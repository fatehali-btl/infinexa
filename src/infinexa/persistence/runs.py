"""The ledger of runs. A row is written before anything happens and closed afterwards."""

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from infinexa.domain.workflow import Workflow
from infinexa.kernel.redaction import clean
from infinexa.kernel.status import SUCCESS, Status
from infinexa.persistence.database import Database


class RunState(StrEnum):
    RUNNING = 'Running'
    COMPLETED = 'Completed'
    ATTENTION = 'Needs attention'
    CANCELLED = 'Cancelled'
    # Something may or may not have happened. Only the user can tell.
    UNKNOWN = 'Unknown'


class AlreadyStarted(ValueError):
    """This start was handled before. run is the one that did."""

    def __init__(self, run: str):
        super().__init__('This start was already handled.')
        self.run = run


@dataclass(frozen=True)
class Run:
    id: str
    workflow: str
    version: int
    name: str
    owner: str
    reason: str
    external: str | None
    state: RunState
    started: float
    finished: float | None
    files: list[str]
    problem: str
    seen: bool


@dataclass(frozen=True)
class RunStep:
    step: str
    state: Status
    detail: str
    files: list[str]
    started: float | None
    finished: float | None
    # Values that the step hands on, by the names its capability declares.
    data: dict[str, Any] = field(default_factory=dict)


_RUN = """select r.id,r.workflow,r.version,w.name,r.owner,r.reason,r.external,r.state,r.started,r.finished,r.files,r.problem,r.seen
    from runs r join workflows w on w.id=r.workflow"""


def _run(row: sqlite3.Row) -> Run:
    values = dict(row)
    values.update(files=json.loads(row['files']), state=RunState(row['state']), seen=bool(row['seen']))
    return Run(**values)


def _kept(data: dict[str, Any]) -> str:
    return json.dumps({k: clean(v)[:20_000] if isinstance(v, str) else v for k, v in data.items()}, ensure_ascii=False)


