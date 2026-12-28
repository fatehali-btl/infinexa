"""Another app as a step. It gets a run of its own, with its own approval, ledger and history. This step only waits for it."""

import time

from infinexa.agent.task import Task
from infinexa.domain.capabilities import CATALOGUE
from infinexa.kernel.outcomes import Cancelled, Outcome
from infinexa.kernel.status import SUCCESS, Status
from infinexa.persistence.runs import AlreadyStarted, Run, Runs, RunState, StillRunning
from infinexa.persistence.workflows import Workflows

# Seconds between looks at the other run, and how long it gets to confirm a stop.
_LOOK, _STOPPING = 0.15, 30


def run_app(task: Task, a: dict, dry: bool) -> Status | None:
    if dry:
        task.log('Would run the other app and wait for its result.')
        return None
    assert task.database and task.begin and task.halt  # noqa: S101  Only a preview has none.
    runs = Runs(task.database)
    run = _begin(task)
    task.log(f'“{runs.get(run).name}” is at work.')
    stopped: Cancelled | TimeoutError | None = None
    until = 0.0
    while (found := runs.get(run)).finished is None:
        if stopped is None:
            try:
                task.check()
            except (Cancelled, TimeoutError) as error:
                stopped, until = error, time.monotonic() + _STOPPING
                try:
                    task.halt(run)
                except (ValueError, OSError) as problem:
                    task.log(f'It could not be told to stop: {problem}')
        elif time.monotonic() > until:
            task.log(f'“{found.name}” did not confirm that it stopped. Look at its run.')
            return Status.UNKNOWN
        time.sleep(_LOOK)
    return _result(task, runs, found, stopped)


def _begin(task: Task) -> str:
    """Start it, after a run of it that is still going on."""
    said = False
    while True:
        task.check()
        try:
            return task.begin()  # type: ignore[misc]
        except AlreadyStarted as again:
            return again.run
        except StillRunning:
            if not said:
                task.log('The other app is still busy with an earlier run. Waiting for its end.')
                said = True
            task.stop.wait(_LOOK * 2)


def _result(task: Task, runs: Runs, run: Run, stopped: Exception | None) -> Status | None:
    """What the other run became is what this step became. A stop that came too late changes nothing about that."""
    assert task.database  # noqa: S101
    flow, steps = Workflows(task.database).version(run.workflow, run.version), runs.steps(run.id)
    titles = {s.id: s.title or (CATALOGUE[s.capability].title if s.capability in CATALOGUE else s.capability) for s in flow.steps}
    for step in steps:
        task.log(f'{titles[step.step]}: {step.state}')
    match run.state:
        case RunState.COMPLETED:
            return None
        case RunState.UNKNOWN:
            task.log(f'Nobody knows whether everything in “{run.name}” took effect. Say in its run what you found.')
            return Status.UNKNOWN
    if stopped:
        raise stopped
    if run.state is RunState.CANCELLED:
        raise Cancelled(f'“{run.name}” was stopped before its end.')
    bad = next((s for s in steps if s.state in (Status.FAILED, Status.CONFLICT)), None) or next((s for s in steps if s.state not in SUCCESS), None)
    reason = (bad.detail.strip().splitlines() if bad else []) or [run.problem or 'No reason was given.']
    raise Outcome(f'“{run.name}” had a problem{f" at “{titles[bad.step]}”" if bad else ""}: {reason[-1]}')
