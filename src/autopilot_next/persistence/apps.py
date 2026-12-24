"""Applications and their versions. Every question names the workspace, so one never sees what belongs to another."""

import json
import sqlite3
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from autopilot_next.domain.apps import App
from autopilot_next.kernel.encoding import encode
from autopilot_next.persistence.database import Database


@dataclass(frozen=True)
class SavedApp:
    id: str
    version: int
    app: App
    values: dict[str, Any]
    # The automation that carries it out. Empty until the settings are complete for the first time.
    workflow: str
    # The version of that automation which this version of the application means. None while something is missing.
    workflow_version: int | None
    pinned: bool
    archived: bool
    updated: float
    category: str = ''


@dataclass(frozen=True)
class AppVersion:
    version: int
    created: float
    author: str
    note: str


_SELECT = """select a.*,v.definition,v.config,v.workflow_version from apps a
    join app_versions v on v.app=a.id and v.version=a.version where a.removed is null and a.workspace=?"""


def _saved(row: Any) -> SavedApp:
    return SavedApp(
        row['id'], row['version'], App.model_validate_json(row['definition']), json.loads(row['config']), row['workflow'] or '',
        row['workflow_version'], bool(row['pinned']), row['archived'] is not None, row['updated'], row['category'],
    )  # fmt: skip


class Apps:
    def __init__(self, database: Database):
        self._database = database

    def save(
        self,
        workspace: str,
        app: App,
        values: dict[str, Any],
        author: str,
        note: str,
        *,
        ident: str = '',
        workflow: str = '',
        workflow_version: int | None = None,
        also: Callable[[sqlite3.Connection, str], None] | None = None,
    ) -> SavedApp:
        """also runs in the same transaction, so that records change together with their definition or not at all."""
        definition, config, now = app.model_dump_json(), encode(values), time.time()
        with self._database.write() as c:
            row = c.execute(
                """select a.version,a.workspace,v.definition,v.config,v.workflow_version from apps a
                join app_versions v on v.app=a.id and v.version=a.version where a.id=?""",
                (ident,),
            ).fetchone()
            if row is None:
                ident, version = uuid.uuid4().hex, 1
                c.execute(
                    'insert into apps(id,workspace,name,version,workflow,created,updated) values(?,?,?,?,?,?,?)',
                    (ident, workspace, app.name, version, workflow or None, now, now),
                )
            else:
                if row['workspace'] != workspace:
                    raise ValueError('This app no longer exists.')
                version = row['version']
                if (row['definition'], row['config'], row['workflow_version']) != (definition, config, workflow_version):
                    version += 1
                c.execute('update apps set name=?,version=?,workflow=?,updated=? where id=?', (app.name, version, workflow or None, now, ident))
            c.execute(
                'insert or ignore into app_versions values(?,?,?,?,?,?,?,?)', (ident, version, definition, config, workflow_version, author, note[:300], now)
            )
            if also:
                also(c, ident)
        return self.get(workspace, ident)

    def get(self, workspace: str, ident: str) -> SavedApp:
        rows = self._database.read(_SELECT + ' and a.id=?', workspace, ident)
        if not rows:
            raise ValueError('This app no longer exists.')
        return _saved(rows[0])

    def all(self, workspace: str) -> list[SavedApp]:
        return [_saved(r) for r in self._database.read(_SELECT + ' order by a.pinned desc, a.updated desc', workspace)]

    def of_workflow(self, workspace: str, workflow: str) -> SavedApp | None:
        rows = self._database.read(_SELECT + ' and a.workflow=?', workspace, workflow)
        return _saved(rows[0]) if rows else None

    def versions(self, workspace: str, ident: str) -> list[AppVersion]:
        self.get(workspace, ident)
        rows = self._database.read('select version,created,author,note from app_versions where app=? order by version desc', ident)
        return [AppVersion(*r) for r in rows]

    def version(self, workspace: str, ident: str, version: int) -> tuple[App, dict[str, Any]]:
        self.get(workspace, ident)
        rows = self._database.read('select definition,config from app_versions where app=? and version=?', ident, version)
        if not rows:
            raise ValueError('This version no longer exists.')
        return App.model_validate_json(rows[0][0]), json.loads(rows[0][1])

    def mark(self, workspace: str, ident: str, *, pinned: bool | None = None, archived: bool | None = None, category: str | None = None) -> None:
        self.get(workspace, ident)
        with self._database.write() as c:
            if pinned is not None:
                c.execute('update apps set pinned=? where id=?', (pinned, ident))
            if category is not None:
                c.execute('update apps set category=? where id=?', (category.strip()[:40], ident))
            if archived is not None:
                c.execute('update apps set archived=? where id=?', (time.time() if archived else None, ident))

    def remove(self, workspace: str, ident: str) -> None:
        self.get(workspace, ident)
        with self._database.write() as c:
            c.execute('update apps set removed=? where id=?', (time.time(), ident))
