"""What a person wants the assistant to remember, such as the name of a folder. They see, change and delete each entry."""

import re
import time

from autopilot_next.kernel.redaction import clean
from autopilot_next.persistence.database import Database

MOST = 100
_SECRET = re.compile(r'\b(pass(word|wd|phrase|code)|secret|token|api[ _-]?key|private key|pin( code)?|cvv|card number)\b', re.IGNORECASE)


class Memories:
    def __init__(self, database: Database):
        self._database = database

    def all(self, user: str) -> list[dict]:
        return [dict(r) for r in self._database.read('select id,name,value,created from memories where user=? order by name collate nocase', user)]

    def keep(self, user: str, name: str, value: str, ident: int = 0) -> None:
        """A new entry, a new value for a name that is there, or a change of the entry ident."""
        name, value = ' '.join(name.split())[:60], value.strip()[:300]
        if len(name) < 2 or not value:
            raise ValueError('Enter a name and what it means.')
        if _SECRET.search(name) or _SECRET.search(value) or clean(f'{name}: {value}') != f'{name}: {value}':
            raise ValueError('Passwords, keys and other secrets are not kept in the memory. Put them into the settings of the connection.')
        with self._database.write() as c:
            if ident:
                c.execute('delete from memories where user=? and name=? collate nocase and id<>?', (user, name, ident))
                if not c.execute('update memories set name=?,value=? where id=? and user=?', (name, value, ident, user)).rowcount:
                    raise ValueError('This entry no longer exists.')
                return
            if c.execute('select count(*) from memories where user=?', (user,)).fetchone()[0] >= MOST:
                raise ValueError('The memory is full. Delete an entry first.')
            c.execute(
                'insert into memories(user,name,value,created) values(?,?,?,?) on conflict(user,name collate nocase) do update set value=excluded.value',
                (user, name, value, time.time()),
            )

    def forget(self, user: str, ident: int = 0) -> None:
        """One entry, or all of them."""
        with self._database.write() as c:
            c.execute('delete from memories where user=?' + (' and id=?' if ident else ''), (user, ident) if ident else (user,))
