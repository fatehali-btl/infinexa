"""What people want the assistant to remember, such as the name of a folder. They see, change, switch off and delete each entry.

An entry belongs to one place: a person, a workspace, a project, an app or a chat. Who may read or change a place is asked before, in app/context.py.
"""

import re
import time
from enum import StrEnum

from infinexa.kernel.redaction import clean
from infinexa.persistence.database import Database

MOST = 100
_SECRET = re.compile(r'\b(pass(word|wd|phrase|code)|secret|token|api[ _-]?key|private key|pin( code)?|cvv|card number)\b', re.IGNORECASE)


class Scope(StrEnum):
    """From the widest to the narrowest. Of two entries with one name the narrower one counts."""

    PERSONAL = 'personal'
    WORKSPACE = 'workspace'
    PROJECT = 'project'
    APP = 'app'
    CHAT = 'chat'


def secret(text: str) -> bool:
    return bool(_SECRET.search(text)) or clean(text) != text


class Memories:
    def __init__(self, database: Database):
        self._database = database

    def all(self, place: str, scope: str = Scope.PERSONAL) -> list[dict]:
        """What has not run out. The person themself is the place of what is personal."""
        rows = self._database.read(
            """select id,name,value,created,enabled,until,scope from memories where scope=? and place=? and (until is null or until>?)
            order by name collate nocase""", scope, place, time.time(),
        )  # fmt: skip
        return [dict(r) | {'enabled': bool(r['enabled'])} for r in rows]

    def keep(self, user: str, name: str, value: str, ident: int = 0, *, scope: str = Scope.PERSONAL, place: str = '', until: float | None = None) -> None:
        """A new entry, a new value for a name that is there, or a change of the entry ident."""
        place = place or user
        name, value = ' '.join(name.split())[:60], value.strip()[:300]
        if len(name) < 2 or not value:
            raise ValueError('Enter a name and what it means.')
        if secret(name) or secret(value) or secret(f'{name}: {value}'):
            raise ValueError('Passwords, keys and other secrets are not kept in the memory. Put them into the settings of the connection.')
        with self._database.write() as c:
            c.execute('delete from memories where until<=?', (time.time(),))
            if ident:
                c.execute('delete from memories where scope=? and place=? and name=? collate nocase and id<>?', (scope, place, name, ident))
                changed = c.execute('update memories set name=?,value=?,until=? where id=? and scope=? and place=?', (name, value, until, ident, scope, place))
                if not changed.rowcount:
                    raise ValueError('This entry no longer exists.')
                return
            known = c.execute('select 1 from memories where scope=? and place=? and name=? collate nocase', (scope, place, name)).fetchone()
            if not known and c.execute('select count(*) from memories where scope=? and place=?', (scope, place)).fetchone()[0] >= MOST:
                raise ValueError('The memory is full. Delete an entry first.')
            c.execute(
                """insert into memories(user,name,value,created,scope,place,until) values(?,?,?,?,?,?,?)
                on conflict(scope,place,name collate nocase) do update set value=excluded.value,until=excluded.until,enabled=1""",
                (user, name, value, time.time(), scope, place, until),
            )

    def switch(self, place: str, ident: int, on: bool, scope: str = Scope.PERSONAL) -> None:
        """An entry that is off stays, and the assistant does not get it."""
        with self._database.write() as c:
            if not c.execute('update memories set enabled=? where id=? and scope=? and place=?', (on, ident, scope, place)).rowcount:
                raise ValueError('This entry no longer exists.')

    def forget(self, place: str, ident: int = 0, scope: str = Scope.PERSONAL) -> None:
        """One entry, or all of them."""
        with self._database.write() as c:
            c.execute('delete from memories where scope=? and place=?' + (' and id=?' if ident else ''), (scope, place, *((ident,) if ident else ())))
