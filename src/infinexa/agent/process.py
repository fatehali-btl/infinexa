"""The background process: it owns the engines, the scheduler and the desktop agent. It has no window and no Qt."""

import json
import logging
import os
import secrets
import socket
import sys
import threading
import time
from pathlib import Path

from infinexa import __version__
from infinexa.agent.bindings import head
from infinexa.agent.executor import Executor
from infinexa.agent.server import AgentServer
from infinexa.domain.workflow import Owner
from infinexa.engine.local import LocalEngine
from infinexa.engine.n8n.adapter import GATEWAY, N8nEngine
from infinexa.engine.n8n.compiler import reported_steps
from infinexa.engine.port import Engine
from infinexa.extensions.registry import Registry
from infinexa.kernel import desktop, places
from infinexa.kernel.itself import build, start_apart
from infinexa.kernel.link import GUARD, HOST, LOCK, NOTE, hook_key
from infinexa.kernel.sealed import seal
from infinexa.kernel.single import Lock
from infinexa.kernel.vault import Vault
from infinexa.persistence.database import FILE, Database
from infinexa.persistence.older import take_over
from infinexa.persistence.record_starts import RecordStarts
from infinexa.persistence.runs import AlreadyStarted
from infinexa.scheduling.scheduler import Scheduler

log = logging.getLogger(__name__)
# Seconds between looks at runs in n8n.
FOLLOW = 2
# Seconds between looks at the guard, and how often it is started. More would be a guard that cannot work here.
GUARDED, GUARDS = 10, 5


