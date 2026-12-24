"""What the screens may ask for. They reach data, engines and secrets only through this."""

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from autopilot_next.agent import bindings
from autopilot_next.app.agent_client import AgentClient
from autopilot_next.app.assistant import Assistant
from autopilot_next.domain import validation
from autopilot_next.domain.capabilities import CATALOGUE, Risk
from autopilot_next.domain.workflow import FileTrigger, GitTrigger, HookTrigger, Owner, RunTrigger, ScheduleTrigger, SystemTrigger, Workflow
from autopilot_next.extensions.registry import Registry
from autopilot_next.kernel import places
from autopilot_next.kernel.link import HEADER, HOST, N8N_KEY, hook_key
from autopilot_next.kernel.vault import Vault
from autopilot_next.persistence.conversations import Conversations
from autopilot_next.persistence.database import Database
from autopilot_next.persistence.memories import Memories
from autopilot_next.persistence.runs import Run, Runs, RunState, RunStep
from autopilot_next.persistence.settings import Settings
from autopilot_next.persistence.workflows import Saved, Workflows
from autopilot_next.scheduling import calendar
from autopilot_next.scheduling.watch import present

if TYPE_CHECKING:
    from autopilot_next.agent.executor import Executor


@dataclass(frozen=True)
class Review:
    """Everything a person needs to decide. Approval covers exactly this version."""

    saved: Saved
    risks: list[Risk]
    lines: list[tuple[str, str, str]]
    when: str
    problems: list[validation.Problem]


def _there(workflow: Workflow) -> dict | None:
    """The files that are no event, noted now, because one can arrive before the scheduler looks for the first time."""
    t = workflow.trigger
    if isinstance(t, GitTrigger):
        try:
            return {'commit': bindings.head(t.folder, t.branch)}
        except (OSError, RuntimeError, ValueError):
            return None
    return present(t.folder, t.pattern, t.subfolders) if isinstance(t, FileTrigger) else None


