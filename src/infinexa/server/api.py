"""The web server: the interface as files, and a typed API for it.

Everything under /api needs a session. What a session may do depends on the role of the person in the workspace. The
interface gets no key, password or address of n8n, and nothing here runs a command that somebody sends.
"""

import asyncio
import contextlib
import json
import logging
import shutil
import sys
import tempfile
import threading
import time
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote, urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict
from pydantic import Field as Entry
from starlette.concurrency import run_in_threadpool
from starlette.types import Receive, Scope, Send

from infinexa import __version__, brand
from infinexa.ai.providers import Billing, ConsentNeeded, Ollama, ProviderError
from infinexa.app import suggestions
from infinexa.app.agent_client import AgentGone
from infinexa.app.answers import Live
from infinexa.app.assistant import LARGEST_FILE
from infinexa.app.context import on_page
from infinexa.app.conversation import Conversation
from infinexa.app.projects import Workroom
from infinexa.app.related import chats_like
from infinexa.app.services import Services
from infinexa.app.studio import Studio, run_card
from infinexa.domain import apps, preferences
from infinexa.domain import files as record_files
from infinexa.domain.apps import App
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.roles import ALLOWED, May, Role
from infinexa.domain.templates import TEMPLATES
from infinexa.extensions import manifest
from infinexa.extensions.registry import STARTER, NeedsReview, pack_text
from infinexa.kernel import desktop
from infinexa.kernel.itself import build, command
from infinexa.kernel.link import PAGE_HEADER
from infinexa.kernel.redaction import clean
from infinexa.persistence import backups, sealed
from infinexa.persistence.conversations import Message
from infinexa.persistence.people import Member, People
from infinexa.server import computer, data_api, projects_api
from infinexa.server.sessions import COOKIE, Sessions

log = logging.getLogger(__name__)
_CONTENT = '; '.join(
    (
        "default-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "font-src 'self' data:",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "object-src 'none'",
    )
)
LARGEST_BODY = 3_000_000


# Seconds. Somebody who signs in elsewhere sees it here soon after.
READY_FOR = 30
# Between two looks at whether anything was written, and the least between two parts of an answer.
LOOK, FRAME = 0.15, 0.025
PREVIEW = 2000


class _Body(BaseModel):
    model_config = ConfigDict(extra='forbid')


class TemplateName(_Body):
    name: str = Entry(default='', max_length=80)


class Login(_Body):
    name: str = Entry(max_length=80)
    password: str = Entry(max_length=200)


class Sealing(_Body):
    """The length is checked elsewhere, because an answer about a wrong field repeats its value."""

    password: str | None = None


