"""Changes to a workflow in the editor. Each returns a new workflow, so that every change can be undone."""

import re
from typing import Any

from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.domain.workflow import FROM_TRIGGER, FileTrigger, Step, Workflow


def _with(workflow: Workflow, steps: list[Step]) -> Workflow:
    return workflow.model_copy(update={'steps': tuple(steps)})


def change(workflow: Workflow, ident: str, **values: Any) -> Workflow:
    return _with(workflow, [s.model_copy(update=values) if s.id == ident else s for s in workflow.steps])


def free_name(workflow: Workflow | None, capability: str) -> str:
    base = re.sub(r'[^a-z0-9]+', '_', capability.split('.')[-1])[:30]
    taken = {s.id for s in workflow.steps} if workflow else set()
    return next(name for n in range(1, 1000) if (name := base if n == 1 else f'{base}_{n}') not in taken)


def new_step(workflow: Workflow | None, capability: str, after: str = '') -> Step:
    """A step with the usual settings. It takes the files of the one before it when it needs some."""
    made = CATALOGUE[capability]
    source = ''
    if made.needs_files and workflow:
        if after and CATALOGUE[workflow.step(after).capability].gives_files:
            source = after
        elif not after and isinstance(workflow.trigger, FileTrigger):
            source = FROM_TRIGGER
    return Step(id=free_name(workflow, capability), capability=capability, params=made.defaults(), after=(after,) if after else (), files_from=source)


def add(workflow: Workflow, capability: str, after: str | None = None) -> tuple[Workflow, str]:
    """Add a step at the end, or after a given one. '' puts it directly behind the trigger."""
    if after is None:
        after = workflow.ordered()[-1].id
    step = new_step(workflow, capability, after)
    return _with(workflow, [*workflow.steps, step]), step.id


def duplicate(workflow: Workflow, ident: str) -> tuple[Workflow, str]:
    """A second step with the same settings, right behind the first."""
    old = workflow.step(ident)
    new = old.model_copy(
        update={'id': free_name(workflow, old.capability), 'after': (ident,), 'when': 'success', 'title': f'{old.title} (copy)'[:80] if old.title else ''}
    )
    if old.files_from:
        new = new.model_copy(update={'files_from': ident if CATALOGUE[old.capability].gives_files else ''})
    steps = [
        s.model_copy(update={'after': tuple(new.id if a == ident else a for a in s.after)}) if s.when == 'success' and s.files_from != ident else s
        for s in workflow.steps
    ]
    at = next(n for n, s in enumerate(steps) if s.id == ident) + 1
    return _with(workflow, [*steps[:at], new, *steps[at:]]), new.id


def remove(workflow: Workflow, ident: str) -> Workflow:
    """Take a step out. What followed it now follows the steps before it."""
    if len(workflow.steps) == 1:
        raise ValueError('An automation needs at least one step.')
    gone = workflow.step(ident)
    steps = []
    for s in workflow.steps:
        if s.id == ident:
            continue
        if ident in s.after:
            after = tuple(dict.fromkeys([*(a for a in s.after if a != ident), *gone.after]))
            s = s.model_copy(update={'after': after, 'when': s.when if after else 'success'})  # noqa: PLW2901
        if s.files_from == ident:
            s = s.model_copy(update={'files_from': gone.files_from if gone.files_from in (*s.after, FROM_TRIGGER) else ''})  # noqa: PLW2901
        steps.append(s)
    return _with(workflow, steps)


def is_line(workflow: Workflow) -> bool:
    """Whether each step follows exactly the one before it."""
    try:
        ordered = workflow.ordered()
    except ValueError:
        return False
    return all(s.after == ((ordered[n - 1].id,) if n else ()) for n, s in enumerate(ordered))


def move(workflow: Workflow, ident: str, by: int) -> Workflow:
    """Move a step up or down in a simple list."""
    if not is_line(workflow):
        raise ValueError('These steps branch. Change their order in the diagram.')
    steps = workflow.ordered()
    at = next(n for n, s in enumerate(steps) if s.id == ident)
    to = at + by
    if not 0 <= to < len(steps):
        return workflow
    steps[at], steps[to] = steps[to], steps[at]
    made = []
    for n, s in enumerate(steps):
        before = steps[n - 1].id if n else ''
        source = s.files_from
        if source and source != before:
            gives = before and CATALOGUE[steps[n - 1].capability].gives_files
            source = before if gives else FROM_TRIGGER if isinstance(workflow.trigger, FileTrigger) else ''
        made.append(s.model_copy(update={'after': (before,) if before else (), 'files_from': source, 'when': s.when if before else 'success'}))
    return _with(workflow, made)


def connect(workflow: Workflow, first: str, then: str) -> Workflow:
    """Let one step follow another."""
    step = workflow.step(then)
    if first == then or first in step.after:
        return workflow
    changed = change(workflow, then, after=(*step.after, first))
    try:
        changed.ordered()
    except ValueError:
        raise ValueError('These steps would wait for each other.') from None
    return changed


def disconnect(workflow: Workflow, first: str, then: str) -> Workflow:
    step = workflow.step(then)
    after = tuple(a for a in step.after if a != first)
    return change(workflow, then, after=after, files_from='' if step.files_from == first else step.files_from, when=step.when if after else 'success')


class History:
    """Undo and redo. Edits of one field that follow each other count as one."""

    LONGEST = 200

    def __init__(self, workflow: Workflow):
        self._states, self._at, self._field = [workflow], 0, ''

    @property
    def now(self) -> Workflow:
        return self._states[self._at]

    def push(self, workflow: Workflow, field: str = '') -> None:
        if workflow == self.now:
            return
        del self._states[self._at + 1 :]
        if field and field == self._field:
            self._states[-1] = workflow
        else:
            self._states.append(workflow)
            del self._states[: -self.LONGEST]
        self._at, self._field = len(self._states) - 1, field

    def undo(self) -> Workflow:
        self._at, self._field = max(0, self._at - 1), ''
        return self.now

    def redo(self) -> Workflow:
        self._at, self._field = min(len(self._states) - 1, self._at + 1), ''
        return self.now

    @property
    def can_undo(self) -> bool:
        return self._at > 0

    @property
    def can_redo(self) -> bool:
        return self._at < len(self._states) - 1
