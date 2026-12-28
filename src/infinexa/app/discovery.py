"""What is there already for a wish: apps, actions, starting points and extensions, asked before anything new is made.

It reads the same lists as everything else and keeps none of its own. It works without AI and without a network.
"""

from typing import Any

from infinexa.app.studio import Studio
from infinexa.domain.apps import App
from infinexa.domain.capabilities import CATALOGUE, UNAVAILABLE, Capability, ranked, terms
from infinexa.domain.templates import TEMPLATES

# Steps that nearly every app has. That two apps share them says nothing.
_USUAL = frozenset({'notify.show', 'person.approve', 'control.check', 'history.first_time'})
_JSON = {'number': 'number', 'flag': 'boolean'}


def describe(c: Capability) -> dict[str, Any]:
    """Everything that is declared about an action, in one shape for built-in ones, extensions and MCP tools."""
    inputs = {}
    for p in c.params:
        inputs[p.name] = {'type': _JSON.get(p.kind, 'string'), 'title': p.label, 'format': p.kind} | ({'enum': list(p.options)} if p.options else {})
        if p.kind == 'number':
            inputs[p.name] |= {'minimum': p.low, 'maximum': p.high}
    outputs: dict[str, Any] = {o.name: {'type': _JSON.get(o.kind, 'string'), 'title': o.label} | ({'unit': o.unit} if o.unit else {}) for o in c.outputs}
    outputs.setdefault('text', {'type': 'string', 'title': 'What happened'})
    if c.gives_files:
        outputs.setdefault('files', {'type': 'array', 'title': 'Files', 'items': {'type': 'string'}})
    if c.gives_rows:
        outputs.setdefault('rows', {'type': 'array', 'title': 'Rows', 'items': {'type': 'object'}})
    return {
        'id': c.id, 'version': c.version, 'title': c.title, 'purpose': c.summary, 'category': c.category,
        'source': c.extension or 'built-in',
        'input': {'type': 'object', 'properties': inputs, 'required': [p.name for p in c.params if p.required]},
        'output': {'type': 'object', 'properties': outputs},
        # Whoever runs it needs the role for running apps, and what it may do is approved for each version of an app.
        'permissions': {'access': c.access, 'role': 'run', 'approval': 'each version of an app'},
        'systems': ['any'] if c.runs_on == 'n8n' or c.extension else ['windows'],
        'runs_in': 'n8n' if c.runs_on == 'n8n' else 'background process',
        'needs': [x for x in ('n8n' if c.runs_on == 'n8n' else '', f'credential {c.node.credential}' if c.node and c.node.credential else '',
                              f'extension {c.extension}' if c.extension else '', 'files of an earlier step' if c.needs_files else '') if x],
        'risk': str(c.risk), 'preview': c.dry_run, 'cancel': c.runs_on == 'desktop',
        # A step is never repeated by itself unless it says that a repetition changes nothing.
        'retry': 'by itself' if c.repeatable else 'only when a person asks', 'idempotent': c.repeatable,
        'available': c.id not in UNAVAILABLE, 'why_not': UNAVAILABLE.get(c.id, ''),
    }  # fmt: skip


def _titles(app: App) -> str:
    return ' '.join(CATALOGUE[s.capability].title for s in app.steps if s.capability in CATALOGUE)


def _entities(app: App) -> set[str]:
    return set().union(*(terms(f'{e.label} {e.plural}') for e in app.data.entities)) if app.data else set()


def find(studio: Studio, workspace: str, request: str, project: str = '', limit: int = 12) -> list[dict[str, Any]]:
    """The best of each kind for the words. Apps of the project come before other apps that fit as well."""
    kinds: list[tuple[str, list[tuple[str, str]], list[dict[str, Any]]]] = []
    apps = sorted((a for a in studio.store.all(workspace) if not a.archived), key=lambda a: a.project != project)
    kinds.append((
        'app', [(a.app.name, f'{a.app.description} {_titles(a.app)} {" ".join(_entities(a.app))}') for a in apps],
        [{'id': a.id, 'title': a.app.name, 'text': a.app.description[:160], 'to': f'/apps/{a.id}', 'ready': True} for a in apps],
    ))  # fmt: skip
    able, own = list(CATALOGUE.values()), studio.templates.all(workspace)
    kinds.append((
        'action', [(f'{c.title} {c.words} {c.verbs} {c.objects}', c.summary) for c in able],
        [{'id': c.id, 'title': c.title, 'text': c.summary, 'to': '/extensions?tab=actions', 'ready': c.id not in UNAVAILABLE} for c in able],
    ))  # fmt: skip
    kinds.append((
        'template', [(t.app.name, f'{t.app.description} {_titles(t.app)}') for t in own] + [(t.title, t.summary) for t in TEMPLATES],
        [{'id': t.id, 'title': t.app.name, 'text': t.app.description[:160], 'to': '/templates', 'ready': True} for t in own]
        + [{'id': t.id, 'title': t.title, 'text': t.summary, 'to': '/templates', 'ready': True} for t in TEMPLATES],
    ))  # fmt: skip
    offered = studio.services.registry.offered()
    kinds.append((
        'extension', [(f'{c.title} {c.words} {c.verbs} {c.objects}', c.summary) for c in offered],
        [{'id': c.extension, 'title': c.title, 'text': c.summary, 'to': f'/extensions?show={c.extension}', 'ready': False} for c in offered],
    ))  # fmt: skip
    found = []
    for kind, texts, entries in kinds:
        best = ranked(request, texts)
        # What shares only a stray word with the best one is noise.
        found += [entries[n] | {'kind': kind, 'points': round(points, 2)} for points, n in best[: max(3, limit // 3)] if points >= best[0][0] / 3]
    return found[:limit]


def similar(studio: Studio, workspace: str, app: App, project: str = '') -> list[dict[str, str]]:
    """Apps that already do what a new draft would do, so that nobody gets the same one twice without knowing."""
    does, keeps, named = {s.capability for s in app.steps} - _USUAL, _entities(app), terms(app.name)
    found = []
    for one in studio.store.all(workspace):
        if one.archived:
            continue
        same_steps = bool(does) and does <= {s.capability for s in one.app.steps} and bool(named & terms(f'{one.app.name} {one.app.description}'))
        there = _entities(one.app)
        same_records = bool(keeps) and len(keeps & there) * 2 >= len(keeps)
        if same_steps or same_records:
            found.append((one.project != project, {'id': one.id, 'name': one.app.name, 'text': studio.status(one)[1]}))
    return [x for _, x in sorted(found, key=lambda f: f[0])][:3]
