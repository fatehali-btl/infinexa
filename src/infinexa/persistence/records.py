"""The records of applications. The caller has checked that the app belongs to the workspace of the person."""

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass
from typing import Any

from infinexa.kernel.encoding import encode
from infinexa.persistence.database import Database
from infinexa.persistence.record_files import RecordFiles


@dataclass(frozen=True)
class Record:
    id: str
    entity: str
    data: dict[str, Any]
    status: str
    author: str
    created: float
    updated: float
    revision: int


def _record(row: sqlite3.Row) -> Record:
    return Record(row['id'], row['entity'], json.loads(row['data']), row['status'], row['author'], row['created'], row['updated'], row['revision'])


class Records:
    def __init__(self, database: Database):
        self._database = database

    def all(self, app: str, connection: sqlite3.Connection | None = None) -> list[Record]:
        sql = 'select * from records where app=? and removed is null order by created, rowid'
        rows = connection.execute(sql, (app,)).fetchall() if connection else self._database.read(sql, app)
        return [_record(r) for r in rows]

    def deleted(self, app: str, ident: str) -> Record | None:
        rows = self._database.read('select * from records where app=? and id=? and removed is not null', app, ident)
        return _record(rows[0]) if rows else None

    def write(self):
        """One transaction, so that a rule that looks at other records and the change itself cannot be split apart."""
        return self._database.write()

    def add(self, c: sqlite3.Connection, app: str, entity: str, data: dict[str, Any], status: str, user: str, ident: str = '') -> str:
        ident, now = ident or uuid.uuid4().hex, time.time()
        c.execute(
            'insert into records(id,app,entity,data,status,author,created,updated) values(?,?,?,?,?,?,?,?)',
            (ident, app, entity, encode(data), status, user, now, now),
        )
        self.event(c, app, ident, user, 'created', data)
        return ident

    def change(self, c: sqlite3.Connection, app: str, record: Record, data: dict[str, Any], status: str, user: str, action: str) -> None:
        c.execute('update records set data=?,status=?,updated=?,revision=revision+1 where id=? and app=?', (encode(data), status, time.time(), record.id, app))
        changes = {k: [record.data.get(k), v] for k, v in data.items() if record.data.get(k) != v}
        if status != record.status:
            changes['status'] = [record.status, status]
        self.event(c, app, record.id, user, action, changes)

    def remove(self, c: sqlite3.Connection, app: str, ident: str, user: str) -> None:
        c.execute('update records set removed=?,revision=revision+1 where id=? and app=?', (time.time(), ident, app))
        self.event(c, app, ident, user, 'deleted', {})
        RecordFiles.delete(c, app, ident)

    def touch(self, c: sqlite3.Connection, app: str, ident: str, user: str, action: str) -> None:
        """Something beside the fields changed, such as a file. Who looked at the record before looks again before deciding about it."""
        c.execute('update records set updated=?,revision=revision+1 where id=? and app=?', (time.time(), ident, app))
        self.event(c, app, ident, user, action, {})

    def rewrite(self, c: sqlite3.Connection, app: str, changed: list[dict[str, Any]], user: str) -> None:
        """After a change of the definition."""
        for record in changed:
            c.execute(
                'update records set entity=?,data=?,status=?,revision=revision+1 where id=? and app=?',
                (record['entity'], encode(record['data']), record['status'], record['id'], app),
            )
            self.event(c, app, record['id'], user, 'adapted to a new version of the app', {})

    def event(self, c: sqlite3.Connection, app: str, record: str, user: str, action: str, changes: dict[str, Any]) -> None:
        c.execute('insert into record_events(record,app,at,user,action,changes) values(?,?,?,?,?,?)', (record, app, time.time(), user, action, encode(changes)))

    def history(self, app: str, record: str) -> list[dict[str, Any]]:
        rows = self._database.read('select at,user,action,changes from record_events where app=? and record=? order by id desc limit 200', app, record)
        return [{'at': r['at'], 'user': r['user'], 'action': r['action'], 'changes': json.loads(r['changes'])} for r in rows]

    def known(self, app: str) -> set[str]:
        """Every record that was ever there, also the deleted ones, so that nothing is added twice."""
        return {r[0] for r in self._database.read('select id from records where app=?', app)}

    def roles(self, app: str) -> dict[str, list[str]]:
        found: dict[str, list[str]] = {}
        for row in self._database.read('select user,role from app_members where app=? order by role', app):
            found.setdefault(row['user'], []).append(row['role'])
        return found

    def set_roles(self, app: str, user: str, roles: list[str]) -> None:
        with self._database.write() as c:
            c.execute('delete from app_members where app=? and user=?', (app, user))
            for role in dict.fromkeys(roles):
                c.execute('insert into app_members values(?,?,?)', (app, user, role))
