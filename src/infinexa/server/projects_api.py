"""The routes for projects, for what is remembered, and for what the assistant would be told."""

import time
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, Request
from pydantic import BaseModel, ConfigDict
from pydantic import Field as Entry

from infinexa.app import discovery
from infinexa.app.context import Contexts, on_page
from infinexa.app.projects import Workroom
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.roles import Role
from infinexa.persistence.memories import Scope
from infinexa.persistence.people import Member

ICONS = 'folder', 'bolt', 'branch', 'chart', 'code', 'files', 'globe', 'grid', 'shield', 'send'
LONGEST_KEEP = 366


class _Body(BaseModel):
    model_config = ConfigDict(extra='forbid')


class New(_Body):
    name: str = Entry(min_length=1, max_length=80)
    description: str = Entry(default='', max_length=500)
    private: bool = False


class Changed(_Body):
    name: str | None = Entry(default=None, max_length=80)
    description: str | None = Entry(default=None, max_length=500)
    icon: str | None = None
    instructions: str | None = Entry(default=None, max_length=8000)
    private: bool | None = None
    personal: bool | None = None


class Archived(_Body):
    on: bool


class Copied(_Body):
    apps: bool = False


class Gone(_Body):
    name: str
    apps: str


class Item(_Body):
    kind: str
    name: str = Entry(max_length=200)
    value: str = Entry(max_length=20_000)
    more: dict[str, str] = Entry(default_factory=dict, max_length=4)


class Part(_Body):
    role: Role | None


class Remember(_Body):
    name: str = Entry(max_length=60)
    value: str = Entry(max_length=300)
    scope: Scope = Scope.PERSONAL
    place: str = ''
    # Days until it is forgotten. 0 keeps it.
    days: int = Entry(default=0, ge=0, le=LONGEST_KEEP)


class Prefer(_Body):
    # None takes the choice back.
    value: Any = None


class Use(_Body):
    on: bool


