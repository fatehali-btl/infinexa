"""Runs one approved step on this computer. Every engine has to come through here.

The settings of a step are read from the approved version, never from the caller. The ledger hands a step out once,
so a repeated request gets the recorded result instead of a second effect.
"""

import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from infinexa.agent import bindings
from infinexa.agent.operations import operation
from infinexa.agent.review import parameters, preview
from infinexa.agent.task import Task
from infinexa.domain.capabilities import CATALOGUE, OTHER_APP, UNAVAILABLE
from infinexa.domain.validation import MENTION, ROW
from infinexa.domain.workflow import FROM_TRIGGER, FileTrigger, Owner, RecordTrigger, Step, Workflow
from infinexa.engine.port import Engine
from infinexa.kernel.encoding import encode
from infinexa.kernel.outcomes import Outcome, Skip
from infinexa.kernel.status import DONE, NUMBER, SUCCESS, TIME, Status, combined
from infinexa.kernel.vault import Vault
from infinexa.persistence.database import Database
from infinexa.persistence.recovery import Recovery
from infinexa.persistence.runs import Run, RunRow, Runs, RunState, RunStep, cleaned, row_step, step_key
from infinexa.persistence.settings import Settings
from infinexa.persistence.workflows import Workflows

log = logging.getLogger(__name__)
# Ordinary ways to fail: a missing file, no network, a program that ends with an error. Anything else is a fault.
EXPECTED = (Outcome, ValueError, OSError, RuntimeError)
# Capabilities that change nothing in the folders they name, so they need not wait for each other.
_MENTIONED = re.compile(f'(?:{ROW.pattern})|(?:{MENTION.pattern})')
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


# State, files and values of finished work.
type Done = tuple[Status, list[str], dict[str, Any]]


@dataclass(frozen=True)
class _Job:
    """One step of a run, taken from the approved version."""

    record: Run
    workflow: Workflow
    step: Step
    stop: threading.Event


def _about(name: str) -> dict[str, str]:
    path = Path(name)
    return {'name': path.name, 'path': str(path), 'folder': str(path.parent)}


@dataclass(frozen=True)
class Found:
    """One row or file that a step runs for."""

    n: int
    values: dict[str, str]
    file: str
    title: str

    @classmethod
    def of_file(cls, n: int, name: str) -> 'Found':
        return cls(n, _about(name), name, Path(name).name)

    def kept(self) -> dict[str, Any]:
        return {'values': self.values, 'file': self.file}


