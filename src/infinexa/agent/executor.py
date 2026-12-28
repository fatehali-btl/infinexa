"""Runs one approved step on this computer. Every engine has to come through here.

The settings of a step are read from the approved version, never from the caller. The ledger hands a step out once,
so a repeated request gets the recorded result instead of a second effect.
"""

import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from infinexa.agent import bindings
from infinexa.agent.operations import operation
from infinexa.agent.review import parameters, preview
from infinexa.agent.task import Task
from infinexa.domain.capabilities import CATALOGUE, OTHER_APP, UNAVAILABLE
from infinexa.domain.validation import MENTION
from infinexa.domain.workflow import FROM_TRIGGER, FileTrigger, Owner, Step, Workflow
from infinexa.engine.port import Engine
from infinexa.kernel.outcomes import Outcome, Skip
from infinexa.kernel.status import SUCCESS, Status
from infinexa.kernel.vault import Vault
from infinexa.persistence.database import Database
from infinexa.persistence.runs import Run, Runs, RunState, RunStep, step_key
from infinexa.persistence.settings import Settings
from infinexa.persistence.workflows import Workflows

log = logging.getLogger(__name__)
# Ordinary ways to fail: a missing file, no network, a program that ends with an error. Anything else is a fault.
EXPECTED = (Outcome, ValueError, OSError, RuntimeError)
# Capabilities that change nothing in the folders they name, so they need not wait for each other.
_SHARING = {'apps.open', 'web.check', 'notify.show', 'person.approve', 'control.check', 'history.first_time', 'system.disk_space', OTHER_APP}


def _why(error: Exception) -> str:
    """Python writes paths with doubled backslashes."""
    return f'{error.strerror} {error.filename or ""}'.strip() if isinstance(error, OSError) and error.strerror else str(error)


class NotAllowed(ValueError):
    """The request is not covered by an approval."""


@dataclass
class Result:
    state: Status
    detail: str
    files: list[str]
    # True when an earlier request did the work.
    repeated: bool = False

    @property
    def ok(self) -> bool:
        return self.state in SUCCESS