class Services:
    def __init__(self, root: Path, vault: Vault | None = None):
        self.root = root
        self._database = self.database = Database(root / 'studio-next.sqlite')
        self.workflows, self.runs, self.settings = Workflows(self._database), Runs(self._database), Settings(self._database)
        self.conversations, self.memories = Conversations(self._database), Memories(self._database)
        self.vault = vault or Vault(places.profile(root))
        self.agent = AgentClient(root)
        self.registry = Registry(self._database, root, self.vault)
        self.registry.refresh()
        self.assistant = Assistant(self.conversations, self.settings, self.vault)

    @cached_property
    def _executor(self) -> 'Executor':
        """Only for previews, which change nothing. Automations run in the background process."""
        from autopilot_next.agent.executor import Executor

        return Executor(self._database, self.vault)

    def pulse(self) -> tuple[int, ...]:
        """Changes whenever anything was written. Cheap enough to ask for all the time."""
        found = []
        for name in (self._database.path, self._database.path.with_name(self._database.path.name + '-wal')):
            try:
                state = name.stat()
                found += [state.st_mtime_ns, state.st_size]
            except OSError:
                found.append(0)
        return tuple(found)

    # Drafts and approval.

    @staticmethod
    def with_owner(workflow: Workflow) -> Workflow:
        return workflow.model_copy(update={'owner': validation.owner_for(workflow)})

    def save(self, workflow: Workflow, ident: str = '', origin: str = 'editor') -> Saved:
        """Save a draft, complete or not. Nothing runs before approval."""
        workflow = self.with_owner(workflow)
        before = self.workflows.get(ident) if ident else None
        saved = self.workflows.save(workflow, ident, origin)
        if before and before.active and before.workflow.owner is Owner.N8N and not saved.active:
            self.agent.withdraw(ident)
        return saved

    def review(self, ident: str) -> Review:
        saved = self.workflows.get(ident)
        found = validation.problems(saved.workflow)
        lines = []
        for step in saved.workflow.steps:
            capability = CATALOGUE.get(step.capability)
            if capability:
                lines.append((step.title or capability.title, describe(saved.workflow, step.id), capability.access))
        return Review(saved, validation.risks(saved.workflow), lines, when(saved.workflow), found)

    def preview(self, workflow: Workflow, report: Callable[[str, str], None], stop: threading.Event | None = None) -> bool:
        """Try every step without its effect. report gets the id of a step and a line. False when one would fail."""
        validation.validate(self.with_owner(workflow))
        good = True
        for step in workflow.ordered():
            try:
                self._executor.preview(step, lambda text, ident=step.id: report(ident, str(text)), stop)
            except (ValueError, OSError, RuntimeError) as error:
                good = False
                report(step.id, f'Would not work: {error}')
            except Exception as error:  # noqa: BLE001  Outcome is not a ValueError. Its text is meant for the user.
                good = False
                report(step.id, f'Would be skipped: {error}')
        return good

    def approve(self, review: Review) -> Saved:
        """Approve what was shown. Fails when it changed in the meantime."""
        saved = review.saved
        validation.validate(saved.workflow)
        self._no_circle(saved)
        bound, risks = bindings.of_workflow(saved.workflow), [str(r) for r in review.risks]
        self.workflows.approve(saved.id, saved.version, saved.workflow.behaviour(), bound, risks, _there(saved.workflow))
        self._database.audit('Approved', f'{saved.workflow.name}, version {saved.version}')
        if saved.workflow.owner is Owner.N8N:
            try:
                self.agent.publish(saved.id)
            except ValueError:
                self.workflows.switch(saved.id, False)
                raise
        return self.workflows.get(saved.id)

    def _no_circle(self, saved: Saved) -> None:
        """Apps that follow each other in a circle would never stop."""
        trigger, seen = saved.workflow.trigger, {saved.id}
        while isinstance(trigger, RunTrigger):
            if trigger.workflow in seen:
                raise ValueError('These apps would start each other for ever. Choose another app to follow.')
            seen.add(trigger.workflow)
            trigger = self.workflows.get(trigger.workflow).workflow.trigger

    def new_hook_key(self, ident: str) -> dict[str, str]:
        """A fresh key for the program that starts this app. The earlier one stops working. It is shown once."""
        if self.workflows.get(ident).workflow.trigger.kind != 'hook':
            raise ValueError('This app does not start this way.')
        key = secrets.token_urlsafe(32)
        self.vault.set(hook_key(ident), key)
        self._database.audit('Key for another program made', self.workflows.get(ident).workflow.name)
        return {'address': f'http://{HOST}:{self.settings.get("agent_port")}/hook/{ident}', 'header': HEADER, 'key': key}

    def tidy(self, runs: int, chats: int) -> int:
        """Delete what is older than so many days. 0 keeps everything. What nobody has cleared up stays."""
        gone = 0
        with self._database.write() as c:
            if runs:
                old = "finished is not null and finished<? and state<>'Unknown'"
                limit = time.time() - runs * 86400
                for table in ('run_steps', 'decisions', 'notices'):
                    c.execute(f'delete from {table} where run in (select id from runs where {old})', (limit,))
                gone += c.execute(f'delete from runs where {old}', (limit,)).rowcount
            if chats:
                old, limit = 'pinned=0 and updated<?', time.time() - chats * 86400
                c.execute(f'delete from messages where conversation in (select id from conversations where {old})', (limit,))
                gone += c.execute(f'delete from conversations where {old}', (limit,)).rowcount
        if gone:
            self._database.audit('Old entries deleted', f'{gone} runs and chats')
        return gone

    def reject(self, ident: str) -> None:
        saved = self.workflows.get(ident)
        self.workflows.reject(ident, saved.version)
        self._database.audit('Rejected', saved.workflow.name)

    def revoke(self, ident: str) -> None:
        saved = self.workflows.get(ident)
        self.workflows.revoke(ident)
        self._database.audit('Approval withdrawn', saved.workflow.name)
        if saved.workflow.owner is Owner.N8N:
            self.agent.withdraw(ident)

    def switch(self, ident: str, active: bool) -> None:
        saved = self.workflows.get(ident)
        self.workflows.switch(ident, active, _there(saved.workflow) if active else None)
        if saved.workflow.owner is Owner.N8N:
            (self.agent.publish if active else self.agent.withdraw)(ident)

    def remove(self, ident: str) -> None:
        saved = self.workflows.get(ident)
        self.workflows.remove(ident)
        self.vault.remove(hook_key(ident))
        if saved.workflow.owner is Owner.N8N:
            self.agent.withdraw(ident)

    def upcoming(self, limit: int = 5) -> list[tuple[float, Saved]]:
        """The next planned starts."""
        if self.settings.get('paused'):
            return []
        now, found = time.time(), []
        for saved in self.workflows.all():
            if saved.active and saved.approved and isinstance(saved.workflow.trigger, ScheduleTrigger):
                at = calendar.upcoming(saved.workflow.trigger.cron, saved.workflow.trigger.zone, now)
                if at:
                    found.append((at, saved))
        return sorted(found, key=lambda x: x[0])[:limit]

    def waiting(self) -> list[Saved]:
        """Automations that need a decision."""
        return [s for s in self.workflows.all() if not s.approved and not s.rejected]

    # Runs.

    def start(self, ident: str, retry: str = '') -> str:
        """retry is an earlier run. What worked in it is not done again."""
        return self.agent.start(ident, retry)

    def explain(self, run: Run, steps: list[RunStep]) -> str:
        """A failure in plain words, with what to do next."""
        workflow = self.workflows.version(run.workflow, run.version)
        if run.state is RunState.UNKNOWN:
            return 'It was cut off, so nobody knows whether the last step took effect. Look at the result yourself before you run it again.'
        bad = next((s for s in steps if s.state in ('Failed', 'Conflict')), None)
        if bad is None:
            return run.problem
        title = workflow.step(bad.step).title or CATALOGUE[workflow.step(bad.step).capability].title
        if bad.state == 'Conflict':
            return f'“{title}” stopped, because both branches changed the same lines. Your branch is unchanged. Merge it by hand, then run this again.'
        reason = bad.detail.strip().splitlines()[-1] if bad.detail.strip() else 'No reason was given.'
        return f'“{title}” did not work. {reason}'

    # Connections.

    def connect_n8n(self, address: str, key: str = '') -> tuple[bool, str]:
        self.settings.set('n8n_address', address.strip().rstrip('/'))
        if key:
            self.vault.set(N8N_KEY, key.strip())
        return self.agent.check_n8n()

    def disconnect_n8n(self) -> None:
        self.vault.remove(N8N_KEY)
        self.settings.set('n8n_address', '')
        self.agent.check_n8n()

    def n8n_known(self) -> bool:
        return bool(self.settings.get('n8n_address') and self.vault.get(N8N_KEY))

    def integrity(self) -> str:
        """What is wrong with the data file, or ''."""
        found = self._database.read('pragma quick_check')[0][0]
        return '' if found == 'ok' else str(found)

    def audit(self, limit: int = 200) -> list[tuple[float, str, str]]:
        return [tuple(r) for r in self._database.read('select at,event,detail from audit order by id desc limit ?', limit)]