class Executor:
    def __init__(self, database: Database, vault: Vault | None = None):
        self._database, self._vault = database, vault
        self.workflows, self.runs, self.settings = Workflows(database), Runs(database), Settings(database)
        self.recovery = Recovery(self.workflows, self.runs)
        self._lock = threading.Lock()
        self._stops: dict[tuple[str, str], threading.Event] = {}
        self._cancelled: set[str] = set()
        self._busy: set[Path] = set()
        # Every engine adds itself, so that a step can run an app of either.
        self.engines: dict[Owner, Engine] = {}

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

        def note(text: object) -> None:
            lines.append(str(text))
            self.runs.progress(run, ident, '\n'.join(lines))

        job = _Job(record, workflow, step, stop)
        try:
            state, files, data = self._each(job, note) if step.over else self._once(job, note)
        except Exception as error:
            log.exception('Unexpected error around %s', step.capability)
            state, files, data = Status.UNKNOWN if step.over else Status.FAILED, [], {}
            lines.append(str(error) or type(error).__name__)
        self.runs.close_step(run, ident, state, '\n'.join(lines), files, data)
        with self._lock:
            self._stops.pop((run, ident), None)
        return Result(state, self.runs.step(run, ident).detail, files)

    def _once(self, job: '_Job', note: Callable[[object], None], item: 'Found | None' = None) -> Done:
        """The work itself, for the whole step or for one row of it. A failure is a result and is not raised."""
        run, step, held, task = job.record.id, job.step, set(), None
        try:
            approval = self.workflows.approval(job.record.workflow, job.record.version)
            if approval is None or approval.behaviour != job.workflow.behaviour():
                raise NotAllowed('The approval was withdrawn.')
            self._check_step(step, approval.bindings)
            action = self._filled(run, step, parameters(step), item)
            task = Task(action['folder'], job.stop, step.timeout, note)
            task.run, task.step = run, row_step(step.id, item.n) if item else step.id
            task.database, task.workflow = self._database, job.record.workflow
            task.secrets = self._secret
            task.capture = True
            task.begin = lambda: self._begin_other(job.record, step, approval.bindings)
            task.halt = self._halt_other
            task.check()
            if item and item.file and CATALOGUE[step.capability].needs_files:
                task.files, task.files_root = (Path(item.file),), self._root(job.workflow, step.over)
            elif not item:
                self._give_files(task, job.workflow, job.record.files, run, step)
            held = self._reserve(task, step, action)
            state = self._attempt(task, step, action)
        except Exception as error:
            if not isinstance(error, EXPECTED):
                log.exception('Unexpected error in %s', step.capability)
            state = error.status if isinstance(error, Outcome) else Status.FAILED
            if task and isinstance(error, TimeoutError) and time.monotonic() >= task.deadline:
                task.data = {**task.data, TIME: step.timeout}
            note(str(error) or type(error).__name__)
        finally:
            with self._lock:
                self._busy -= held
        return state, [str(p) for p in task.output] if task else [], task.data if task else {}

    # A step for each row or file that an earlier one found.

    def _each(self, job: '_Job', note: Callable[[object], None]) -> Done:
        """One after the other, each with a result of its own. More than were allowed is refused before the first one."""
        run, step = job.record.id, job.step
        found = self._found(job)
        if len(found) > step.most:
            note(f'{len(found)} were found, and this step may run for {step.most} at most. Nothing was done.')
            return Status.FAILED, [], {NUMBER: len(found)}
        if not found:
            record = step.over == FROM_TRIGGER and isinstance(job.workflow.trigger, RecordTrigger)
            note('No record started this run, so there was nothing to do.' if record else 'Nothing was found, so there was nothing to do.')
            return Status.COMPLETED, [], {}
        before = self._done_before(run, step.id)
        # Compared as they are kept, so that something left out of the history does not look like another row.
        earlier = [done.pop() if (done := before.get(encode(cleaned(f.kept())))) else None for f in found]
        self.runs.open_rows(run, step.id, [(f.title, f.kept(), row) for f, row in zip(found, earlier, strict=True)])
        states, files = [], []
        for item, row in zip(found, earlier, strict=True):
            failed = combined(states) in (Status.FAILED, Status.UNKNOWN) and job.workflow.on_failure == 'stop'
            if row:
                state = row.state
                files += row.files
                note(f'{item.title}: done in the earlier run')
            elif job.stop.is_set() or failed:
                state = Status.CANCELLED
                self.runs.close_row(run, step.id, item.n, state, 'Not started.', [], {})
            else:
                lines: list[str] = []
                self.runs.start_row(run, step.id, item.n)
                state, made, data = self._once(job, lambda text, lines=lines: lines.append(str(text)), item)
                if state is Status.CANCELLED and not job.stop.is_set():
                    state = Status.KNOWN  # A no for this row. It says nothing about the others.
                self.runs.close_row(run, step.id, item.n, state, '\n'.join(lines), made, data)
                files += made
                note(f'{item.title}: {"Declined" if state is Status.KNOWN and step.capability == "person.approve" else state}')
            states.append(state)
        return combined(states), files, {}

    def _done_before(self, run: str, step: str) -> dict[str, list[RunRow]]:
        """Rows that an earlier attempt finished, by their content. The latest attempt that got to this step knows all of them."""
        found: dict[str, list[RunRow]] = {}
        redo: set[int] = set()
        for later, earlier in pairwise((run, *self.runs.earlier(run))):
            again = self.runs.anew(later).get(step, [])
            if again is None:
                break
            redo.update(again)
            if rows := self.runs.rows(earlier, step).get(step):
                for row in rows:
                    if row.state in DONE and row.n not in redo:
                        found.setdefault(encode(row.value), []).append(row)
                break
        return found

    def _found(self, job: '_Job') -> list['Found']:
        run, over = job.record.id, job.step.over
        if over == FROM_TRIGGER and isinstance(job.workflow.trigger, RecordTrigger):
            given = self.runs.given(run)
            return [Found(1, given['values'], '', given['title'])] if given else []
        if over == FROM_TRIGGER:
            return [Found.of_file(n, name) for n, name in enumerate(job.record.files, 1)]
        giver, result = job.workflow.step(over), self.runs.step(run, over)
        capability = CATALOGUE[giver.capability]
        if giver.over:
            # What worked there goes on, with what was found out about it.
            made = []
            for row in self.runs.rows(run, over).get(over, []):
                if row.state in SUCCESS:
                    values = row.value['values'] | {k: '' if v is None else str(v) for k, v in row.data.items()}
                    names = row.files if capability.gives_files else [row.value['file']]
                    made += [(values | (_about(name) if capability.gives_files else {}), name, row.title) for name in names]
            return [Found(n, values, name, title) for n, (values, name, title) in enumerate(made, 1)]
        if capability.gives_rows:
            return [Found(n, row, '', next((v for v in row.values() if v), f'Row {n}')) for n, row in enumerate(result.data.get('rows', []), 1)]
        return [Found.of_file(n, name) for n, name in enumerate(result.files, 1)]

    @staticmethod
    def _root(workflow: Workflow, source: str) -> Path | None:
        """The folder in which the files of a step must still be."""
        while source != FROM_TRIGGER:
            giver = workflow.step(source)
            if CATALOGUE[giver.capability].gives_files or not giver.over:
                break
            source = giver.over
        if source == FROM_TRIGGER:
            root = workflow.trigger.folder if isinstance(workflow.trigger, FileTrigger) else ''
        else:
            root = workflow.step(source).params.get('folder', '')
        return Path(root).resolve() if root else None

    preview = staticmethod(preview)

    # Another app as a step.

    def _begin_other(self, record: Run, step: Step, approved: dict[str, dict[str, str]]) -> str:
        """Start the approved content of the other app, never another one: what was compared here is the version that starts."""
        saved = self.workflows.get(step.params['app'])
        if self.workflows.covered(saved) != approved[step.id]['content']:
            raise NotAllowed(f'“{saved.workflow.name}” was changed since you approved this app. Review this app again.')
        engine = self.engines.get(saved.workflow.owner)
        if engine is None:
            raise NotAllowed(f'“{saved.workflow.name}” cannot run here.')
        key, reason = step_key(record.id, step.id), f'Step of {record.name}'
        if before := self._before(record.id, step.id):
            if before.state is RunState.UNKNOWN or before.finished is None:
                raise ValueError(f'Say first in the earlier run of “{before.name}” what became of it.')
            if before.workflow == saved.id and before.state is not RunState.COMPLETED and before.owner == saved.workflow.owner == Owner.LOCAL:
                return engine.start(saved, f'{reason}, only what did not work', key, before.files, before.id)
            if done := self.recovery.effects(before):
                raise ValueError(f'“{before.name}” cannot start from its beginning, because this took effect in the earlier run: {", ".join(done)}.')
        return engine.start(saved, reason, key, [])

    def _before(self, run: str, step: str) -> Run | None:
        """The run of the other app that this one repeats, from the latest attempt that got to it."""
        for later, earlier in pairwise((run, *self.runs.earlier(run))):
            if step in self.runs.anew(later):
                return None
            if found := self.runs.inner(earlier, step):
                return found
        return None

    def _halt_other(self, run: str) -> None:
        self.engines[Owner(self.runs.get(run).owner)].cancel(run)

    def _secret(self, extension: str, name: str) -> str:
        return self._vault.get(f'extension:{extension}:{name}') if self._vault else ''

    def _filled(self, run: str, step: Step, action: dict[str, Any], item: Found | None) -> dict[str, Any]:
        """The settings with [[step]], [[step.value]] and [[row.value]] replaced, once, so that nothing in a result is read as a mention itself.

        Only texts can hold them, never a folder, branch or program.
        """

        def result(match: re.Match[str]) -> str:
            if item and (value := ROW.fullmatch(match[0])):
                return item.values.get(value[1], '')
            match = MENTION.fullmatch(match[0]) or match
            earlier = self.runs.step(run, match[1])
            return str(earlier.data.get(match[2], '')) if match[2] else f'{earlier.state}. {earlier.detail}'.strip()

        texts = {p.name for p in CATALOGUE[step.capability].params if p.kind in ('text', 'long_text')}
        return {k: _MENTIONED.sub(result, v) if k in texts and isinstance(v, str) else v for k, v in action.items()}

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
        names = started_with if step.files_from == FROM_TRIGGER else self.runs.step(run, step.files_from).files
        task.files = tuple(Path(name) for name in names)
        task.files_root = self._root(workflow, step.files_from)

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