class Runs:
    def __init__(self, database: Database):
        self._database = database

    def begin(
        self, ident: str, version: int, workflow: Workflow, reason: str, start_key: str, *, files: list[str] | None = None, external: str | None = None
    ) -> str:
        """Open a run. Raises AlreadyStarted for a start_key that was used before, also after a restart."""
        run = uuid.uuid4().hex
        with self._database.write() as c:
            if used := c.execute('select id from runs where start_key=?', (start_key,)).fetchone():
                raise AlreadyStarted(used[0])
            if c.execute('select 1 from runs where workflow=? and finished is null', (ident,)).fetchone():
                raise ValueError('This automation is still running.')
            c.execute(
                'insert into runs(id,workflow,version,owner,reason,start_key,external,state,started,files) values(?,?,?,?,?,?,?,?,?,?)',
                (run, ident, version, workflow.owner, clean(reason)[:200], start_key, external, RunState.RUNNING, time.time(), json.dumps(files or [])),
            )
            c.executemany(
                'insert into run_steps(run,step,n,state) values(?,?,?,?)',
                [(run, s.id, n, Status.PENDING) for n, s in enumerate(workflow.steps)],
            )
        return run

    def attach(self, run: str, external: str) -> bool:
        """Tie a run to one execution of an engine. False when another execution already has it."""
        with self._database.write() as c:
            c.execute('update runs set external=? where id=? and external is null and finished is null', (external, run))
            row = c.execute('select external from runs where id=? and finished is null', (run,)).fetchone()
            return row is not None and row[0] == external

    def claim(self, run: str, step: str) -> bool:
        """Take a step for execution. True exactly once, whoever asks and however often."""
        with self._database.write() as c:
            done = c.execute(
                """update run_steps set state=?,started=? where run=? and step=? and state=?
                and exists(select 1 from runs where id=? and finished is null)""",
                (Status.RUNNING, time.time(), run, step, Status.PENDING, run),
            )
            return done.rowcount == 1

    def close_step(self, run: str, step: str, state: Status, detail: str = '', files: list[str] | None = None, data: dict | None = None) -> None:
        with self._database.write() as c:
            c.execute(
                'update run_steps set state=?,detail=?,files=?,data=?,finished=? where run=? and step=? and finished is null',
                (state, clean(detail)[-60000:], json.dumps(files or []), _kept(data or {}), time.time(), run, step),
            )

    def progress(self, run: str, step: str, detail: str) -> None:
        with self._database.write() as c:
            c.execute('update run_steps set detail=? where run=? and step=? and finished is null', (clean(detail)[-60000:], run, step))

    def finish(self, run: str, problem: str = '', state: RunState | None = None) -> RunState:
        """Close a run. What its steps became decides the state unless one is given."""
        with self._database.write() as c:
            row = c.execute('select state,finished from runs where id=?', (run,)).fetchone()
            if row is None:
                raise ValueError('This run is not in the history.')
            if row['finished'] is not None:
                return RunState(row['state'])
            now = time.time()
            states = {Status(r[0]) for r in c.execute('select state from run_steps where run=?', (run,))}
            c.execute(
                'update run_steps set state=?,finished=?,detail=? where run=? and state=?',
                (Status.CANCELLED, now, 'Not started.', run, Status.PENDING),
            )
            c.execute(
                'update run_steps set state=?,finished=?,detail=detail||? where run=? and state=?',
                (Status.UNKNOWN, now, '\nThe result is unknown. Check it before you repeat this step.', run, Status.RUNNING),
            )
            if state is None:
                if states & {Status.UNKNOWN, Status.RUNNING}:
                    state = RunState.UNKNOWN
                elif states <= SUCCESS | {Status.KNOWN}:
                    state = RunState.COMPLETED
                elif states & {Status.CANCELLED, Status.PENDING} and not states & {Status.FAILED, Status.CONFLICT}:
                    state = RunState.CANCELLED
                else:
                    state = RunState.ATTENTION
                if problem and state is RunState.COMPLETED:
                    state = RunState.ATTENTION
            c.execute('update runs set state=?,finished=?,problem=? where id=?', (state, now, clean(problem)[:2000], run))
            return state

    def settle(self, run: str, step: str, worked: bool, who: str) -> None:
        """A person looked and says what became of a step whose result nobody knew. Only then may the rest be done again."""
        with self._database.write() as c:
            state = Status.COMPLETED if worked else Status.FAILED
            said = f'\n{who} checked it: it {"took effect" if worked else "did not take effect"}.'
            done = c.execute(
                """update run_steps set state=?,detail=detail||? where run=? and step=? and state=?
                and exists(select 1 from runs where id=? and finished is not null)""",
                (state, said, run, step, Status.UNKNOWN, run),
            )
            if not done.rowcount:
                raise ValueError('The result of this step is known already.')
            states = {Status(r[0]) for r in c.execute('select state from run_steps where run=?', (run,))}
            if Status.UNKNOWN not in states:
                left = RunState.COMPLETED if states <= SUCCESS | {Status.KNOWN} else RunState.ATTENTION
                c.execute('update runs set state=? where id=?', (left, run))

    def get(self, run: str) -> Run:
        rows = self._database.read(_RUN + ' where r.id=?', run)
        if not rows:
            raise ValueError('This run is not in the history.')
        return _run(rows[0])

    def steps(self, run: str) -> list[RunStep]:
        rows = self._database.read('select step,state,detail,files,started,finished,data from run_steps where run=? order by n', run)
        return [RunStep(r[0], Status(r[1]), r[2], json.loads(r[3]), r[4], r[5], json.loads(r[6])) for r in rows]

    def step(self, run: str, step: str) -> RunStep:
        return next(s for s in self.steps(run) if s.step == step)

    def recent(self, limit: int = 100, workflow: str = '', attention: bool = False) -> list[Run]:
        where, values = [], []
        if workflow:
            where.append('r.workflow=?')
            values.append(workflow)
        if attention:
            where.append(f"r.state in ('{RunState.ATTENTION}','{RunState.UNKNOWN}')")
        sql = _RUN + (' where ' + ' and '.join(where) if where else '') + ' order by r.started desc limit ?'
        return [_run(r) for r in self._database.read(sql, *values, limit)]

    def open(self) -> list[Run]:
        return [_run(r) for r in self._database.read(_RUN + ' where r.finished is null')]

    def unseen_problems(self) -> list[Run]:
        """Failures that the user has not opened. Kept in the data, so a restart does not lose them."""
        return [
            _run(r)
            for r in self._database.read(
                _RUN + ' where r.seen=0 and r.finished is not null and r.state in (?,?) order by r.started desc', RunState.ATTENTION, RunState.UNKNOWN
            )
        ]

    def mark_seen(self, run: str = '') -> None:
        with self._database.write() as c:
            c.execute("update runs set seen=1 where ?='' or id=?", (run, run))

    def recover(self, owner: str) -> list[str]:
        """Close what an earlier process left open. Its outcome is unknown, so nothing is repeated."""
        left = [r.id for r in self.open() if r.owner == owner]
        for run in left:
            self.finish(run, 'The application was closed or stopped during this run.')
        return left