def when(workflow: Workflow) -> str:
    trigger = workflow.trigger
    if isinstance(trigger, ScheduleTrigger):
        return calendar.in_words(trigger.cron) + (f' ({trigger.zone})' if trigger.zone else '')
    if isinstance(trigger, FileTrigger):
        does = {'New file': 'arrives', 'Changed file': 'changes', 'Renamed file': 'gets another name', 'Deleted file': 'is deleted'}[trigger.event]
        return f'When {trigger.pattern} {does} in {trigger.folder or "a folder you choose"}'
    if isinstance(trigger, GitTrigger):
        return f'When {trigger.branch or "a branch"} gets a new commit in {trigger.folder or "a repository you choose"}'
    if isinstance(trigger, RunTrigger):
        return {'success': 'After another app has worked', 'failure': 'After another app had a problem', 'any': 'After another app has finished'}[
            trigger.result
        ]
    if isinstance(trigger, HookTrigger):
        return 'When another program on this computer asks for it'
    if isinstance(trigger, SystemTrigger):
        return 'After you sign in to this computer'
    return 'When you start it'


def describe(workflow: Workflow, ident: str) -> str:
    """One line about the settings of a step."""
    step = workflow.step(ident)
    p = {**CATALOGUE[step.capability].defaults(), **step.params}
    match step.capability:
        case 'files.backup':
            keep = f', keep the newest {p["keep"]}' if p['keep'] else ', keep all'
            return f'{p["folder"] or "(folder)"} → {p["destination"] or "(where?)"}{keep}'
        case 'git.reverse_merge':
            return f'{p["folder"]}: {p["remote"]}/{p["source"]} into {p["target"]}' + (', then push' if p['push'] else '')
        case 'files.find':
            return f'{p["pattern"]} in {p["folder"]}'
        case 'script.run':
            return f'{p["language"]} in {p["folder"]}'
        case 'apps.open':
            return p['app']
        case 'files.check_table':
            return f'Columns: {p["columns"]}' if p['columns'] else 'Opens and has a first row'
    shown = [str(p[x.name]) for x in CATALOGUE[step.capability].params if x.kind != 'long_text' and p[x.name] not in ('', None)]
    return ', '.join(shown[:3])
