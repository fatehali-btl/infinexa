"""Runs workflows in an n8n that the user installed. Nothing of n8n is part of this application."""

import logging
import secrets
import threading
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from infinexa import brand
from infinexa.agent.executor import Executor
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.engines import LIMITS
from infinexa.domain.workflow import Owner
from infinexa.engine.n8n.client import N8nClient, N8nError
from infinexa.engine.n8n.compiler import Target, compile_workflow
from infinexa.engine.port import EngineUnavailable, Health, OutcomeUnknown
from infinexa.kernel import legacy
from infinexa.kernel.link import HEADER, N8N_KEY
from infinexa.kernel.status import LIVE, Status
from infinexa.kernel.vault import Vault
from infinexa.persistence.runs import Run, RunState
from infinexa.persistence.workflows import Saved

log = logging.getLogger(__name__)
GATEWAY, WEBHOOK = 'n8n-gateway-token', 'n8n-webhook-token'
# States of an execution that will not change any more.
ENDED = {'success', 'error', 'canceled', 'crashed'}


class N8nEngine:
    def __init__(self, executor: Executor, vault: Vault, gateway: Callable[[], str], finished: Callable[[Run], object] = lambda run: None):
        self._executor, self._vault, self._gateway, self._finished = executor, vault, gateway, finished
        self._client: N8nClient | None = None
        self._lock = threading.Lock()

    # Connection.

    def client(self) -> N8nClient:
        address, key = self._executor.settings.get('n8n_address'), self._vault.get(N8N_KEY)
        if not address or not key:
            raise EngineUnavailable('n8n is not connected. Add its address and API key under Integrations.')
        if urlsplit(address).hostname not in ('127.0.0.1', 'localhost', '::1'):
            # A server elsewhere could reach the agent only if this computer were opened to the network.
            raise EngineUnavailable('Use an n8n that runs on this computer.')
        with self._lock:
            if self._client is None or self._client.address != address.rstrip('/'):
                self._client = N8nClient(address, key)
            return self._client

    def forget(self) -> None:
        """The address or key changed."""
        with self._lock:
            if self._client:
                self._client.close()
            self._client = None

    def health(self) -> Health:
        try:
            self.client().workflows()
        except N8nError as error:
            return Health(False, 'n8n refused the API key.' if error.status == 401 else str(error))
        except ValueError as error:
            return Health(False, str(error))
        return Health(True, 'Connected')

    def token(self, name: str) -> str:
        value = self._vault.get(name)
        if not value:
            value = secrets.token_urlsafe(32)
            self._vault.set(name, value)
        return value

    def _target(self, path: str) -> Target:
        """The credentials with which n8n and the agent recognise each other. Made once for each n8n."""
        client, settings = self.client(), self._executor.settings
        kept = settings.get('n8n_credentials')
        if kept.get('address') != client.address:
            kept = {
                'address': client.address,
                'called': brand.NAME,
                'header': HEADER,
                'gateway': client.create_credential(f'{brand.NAME} gateway', 'httpHeaderAuth', {'name': HEADER, 'value': self.token(GATEWAY)}),
                'webhook': client.create_credential(f'{brand.NAME} webhook', 'httpHeaderAuth', {'name': HEADER, 'value': self.token(WEBHOOK)}),
            }
            settings.set('n8n_credentials', kept)
        accounts = {c['type']: c['id'] for c in client.credentials()}
        return Target(self._gateway(), kept['gateway'], kept['webhook'], path, accounts, kept.get('called', legacy.N8N_NAME))

    def _header(self) -> str:
        """What the credential in n8n asks for. One that was made under the earlier name keeps its header."""
        return self._executor.settings.get('n8n_credentials').get('header', legacy.TOKEN_HEADER)

    # Workflows.

    def publish(self, saved: Saved) -> None:
        self._executor.check_approval(saved.id, saved.version)
        client, workflows = self.client(), self._executor.workflows
        link = workflows.link(saved.id)
        # A path for each version, so that a start never reaches the translation of an earlier one.
        path = f'{brand.IDENTIFIER}-' + secrets.token_hex(16)
        target = self._target(path)
        for step in saved.workflow.steps:
            node = CATALOGUE[step.capability].node
            if node and node.credential and node.credential not in target.accounts:
                raise ValueError(f'{CATALOGUE[step.capability].title}: connect the account in n8n first, under Credentials.')
        body = compile_workflow(saved.id, saved.version, saved.workflow, target)
        external = link['external'] if link else ''
        if external:
            try:
                client.unpublish(external)
                client.update_workflow(external, body)
            except N8nError as error:
                if error.status != 404:
                    raise
                external = ''
        if not external:
            external = client.create_workflow(body, once=path)['id']
        workflows.set_link(saved.id, saved.version, external, path, False)
        client.publish(external)
        workflows.set_link(saved.id, saved.version, external, path, True)

    def withdraw(self, ident: str) -> None:
        link = self._executor.workflows.link(ident)
        if link and link['active']:
            self.client().unpublish(link['external'])
            self._executor.workflows.set_link(ident, link['version'], link['external'], link['path'], False)

    def start(self, saved: Saved, reason: str, start_key: str, files: list[str], retry: str = '', given: dict[str, Any] | None = None) -> str:
        if retry and not LIMITS[Owner.N8N].going_on:
            raise ValueError('n8n cannot go on with an earlier run. Run the automation as a whole.')
        workflow = self._executor.check_approval(saved.id, saved.version)
        client = self.client()
        link = self._executor.workflows.link(saved.id)
        if not link or link['version'] != saved.version or not link['active']:
            self.publish(saved)
            link = self._executor.workflows.link(saved.id)
        if link is None:
            raise ValueError('The automation is not in n8n.')
        run = self._executor.runs.begin(saved.id, saved.version, workflow, reason, start_key, files=files, given=given)
        try:
            client.webhook(link['path'], self._header(), self.token(WEBHOOK), {'run': run})
        except OutcomeUnknown:
            # n8n may have started it. The agent still accepts the execution, and reconcile() closes the run if none comes.
            log.warning('The start of run %s was not confirmed', run)
        except (EngineUnavailable, N8nError) as error:
            self._close(run, f'n8n did not start the automation. Nothing was done. {error}')
            raise EngineUnavailable(f'n8n did not start the automation. Nothing was done. {error}') from error
        return run

    def cancel(self, run: str) -> None:
        self._executor.cancel(run)
        external = self._executor.runs.get(run).external
        if external:
            try:
                self.client().stop(external)
            except N8nError as error:
                # It ended by itself in the meantime.
                if error.status not in (404, 409):
                    raise

    # Results.

    def begin(self, ident: str, version: int, execution: str, run: str) -> str:
        """An execution reports that it has started. Returns its run, or refuses one that must not go on."""
        saved = self._executor.workflows.get(ident)
        if not saved.active or saved.version != version:
            raise ValueError('This automation is switched off or was changed.')
        workflow = self._executor.check_approval(ident, version)
        if self._executor.settings.get('paused'):
            raise ValueError('All automations are paused.')
        if not run:
            # n8n owns the schedule, so the run begins there. One execution is one run.
            run = self._executor.runs.begin(ident, version, workflow, 'Schedule', f'n8n:{ident}:{execution}', external=execution)
        elif self._executor.runs.get(run).workflow != ident or not self._executor.runs.attach(run, execution):
            raise ValueError('This start was already handled.')
        return run

    def reconcile(self) -> None:
        import time

        for run in self._executor.runs.open():
            if run.owner != 'n8n':
                continue
            if run.external is None:
                if time.time() - run.started > 90:
                    self._close(run.id, 'n8n never began this run. Nothing was done.')
                continue
            try:
                execution = self.client().execution(run.external, data=True)
            except N8nError as error:
                if error.status == 404:
                    self._close(run.id, 'n8n no longer knows this execution.', RunState.UNKNOWN)
                continue
            except ValueError:
                # Unreachable just now. The run stays open until n8n answers again.
                continue
            self._sync(run, execution)

    def _sync(self, run: Run, execution: dict) -> None:
        workflow = self._executor.workflows.version(run.workflow, run.version)
        result = (execution.get('data') or {}).get('resultData') or {}
        done = result.get('runData') or {}
        for step in workflow.steps:
            if CATALOGUE[step.capability].runs_on != 'n8n' or step.id not in done:
                continue
            failed = done[step.id][-1].get('error') or _on_error_output(done[step.id][-1])
            if self._executor.runs.step(run.id, step.id).state in LIVE:
                self._executor.runs.close_step(run.id, step.id, Status.FAILED if failed else Status.COMPLETED, _reason(failed) if failed else 'Sent')
        if execution.get('status') not in ENDED:
            return
        if any(s.state is Status.RUNNING for s in self._executor.runs.steps(run.id)) and self._executor.busy():
            # n8n gave up waiting, but the step on this computer is still at work.
            return
        for step in workflow.steps:
            state = self._executor.runs.step(run.id, step.id).state
            if state is Status.PENDING and execution['status'] == 'success':
                self._executor.runs.close_step(run.id, step.id, Status.NOT_APPLICABLE, 'Not needed. Its condition was not met.')
        cancelled = execution['status'] == 'canceled'
        self._close(run.id, _reason(result.get('error')) if execution['status'] in ('error', 'crashed') else '', RunState.CANCELLED if cancelled else None)

    def _close(self, run: str, problem: str, state: RunState | None = None) -> None:
        self._executor.runs.finish(run, problem, state)
        self._finished(self._executor.runs.get(run))


def _on_error_output(result: dict) -> dict | None:
    """With an error output the node counts as successful and hands the error on."""
    outputs = (result.get('data') or {}).get('main') or []
    if len(outputs) > 1 and outputs[1]:
        error = outputs[1][0].get('json', {}).get('error', 'Failed')
        return error if isinstance(error, dict) else {'message': str(error)}
    return None


def _reason(error: dict | None) -> str:
    if not error:
        return 'n8n reported an error without a reason.'
    return ' '.join(str(error[k]) for k in ('message', 'description') if error.get(k))