class Agent:
    def __init__(self, root: Path, vault: Vault | None = None):
        self.root = root
        self.database = Database(root / FILE)
        self.vault = vault or places.vault(root)
        self.executor = Executor(self.database, self.vault)
        self.registry = Registry(self.database, root)
        self.registry.refresh()
        self.local = LocalEngine(self.executor)
        self.n8n = N8nEngine(self.executor, self.vault, lambda: self.server.address)
        self.engines: dict[Owner, Engine] = {Owner.LOCAL: self.local, Owner.N8N: self.n8n}
        self.executor.engines = self.engines
        self.scheduler = Scheduler(
            self.executor.workflows, self.executor.settings, self.engines, head=head, signed_in=desktop.signed_in_at, records=RecordStarts(self.database)
        )
        self.ending = threading.Event()
        self.control = secrets.token_urlsafe(32)
        self.server = self._serve()

    def _serve(self) -> AgentServer:
        # The key of n8n is made when the first workflow is published. Until then nothing may come from there.
        keys = {'control': lambda: self.control, 'gateway': lambda: self.vault.get(GATEWAY)}
        routes = {
            '/control/state': self._state,
            '/control/start': self._start,
            '/control/publish': self._publish,
            '/control/withdraw': self._withdraw,
            '/control/cancel': self._cancel,
            '/control/pause': self._pause,
            '/control/stop_all': self._stop_all,
            '/control/n8n': self._check_n8n,
            '/control/quit': self._quit,
            '/gateway/begin': self._begin,
            '/gateway/step': self._step,
        }
        hook = (lambda ident: self.vault.get(hook_key(ident)), self._hook)
        # n8n keeps the address in its workflows, so the port stays the same from one start to the next.
        wanted = self.executor.settings.get('agent_port')
        try:
            server = AgentServer(wanted or _free_port(), keys, routes, hook)
        except OSError:
            log.warning('Port %s is taken by another program', wanted)
            server = AgentServer(_free_port(), keys, routes, hook)
        port = server.server_address[1]
        if port != wanted:
            self.executor.settings.set('agent_port', port)
            with self.database.write() as c:
                # Workflows in n8n still have the old address. The next start publishes them again.
                c.execute('update engine_links set version=0')
        return server

    def _hook(self, ident: str, body: dict) -> dict:
        """Another program says that it is time. It can start this one approved app and hand over nothing."""
        if body.keys() - {'id'} or not isinstance(body.get('id', ''), str) or len(body.get('id', '')) > 100:
            raise ValueError('Send {} or {"id": "a name that is new for each start"}.')
        self.registry.refresh()
        saved = self.executor.workflows.get(ident)
        if self.executor.settings.get('paused'):
            raise ValueError('All automations are paused.')
        if not saved.active or not saved.approved or saved.workflow.trigger.kind != 'hook':
            raise ValueError('This app is switched off or does not start this way.')
        key = f'hook:{ident}:{body.get("id") or secrets.token_hex(8)}'
        try:
            if any(r.workflow == ident for r in self.executor.runs.open()):
                raise ValueError('This app is still running.')
            return {'run': self.engines[saved.workflow.owner].start(saved, 'Asked by another program', key, [])}
        except AlreadyStarted as again:
            return {'run': again.run}

    # Requests of the window.

    def _state(self, body: dict) -> dict:
        return {'version': __version__, 'paused': self.executor.settings.get('paused'), 'running': len(self.executor.runs.open())}

    def _start(self, body: dict) -> dict:
        if self.executor.settings.get('paused'):
            raise ValueError('All automations are paused. Resume them first.')
        self.registry.refresh()
        saved = self.executor.workflows.get(body['workflow'])
        if not saved.approved:
            raise ValueError('Review and approve this automation first.')
        # key comes from the window, so that a repeated click or request is one start.
        key = f'manual:{body["key"]}'
        if not (earlier := body.get('retry')):
            return {'run': self.engines[saved.workflow.owner].start(saved, 'Started by you', key, [])}
        before = self.executor.runs.get(earlier)
        plan, changed = self.executor.recovery.plan(before, saved), before.version != saved.version
        # Whoever goes on with a changed app has seen what becomes of each step, and it is still the same.
        if (changed or body.get('plan')) and body.get('plan') != plan.token:
            raise ValueError('What would happen is another thing now than what you looked at. Look at it again.')
        return {'run': self.local.start(saved, 'What was left, with the changed app' if changed else 'Only what did not work', key, before.files, earlier)}

    def _publish(self, body: dict) -> dict:
        saved = self.executor.workflows.get(body['workflow'])
        try:
            self.engines[saved.workflow.owner].publish(saved)
        except ValueError as error:
            self.executor.workflows.set_problem(saved.id, str(error))
            raise
        self.executor.workflows.set_problem(saved.id, None)
        return {}

    def _withdraw(self, body: dict) -> dict:
        self.n8n.withdraw(body['workflow'])
        return {}

    def _cancel(self, body: dict) -> dict:
        run = self.executor.runs.get(body['run'])
        self.engines[Owner(run.owner)].cancel(run.id)
        return {}

    def _pause(self, body: dict) -> dict:
        self.executor.settings.set('paused', bool(body['paused']))
        self.database.audit('Paused' if body['paused'] else 'Resumed')
        return {}

    def _stop_all(self, body: dict) -> dict:
        """Emergency stop. Steps are stopped first, because the database may be slow and n8n unreachable."""
        self.executor.cancel()
        self.executor.settings.set('paused', True)
        self.executor.cancel()
        self.database.audit('Emergency stop')
        for run in self.executor.runs.open():
            if run.owner == Owner.N8N:
                try:
                    self.n8n.cancel(run.id)
                except ValueError as error:
                    log.warning('n8n could not be told to stop: %s', error)
        return {}

    def _check_n8n(self, body: dict) -> dict:
        self.n8n.forget()
        health = self.n8n.health()
        return {'ready': health.ready, 'text': health.text}

    def _quit(self, body: dict) -> dict:
        self.ending.set()
        return {}

    # Requests of n8n.

    def _begin(self, body: dict) -> dict:
        return {'run': self.n8n.begin(str(body['workflow']), int(body['version']), str(body['execution']), str(body['run']))}

    def _step(self, body: dict) -> dict:
        run = self.executor.runs.get(str(body['run']))
        if run.owner != Owner.N8N or run.external != str(body['execution']):
            raise ValueError('This execution does not belong to the run.')
        workflow = self.executor.workflows.version(run.workflow, run.version)
        step = workflow.step(str(body['step']))
        states = {s.step: s.state for s in self.executor.runs.steps(run.id)}
        if workflow.on_failure == 'stop' and step.when == 'success' and any(s in ('Failed', 'Conflict', 'Unknown') for s in states.values()):
            from infinexa.kernel.status import Status

            self.executor.runs.close_step(run.id, step.id, Status.CANCELLED, 'Not started, because an earlier step failed.')
        result = self.executor.run_step(run.id, step.id)
        answer: dict = {'ok': result.ok, 'state': result.state, 'repeated': result.repeated}
        if step.id in reported_steps(workflow):
            answer['detail'] = result.detail[-4000:]
        return answer

    # Life.

    def guard(self) -> None:
        """Keep one guard, who starts this process again when it is lost. See guard.py."""
        lock, started = Lock(self.root / GUARD), 0
        while started < GUARDS:
            if not lock.held_elsewhere():
                started += 1
                try:
                    start_apart('--guard')
                except OSError:
                    log.exception('The guard could not be started')
            if self.ending.wait(GUARDED):
                return
        log.error('The guard ended too often. Nobody starts this process again when it is lost while the interface is closed')

    def run(self) -> None:
        self.local.reconcile()
        threading.Thread(target=self.server.serve_forever, name='server', daemon=True).start()
        _write_note(self.root, self.server.server_address[1], self.control)
        log.info('Agent %s %s ready on port %s', __version__, build() or 'from source', self.server.server_address[1])
        guarding = threading.Thread(target=self.guard, name='guard', daemon=True)
        if sys.platform == 'win32':
            guarding.start()
        followed = 0.0
        try:
            while not self.ending.wait(1):
                self.registry.refresh()
                self.scheduler.tick()
                if time.monotonic() - followed > FOLLOW:
                    followed = time.monotonic()
                    self.n8n.reconcile()
        finally:
            self.ending.set()
            if guarding.ident:
                guarding.join(10)  # Whoever ends the program must also find a guard that is just starting.
            self.close()

    def close(self) -> None:
        """Let steps notice the end and record it, then go. What does not stop in time is recorded as unknown."""
        self.executor.cancel()
        end = time.monotonic() + 15
        while self.local.running() and time.monotonic() < end:
            time.sleep(0.05)
        self.server.shutdown()
        self.server.server_close()
        (self.root / NOTE).unlink(missing_ok=True)
        log.info('Agent ended')


def _free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def _write_note(root: Path, port: int, control: str) -> None:
    path = root / NOTE
    part = path.with_suffix('.part')
    file = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(file, 'w', encoding='utf-8') as f:
        json.dump({'pid': os.getpid(), 'port': port, 'key': seal(control), 'version': __version__}, f)
    part.replace(path)


def main() -> int:
    root = places.data_folder()
    lock = Lock(root / LOCK)
    # Nobody sees this process, so a fault goes to the log. Otherwise Windows shows a message and waits for a click.
    try:
        places.start_log(root, 'agent')
        take_over(root)
        if not lock.take_soon():
            return 0  # Another agent already looks after this folder.
        (root / NOTE).unlink(missing_ok=True)  # Left by a process that was killed.
        places.use_work_folder(root)
        places.clear_work_folder(root)
        Agent(root).run()
    except Exception:
        log.exception('The agent stopped because of a fault')
        return 1
    finally:
        lock.release()
    return 0