class Executor:
    def __init__(self, database: Database, vault: Vault | None = None):
        self._database, self._vault = database, vault
        self.workflows, self.runs, self.settings = Workflows(database), Runs(database), Settings(database)
        self._lock = threading.Lock()
        self._stops: dict[tuple[str, str], threading.Event] = {}
        self._cancelled: set[str] = set()
        self._busy: set[Path] = set()
        # Every engine adds itself, so that a step can run an app of either.
        self.engines: dict[Owner, Engine] = {}
        # A run that repeats what did not work in an earlier one, and that one.
        self.repeats: dict[str, str] = {}

    # Permission.

    def check_approval(self, ident: str, version: int) -> Workflow:
        """The approved workflow, or NotAllowed. Also refuses when a folder, script program or remote has changed."""
        workflow = self.workflows.version(ident, version)
        approval = self.workflows.approval(ident, version)
        if approval is None or approval.behaviour != workflow.behaviour():
            raise NotAllowed('This version has no valid approval. Review it again.')
        for step in workflow.steps:
            if step.capability not in CATALOGUE:
                raise NotAllowed(UNAVAILABLE.get(step.capability, f'“{step.capability}” is not available.'))
            self._check_step(step, approval.bindings)
        return workflow

    def _check_step(self, step: Step, approved: dict[str, dict[str, str]]) -> None:
        if CATALOGUE[step.capability].runs_on != 'desktop':
            return
        try:
            now = bindings.of_step(step, self.workflows)
        except (OSError, RuntimeError) as error:
            raise NotAllowed(f'{CATALOGUE[step.capability].title}: a folder or program cannot be reached. {_why(error)}') from error
        if now != approved.get(step.id) and step.capability == OTHER_APP:
            raise NotAllowed('The app that a step runs was changed since you approved this one. Review this app again.')
        if now != approved.get(step.id):
            raise NotAllowed(f'{CATALOGUE[step.capability].title}: a folder, program or Git address changed since you approved it.')

    # Cancelling.

    def cancel(self, run: str = '') -> None:
        """Stop a run, or everything. A step notices at its next check."""
        with self._lock:
            for (owner, _), stop in self._stops.items():
                if not run or owner == run:
                    stop.set()
            if run:
                self._cancelled.add(run)
        if not run:
            for item in self.runs.open():
                self._cancelled.add(item.id)

    def cancelled(self, run: str) -> bool:
        return run in self._cancelled

    def busy(self) -> bool:
        return bool(self._stops)

    # Work.

    def run_step(self, run: str, ident: str) -> Result:
        """Do one step of a run that was started from an approved workflow. Never raises for an ordinary failure."""
        record = self.runs.get(run)
        workflow = self.workflows.version(record.workflow, record.version)
        step = workflow.step(ident)
        if step.capability not in CATALOGUE:
            raise NotAllowed(UNAVAILABLE.get(step.capability, 'This step is not available.'))
        if CATALOGUE[step.capability].runs_on != 'desktop':
            raise NotAllowed('This step does not run on this computer.')
        stop = threading.Event()
        with self._lock:
            if self.settings.get('paused') or run in self._cancelled:
                stop.set()
            if not self.runs.claim(run, ident):
                return self._recorded(self.runs.step(run, ident))
            self._stops[run, ident] = stop
        lines: list[str] = []
        held: set[Path] = set()
        task = None
        try:

            def note(text: object) -> None:
                lines.append(str(text))
                self.runs.progress(run, ident, '\n'.join(lines))

            approval = self.workflows.approval(record.workflow, record.version)
            if approval is None or approval.behaviour != workflow.behaviour():
                raise NotAllowed('The approval was withdrawn.')
            self._check_step(step, approval.bindings)
            action = self._filled(run, step, parameters(step))
            task = Task(action['folder'], stop, step.timeout, note)
            task.run, task.step = run, step.id
            task.database, task.workflow = self._database, record.workflow
            task.secrets = self._secret
            task.capture = True
            task.begin = lambda: self._begin_other(task, record, step, approval.bindings)
            task.halt = self._halt_other
            task.check()
            self._give_files(task, workflow, record.files, run, step)
            held = self._reserve(task, step, action)
            state = self._attempt(task, step, action)
        except Exception as error:
            if not isinstance(error, EXPECTED):
                log.exception('Unexpected error in %s', step.capability)
            state = error.status if isinstance(error, Outcome) else Status.FAILED
            lines.append(str(error) or type(error).__name__)
        finally:
            with self._lock:
                self._busy -= held
        files = [str(p) for p in task.output] if task else []
        detail = '\n'.join(lines)
        self.runs.close_step(run, ident, state, detail, files, task.data if task else {})
        with self._lock:
            self._stops.pop((run, ident), None)
        return Result(state, self.runs.step(run, ident).detail, files)

    preview = staticmethod(preview)

    # Another app as a step.

    def _begin_other(self, task: Task, record: Run, step: Step, approved: dict[str, dict[str, str]]) -> str:
        """Start the approved content of the other app, never another one: what was compared here is the version that starts."""
        saved = self.workflows.get(step.params['app'])
        if self.workflows.covered(saved) != approved[step.id]['content']:
            raise NotAllowed(f'“{saved.workflow.name}” was changed since you approved this app. Review this app again.')
        engine = self.engines.get(saved.workflow.owner)
        if engine is None:
            raise NotAllowed(f'“{saved.workflow.name}” cannot run here.')
        key, reason = step_key(record.id, step.id), f'Step of {record.name}'
        if before := self._before(task, record.id, step.id):
            task.data['before'] = before.id
            if before.state is RunState.UNKNOWN or before.finished is None:
                raise ValueError(f'Say first in the earlier run of “{before.name}” what became of it.')
            if before.workflow == saved.id and before.version == saved.version and before.state is not RunState.COMPLETED and before.owner == Owner.LOCAL:
                return engine.start(saved, f'{reason}, only what did not work', key, before.files, before.id)
        return engine.start(saved, reason, key, [])

    def _before(self, task: Task, run: str, step: str) -> Run | None:
        """The run of the other app that this one repeats. An attempt that never got to it hands the earlier one on."""
        if not (earlier := self.repeats.get(run)):
            return None
        if found := self.runs.inner(earlier, step):
            return found
        known = self.runs.step(earlier, step).data.get('before')
        return self.runs.get(known) if known else None

    def _halt_other(self, run: str) -> None:
        self.engines[Owner(self.runs.get(run).owner)].cancel(run)

    def _secret(self, extension: str, name: str) -> str:
        return self._vault.get(f'extension:{extension}:{name}') if self._vault else ''

    def _filled(self, run: str, step: Step, action: dict[str, Any]) -> dict[str, Any]:
        """The settings with [[step]] and [[step.value]] replaced. Only texts can hold them, never a folder, branch or program."""

        def result(match: re.Match[str]) -> str:
            earlier = self.runs.step(run, match[1])
            return str(earlier.data.get(match[2], '')) if match[2] else f'{earlier.state}. {earlier.detail}'.strip()

        texts = {p.name for p in CATALOGUE[step.capability].params if p.kind in ('text', 'long_text')}
        return {k: MENTION.sub(result, v) if k in texts and isinstance(v, str) else v for k, v in action.items()}

    def _attempt(self, task: Task, step: Step, action: dict[str, Any]) -> Status:
        """Only work that changes nothing is tried again."""
        left = step.retries if CATALOGUE[step.capability].repeatable else 0
        wait = 1.0
        while True:
            try:
                return Status(operation(step.capability)(task, action, False) or Status.COMPLETED)
            except TimeoutError:
                raise
            except (OSError, RuntimeError) as error:
                if not left:
                    raise
                left -= 1
                task.log(f'Trying again after: {error}')
                task.stop.wait(wait)
                wait *= 2

    def _give_files(self, task: Task, workflow: Workflow, started_with: list[str], run: str, step: Step) -> None:
        if not step.files_from:
            return
        if step.files_from == FROM_TRIGGER:
            names = started_with
            root = workflow.trigger.folder if isinstance(workflow.trigger, FileTrigger) else ''
        else:
            names = self.runs.step(run, step.files_from).files
            root = workflow.step(step.files_from).params.get('folder', '')
        task.files = tuple(Path(name) for name in names)
        if root:
            task.files_root = Path(root).resolve()

    def _reserve(self, task: Task, step: Step, action: dict[str, Any]) -> set[Path]:
        """Two steps never work in the same folder at once, whichever run or engine they belong to."""
        if step.capability in _SHARING:
            return set()
        names = [p.name for p in CATALOGUE[step.capability].params if p.kind == 'folder']
        places = {Path(action[name]).resolve() for name in names if action.get(name)}
        if step.capability.startswith('git.'):
            places.add((task.folder / task.git('rev-parse', '--git-common-dir')).resolve())
        # Copies of several folders may go to one place, because every copy gets a folder of its own.
        if step.capability == 'files.backup':
            places.discard(Path(action['destination']).resolve())
        with self._lock:
            if any(p.is_relative_to(q) or q.is_relative_to(p) for p in places for q in self._busy):
                raise Skip('Another automation is working in this folder.')
            self._busy |= places
        return places

    @staticmethod
    def _recorded(step: RunStep) -> Result:
        if step.state is Status.RUNNING:
            raise NotAllowed('This step is already at work.')
        if step.state is Status.PENDING:
            raise NotAllowed('This run has ended.')
        return Result(step.state, step.detail, step.files, repeated=True)