def add(app: FastAPI, room: Workroom, view: Any, mine: Callable[[str, Member], None]) -> None:
    contexts = Contexts(room.studio)
    services = room.services

    @app.get('/api/projects')
    def projects(who: Member = view) -> list:
        return room.all(who)

    @app.post('/api/projects')
    def make(body: New, who: Member = view) -> dict:
        return {'id': room.create(who, body.name, description=body.description, private=body.private)}

    @app.get('/api/projects/{ident}')
    def one(ident: str, who: Member = view) -> dict:
        return room.detail(who, ident)

    @app.patch('/api/projects/{ident}')
    def change(ident: str, body: Changed, who: Member = view) -> dict:
        fields = body.model_dump(exclude_none=True)
        if fields.get('icon', ICONS[0]) not in ICONS:
            raise ValueError('There is no such symbol.')
        if fields:
            room.change(who, ident, fields)
        return room.detail(who, ident)

    @app.post('/api/projects/{ident}/archive')
    def archive(ident: str, body: Archived, who: Member = view) -> dict:
        room.archive(who, ident, body.on)
        return {}

    @app.post('/api/projects/{ident}/duplicate')
    def duplicate(ident: str, body: Copied, who: Member = view) -> dict:
        return {'id': room.duplicate(who, ident, body.apps)}

    @app.post('/api/projects/{ident}/delete')
    def delete(ident: str, body: Gone, who: Member = view) -> dict:
        room.remove(who, ident, body.name, body.apps)
        return {}

    @app.get('/api/projects/{ident}/plan')
    def plan(ident: str, who: Member = view) -> dict:
        return room.plan(who, ident)

    @app.put('/api/projects/{ident}/preferences/{key}')
    def prefer(ident: str, key: str, body: Prefer, who: Member = view) -> dict:
        room.prefer(who, ident, key, body.value)
        return room.detail(who, ident)

    @app.get('/api/projects/{ident}/history')
    def history(ident: str, who: Member = view) -> list:
        return room.history(who, ident)

    @app.post('/api/projects/{ident}/items')
    def keep(ident: str, body: Item, who: Member = view) -> dict:
        return {'id': room.keep(who, ident, body.model_dump())}

    @app.put('/api/projects/{ident}/items/{number}')
    def change_item(ident: str, number: int, body: Item, who: Member = view) -> dict:
        return {'id': room.keep(who, ident, body.model_dump(), number)}

    @app.delete('/api/projects/{ident}/items/{number}')
    def drop(ident: str, number: int, who: Member = view) -> dict:
        room.drop(who, ident, number)
        return {}

    @app.get('/api/projects/{ident}/candidates')
    def candidates(ident: str, who: Member = view) -> list:
        """People of the workspace who do not take part yet. Names only, and only for somebody who may add them."""
        room.need_lead(who, ident)
        there = {m['id'] for m in room.store.members(ident)}
        rows = services.database.read('select u.id,u.name from members m join users u on u.id=m.user where m.workspace=? order by u.name', who.workspace)
        return [dict(r) for r in rows if r['id'] not in there]

    @app.put('/api/projects/{ident}/people/{user}')
    def set_role(ident: str, user: str, body: Part, who: Member = view) -> dict:
        room.set_role(who, ident, user, body.role)
        return {}

    # Memory. The scope says whose it is, and the place which one.

    def place(who: Member, scope: str, ident: str, change: bool) -> str:
        def owns(chat: str) -> bool:
            mine(chat, who)
            return True

        return room.memory_place(who, scope, ident, change, owns)

    @app.get('/api/memory')
    def memory(who: Member = view, scope: Scope = Scope.PERSONAL, place_id: str = '') -> list:
        return services.memories.all(place(who, scope, place_id, False), scope)

    @app.post('/api/memory')
    def remember(body: Remember, who: Member = view) -> list:
        at = place(who, body.scope, body.place, True)
        until = time.time() + body.days * 86400 if body.days else None
        services.memories.keep(who.user, body.name, body.value, scope=body.scope, place=at, until=until)
        return services.memories.all(at, body.scope)

    @app.put('/api/memory/{ident}')
    def change_memory(ident: int, body: Remember, who: Member = view) -> list:
        at = place(who, body.scope, body.place, True)
        until = time.time() + body.days * 86400 if body.days else None
        services.memories.keep(who.user, body.name, body.value, ident, scope=body.scope, place=at, until=until)
        return services.memories.all(at, body.scope)

    @app.post('/api/memory/{ident}/use')
    def use_memory(ident: int, body: Use, who: Member = view, scope: Scope = Scope.PERSONAL, place_id: str = '') -> list:
        at = place(who, scope, place_id, True)
        services.memories.switch(at, ident, body.on, scope)
        return services.memories.all(at, scope)

    @app.delete('/api/memory/{ident}')
    def forget(ident: int, who: Member = view, scope: Scope = Scope.PERSONAL, place_id: str = '') -> list:
        """One entry. 0 forgets everything of this place."""
        at = place(who, scope, place_id, True)
        services.memories.forget(at, ident, scope)
        return services.memories.all(at, scope)

    @app.post('/api/chats/{ident}/messages/{message}/pin')
    def pin(ident: str, message: int, body: Use, who: Member = view) -> dict:
        mine(ident, who)
        services.assistant.pin(ident, message, body.on)
        return {}

    @app.get('/api/chats/{ident}/context')
    def context(ident: str, request: Request, who: Member = view, q: str = '') -> dict:
        """What would go to the assistant with the next message, so that a person can look before sending. A page beside the chat says what is open."""
        mine(ident, who)
        last = next((m for m in reversed(services.conversations.messages(ident)) if m.role == 'user'), None)
        screen = on_page(request.query_params) or (last.extra.get('screen') if last else None)
        found = contexts.known(who.workspace, who.user, ident, q or (last.text if last else ''), screen)
        provider = services.assistant.provider
        return {
            'provider': provider.title, 'leaves': provider.name not in ('guide', 'ollama'), 'project': found.project.name if found.project else '',
            'parts': [{'source': p.source, 'name': p.name, 'text': p.text} for p in found.parts], 'left_out': found.left_out,
            'letters': len(found.text()), 'memory': contexts.uses_memory(who.user),
        }  # fmt: skip

    # What is there already.

    @app.get('/api/registry')
    def registry(who: Member = view) -> list:
        return [discovery.describe(c) for c in CATALOGUE.values()]

    @app.get('/api/discover')
    def discover(q: str, who: Member = view, project: str = '') -> list:
        if project:
            room.store.get(who.workspace, project)
        return discovery.find(room.studio, who.workspace, q[:2000], project)