class _Once(FileResponse):
    """A file that is gone afterwards, also when the browser gave up in between."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            shutil.rmtree(Path(self.path).parent, ignore_errors=True)


class Draft(_Body):
    definition: App
    values: dict[str, Any]
    note: str = Entry(default='', max_length=300)
    conversation: str = ''
    project: str = ''


class Change(_Body):
    name: str | None = None
    pinned: bool | None = None
    archived: bool | None = None
    category: str | None = Entry(default=None, max_length=40)
    # '' takes it out of its project.
    project: str | None = Entry(default=None, max_length=40)


class Version(_Body):
    version: int


class Switch(_Body):
    on: bool


class Edit(_Body):
    definition: App
    values: dict[str, Any]
    change: dict[str, Any] = Entry(default_factory=dict)
    step: str = ''
    # The project of the app, for what it decided about new steps.
    project: str = ''


class Target(_Body):
    workspace: str


class Answered(_Body):
    state: str


class Text(_Body):
    text: str = Entry(max_length=1_000_000)
    readme: str = Entry(default='', max_length=100_000)


class Say(_Body):
    text: str = Entry(min_length=1, max_length=20_000)
    files: list[dict[str, str]] = Entry(default_factory=list, max_length=5)
    # A message of the user to replace. What came after it is forgotten.
    replace: int | None = None
    # The page the person is on, when they ask from there: its name and the app or run that is open.
    screen: dict[str, str] | None = None


class Answers(_Body):
    values: dict[str, Any]


class Preference(_Body):
    value: Any = None
    # Go back to what the workspace or the application chose.
    reset: bool = False
    scope: str = 'user'
    # The page that asks, and its how manieth change this is. Two requests of a page may arrive in the wrong order.
    page: str = Entry('', max_length=60)
    turn: int = 0


class Shortcuts(_Body):
    keys: dict[str, str]


class Model(_Body):
    provider: str
    model: str = ''
    agree: bool = False
    key: str = Entry(default='', max_length=500)
    address: str = Entry(default='', max_length=300)


class Agree(_Body):
    agreed: list[str] | None = None


class McpConnection(_Body):
    name: str = Entry(min_length=1, max_length=60)
    address: str = Entry(min_length=8, max_length=300)
    key: str = Entry(default='', max_length=2000)
    agreed: list[str] | None = None


class Values(_Body):
    values: dict[str, str]


class N8n(_Body):
    address: str = Entry(max_length=300)
    key: str = Entry(default='', max_length=2000)


class Person(_Body):
    name: str = Entry(max_length=80)
    password: str = Entry(max_length=200)
    role: Role


class Password(_Body):
    password: str = Entry(max_length=200)


class RoleChange(_Body):
    role: Role | None


class MadeFile(_Body):
    run: str
    step: str
    number: int


class Name(_Body):
    name: str = Entry(min_length=1, max_length=80)


def _preview(file: dict[str, str]) -> dict[str, Any]:
    """The beginning of an attached file. All of it would travel again with every look at the chat."""
    return {'name': file['name'], 'text': file['text'][:PREVIEW], 'size': len(file['text'])}


def _shown(message: Message) -> dict[str, Any]:
    files = {'files': [_preview(f) for f in message.extra['files']]} if message.extra.get('files') else {}
    return message.__dict__ | {'extra': message.extra | files}


class Told:
    """What one page knows of an answer. It gets only what is new, so a long answer costs no more than its length."""

    def __init__(self) -> None:
        self.text, self.rest = '', None

    def part(self, answer: Live) -> dict[str, Any] | None:
        text, problem, steps = answer.text, answer.problem, answer.steps[:]
        rest = (problem, len(steps))
        if text == self.text and rest == self.rest:
            return None
        same = len(self.text)
        if not text.startswith(self.text):
            same = next((n for n, (a, b) in enumerate(zip(self.text, text, strict=False)) if a != b), min(len(self.text), len(text)))
        # Counted as the browser counts, where some letters are two.
        at = len(text[:same].encode('utf-16-le')) // 2
        found = {'id': answer.chat, 'number': answer.number, 'at': at, 'text': text[same:], 'problem': problem, 'streams': answer.streams, 'by': answer.by}
        if rest != self.rest:
            found['steps'] = [{'text': s['text'], 'at': s['at']} for s in steps]
        self.text, self.rest = text, rest
        return found


@dataclass(frozen=True)
class Host:
    """What the server is started with."""

    services: Services
    sessions: Sessions
    port: int
    files: Path
    # Opens a further window or tab for the person at this computer. Not used by the API itself.
    end: Callable[[], None]


def create(host: Host) -> FastAPI:
    services, sessions = host.services, host.sessions
    studio = Studio(services)
    talk = Conversation(studio)
    room = Workroom(studio)
    people = People(services.database)
    writing = talk.answers
    writing.recover()
    app = FastAPI(title=brand.NAME, version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.answers, app.state.ending = writing, False
    allowed = {f'127.0.0.1:{host.port}', f'localhost:{host.port}'}

    @app.middleware('http')
    async def guard(request: Request, call_next: Callable) -> Response:
        """Only this page may talk to this server, also when another page in the same browser knows its address."""
        if request.headers.get('host') not in allowed:
            return JSONResponse({'message': 'Unknown address.'}, 421)
        if request.method not in ('GET', 'HEAD'):
            origin = request.headers.get('origin', '')
            if urlsplit(origin).netloc not in allowed or request.headers.get(PAGE_HEADER) != '1':
                return JSONResponse({'message': 'This request did not come from the interface.'}, 403)
            # A backup is read piece by piece, and only after the route has looked who sends it.
            if data_api.UPLOAD.fullmatch(request.url.path):
                largest = record_files.LARGEST
            else:
                largest = backups.LARGEST if request.url.path == '/api/backup/file' else LARGEST_BODY
            if int(request.headers.get('content-length') or largest + 1) > largest:
                return JSONResponse({'message': 'This is too large.'}, 413)
        answer = await call_next(request)
        answer.headers.update(
            {'Content-Security-Policy': _CONTENT, 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY'}
        )
        if request.url.path.startswith('/api') or request.url.path in ('/', '/open'):
            answer.headers['Cache-Control'] = 'no-store'
        return answer

    def problem(status: int) -> Callable:
        async def answer(request: Request, error: Exception) -> JSONResponse:
            return JSONResponse({'message': clean(str(error)) or 'This is not possible.'}, status)

        return answer

    for kind, status in ((AgentGone, 503), (PermissionError, 403), (ValueError, 400), (FileNotFoundError, 404), (OSError, 400), (ProviderError, 400)):
        app.add_exception_handler(kind, problem(status))

    async def misshapen(request: Request, error: Exception) -> JSONResponse:
        # Without the value: it can be a password in the wrong place.
        found = error.errors() if isinstance(error, RequestValidationError) else []
        return JSONResponse({'detail': [{'loc': [str(x) for x in e['loc']], 'msg': clean(e['msg']), 'type': e['type']} for e in found]}, 422)

    app.add_exception_handler(RequestValidationError, misshapen)

    async def fault(request: Request, error: Exception) -> JSONResponse:
        log.error('Request %s failed', request.url.path, exc_info=error)
        return JSONResponse({'message': 'Something went wrong. Details are in the logs folder.'}, 500)

    app.add_exception_handler(Exception, fault)

    async def review(request: Request, error: Exception) -> JSONResponse:
        assert isinstance(error, NeedsReview)  # noqa: S101
        m = error.manifest
        body = {'message': str(error), 'review': {'name': m.name, 'publisher': m.publisher, 'version': m.version, 'permissions': error.new}}
        return JSONResponse(body, 409)

    app.add_exception_handler(NeedsReview, review)

    # Who is asking.

    def signed_in(request: Request) -> Member:
        session = sessions.find(request.cookies.get(COOKIE, ''))
        if session is None:
            raise HTTPException(401, 'Sign in first.')
        return people.member(session.user, session.workspace)

    def project_of(request: Request, who: Member) -> str:
        """The project that the address is about, by its app or run."""
        parts, ident = request.url.path.split('/'), request.path_params.get('ident', '')
        if not ident or len(parts) < 4 or parts[3] != ident:
            return ''
        if parts[2] == 'apps':
            return studio.store.get(who.workspace, ident).project
        if parts[2] in ('runs', 'decisions'):
            found = studio.store.of_workflow(who.workspace, services.runs.get(ident).workflow)
            return found.project if found else ''
        return ''

    def need(what: May) -> Any:
        def check(request: Request, who: Annotated[Member, Depends(signed_in)]) -> Member:
            if what not in ALLOWED[who.role]:
                raise PermissionError(f'As {who.role} you may not do this. Ask an owner of the workspace.')
            # An app or run in a project also needs what the project allows. Looking is decided where the rows are read.
            if what is not May.VIEW and (project := project_of(request, who)):
                room.need(who, project, what)
            # Records are written by everybody whom the app itself allows, but not in a project that is put away.
            elif (
                what is May.VIEW
                and request.method != 'GET'
                and '/data/' in request.url.path
                and (project := project_of(request, who))
                and (room.store.get(who.workspace, project).archived)
            ):
                raise PermissionError('This project is archived. Restore it first.')
            return who

        return Depends(check)

    view, run, edit, agree, manage, at_computer = map(need, (May.VIEW, May.RUN, May.EDIT, May.APPROVE, May.MANAGE, May.COMPUTER))

    def mine(ident: str, who: Member) -> None:
        project = services.conversations.project(ident)
        if services.conversations.owner(ident) != who.user or (project and not in_project(project, who)):
            raise ValueError('This chat no longer exists.')

    def in_project(ident: str, who: Member) -> bool:
        try:
            return bool(room.store.get(who.workspace, ident))
        except ValueError:
            return False

    def let_in(answer: Response, user: str, request: Request) -> None:
        spaces = people.workspaces(user)
        if not spaces:
            raise PermissionError('You are not a member of any workspace.')
        answer.set_cookie(COOKIE, sessions.open(user, spaces[0]['id'], request.headers.get('user-agent', '')), httponly=True, samesite='strict', path='/')

    @app.get('/open')
    def enter(ticket: str, request: Request) -> Response:
        """The way in for the person at this computer. The ticket works once, so the address is worthless afterwards."""
        if not sessions.redeem(ticket):
            return RedirectResponse('/?expired=1', 303)
        answer = RedirectResponse('/', 303)
        let_in(answer, 'owner', request)
        return answer

    @app.post('/api/login')
    def login(body: Login, request: Request) -> Response:
        if not sessions.may_try(body.name):
            raise PermissionError('Too many attempts. Wait five minutes.')
        user = people.check(body.name, body.password)
        if not user:
            sessions.failed(body.name)
            raise PermissionError('The name or the password is not right.')
        answer = JSONResponse({})
        let_in(answer, user, request)
        return answer

    @app.get('/api/sessions')
    def my_sessions(request: Request, who: Member = view) -> list:
        return sessions.of(who.user, request.cookies.get(COOKIE, ''))

    @app.delete('/api/sessions/{ident}')
    def end_session(ident: str, request: Request, who: Member = view) -> dict:
        """One session of the person who asks, or “others” for all but this one."""
        if ident == 'others':
            sessions.end(who.user, but=request.cookies.get(COOKIE, ''))
        elif ident:
            sessions.end(who.user, ident)
        return {}

    @app.post('/api/logout')
    def logout(request: Request) -> Response:
        sessions.close(request.cookies.get(COOKIE, ''))
        answer = JSONResponse({})
        answer.delete_cookie(COOKIE, path='/')
        return answer

    @app.post('/api/workspace/{ident}')
    def go_to(ident: str, request: Request, who: Annotated[Member, Depends(signed_in)]) -> dict:
        people.member(who.user, ident)
        session = sessions.find(request.cookies.get(COOKIE, ''))
        assert session  # noqa: S101
        session.workspace = ident
        return {}

    # The start of the interface.

    @app.get('/api/me')
    def me(who: Member = view) -> dict:
        stored = services.settings.get('preferences')
        return {
            'user': who.user, 'name': who.name, 'role': who.role, 'may': sorted(ALLOWED[who.role]), 'workspace': who.workspace,
            'workspaces': people.workspaces(who.user), 'version': __version__, 'preferences': preferences.resolve(stored, who.user, who.workspace),
            'shortcuts': services.settings.get('shortcuts').get(who.user, {}), 'local': who.user == 'owner',
            'schema': [
                {'key': p.key, 'group': p.group,
                'section': p.section, 'label': p.label, 'help': p.help, 'kind': p.kind, 'options': p.options, 'low': p.low, 'high': p.high,
                 'scopes': p.scopes, 'words': p.words, 'default': p.default, 'needs': p.needs, 'restart': p.restart,
                 'may': May.MANAGE in ALLOWED[who.role] if 'device' in p.scopes else not p.permission or p.permission in ALLOWED[who.role]}
                for p in preferences.PREFERENCES if not p.hidden and (not p.platforms or sys.platform in p.platforms)
            ],
        }  # fmt: skip

    @app.get('/api/state')
    def state(who: Member = view) -> dict:
        """Numbers for the badges, and whether the background process works."""
        try:
            agent = services.agent.state() | {'ready': True}
        except (AgentGone, ValueError):
            agent = {'ready': False, 'starting': services.agent.starting, 'paused': services.settings.get('paused'), 'running': 0}
        cards = [studio.card(a) for a in studio.store.all(who.workspace)]
        waiting = sum(c['state'] == 'review' for c in cards) + len(studio.decisions(who.workspace))
        bad = sum(1 for r in services.runs.unseen_problems() if studio.store.of_workflow(who.workspace, r.workflow))
        return {'agent': agent, 'approvals': waiting, 'problems': bad, 'notices': studio.notices(who.workspace)[:20]}

    @app.get('/api/events')
    async def events(request: Request, who: Member = view) -> StreamingResponse:
        async def stream() -> AsyncIterator[str]:
            seen, looked, quiet = None, 0.0, time.monotonic()
            told: dict[tuple[str, int], Told] = {}
            loop, news = asyncio.get_running_loop(), asyncio.Event()
            unwatch = writing.watch(lambda: loop.call_soon_threadsafe(news.set))
            try:
                yield 'event: hello\ndata: {}\n\n'
                while not app.state.ending and not await request.is_disconnected():
                    news.clear()
                    if time.monotonic() - looked >= LOOK:
                        looked = time.monotonic()
                        if (now := services.pulse()) != seen:
                            seen, quiet = now, looked
                            yield 'event: changed\ndata: {}\n\n'
                    there = [a for a in writing.all() if a.owner == who.user]
                    for answer in there:
                        before = told.get((answer.chat, answer.number)) or Told()
                        if part := before.part(answer):
                            told[answer.chat, answer.number] = before
                            yield f'event: chat\ndata: {json.dumps(part, ensure_ascii=False)}\n\n'
                    for chat, number in set(told) - {(a.chat, a.number) for a in there}:
                        del told[chat, number]
                        yield f'event: answered\ndata: {json.dumps({"id": chat, "number": number})}\n\n'
                    if time.monotonic() - quiet > 15:
                        quiet = time.monotonic()
                        yield ': still here\n\n'
                    # At once when an answer goes on, but not more often than a screen can use.
                    await asyncio.sleep(FRAME)
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(news.wait(), LOOK)
            finally:
                unwatch()

        return StreamingResponse(stream(), media_type='text/event-stream')

    # Applications.

    @app.get('/api/apps')
    def all_apps(who: Member = view) -> list:
        return [studio.card(a) for a in studio.store.all(who.workspace)]

    @app.get('/api/apps/{ident}')
    def one_app(ident: str, who: Member = view) -> dict:
        return studio.detail(studio.store.get(who.workspace, ident))

    @app.post('/api/apps')
    def make_app(body: Draft, who: Member = edit) -> dict:
        project = body.project
        if body.conversation:
            mine(body.conversation, who)
            project = project or services.conversations.project(body.conversation)
        room.need(who, project, May.EDIT)
        saved = studio.save(who.workspace, body.definition, body.values, who.name, body.note or 'Created', project=project)
        if project:
            room.store.note(project, who.user, 'App added', saved.app.name)
        if body.conversation:
            talk.keep(body.conversation, saved.app, saved.values, saved.id)
        return studio.detail(saved)

    @app.put('/api/apps/{ident}')
    def change_app(ident: str, body: Draft, who: Member = edit) -> dict:
        saved = studio.save(who.workspace, body.definition, body.values, who.name, body.note, ident)
        if body.conversation:
            mine(body.conversation, who)
            talk.keep(body.conversation, saved.app, saved.values, saved.id)
        return studio.detail(saved)

    @app.patch('/api/apps/{ident}')
    def mark_app(ident: str, body: Change, who: Member = edit) -> dict:
        if body.name is not None:
            studio.rename(who.workspace, ident, body.name, who.name)
        if body.project is not None:
            room.move_app(who, ident, body.project)
        if body.archived is not None:
            studio.archive(who.workspace, ident, body.archived)
        studio.store.mark(who.workspace, ident, pinned=body.pinned, category=body.category)
        return studio.card(studio.store.get(who.workspace, ident))

    @app.delete('/api/apps/{ident}')
    def remove_app(ident: str, who: Member = edit) -> dict:
        studio.remove(who.workspace, ident)
        return {}

    @app.post('/api/apps/{ident}/duplicate')
    def copy_app(ident: str, who: Member = edit) -> dict:
        return studio.card(studio.duplicate(who.workspace, ident, who.name))

    @app.post('/api/apps/{ident}/template')
    def keep_template(ident: str, body: TemplateName, who: Member = edit) -> dict:
        return {'id': studio.keep_template(who.workspace, ident, body.name, who.name)}

    @app.delete('/api/templates/{ident}')
    def drop_template(ident: str, who: Member = edit) -> dict:
        room.need(who, studio.templates.get(who.workspace, ident).project, May.EDIT)
        studio.templates.remove(who.workspace, ident)
        return {}

    @app.get('/api/apps/{ident}/versions')
    def app_versions(ident: str, who: Member = view) -> list:
        return [v.__dict__ for v in studio.store.versions(who.workspace, ident)]

    @app.get('/api/apps/{ident}/compare')
    def compare_app(ident: str, old: int, new: int, who: Member = view) -> list[str]:
        return studio.compare(who.workspace, ident, old, new)

    @app.post('/api/apps/{ident}/restore')
    def restore_app(ident: str, body: Version, who: Member = edit) -> dict:
        return studio.detail(studio.restore(who.workspace, ident, body.version, who.name))

    @app.get('/api/apps/{ident}/file')
    def export_app(ident: str, who: Member = view) -> Response:
        name = quote(studio.store.get(who.workspace, ident).app.name)
        headers = {'Content-Disposition': f"attachment; filename*=UTF-8''{name}.{brand.IDENTIFIER}.json"}
        return Response(studio.export(who.workspace, ident), media_type='application/json', headers=headers)

    @app.post('/api/import')
    async def import_app(request: Request, who: Member = edit) -> dict:
        try:
            text = (await request.body()).decode('utf-8')
        except UnicodeDecodeError:
            raise ValueError(f'This file is not an app of {brand.NAME}, or it was damaged.') from None
        return studio.card(studio.read_file(who.workspace, text, who.name))

    @app.get('/api/automations')
    def automations(who: Member = edit) -> list:
        """Automations of the earlier window. They belong to the person at this computer."""
        return studio.loose() if who.user == 'owner' else []

    @app.post('/api/automations/{ident}/app')
    def adopt(ident: str, who: Member = edit) -> dict:
        if who.user != 'owner':
            raise PermissionError('Only the person at this computer may do this.')
        return studio.card(studio.adopt(who.workspace, ident, who.name))

    @app.post('/api/apps/{ident}/share')
    def share(ident: str, body: Target, who: Member = view) -> dict:
        if May.EDIT not in ALLOWED[people.member(who.user, body.workspace).role]:
            raise PermissionError('You may not add apps to that workspace.')
        studio.share(who.workspace, ident, body.workspace, who.name)
        return {}

    @app.post('/api/apps/{ident}/key')
    def hook_key(ident: str, who: Member = agree) -> dict:
        """The address and a new key with which another program on this computer starts the app."""
        saved = studio.store.get(who.workspace, ident)
        if saved.workflow_version is None:
            raise ValueError('Complete the settings first.')
        return services.new_hook_key(saved.workflow)

    data_api.add(app, studio, view, edit)
    projects_api.add(app, room, view, mine)

    @app.get('/api/capabilities')
    def capabilities(who: Member = view) -> list:
        return [
            {'id': c.id, 'title': c.title, 'icon': c.icon, 'category': c.category, 'summary': c.summary, 'access': c.access, 'risk': c.risk,
             'needs_files': c.needs_files, 'gives_files': c.gives_files, 'gives_rows': c.gives_rows, 'runs_on': c.runs_on, 'extension': c.extension,
             'params': [{'name': p.name, 'label': p.label, 'kind': p.kind, 'options': p.options, 'required': p.required} for p in c.params],
             'outputs': [{'name': o.name, 'label': o.label, 'kind': o.kind} for o in c.outputs]}
            for c in CATALOGUE.values()
        ]  # fmt: skip

    @app.get('/api/record-starts')
    def record_starts(who: Member = view) -> list:
        return studio.record_starts(who.workspace)

    @app.post('/api/draft/edit')
    def edit_draft(body: Edit, who: Member = edit) -> dict:
        chosen = preferences.resolve(services.settings.get('preferences'), who.user, who.workspace)
        here = room.preferences(who, body.project) if body.project else {}
        minutes = here.get('automation.minutes', chosen['automation.minutes']['value'])
        return studio.edit(who.workspace, body.definition, body.values, body.change, minutes * 60)

    @app.post('/api/draft/try')
    def try_step(body: Edit, who: Member = edit) -> dict:
        return studio.try_step(body.definition, body.values, body.step)

    @app.post('/api/draft')
    def draft(body: Draft, who: Member = view) -> dict:
        return studio.draft_steps(body.definition, body.values)

    @app.post('/api/apps/{ident}/preview')
    def preview(ident: str, who: Member = run) -> dict:
        return studio.preview(who.workspace, ident)

    @app.post('/api/apps/{ident}/approve')
    def approve(ident: str, body: Version, who: Member = agree) -> dict:
        studio.approve(who.workspace, ident, body.version)
        return studio.detail(studio.store.get(who.workspace, ident))

    @app.post('/api/apps/{ident}/reject')
    def reject(ident: str, who: Member = agree) -> dict:
        studio.reject(who.workspace, ident)
        return {}

    @app.post('/api/apps/{ident}/switch')
    def switch(ident: str, body: Switch, who: Member = run) -> dict:
        studio.switch(who.workspace, ident, body.on)
        return {}

    @app.post('/api/apps/{ident}/run')
    def start(ident: str, who: Member = run, retry: str = '', plan: str = '', again: bool = False) -> dict:
        return {'run': studio.start(who.workspace, ident, retry, plan, again)}

    @app.get('/api/apps/{ident}/runs')
    def app_runs(ident: str, who: Member = view) -> list:
        return studio.runs(who.workspace, ident)

    @app.get('/api/apps/{ident}/series')
    def series(ident: str, value: str, who: Member = view) -> list:
        return studio.series(who.workspace, ident, value)

    # Runs and decisions.

    @app.get('/api/runs')
    def runs(who: Member = view, problems: bool = False) -> list:
        known = {a.workflow: a for a in studio.store.all(who.workspace) if a.workflow}
        return [
            r | {'app': known[r['workflow']].id, 'name': known[r['workflow']].app.name}
            for r in (run_card(x) for x in services.runs.recent(300, attention=problems))
            if r['workflow'] in known
        ][:100]

    @app.get('/api/runs/{ident}')
    def one_run(ident: str, who: Member = view) -> dict:
        return studio.run(who.workspace, ident)

    @app.get('/api/runs/{ident}/going-on')
    def going_on(ident: str, who: Member = view) -> dict:
        return studio.going_on(who.workspace, ident)

    @app.post('/api/runs/{ident}/seen')
    def seen(ident: str, who: Member = view) -> dict:
        studio.run(who.workspace, ident)
        services.runs.mark_seen(ident)
        return {}

    @app.post('/api/runs/{ident}/steps/{step}/settle')
    def settle(ident: str, step: str, body: Switch, who: Member = run, row: int = 0) -> dict:
        """on: it took effect. row says which one, for a step that ran for several."""
        studio.settle(who.workspace, ident, step, body.on, who.name, row)
        return {}

    @app.post('/api/runs/{ident}/correct')
    def correct(ident: str, who: Member = edit) -> dict:
        """A chat that proposes a change of the app. It is a draft: a person applies and approves it."""
        chat = talk.correct(who.workspace, ident, who.user)
        work(chat, who)
        return {'id': chat}

    @app.post('/api/runs/{ident}/cancel')
    def cancel(ident: str, who: Member = run) -> dict:
        studio.run(who.workspace, ident)
        services.agent.cancel(ident)
        return {}

    @app.get('/api/runs/{ident}/files/{step}/{number}')
    def file(ident: str, step: str, number: int, who: Member = view) -> FileResponse:
        path = Path(studio.file(who.workspace, ident, step, number))
        if not path.is_file():
            raise FileNotFoundError(f'{path.name} is no longer there.')
        return FileResponse(path, filename=path.name, media_type='application/octet-stream')

    @app.get('/api/approvals')
    def approvals(who: Member = view) -> dict:
        waiting = [studio.detail(a) for a in studio.store.all(who.workspace) if studio.status(a)[0] == 'review']
        return {'apps': waiting, 'questions': studio.decisions(who.workspace)}

    @app.post('/api/decisions/{ident}/{step}')
    def decide(ident: str, step: str, body: Switch, who: Member = agree) -> dict:
        studio.decide(who.workspace, ident, step, body.on)
        return {}

    @app.post('/api/pause')
    def pause(body: Switch, who: Member = run) -> dict:
        services.agent.pause(body.on)
        return {}

    @app.post('/api/stop')
    def stop_all(who: Member = run) -> dict:
        services.agent.stop_all()
        return {}

    # Chat.

    @app.get('/api/chats')
    def chats(who: Member = view, search: str = '') -> list:
        return [c.__dict__ for c in services.conversations.all(search, who.user, who.workspace)]

    @app.get('/api/chats/{ident}/related')
    def related(ident: str, who: Member = view) -> list:
        """Other chats of this person about the same words. Found without AI, and only among what the person may see."""
        mine(ident, who)
        return [c.__dict__ for c in chats_like(services.conversations, ident, who.user, who.workspace)]

    @app.post('/api/chats')
    def new_chat(who: Member = edit, app_id: str = '', project: str = '') -> dict:
        if app_id:
            return {'id': talk.about(who.workspace, app_id, who.user)}
        room.need(who, project, May.VIEW)
        return {'id': services.conversations.create(owner=who.user, project=project)}

    @app.get('/api/chats/{ident}')
    def chat(ident: str, who: Member = view) -> dict:
        mine(ident, who)
        # Asked first. An answer that ends while the rest is read then still counts as busy, and the old draft never as the finished one.
        answer = writing.get(ident)
        found = talk.draft(ident)
        draft = None
        if found:
            draft = {
                'definition': found[0].model_dump(mode='json'),
                'values': found[1],
                'saved': found[2],
                'pending': True,
                'missing': len(apps.gaps(found[0], found[1])),
            }
            if found[2]:
                try:
                    saved = studio.store.get(who.workspace, found[2])
                    draft['pending'] = saved.app != found[0] or saved.values != found[1]
                except ValueError:
                    draft['saved'] = ''
        messages = services.conversations.messages(ident)
        return {
            'id': ident, 'title': services.conversations.title(ident), 'project': services.conversations.project(ident),
            # The program ended before the answer was there. The question is kept, so it can be asked again without writing it anew.
            'unanswered': answer is None and bool(messages) and messages[-1].role == 'user',
            'messages': [_shown(m) for m in messages],
            'draft': draft,
            'busy': answer is not None and not answer.problem, 'text': answer.text if answer else '', 'problem': answer.problem if answer else '',
            'number': answer.number if answer else 0,
        }  # fmt: skip

    @app.patch('/api/chats/{ident}')
    def mark_chat(ident: str, body: Change, who: Member = view) -> dict:
        mine(ident, who)
        if body.name is not None:
            services.conversations.rename(ident, body.name)
        if body.project is not None:
            room.move_chat(who, ident, body.project)
        services.conversations.mark(ident, pinned=body.pinned, archived=body.archived)
        return {}

    @app.delete('/api/chats/{ident}')
    def delete_chat(ident: str, who: Member = view) -> dict:
        mine(ident, who)
        writing.drop(ident)
        services.conversations.delete(ident)
        return {}

    def work(ident: str, who: Member) -> None:
        may_edit = May.EDIT in room.rights(who, services.conversations.project(ident))
        answer = talk.begin(ident, who.user)

        def job() -> None:
            try:
                talk.answer(answer, who.workspace, may_edit)
                writing.finished(answer)
            except ConsentNeeded as error:
                writing.failed(answer, f'consent:{error}')
            except (ProviderError, ValueError, OSError) as error:
                writing.failed(answer, clean(str(error)))
            except Exception:
                log.exception('An answer failed')
                writing.failed(answer, 'The assistant could not answer because of a fault. Details are in the logs folder.')

        threading.Thread(target=job, name=f'chat-{ident[:8]}', daemon=True).start()

    @app.post('/api/chats/{ident}/messages')
    def say(ident: str, body: Say, who: Member = edit) -> dict:
        mine(ident, who)
        writing.free(ident)
        for item in body.files:
            if item.keys() != {'name', 'text'} or len(item['text']) > LARGEST_FILE:
                raise ValueError('Attach text files of up to 200 KB.')
        files = [{'name': f['name'][:200], 'text': clean(f['text'])} for f in body.files]
        screen = on_page(body.screen or {})
        if screen:
            # Refused here already when the person may not see it.
            talk.contexts.known(who.workspace, who.user, ident, '', screen)
        if body.replace is not None:
            services.assistant.edit(ident, body.replace, body.text, screen)
        else:
            services.assistant.say(ident, body.text, files or None, screen or None)
        work(ident, who)
        return {}

    @app.post('/api/chats/{ident}/again')
    def again(ident: str, who: Member = edit) -> dict:
        mine(ident, who)
        writing.free(ident)
        services.assistant.again(ident)
        work(ident, who)
        return {}

    @app.post('/api/chats/{ident}/stop')
    def stop(ident: str, who: Member = edit) -> dict:
        mine(ident, who)
        return {'stopped': writing.stop(ident)}

    @app.post('/api/chats/{ident}/answers')
    def answers(ident: str, body: Answers, who: Member = edit) -> dict:
        mine(ident, who)
        talk.set_values(ident, body.values)
        return chat(ident, who)

    # Extensions.

    @app.get('/api/extensions')
    def extensions(who: Member = view) -> dict:
        used = {i for a in studio.store.all(who.workspace) for i in a.app.extensions}
        included = {m.id for m in services.registry.available()}
        installed = [
            {
                'id': i.manifest.id, 'name': i.manifest.name, 'description': i.manifest.description, 'publisher': i.manifest.publisher,
                'version': i.manifest.version, 'enabled': i.enabled, 'problem': i.problem, 'ready': i.ready, 'previous': i.previous,
                'permissions': manifest.permissions(i.manifest), 'used': i.manifest.id in used, 'included': i.manifest.id in included,
                'capabilities': [{'title': c.title, 'summary': c.summary, 'risk': c.risk} for c in i.manifest.capabilities],
                'settings': [s.model_dump() | {'value': i.settings.get(s.name, s.default) if s.kind != 'secret' else '', 'set': i.secrets.get(s.name, False)}
                             for s in i.manifest.settings],
            }
            for i in services.registry.installed()
        ]  # fmt: skip
        there = {i['id'] for i in installed}
        offered = [
            {'id': m.id, 'name': m.name, 'description': m.description, 'publisher': m.publisher, 'version': m.version, 'permissions': manifest.permissions(m),
             'capabilities': [{'title': c.title, 'summary': c.summary, 'risk': c.risk} for c in m.capabilities]}
            for m in services.registry.available() if m.id not in there
        ]  # fmt: skip
        return {'installed': installed, 'available': offered, 'damaged': [{'id': i, 'why': w} for i, w in services.registry.damaged()]}

    @app.post('/api/extensions/{ident}/install')
    def install(ident: str, body: Agree, who: Member = manage) -> dict:
        services.registry.install_included(ident, body.agreed)
        return {}

    @app.post('/api/extensions/mcp')
    def connect_mcp(body: McpConnection, who: Member = manage) -> dict:
        """Ask an MCP server for its tools and install them as an extension, once the person has agreed to each."""
        return {'left_out': services.registry.connect_mcp(body.name, body.address, body.key, body.agreed)}

    @app.post('/api/extensions/package')
    async def package(request: Request, who: Member = manage, agreed: str = '') -> dict:
        """A package from a file. Without agreement the answer lists what it asks for."""
        data = await request.body()
        services.registry.install(data, json.loads(agreed) if agreed else None)
        return {}

    @app.post('/api/extensions/check')
    def check_extension(body: Text, who: Member = manage) -> dict:
        """For people who make extensions: what is wrong with a description, or what it would be allowed to do. Installs nothing."""
        try:
            made = manifest.read(body.text)
        except manifest.BadPackage as error:
            return {'good': False, 'problems': str(error).split('; ')}
        does = [{'title': c.title, 'summary': c.summary, 'risk': c.risk} for c in made.capabilities]
        return {'good': True, 'problems': [], 'name': made.name, 'version': made.version, 'permissions': manifest.permissions(made), 'capabilities': does}

    @app.post('/api/extensions/pack')
    def pack_extension(body: Text, who: Member = manage) -> Response:
        name, data = pack_text(body.text, body.readme)
        return Response(data, media_type='application/zip', headers={'Content-Disposition': f'attachment; filename="{name}"'})

    @app.get('/api/extensions/schema')
    def extension_schema(who: Member = view) -> dict:
        """The format as JSON Schema, for editors. With one that works as a start."""
        return {'schema': manifest.Manifest.model_json_schema(), 'example': STARTER}

    @app.post('/api/extensions/{ident}/switch')
    def switch_extension(ident: str, body: Switch, who: Member = manage) -> dict:
        services.registry.switch(ident, body.on)
        return {}

    @app.post('/api/extensions/{ident}/rollback')
    def roll_back(ident: str, who: Member = manage) -> dict:
        services.registry.roll_back(ident)
        return {}

    @app.put('/api/extensions/{ident}/settings')
    def configure(ident: str, body: Values, who: Member = manage) -> dict:
        services.registry.configure(ident, body.values)
        return {}

    @app.delete('/api/extensions/{ident}')
    def uninstall(ident: str, who: Member = manage) -> dict:
        services.registry.remove(ident)
        return {}

    # Templates and search.

    @app.get('/api/templates')
    def templates(who: Member = view) -> list:
        found: list[dict] = []
        for own in studio.templates.all(who.workspace):
            found.append({'id': own.id, 'name': own.app.name, 'description': own.app.description, 'icon': own.app.icon, 'category': 'Your own', 'own': True,
                          'project': own.project, 'definition': own.app.model_dump(mode='json'), 'values': {}})  # fmt: skip
        for t in TEMPLATES:
            app_, values = apps.design(apps.plan_from(t.workflow))
            found.append({'id': t.id, 'name': app_.name, 'description': app_.description, 'icon': app_.icon,
                          'category': t.category, 'definition': app_.model_dump(mode='json'), 'values': values})  # fmt: skip
        for m in (i.manifest for i in services.registry.installed() if i.enabled and not i.problem):
            for n, made in enumerate(m.templates):
                found.append({'id': f'{m.id}:{n}', 'name': made.name, 'description': made.description, 'icon': made.icon, 'category': m.name,
                              'definition': made.model_dump(mode='json'), 'values': {}})  # fmt: skip
        return found

    @app.get('/api/search')
    def search(q: str, who: Member = view) -> list:
        words = q.casefold().split()

        def fits(*texts: str) -> bool:
            whole = ' '.join(texts).casefold()
            return bool(words) and all(w in whole for w in words)

        found = [{'kind': 'App', 'title': a.app.name, 'text': a.app.description[:120], 'to': f'/apps/{a.id}'}
                 for a in studio.store.all(who.workspace) if fits(a.app.name, a.app.description)]  # fmt: skip
        found += [{'kind': 'Chat', 'title': c.title, 'text': '', 'to': f'/chat/{c.id}'} for c in services.conversations.all(q, who.user, who.workspace)[:20]]
        found += [{'kind': 'Project', 'title': p.name, 'text': p.description[:120], 'to': f'/projects/{p.id}'}
                  for p in room.store.all(who.workspace) if fits(p.name, p.description)]  # fmt: skip
        known = {a.workflow: a for a in studio.store.all(who.workspace) if a.workflow}
        for r in services.runs.recent(300):
            if r.workflow in known and fits(known[r.workflow].app.name, r.reason, r.state, r.problem) and sum(f['kind'] == 'Run' for f in found) < 5:
                text = f'{r.state}, {time.strftime("%d %b %H:%M", time.localtime(r.started))}. {r.reason}'
                found.append({'kind': 'Run', 'title': known[r.workflow].app.name, 'text': text, 'to': f'/apps/{known[r.workflow].id}?run={r.id}'})
        found += [{'kind': 'Setting', 'title': p.label, 'text': p.help or p.group, 'to': f'/settings?find={quote(p.label)}'}
                  for p in preferences.PREFERENCES if not p.hidden and fits(p.label, p.help, p.words, p.group)][:8]  # fmt: skip
        found += [{'kind': 'Memory', 'title': m['name'], 'text': m['value'], 'to': '/settings?find=memory'}
                  for m in services.memories.all(who.user) if fits(m['name'], m['value'])]  # fmt: skip
        found += [{'kind': 'Template', 'title': t.app.name, 'text': t.app.description[:120], 'to': '/templates'}
                  for t in studio.templates.all(who.workspace) if fits(t.app.name, t.app.description)]  # fmt: skip
        found += [{'kind': 'Template', 'title': t.workflow.name, 'text': t.workflow.description[:120], 'to': '/templates'}
                  for t in TEMPLATES if fits(t.workflow.name, t.workflow.description)]  # fmt: skip
        found += [{'kind': 'Extension', 'title': m.name, 'text': m.description[:120], 'to': '/extensions'}
                  for m in services.registry.available() if fits(m.name, m.description)]  # fmt: skip
        found += [{'kind': 'Can do', 'title': c.title, 'text': c.summary, 'to': f'/chat?ask={quote(c.title)}'}
                  for c in CATALOGUE.values() if fits(c.title, c.words, c.summary)][:8]  # fmt: skip
        return found[:40]

    # Settings.

    # Each change reads all of them and writes them back.
    changing = threading.Lock()
    latest: dict[tuple[str, str], tuple[str, int]] = {}

    @app.put('/api/preferences/{key}')
    def set_preference(key: str, body: Preference, who: Member = view) -> dict:
        known = preferences.BY_KEY.get(key)
        if known is None or body.scope not in known.scopes:
            raise ValueError('There is no such setting.')
        if body.scope in ('workspace', 'device') and May.MANAGE not in ALLOWED[who.role]:
            raise PermissionError('Only an administrator changes what applies to everybody.')
        place = {'workspace': f'workspace:{who.workspace}', 'device': 'device'}.get(body.scope, f'user:{who.user}')
        value = None if body.reset else preferences.check(key, body.value)
        with changing:
            page, turn = latest.get((place, key), ('', 0))
            if not body.page or body.page != page or body.turn > turn:
                latest[place, key] = (body.page, body.turn)
                services.settings.change('preferences', lambda old: preferences.chosen(old, place, key, value))
        return preferences.resolve(services.settings.get('preferences'), who.user, who.workspace)

    def wants_ideas(who: Member) -> bool:
        return bool(preferences.resolve(services.settings.get('preferences'), who.user, who.workspace)['automation.suggestions']['value'])

    @app.get('/api/suggestions')
    def suggested(who: Member = view) -> list:
        return suggestions.current(studio, who.workspace, who.user) if wants_ideas(who) else []

    @app.post('/api/suggestions/{key}')
    def answer_suggestion(key: str, body: Answered, who: Member = view) -> dict:
        suggestions.answer(studio, who.user, key, body.state)
        return {}

    @app.put('/api/shortcuts')
    def set_shortcuts(body: Shortcuts, who: Member = view) -> dict:
        if len(body.keys) > 100 or any(len(k) > 60 or len(v) > 40 for k, v in body.keys.items()):
            raise ValueError('These shortcuts are not possible.')
        used = [v for v in body.keys.values() if v]
        if len(set(used)) < len(used):
            raise ValueError('Two commands cannot have the same shortcut.')
        with changing:
            services.settings.set('shortcuts', services.settings.get('shortcuts') | {who.user: body.keys})
        return body.keys

    checked: dict[str, Any] = {'at': 0.0, 'ready': []}
    checking = threading.Lock()

    def readiness() -> list:
        """Which AI can answer. The checks start programs and wait for other servers, and the interface asks after every change."""
        with checking:
            if time.monotonic() - checked['at'] > READY_FOR or not checked['ready']:
                known = list(services.assistant.providers.values())
                with ThreadPoolExecutor(len(known)) as pool:
                    checked['ready'] = list(zip(known, pool.map(lambda p: p.ready(), known), strict=True))
                checked['at'] = time.monotonic()
            return checked['ready']

    @app.get('/api/models')
    def models(who: Member = view) -> dict:
        talk.warm()
        found = []
        for p, ready in readiness():
            found.append({'name': p.name, 'title': p.title, 'ready': ready.ok, 'text': ready.text, 'paid': p.billing is Billing.PAID, 'billing': p.billing,
                          'agreed': p.name in services.settings.get('paid_agreed'), 'streams': p.streams, 'needs_key': bool(p.key_name)})  # fmt: skip
        chosen = services.assistant.provider
        return {'providers': found, 'provider': chosen.name, 'model': services.settings.get('model')}

    @app.get('/api/local-model')
    def local_model(who: Member = view) -> dict:
        """Where this person stands with a model on this computer (Ollama). Looking changes nothing and downloads nothing."""
        found = services.assistant.providers.get('ollama')
        if not isinstance(found, Ollama):
            raise ValueError('This provider is not available.')
        seen = found.setup()
        return {
            'state': seen.state,
            'title': seen.title,
            'steps': seen.steps,
            'models': [{'name': n, 'size': b} for n, b in seen.models],
            'download': seen.download,
            'library': seen.library,
            'problem': seen.problem,
        }

    @app.get('/api/models/{name}')
    def models_of(name: str, who: Member = view) -> list[str]:
        if name not in services.assistant.providers:
            raise ValueError('This provider is not available.')
        return services.assistant.providers[name].models()

    @app.put('/api/models')
    def choose(body: Model, who: Member = manage) -> dict:
        chosen = services.assistant.providers.get(body.provider)
        if chosen and chosen.key_name and body.key:
            services.vault.set(chosen.key_name, body.key.strip())
        if body.address and body.provider in ('ollama', 'openai'):
            services.settings.set(f'{body.provider}_address', body.address.strip().rstrip('/'))
        if body.agree:
            services.assistant.agree_to_cost(body.provider)
        services.assistant.choose(body.provider, body.model)
        checked['ready'] = []
        return models(who)

    @app.get('/api/connections')
    def connections(who: Member = view) -> dict:
        """The state only. Neither the address nor the key of n8n goes to the browser of somebody who does not manage it."""
        known = services.n8n_known()
        shown = {'known': known, 'address': services.settings.get('n8n_address') if May.MANAGE in ALLOWED[who.role] else ''}
        if known:
            try:
                ready, text = services.agent.check_n8n()
            except (AgentGone, ValueError) as error:
                ready, text = False, str(error)
            shown |= {'ready': ready, 'text': text}
        return {'n8n': shown}

    @app.put('/api/connections/n8n')
    def connect(body: N8n, who: Member = manage) -> dict:
        ready, text = services.connect_n8n(body.address, body.key)
        return {'ready': ready, 'text': text}

    @app.delete('/api/connections/n8n')
    def disconnect(who: Member = manage) -> dict:
        services.disconnect_n8n()
        return {}

    # This computer.

    @app.get('/api/places')
    def places(path: str = '', kind: str = 'folder', who: Member = at_computer) -> dict:
        return computer.places(path, kind)

    @app.get('/api/listing')
    def listing(path: str, who: Member = at_computer) -> dict:
        """The names in a folder, to give a chat something to go by. Never what is in the files."""
        return {'text': computer.listing(path)}

    @app.get('/api/repositories')
    def repositories(path: str, who: Member = at_computer) -> list:
        return computer.repositories(path)

    @app.get('/api/branches')
    def branches(path: str, who: Member = at_computer) -> dict:
        if not Path(path).is_absolute() or not Path(path).is_dir():
            raise ValueError(f'{path} is not a folder on this computer.')
        return computer.branches(path)

    @app.get('/api/programs')
    def programs(who: Member = at_computer) -> list:
        return computer.programs()

    @app.get('/api/devices')
    def devices(who: Member = view) -> list:
        import platform

        try:
            agent = services.agent.state()
            found = {'ready': True, 'text': 'Ready', 'running': agent['running'], 'paused': agent['paused']}
        except (AgentGone, ValueError) as error:
            found = {'ready': False, 'text': str(error), 'running': 0, 'paused': False}
        able = [c.title for c in CATALOGUE.values() if c.runs_on == 'desktop']
        return [found | {'id': 'this', 'name': platform.node() or 'This computer', 'system': f'{platform.system()} {platform.release()}', 'capabilities': able,
                         'sign_in': desktop.opens_at_sign_in()}]  # fmt: skip

    @app.put('/api/devices/this/sign-in')
    def at_sign_in(body: Switch, who: Member = manage) -> dict:
        """Only the background process starts with Windows. It has no window."""
        desktop.open_at_sign_in(body.on, command('--agent'))
        return {'on': desktop.opens_at_sign_in()}

    @app.post('/api/devices/this/restart')
    def restart_agent(who: Member = manage) -> dict:
        services.agent.ensure()
        return {}

    @app.post('/api/folder')
    def open_folder(body: MadeFile, who: Member = at_computer) -> dict:
        """Shows a file that a run made in the file manager of this computer."""
        desktop.show_folder(studio.file(who.workspace, body.run, body.step, body.number))
        return {}

    # People.

    @app.get('/api/people')
    def members(who: Member = manage) -> list:
        return people.members(who.workspace)

    @app.post('/api/people')
    def add_person(body: Person, who: Member = manage) -> dict:
        if body.role is Role.OWNER and who.role is not Role.OWNER:
            raise PermissionError('Only an owner makes somebody else an owner.')
        return {'id': people.add(body.name, body.password, who.workspace, body.role)}

    @app.put('/api/people/{user}')
    def set_role(user: str, body: RoleChange, who: Member = manage) -> dict:
        target = people.member(user, who.workspace)
        if who.role is not Role.OWNER and Role.OWNER in (body.role, target.role):
            raise PermissionError('Only an owner changes who is an owner.')
        people.set_role(who.workspace, user, body.role)
        return {}

    @app.put('/api/people/{user}/password')
    def set_password(user: str, body: Password, who: Member = manage) -> dict:
        owner_only(who)
        people.member(user, who.workspace)
        people.set_password(user, body.password)
        sessions.end(user)
        return {}

    # A backup holds everything of everybody, so only the owner of this computer makes one or puts one back.

    def owner_only(who: Member) -> None:
        if who.user != 'owner':
            raise PermissionError('Only the owner of this computer may do this.')

    def room_for_file() -> str:
        # The background process empties this folder of what a crash left behind.
        work = services.root / 'work'
        work.mkdir(exist_ok=True)
        return tempfile.mkdtemp(prefix=backups.WORK, dir=work)

    @app.get('/api/backup')
    def backup_state(who: Member = manage) -> dict:
        owner_only(who)
        root = services.root
        return {
            'empty': backups.empty(services.database.path),
            'waiting': backups.waiting(root),
            'agreed': backups.agreed(root),
            'problem': backups.problem(root),
            # A file with a password that was sent and waits for it.
            'locked': backups.locked(root),
            # Why no password is possible on this computer, or ''.
            'no_password': sealed.missing(),
            'kept': backups.kept(root),
        }

    @app.post('/api/backup')
    def make_backup(body: Sealing | None = None, who: Member = manage) -> FileResponse:
        owner_only(who)
        password = body.password if body else None
        folder = Path(room_for_file())
        try:
            backups.make(services.root, folder / 'backup.zip', password)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        services.database.audit('Backup made', who.name)
        name = f'{brand.NAME}-backup-{time.strftime("%Y-%m-%d")}{".zip" if password is None else sealed.ENDING}'
        return _Once(folder / 'backup.zip', filename=name, media_type='application/zip' if password is None else 'application/octet-stream')

    def newest() -> int:
        """How many of those that stay here are kept. 0 is all."""
        chosen = services.settings.get('preferences').get('device', {}).get('privacy.keep_backups', 'always')
        return int(chosen) if str(chosen).isdecimal() else 0

    @app.post('/api/backup/kept')
    def keep_backup(body: Sealing, who: Member = manage) -> dict:
        """Make one that stays on this computer."""
        owner_only(who)
        made = backups.keep(services.root, body.password, newest())
        services.database.audit('Backup made', f'{who.name}: {made["name"]}')
        for name in made['removed']:
            services.database.audit('Old backup deleted', name)
        return made

    @app.get('/api/backup/kept/{name}')
    def kept_backup(name: str, who: Member = manage) -> FileResponse:
        owner_only(who)
        return FileResponse(backups.kept_file(services.root, name), filename=name, media_type='application/octet-stream')

    @app.delete('/api/backup/kept/{name}')
    def remove_backup(name: str, who: Member = manage) -> dict:
        owner_only(who)
        backups.remove(services.root, name)
        services.database.audit('Backup deleted', f'{who.name}: {name}')
        return {}

    @app.post('/api/backup/file')
    async def read_backup(request: Request, who: Member = manage) -> dict:
        """Look at a backup and keep it. Nothing changes before the person agrees and the program starts again. One with a password waits for that."""
        owner_only(who)
        folder = Path(room_for_file())
        try:
            size = 0
            backups.need_room(folder, int(request.headers.get('content-length', 0)))
            with backups.enough_room(), (folder / 'backup.zip').open('wb') as out:
                async for part in request.stream():
                    size += len(part)
                    if size > backups.LARGEST:
                        raise ValueError('This is too large.')
                    out.write(part)
            return await run_in_threadpool(backups.receive, services.root, folder / 'backup.zip')
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    @app.post('/api/backup/open')
    def open_backup(body: Sealing, who: Member = manage) -> dict:
        """The password for the file that waits. It is sent in the body, because addresses are written down in many places."""
        owner_only(who)
        return backups.unlock(services.root, body.password or '')

    @app.delete('/api/backup/file')
    def drop_backup(who: Member = manage) -> dict:
        owner_only(who)
        backups.drop(services.root)
        return {}

    @app.post('/api/backup/restore')
    def restore(who: Member = manage) -> dict:
        """Put it back at the next start, and end this one."""
        owner_only(who)
        backups.agree(services.root)
        host.end()
        return {}

    @app.post('/api/workspaces')
    def add_workspace(body: Name, who: Member = manage) -> dict:
        return {'id': people.add_workspace(body.name, who.user)}

    @app.get('/api/audit')
    def audit(who: Member = manage) -> list:
        return [{'at': a, 'event': e, 'detail': d} for a, e, d in services.audit()]

    @app.get('/api/about')
    def about(who: Member = view) -> dict:
        return {
            'name': brand.NAME,
            'version': __version__,
            'build': build(),
            'fastapi': metadata.version('fastapi'),
            'data': str(services.root) if who.user == 'owner' else '',
        }

    @app.post('/api/quit')
    def end(who: Member = manage) -> dict:
        """End the web server. Automations go on in the background process."""
        host.end()
        return {}

    @app.api_route('/api/{rest:path}', methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'])
    def nothing(rest: str) -> Response:
        return JSONResponse({'message': 'There is nothing at this address.'}, 404)

    @app.get('/{path:path}')
    def page(path: str) -> FileResponse:
        """Files of the interface. Every other address is a page inside it."""
        root = host.files.resolve()
        wanted = (root / path).resolve()
        if path and wanted.is_relative_to(root) and wanted.is_file():
            kept = 'public, max-age=31536000, immutable' if path.startswith('assets/') else 'no-cache'
            return FileResponse(wanted, headers={'Cache-Control': kept})
        if not (root / 'index.html').is_file():
            raise FileNotFoundError('The interface was not built yet. Run .\\dev.ps1 build-web.')
        return FileResponse(root / 'index.html', headers={'Cache-Control': 'no-cache'})

    return app
