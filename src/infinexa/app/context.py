"""What the assistant knows besides the words of a chat, and only what this person may see and has not switched off.

One place puts it together for the built-in guide, for every provider and for the panel that shows a person what would be sent.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from infinexa.app.studio import Studio
from infinexa.domain import preferences
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.projects import KINDS
from infinexa.kernel.status import SUCCESS
from infinexa.persistence.memories import Scope
from infinexa.persistence.projects import Project, Projects

# Letters. About four of them are one token, so this is small beside the rules and the chat itself.
BUDGET = 12_000
_ASKS_APPS = re.compile(r'\b(?:my|which|what|all|list|existing|mere|meri|kaunse?)\b.{0,40}\b(?:apps?|automations?|workflows?)\b', re.IGNORECASE | re.DOTALL)
_WORD = re.compile(r'[\w\u0900-\u097f]{3,}')
_TITLES = {
    Scope.CHAT: 'Remembered for this chat', Scope.APP: 'Remembered for this app', Scope.PROJECT: 'Remembered for this project',
    Scope.WORKSPACE: 'Remembered for this workspace', Scope.PERSONAL: 'Remembered for you',
}  # fmt: skip


@dataclass
class Part:
    """One piece of what is known: where it comes from, its name and its text."""

    source: str
    name: str
    text: str
    # The place in memory, or the kind of the project's entry.
    kind: str = ''
    more: dict[str, Any] = field(default_factory=dict)


@dataclass
class Known:
    project: Project | None
    parts: list[Part]
    # What did not fit. It is said instead of being dropped in silence.
    left_out: list[str]

    def text(self) -> str:
        """For a provider. Marked as information, because parts of it may come from others."""
        found: list[str] = []
        source = ''
        for part in self.parts:
            if part.source != source:
                source = part.source
                found.append(f'\n{source}:')
            found.append(f'- {part.name}: {part.text}' if part.name else part.text)
        return '\n'.join(found).strip()

    def shared(self) -> list[dict[str, str]]:
        """What is kept with an answer: names only, so that a person can see later what was used."""
        return [{'source': p.source, 'name': p.name} for p in self.parts]


def _words(text: str) -> set[str]:
    return {w.casefold() for w in _WORD.findall(text)}


class Contexts:
    def __init__(self, studio: Studio):
        self.studio, self.services = studio, studio.services
        self.projects = Projects(studio.services.database)

    def uses_memory(self, user: str) -> bool:
        return bool(preferences.resolve(self.services.settings.get('preferences'), user, '')['chat.memory']['value'])

    def project(self, workspace: str, chat: str) -> Project | None:
        """The project of a chat, unless the person can no longer see it."""
        ident = self.services.conversations.project(chat)
        if not ident:
            return None
        try:
            return self.projects.get(workspace, ident)
        except ValueError:
            return None

    def known(self, workspace: str, user: str, chat: str, request: str = '', screen: dict[str, str] | None = None) -> Known:
        project = self.project(workspace, chat)
        app = (screen or {}).get('app') or (self.services.conversations.draft(chat) or {}).get('ident', '')
        always: list[Part] = []
        ranked: list[tuple[int, int, Part]] = []
        asked = _words(request)
        if project:
            about = f'{project.name}. {project.description}'.strip(' .')
            always.append(Part('The project', 'Name', about, 'project'))
            if project.instructions:
                always.append(Part('Instructions of the project', '', project.instructions, 'instructions'))
            for item in self.projects.items(project.id):
                part = Part(
                    'What the project holds', f'{KINDS[item["kind"]]} “{item["name"]}”', item['value'], item['kind'], item['more'] | {'name': item['name']}
                )
                if item['kind'] == 'repository' and any(item['more'].values()):
                    part.text += f' (from {item["more"].get("source") or "?"} into {item["more"].get("target") or "?"})'
                ranked.append((len(asked & _words(f'{item["name"]} {item["value"]}')), 1 if item['kind'] == 'note' else 3, part))
        if self.uses_memory(user):
            for scope, place in self._places(workspace, user, chat, app, project):
                for m in self.services.memories.all(place, scope):
                    if m['enabled']:
                        part = Part(_TITLES[scope], m['name'], m['value'], scope)
                        ranked.append((len(asked & _words(f'{m["name"]} {m["value"]}')), 2, part))
        if screen:
            always += self._screen(workspace, screen)
        always += self._apps(workspace, project.id if project else '', request, app if not (screen or {}).get('app') else '')
        ranked.sort(key=lambda r: (-r[0], -r[1]))
        room = BUDGET - sum(len(p.text) for p in always)
        kept, left = [], []
        for _, _, part in ranked:
            if len(part.text) + len(part.name) > room:
                left.append(part.name)
                continue
            room -= len(part.text) + len(part.name)
            kept.append(part)
        order = {t: n for n, t in enumerate(('What the project holds', *_TITLES.values()))}
        kept.sort(key=lambda p: order[p.source])
        return Known(project, always + kept, left)

    def _places(self, workspace: str, user: str, chat: str, app: str, project: Project | None) -> list[tuple[Scope, str]]:
        """The places that count here. An entry of another project is never among them."""
        found = [(Scope.CHAT, chat)]
        if app:
            try:
                self.studio.store.get(workspace, app)
                found.append((Scope.APP, app))
            except ValueError:
                pass
        if project:
            found.append((Scope.PROJECT, project.id))
        if workspace:
            found.append((Scope.WORKSPACE, str(workspace)))
        if project is None or project.personal:
            found.append((Scope.PERSONAL, user))
        return found

    def _screen(self, workspace: str, screen: dict[str, str]) -> list[Part]:
        """What the person was looking at. Looked up again here, so that a page can name nothing that the person may not see."""
        found = []
        if screen.get('page'):
            found.append(Part('What the person is looking at', 'Page', screen['page'][:80], 'page'))
        if screen.get('app'):
            saved = self.studio.store.get(workspace, screen['app'])
            state, text = self.studio.status(saved)
            found.append(Part('What the person is looking at', 'App', f'{saved.app.name}. {saved.app.description[:300]} State: {state}. {text}', 'app'))
        if screen.get('run'):
            run = self.studio.run(workspace, screen['run'])
            lines = [f'{run["name"]}, {run["state"]}. {run["reason"]}. {run["explanation"]}']
            lines += [f'  {s["title"]}: {s["state"]}. {s["detail"][-300:]}' for s in run['steps'] if s['state'] not in SUCCESS][:8]
            found.append(Part('What the person is looking at', 'Run', '\n'.join(lines), 'run'))
        return found

    def _apps(self, workspace: str, project: str, request: str, open_here: str) -> list[Part]:
        """The apps that the words are about, with how they are set and how they ran last. Only those of the same project, or of none."""
        said = request.casefold()
        there = [a for a in self.studio.store.all(workspace) if a.project == project and not a.archived]
        meant = [a for a in there if a.id == open_here or (len(a.app.name) > 3 and a.app.name.casefold() in said)][:3]
        found = []
        for saved in meant:
            state, text = self.studio.status(saved)
            steps = '; '.join(CATALOGUE[s.capability].title for s in saved.app.steps if s.capability in CATALOGUE)
            lines = [f'{saved.app.description[:300]} Steps: {steps or "none"}. State: {state}. {text}']
            if last := self.services.runs.recent(1, saved.workflow) if saved.workflow else []:
                run = self.studio.run(workspace, last[0].id)
                lines.append(f'  Last run: {run["state"]}. {run["explanation"]}'.rstrip())
                lines += [f'  {s["title"]}: {s["state"]}. {s["detail"][-300:]}' for s in run['steps'] if s['state'] not in SUCCESS][:6]
            found.append(Part('Apps that the message is about', saved.app.name, '\n'.join(lines), 'app'))
        if not found and _ASKS_APPS.search(request) and there:
            names = '\n'.join(f'  {a.app.name}: {self.studio.status(a)[1]}' for a in there[:20])
            found.append(Part('Apps that exist', '', names, 'apps'))
        return found

    def with_places(self, known: Known, request: str) -> str:
        """The request with the folders that the project or the memory gave a name, as in “back up my work folder” or “merge the project repositories”."""
        named: dict[str, str] = {}
        # The narrower entry stands first and counts.
        for part in [p for p in known.parts if p.kind in ('folder', 'file', 'repository')] + [p for p in known.parts if p.kind in set(Scope)]:
            name = part.more.get('name') or part.name
            value = part.text.split(' (from ')[0] if part.kind == 'repository' else part.text
            named.setdefault(name.casefold(), value.strip('"“” '))
        for name, value in named.items():
            if not re.match(r'(?:[A-Za-z]:|~)[\\/]|[\\/]{2}|/', value):
                continue
            pattern = re.compile(rf'(?<!\w){re.escape(name)}(?!\w)(?!\s*["“]?(?:[A-Za-z]:|~)[\\/])', re.IGNORECASE)
            if found := pattern.search(request):
                request = f'{request[: found.end()]} "{value}"{request[found.end() :]}'
        return request

    @staticmethod
    def together(known: Known, request: str) -> list[str]:
        """All repositories or folders of the project, when the request speaks of them without naming one."""
        for kind, words in (('repository', r'repositor(?:y|ies)|repos'), ('folder', r'folders')):
            held = [p.text.split(' (from ')[0] for p in known.parts if p.kind == kind]
            if held and re.search(rf'\b(?:{words})\b', request, re.IGNORECASE):
                return held
        return []


def branches(known: Known, values: dict[str, Any], request: str) -> dict[str, Any]:
    """The settings of an app with the branches that the project gives each repository. What is filled in already stays."""
    # “main” is the default of the setting, unless the person said it.
    standard = ('', None) if re.search(r'\bmain\b', request, re.IGNORECASE) else ('', None, 'main')
    mapped = {str(Path(p.text.split(' (from ')[0])).casefold(): p.more for p in known.parts if p.kind == 'repository'}

    def filled(row: Any) -> Any:
        if not isinstance(row, dict) or not isinstance(row.get('folder'), str) or not row['folder']:
            return row
        more = mapped.get(str(Path(row['folder'])).casefold(), {})
        return row | {k: more[k] for k in ('source', 'target') if more.get(k) and row.get(k, '') in standard}

    found = {k: [filled(r) for r in v] if isinstance(v, list) else v for k, v in values.items()}
    return filled(found)
