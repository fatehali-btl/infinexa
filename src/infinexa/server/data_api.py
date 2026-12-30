"""The routes for the records of apps. Who may do what with a record is decided by the app's roles in app/data.py."""

import re
from typing import Any
from urllib.parse import quote, unquote

from fastapi import FastAPI, Request, Response
from pydantic import BaseModel, ConfigDict
from pydantic import Field as Entry

from infinexa.app.studio import Studio
from infinexa.domain.apps import App
from infinexa.persistence.people import Member

NAME_HEADER = 'x-file-name'
# The addresses that take a file of a record. Only they may send more than other requests.
UPLOAD = re.compile(r'/api/apps/[^/]+/data/[^/]+/[^/]+/files')
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class _Body(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Entered(_Body):
    values: dict[str, Any] = Entry(max_length=60)
    revision: int = 0


class Seen(_Body):
    revision: int


class Moved(_Body):
    move: str
    revision: int


class Roles(_Body):
    roles: list[str] = Entry(max_length=8)


class Proposed(_Body):
    definition: App


def add(app: FastAPI, studio: Studio, view: Any, edit: Any) -> None:
    records = studio.data

    def saved(ident: str, who: Member):
        return studio.store.get(who.workspace, ident)

    @app.get('/api/apps/{ident}/data')
    def describe(ident: str, who: Member = view) -> dict:
        return records.describe(saved(ident, who), who)

    @app.get('/api/apps/{ident}/data/{entity}')
    def rows(ident: str, entity: str, request: Request, q: str = '', sort: str = '', desc: bool = False, who: Member = view) -> dict:
        filters = {k[2:]: v for k, v in request.query_params.items() if k.startswith('f.')}
        return records.rows(saved(ident, who), who, entity, q, sort, desc, filters)

    @app.post('/api/apps/{ident}/data/{entity}')
    def create(ident: str, entity: str, body: Entered, who: Member = view) -> dict:
        return {'id': records.save(saved(ident, who), who, entity, body.values)}

    @app.put('/api/apps/{ident}/data/{entity}/{record}')
    def change(ident: str, entity: str, record: str, body: Entered, who: Member = view) -> dict:
        return {'id': records.save(saved(ident, who), who, entity, body.values, record, body.revision)}

    @app.post('/api/apps/{ident}/data/{entity}/{record}/remove')
    def remove(ident: str, entity: str, record: str, body: Seen, who: Member = view) -> dict:
        records.remove(saved(ident, who), who, entity, record, body.revision)
        return {}

    @app.post('/api/apps/{ident}/data/{entity}/{record}/move')
    def move(ident: str, entity: str, record: str, body: Moved, who: Member = view) -> dict:
        records.move(saved(ident, who), who, entity, record, body.move, body.revision)
        return {}

    @app.get('/api/apps/{ident}/data/{entity}/{record}/files')
    def files(ident: str, entity: str, record: str, who: Member = view) -> dict:
        return records.files(saved(ident, who), who, entity, record)

    @app.post('/api/apps/{ident}/data/{entity}/{record}/files')
    async def add_file(ident: str, entity: str, record: str, revision: int, request: Request, who: Member = view) -> dict:
        # In a header, percent-encoded: addresses are written down in many places.
        name = unquote(request.headers.get(NAME_HEADER, ''), errors='replace')
        return {'id': records.add_file(saved(ident, who), who, entity, record, name, await request.body(), revision)}

    @app.post('/api/apps/{ident}/data/{entity}/{record}/files/{file}/remove')
    def remove_file(ident: str, entity: str, record: str, file: str, body: Seen, who: Member = view) -> dict:
        records.remove_file(saved(ident, who), who, entity, record, file, body.revision)
        return {}

    @app.get('/api/apps/{ident}/files/{file}')
    def download_file(ident: str, file: str, who: Member = view) -> Response:
        name, content = records.file(saved(ident, who), who, file)
        # Always saved and never shown, whatever it is.
        headers = {'Content-Disposition': f"attachment; filename*=UTF-8''{quote(name, safe='')}"}
        return Response(content, media_type='application/octet-stream', headers=headers)

    @app.get('/api/apps/{ident}/records/{record}/history')
    def history(ident: str, record: str, who: Member = view) -> list:
        return records.history(saved(ident, who), who, record)

    @app.get('/api/apps/{ident}/balances/{name}')
    def balances(ident: str, name: str, who: Member = view) -> dict:
        return records.balances(saved(ident, who), who, name)

    @app.get('/api/apps/{ident}/reports/{name}')
    def report(ident: str, name: str, who: Member = view) -> dict:
        return records.report(saved(ident, who), who, name)

    @app.get('/api/apps/{ident}/export/{entity}')
    def export(ident: str, entity: str, kind: str = 'csv', who: Member = view) -> Response:
        content, name = records.export(saved(ident, who), who, entity, kind)
        headers = {'Content-Disposition': f"attachment; filename*=UTF-8''{quote(name)}"}
        return Response(content, media_type=XLSX if kind == 'xlsx' else 'text/csv; charset=utf-8', headers=headers)

    @app.post('/api/apps/{ident}/import/{entity}')
    async def read_file(ident: str, entity: str, request: Request, check: bool = False, who: Member = view) -> dict:
        return records.read_file(saved(ident, who), who, entity, await request.body(), check)

    @app.get('/api/apps/{ident}/members')
    def members(ident: str, who: Member = edit) -> list:
        return records.members(saved(ident, who), who.workspace)

    @app.put('/api/apps/{ident}/members/{user}')
    def set_roles(ident: str, user: str, body: Roles, who: Member = edit) -> dict:
        records.set_roles(saved(ident, who), who.workspace, user, body.roles)
        return {}

    @app.post('/api/apps/{ident}/plan')
    def plan(ident: str, body: Proposed, who: Member = edit) -> dict:
        """What a new definition would do with the records, before it is saved."""
        return records.plan(saved(ident, who), body.definition).model_dump()
