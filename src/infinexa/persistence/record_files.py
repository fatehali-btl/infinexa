"""The files of records. They lie in the database, so they are added, deleted and backed up in one piece with their record, and no name of a
file ever becomes a path. The caller has checked who may do what."""

import sqlite3
import time
import uuid
from typing import Any

from infinexa.persistence.database import Database


class RecordFiles:
    def __init__(self, database: Database):
        self._database = database

    def add(self, c: sqlite3.Connection, app: str, record: str, name: str, content: bytes, user: str) -> str:
        ident = uuid.uuid4().hex
        c.execute(
            'insert into record_files(id,app,record,name,size,author,added,content) values(?,?,?,?,?,?,?,?)',
            (ident, app, record, name, len(content), user, time.time(), content),
        )
        return ident

    def of(self, app: str, record: str) -> list[dict[str, Any]]:
        rows = self._database.read('select id,name,size,author,added from record_files where app=? and record=? order by added, rowid', app, record)
        return [dict(r) for r in rows]

    def counts(self, app: str) -> dict[str, int]:
        rows = self._database.read('select record,count(*) from record_files where app=? group by record', app)
        return {r[0]: r[1] for r in rows}

    def one(self, app: str, ident: str) -> tuple[str, str] | None:
        """The record and the name of a file of this app."""
        rows = self._database.read('select record,name from record_files where app=? and id=?', app, ident)
        return (rows[0]['record'], rows[0]['name']) if rows else None

    def content(self, app: str, ident: str) -> bytes:
        rows = self._database.read('select content from record_files where app=? and id=?', app, ident)
        if not rows:
            raise ValueError('This file no longer exists.')
        return rows[0]['content']

    @staticmethod
    def count(c: sqlite3.Connection, record: str) -> int:
        return c.execute('select count(*) from record_files where record=?', (record,)).fetchone()[0]

    @staticmethod
    def total(c: sqlite3.Connection) -> int:
        return c.execute('select coalesce(sum(size),0) from record_files').fetchone()[0]

    @staticmethod
    def delete(c: sqlite3.Connection, app: str, record: str = '', ident: str = '') -> None:
        """One file, all of a record, or all of an app. What was in it is written over in the database."""
        c.execute('pragma secure_delete=on')
        sql, values = 'delete from record_files where app=?', [app]
        if record:
            sql, values = sql + ' and record=?', [*values, record]
        if ident:
            sql, values = sql + ' and id=?', [*values, ident]
        c.execute(sql, values)
