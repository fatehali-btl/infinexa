"""Projects of a workspace: what they are, who takes part, what they hold and what happened. Every question names the workspace."""

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

from infinexa.domain.projects import MOST
from infinexa.domain.roles import Role
from infinexa.kernel.redaction import clean
from infinexa.persistence.database import Database
from infinexa.persistence.people import visible


@dataclass(frozen=True)
class Project:
    id: str
    name: str
    description: str
    icon: str
    instructions: str
    # Only its members and the administrators of the workspace see it.
    private: bool
    # Whether the assistant may use what a person taught it for themself.
    personal: bool
    archived: bool
    created: float
    updated: float


_SELECT = 'select a.* from projects a where a.removed is null and a.workspace=?'


def _named(name: str) -> str:
    if not name.strip():
        raise ValueError('Enter a name.')
    return ' '.join(name.split())[:80]


class Projects:
    def __init__(self, database: Database):
        self._database = database

    def _find(self, workspace: str, more: str, *values: object) -> list[Project]:
        seen, who = visible(workspace, 'a.id')
        rows = self._database.read(_SELECT + seen + more, workspace, *who, *values)
        return [
            Project(r['id'], r['name'], r['description'], r['icon'], r['instructions'], bool(r['private']), bool(r['personal']),
                    r['archived'] is not None, r['created'], r['updated'])
            for r in rows
        ]  # fmt: skip

    def all(self, workspace: str) -> list[Project]:
        return self._find(workspace, ' order by a.name collate nocase')

    def get(self, workspace: str, ident: str) -> Project:
        found = self._find(workspace, ' and a.id=?', ident)
        if not found:
            raise ValueError('This project no longer exists.')
        return found[0]

    def create(self, workspace: str, user: str, name: str, **more: Any) -> str:
        ident, now = uuid.uuid4().hex, time.time()
        with self._database.write() as c:
            c.execute('insert into projects(id,workspace,name,author,created,updated) values(?,?,?,?,?,?)', (ident, workspace, _named(name), user, now, now))
            c.execute('insert into project_members values(?,?,?)', (ident, user, Role.OWNER))
            self._set(c, ident, more)
            self._note(c, ident, user, 'Created')
        return ident

    @staticmethod
    def _set(c: Any, ident: str, fields: dict[str, Any]) -> None:
        longest = {'name': 80, 'description': 500, 'icon': 20, 'instructions': 8000}
        for key, given in fields.items():
            value: Any = given
            if key in longest:
                value = _named(given) if key == 'name' else clean(str(given).strip())[: longest[key]]
            elif key not in ('private', 'personal'):
                raise ValueError('A project has no such setting.')
            c.execute(f'update projects set {key}=? where id=?', (value, ident))

    @staticmethod
    def _note(c: Any, ident: str, user: str, event: str, detail: str = '') -> None:
        now = time.time()
        c.execute('insert into project_events(project,at,user,event,detail) values(?,?,?,?,?)', (ident, now, user, event, clean(detail)[:300]))
        c.execute('update projects set updated=? where id=?', (now, ident))

    def note(self, ident: str, user: str, event: str, detail: str = '') -> None:
        with self._database.write() as c:
            self._note(c, ident, user, event, detail)

    def change(self, workspace: str, ident: str, user: str, fields: dict[str, Any]) -> None:
        self.get(workspace, ident)
        with self._database.write() as c:
            self._set(c, ident, fields)
            self._note(c, ident, user, 'Changed', ', '.join(fields))

    def archive(self, workspace: str, ident: str, user: str, archived: bool) -> None:
        self.get(workspace, ident)
        with self._database.write() as c:
            c.execute('update projects set archived=? where id=?', (time.time() if archived else None, ident))
            self._note(c, ident, user, 'Archived' if archived else 'Restored')

    def remove(self, workspace: str, ident: str, user: str) -> None:
        """What it held goes for good. Apps and chats that are still in it are in no project afterwards."""
        self.get(workspace, ident)
        with self._database.write() as c:
            c.execute('update apps set project=null where project=?', (ident,))
            c.execute('update conversations set project=null where project=?', (ident,))
            c.execute("delete from memories where scope='project' and place=?", (ident,))
            c.execute('delete from templates where project=?', (ident,))
            c.execute('delete from project_items where project=?', (ident,))
            c.execute('delete from project_members where project=?', (ident,))
            self._note(c, ident, user, 'Deleted')
            c.execute("update projects set removed=?,instructions='',description='' where id=?", (time.time(), ident))

    # What it holds.

    def items(self, ident: str) -> list[dict[str, Any]]:
        rows = self._database.read('select id,kind,name,value,more,created from project_items where project=? order by kind, name collate nocase', ident)
        return [dict(r) | {'more': json.loads(r['more'])} for r in rows]

    def keep(self, ident: str, user: str, kind: str, name: str, value: str, more: dict[str, Any], number: int = 0) -> int:
        """A new entry, or with its number a change of one. The values were checked by domain.projects.item."""
        with self._database.write() as c:
            if c.execute('select 1 from project_items where project=? and kind=? and name=? collate nocase and id<>?', (ident, kind, name, number)).fetchone():
                raise ValueError(f'“{name}” is there already.')
            if number:
                changed = c.execute(
                    'update project_items set name=?,value=?,more=? where id=? and project=? and kind=?', (name, value, json.dumps(more), number, ident, kind)
                )
                if not changed.rowcount:
                    raise ValueError('This entry no longer exists.')
            else:
                if c.execute('select count(*) from project_items where project=?', (ident,)).fetchone()[0] >= MOST:
                    raise ValueError(f'A project holds at most {MOST} entries.')
                made = c.execute(
                    'insert into project_items(project,kind,name,value,more,created) values(?,?,?,?,?,?)',
                    (ident, kind, name, value, json.dumps(more), time.time()),
                )
                number = made.lastrowid or 0
            self._note(c, ident, user, 'Entry kept', f'{kind} {name}')
        return number

    def drop(self, ident: str, user: str, number: int) -> None:
        with self._database.write() as c:
            row = c.execute('select kind,name from project_items where id=? and project=?', (number, ident)).fetchone()
            if row:
                c.execute('delete from project_items where id=?', (number,))
                self._note(c, ident, user, 'Entry removed', f'{row[0]} {row[1]}')

    # Who takes part.

    def role(self, ident: str, user: str) -> Role | None:
        rows = self._database.read('select role from project_members where project=? and user=?', ident, user)
        return Role(rows[0][0]) if rows else None

    def members(self, ident: str) -> list[dict[str, str]]:
        rows = self._database.read(
            'select u.id,u.name,m.role from project_members m join users u on u.id=m.user where m.project=? order by u.name collate nocase', ident
        )
        return [dict(r) for r in rows]

    def set_role(self, workspace: str, ident: str, by: str, user: str, role: Role | None) -> None:
        """Only people of the workspace can take part. None takes the person out."""
        with self._database.write() as c:
            if role is None:
                c.execute('delete from project_members where project=? and user=?', (ident, user))
            else:
                if not c.execute('select 1 from members where workspace=? and user=?', (workspace, user)).fetchone():
                    raise ValueError('This person is not in the workspace.')
                c.execute('insert into project_members values(?,?,?) on conflict(project,user) do update set role=excluded.role', (ident, user, role))
            self._note(c, ident, by, 'People changed')

    def events(self, ident: str, limit: int = 100) -> list[dict[str, Any]]:
        rows = self._database.read(
            'select e.at,u.name,e.event,e.detail from project_events e left join users u on u.id=e.user where e.project=? order by e.id desc limit ?',
            ident, limit,
        )  # fmt: skip
        return [{'at': r[0], 'who': r[1] or '', 'event': r[2], 'detail': r[3]} for r in rows]
