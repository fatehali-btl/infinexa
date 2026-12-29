"""Runs the steps of one workflow in order on this computer.

It decides only which step is next. Everything else is the task of the executor, which n8n uses as well. There are no
expressions or loops here on purpose: a workflow that needs more belongs in n8n. A step that runs another app is an
ordinary step, and that app gets a run of its own.
"""

import logging
import threading
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from typing import Any

from infinexa.agent.executor import Executor
from infinexa.domain.workflow import Owner, Step, Workflow
from infinexa.engine.port import Health
from infinexa.kernel.status import SUCCESS, Status
from infinexa.persistence.recovery import Fate, Plan
from infinexa.persistence.runs import TAKEN_OVER, Run, RunState
from infinexa.persistence.workflows import Saved

log = logging.getLogger(__name__)


def wanted(step: Step, states: dict[str, Status], left_out: set[str], gave: Callable[[], set[str]] = set) -> bool:
    """Whether the condition of a step is met by the steps it follows. A step that was left out neither worked nor failed."""
    if step.when == 'always' or not step.after:
        return True
    if step.when != 'failure':
        worked = all(states[p] in SUCCESS and p not in left_out for p in step.after)
        return worked and (step.when == 'success' or bool(gave() & set(step.after)) == (step.when == 'found'))
    return any(states[p] not in SUCCESS and states[p] is not Status.KNOWN and p not in left_out for p in step.after)


class LocalEngine:
    def __init__(self, executor: Executor, finished: Callable[[Run], object] = lambda run: None):
        self._executor, self._finished = executor, finished
        self._threads: set[threading.Thread] = set()
        self._lock = threading.Lock()
        executor.engines[Owner.LOCAL] = self

    def health(self) -> Health:
        return Health(True, 'Ready')

    def publish(self, saved: Saved) -> None:
        pass

    def withdraw(self, ident: str) -> None:
        pass

    def reconcile(self) -> None:
        self._executor.runs.recover('local')

    def cancel(self, run: str) -> None:
        self._executor.cancel(run)

    def running(self) -> bool:
        return any(t.is_alive() for t in tuple(self._threads))

    def start(self, saved: Saved, reason: str, start_key: str, files: list[str], retry: str = '', given: dict[str, Any] | None = None) -> str:
        workflow = self._executor.check_approval(saved.id, saved.version)
        plan = self._executor.recovery.plan(self._executor.runs.get(retry), saved) if retry else None
        if plan and not plan.possible:
            raise ValueError(f'This run cannot go on safely. {" ".join(plan.reasons)}')
        run = self._executor.runs.begin(
            saved.id, saved.version, workflow, reason, start_key, files=files, repeats=retry or None, given=given, anew=plan.anew if plan else None
        )
        thread = threading.Thread(target=self._work, args=(run, workflow, plan), name=f'run-{run[:8]}')
        # Steps start runs as well, so two may come at once.
        with self._lock:
            self._threads = {t for t in self._threads if t.is_alive()} | {thread}
            thread.start()
        return run

    def _work(self, run: str, workflow: Workflow, plan: Plan | None = None) -> None:
        problem = ''
        try:
            self._steps(run, workflow, self._taken_over(run, plan) if plan else {})
        except Exception as error:
            log.exception('Run %s stopped', run)
            problem = f'The run stopped because of a fault: {error}'
        state = RunState.CANCELLED if self._executor.cancelled(run) and not problem else None
        self._executor.runs.finish(run, problem, state if state and self._clean_stop(run) else None)
        self._finished(self._executor.runs.get(run))

    def _clean_stop(self, run: str) -> bool:
        return not any(s.state in (Status.FAILED, Status.CONFLICT, Status.UNKNOWN) for s in self._executor.runs.steps(run))

    def _taken_over(self, run: str, plan: Plan) -> dict[str, Status]:
        """Steps that worked in an earlier run and are still the same keep their result and are not done again."""
        found = {}
        for item in plan.items:
            if item.fate is Fate.KEEP:
                step = plan.past[item.source]
                before = next(s for s in self._executor.runs.steps(step.run.id) if s.step == item.source)
                self._executor.runs.copy_rows(run, item.step, step.rows)
                detail = f'{TAKEN_OVER}\n{before.detail.removeprefix(TAKEN_OVER).lstrip()}'
                self._executor.runs.close_step(run, item.step, before.state, detail, before.files, before.data)
                found[item.step] = before.state
        return found

    def _steps(self, run: str, workflow: Workflow, states: dict[str, Status]) -> None:
        waiting = [s for s in workflow.ordered() if s.id not in states]
        left_out: set[str] = set()
        failed = False
        with ThreadPoolExecutor(workflow.parallel, thread_name_prefix=f'step-{run[:8]}') as pool:
            active: dict[Future, Step] = {}
            while waiting or active:
                for step in [s for s in waiting if all(p in states for p in s.after)]:
                    if len(active) >= workflow.parallel:
                        break
                    waiting.remove(step)
                    # A step that waits for a failure is the user's own answer to it, so it still runs.
                    stopped = failed and workflow.on_failure == 'stop' and step.when not in ('failure', 'always')
                    if self._executor.cancelled(run) or stopped:
                        self._leave_out(run, step, 'Not started, because the run was stopped.', Status.CANCELLED, states)
                        left_out.add(step.id)
                    elif not wanted(step, states, left_out, lambda: {s.step for s in self._executor.runs.steps(run) if s.files}):
                        self._leave_out(run, step, 'Not needed. Its condition was not met.', Status.NOT_APPLICABLE, states)
                        left_out.add(step.id)
                    else:
                        active[pool.submit(self._executor.run_step, run, step.id)] = step
                if active:
                    done, _ = wait(active, return_when=FIRST_COMPLETED)
                    for future in done:
                        step = active.pop(future)
                        states[step.id] = future.result().state
                        failed = failed or states[step.id] in (Status.FAILED, Status.CONFLICT, Status.UNKNOWN)

    def _leave_out(self, run: str, step: Step, why: str, state: Status, states: dict[str, Status]) -> None:
        self._executor.runs.close_step(run, step.id, state, why)
        states[step.id] = state
