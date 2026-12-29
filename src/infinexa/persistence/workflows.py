"""Workflows, their versions and approvals."""

import json
import time
import uuid
from dataclasses import dataclass

from infinexa.domain.workflow import FROM_TRIGGER, Owner, Workflow
from infinexa.kernel.encoding import digest, encode
from infinexa.persistence.database import Database


@dataclass(frozen=True)
class Saved:
    id: str
    version: int
    active: bool
    workflow: Workflow
    approved: bool
    rejected: bool = False


@dataclass(frozen=True)
class Approval:
    behaviour: str
    bindings: dict[str, dict[str, str]]
    approved: float


_SELECT = """select w.id,w.version,w.active,w.rejected=w.version as rejected,v.body,v.behaviour,
    (select 1 from approvals a where a.workflow=w.id and a.version=w.version and a.behaviour=v.behaviour and a.revoked is null) as ok
    from workflows w join versions v on v.workflow=w.id and v.version=w.version where w.removed is null"""


def _files(there: dict | None) -> str | None:
    return None if there is None else json.dumps(there)


def _saved(row) -> Saved:
    return Saved(row['id'], row['version'], bool(row['active']), Workflow.model_validate_json(row['body']), bool(row['ok']), bool(row['rejected']))


class Workflows:
    def __init__(self, database: Database):
        self._database = database

    def save(self, workflow: Workflow, ident: str = '', origin: str = 'editor') -> Saved:
        """Save a new version. It is switched off until somebody approves it, unless nothing that runs has changed."""
        now = time.time()
        with self._database.write() as c:
            row = c.execute(
                'select w.version,v.body,v.behaviour from workflows w join versions v on v.workflow=w.id and v.version=w.version where w.id=?',
                (ident,),
            ).fetchone()
            behaviour = workflow.behaviour()
            if row is None:
                ident, version = ident or uuid.uuid4().hex, 1
                c.execute('insert into workflows(id,name,owner,version,created) values(?,?,?,?,?)', (ident, workflow.name, workflow.owner, version, now))
            elif row['body'] == workflow.canonical():
                version = row['version']
            else:
                version = row['version'] + 1
                same = row['behaviour'] == behaviour
                c.execute(
                    'update workflows set name=?,owner=?,version=?,active=active*? where id=?',
                    (workflow.name, workflow.owner, version, int(same), ident),
                )
                if same:
                    # Only a name or description changed, so the approval still covers what runs.
                    c.execute(
                        """insert into approvals(workflow,version,behaviour,bindings,risks,approved)
                        select workflow,?,behaviour,bindings,risks,approved from approvals
                        where workflow=? and version=? and revoked is null""",
                        (version, ident, row['version']),
                    )
            c.execute('insert or ignore into versions values(?,?,?,?,?,?)', (ident, version, workflow.canonical(), behaviour, now, origin))
        return self.get(ident)

    def get(self, ident: str) -> Saved:
        rows = self._database.read(_SELECT + ' and w.id=?', ident)
        if not rows:
            raise ValueError('This automation no longer exists.')
        return _saved(rows[0])

    def all(self) -> list[Saved]:
        return [_saved(row) for row in self._database.read(_SELECT + ' order by w.name collate nocase')]

    def active(self, owner: Owner) -> list[Saved]:
        return [s for s in map(_saved, self._database.read(_SELECT + ' and w.active=1 and w.owner=?', owner)) if s.approved]

    def version(self, ident: str, version: int) -> Workflow:
        rows = self._database.read('select body from versions where workflow=? and version=?', ident, version)
        if not rows:
            raise ValueError('This version no longer exists.')
        return Workflow.model_validate_json(rows[0][0])

    def history(self, ident: str) -> list[tuple[int, float, str]]:
        rows = self._database.read('select version,created,origin from versions where workflow=? order by version desc', ident)
        return [tuple(row) for row in rows]

    def approve(self, ident: str, version: int, behaviour: str, bindings: dict, risks: list[str], there: dict | None = None) -> None:
        """there: the files of a watched folder at this moment."""
        with self._database.write() as c:
            row = c.execute(
                'select v.behaviour from workflows w join versions v on v.workflow=w.id and v.version=w.version where w.id=? and w.version=?',
                (ident, version),
            ).fetchone()
            if row is None or row[0] != behaviour:
                raise ValueError('This automation changed while you reviewed it. Review it again.')
            now = time.time()
            c.execute('update approvals set revoked=? where workflow=? and revoked is null', (now, ident))
            c.execute(
                'insert into approvals(workflow,version,behaviour,bindings,risks,approved) values(?,?,?,?,?,?)',
                (ident, version, behaviour, json.dumps(bindings), json.dumps(risks), now),
            )
            c.execute('update workflows set active=1,rejected=null where id=?', (ident,))
            # A schedule counts from now. Files that are already there are not an event.
            c.execute('insert or replace into watching values(?,?,?,null)', (ident, now, _files(there)))

    def approval(self, ident: str, version: int) -> Approval | None:
        rows = self._database.read(
            'select behaviour,bindings,approved from approvals where workflow=? and version=? and revoked is null order by id desc limit 1',
            ident,
            version,
        )
        return Approval(rows[0][0], json.loads(rows[0][1]), rows[0][2]) if rows else None

    def bindings_at(self, ident: str, version: int, when: float) -> dict[str, dict[str, str]] | None:
        """What an approval was tied to at that time, also when it was withdrawn since."""
        rows = self._database.read(
            'select bindings from approvals where workflow=? and version=? and approved<=? order by id desc limit 1', ident, version, when
        )
        return json.loads(rows[0][0]) if rows else None

    def covered(self, saved: Saved) -> str:
        """Fingerprint of what the approval of an app allows, with everything it is tied to. Another app that runs it is approved for exactly this.

        An app inside this one is part of what it is tied to, so a change at any depth is noticed.
        """
        approval = self.approval(saved.id, saved.version)
        if approval is None or approval.behaviour != saved.workflow.behaviour():
            raise ValueError(f'“{saved.workflow.name}” has to be approved first.')
        return digest(encode([saved.workflow.as_step(), {k: v for k, v in approval.bindings.items() if k != FROM_TRIGGER}]))

    def reject(self, ident: str, version: int) -> None:
        with self._database.write() as c:
            c.execute('update workflows set rejected=? where id=?', (version, ident))

    def revoke(self, ident: str) -> None:
        with self._database.write() as c:
            c.execute('update approvals set revoked=? where workflow=? and revoked is null', (time.time(), ident))
            c.execute('update workflows set active=0,rejected=version where id=?', (ident,))

    def switch(self, ident: str, active: bool, there: dict | None = None) -> None:
        if active and not self.get(ident).approved:
            raise ValueError('Review and approve this automation first.')
        with self._database.write() as c:
            c.execute('update workflows set active=? where id=?', (int(active), ident))
            if active:
                c.execute('insert or replace into watching values(?,?,?,null)', (ident, time.time(), _files(there)))

    def remove(self, ident: str) -> None:
        """Take it off the list. Its results stay in the history."""
        self.revoke(ident)
        with self._database.write() as c:
            c.execute('update workflows set removed=? where id=?', (time.time(), ident))

    # What the scheduler remembers.

    def watching(self, ident: str) -> tuple[float, dict | None]:
        rows = self._database.read('select cursor,handled from watching where workflow=?', ident)
        return (rows[0][0] or 0, json.loads(rows[0][1]) if rows[0][1] else None) if rows else (0, None)

    def set_cursor(self, ident: str, cursor: float) -> None:
        with self._database.write() as c:
            c.execute('update watching set cursor=? where workflow=?', (cursor, ident))

    def set_handled(self, ident: str, handled: dict) -> None:
        with self._database.write() as c:
            c.execute('update watching set handled=? where workflow=?', (json.dumps(handled), ident))

    def begun(self, start_key: str) -> bool:
        """Whether a run was opened for this start."""
        return bool(self._database.read('select 1 from runs where start_key=?', start_key))

    def busy(self, ident: str) -> bool:
        """Whether a run of it is going on. It does one at a time."""
        return bool(self._database.read('select 1 from runs where workflow=? and finished is null', ident))

    def set_problem(self, ident: str, text: str | None) -> None:
        with self._database.write() as c:
            c.execute('update watching set problem=? where workflow=?', (text, ident))

    def problem(self, ident: str) -> str:
        rows = self._database.read('select problem from watching where workflow=?', ident)
        return (rows[0][0] or '') if rows else ''

    def ended(self, ident: str, since: float, states: tuple[str, ...]) -> list[tuple[str, str, float]]:
        """Runs of another workflow that ended after a moment, oldest first: id, name and time."""
        marks = ','.join('?' * len(states))
        rows = self._database.read(
            f'''select r.id,w.name,r.finished from runs r join workflows w on w.id=r.workflow
            where r.workflow=? and r.finished>? and r.state in ({marks}) order by r.finished limit 20''',
            ident, since, *states,
        )  # fmt: skip
        return [tuple(r) for r in rows]

    # Where a workflow lives in n8n.

    def link(self, ident: str) -> dict | None:
        rows = self._database.read('select version,external,path,active from engine_links where workflow=?', ident)
        return dict(rows[0]) if rows else None

    def set_link(self, ident: str, version: int, external: str, path: str, active: bool) -> None:
        with self._database.write() as c:
            c.execute('insert or replace into engine_links values(?,?,?,?,?)', (ident, version, external, path, int(active)))
