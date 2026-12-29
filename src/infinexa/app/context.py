"""What the assistant knows besides the words of a chat, and only what this person may see and has not switched off.

One place puts it together for the built-in guide, for every provider and for the panel that shows a person what would be sent.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from infinexa.app.studio import Studio
from infinexa.domain import preferences
from infinexa.domain.apps import Input
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.projects import KINDS
from infinexa.domain.validation import valid_ref
from infinexa.kernel.redaction import clean
from infinexa.kernel.status import SUCCESS
from infinexa.persistence.apps import SavedApp
from infinexa.persistence.memories import Scope
from infinexa.persistence.projects import Project, Projects

# Letters. About four of them are one token, so this is small beside the rules and the chat itself.
BUDGET = 12_000
# What a page may say about itself with a message. All but the first are numbers, and are looked up again for the person who asks.
SCREEN = ('page', 'app', 'run', 'record')
# What a page adds at most: the settings of its app, one record, and one value of either.
MOST_SETTINGS, MOST_RECORD, MOST_VALUE = 2_500, 2_500, 400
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


def _cut(text: str, most: int) -> str:
    return text if len(text) <= most else f'{text[: most - 1]}…'


def _one_line(text: str) -> str:
    """Without the line breaks with which a value could begin a section of its own."""
    return ' '.join(text.split())


def _line(name: str, value: str) -> str:
    """A name with its value. Passwords and keys are hidden in the whole value, before anything is joined or cut: a part of one is not recognised."""
    return clean(f'{_one_line(name)}: {_one_line(clean(value))}')


def _fitting(lines: list[str], most: int) -> str:
    """As many lines as fit. What is left out is said."""
    kept: list[str] = []
    room = most
    for n, whole in enumerate(lines):
        line = f'  {_cut(whole, MOST_VALUE)}'
        if len(line) + 1 > room:
            return '\n'.join([*kept, f'  and {len(lines) - n} more that do not fit here'])
        room -= len(line) + 1
        kept.append(line)
    return '\n'.join(kept)


def _setting(item: Input, value: Any) -> str:
    """A setting in words. A table is told row by row, each value with the name of its column, so that a password in one is recognised."""
    if value is None or value == '' or value == []:
        return f'{_one_line(item.label)}: not filled in'
    if isinstance(value, bool):
        return f'{_one_line(item.label)}: {"yes" if value else "no"}'
    if not isinstance(value, list | dict):
        return _line(item.label, str(value))
    columns = {c.name: c.label for c in item.columns}
    rows = value if isinstance(value, list) else [value]
    told = []
    for row in rows:
        cells = row.items() if isinstance(row, dict) else []
        told.append(', '.join(_line(columns.get(k) or k, str(v)) for k, v in cells if v not in (None, '')) or _one_line(clean(str(row))))
    count = f'{len(rows)} {"row" if len(rows) == 1 else "rows"}: ' if isinstance(value, list) else ''
    return f'{_one_line(item.label)}: {count}{"; ".join(told)}'


def on_page(given: Mapping[str, str]) -> dict[str, str]:
    return {k: given[k][:200] for k in SCREEN if given.get(k)}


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
                    'What the project holds',
                    f'{KINDS[item["kind"]]} “{item["name"]}”',
                    item['value'],
                    item['kind'],
                    item['more'] | {'name': item['name'], 'place': item['value']},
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
            always += self._screen(workspace, user, screen)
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

    def _screen(self, workspace: str, user: str, screen: dict[str, str]) -> list[Part]:
        """What the person was looking at. Looked up again here, so that a page can name nothing that the person may not see."""
        found = []
        if screen.get('page'):
            found.append(Part('What the person is looking at', 'Page', screen['page'][:80], 'page'))
        if screen.get('app'):
            saved = self.studio.store.get(workspace, screen['app'])
            state, text = self.studio.status(saved)
            found.append(Part('What the person is looking at', 'App', f'{saved.app.name}. {saved.app.description[:300]} State: {state}. {text}', 'app'))
            values = saved.app.defaults() | saved.values
            if settings := [_setting(i, values.get(i.name)) for i in saved.app.inputs if i.kind != 'schedule']:
                found.append(Part('What the person is looking at', 'Settings of the app', '\n' + _fitting(settings, MOST_SETTINGS), 'settings'))
            if screen.get('record'):
                found.append(self._record(workspace, user, saved, screen['record']))
        if screen.get('run'):
            run = self.studio.run(workspace, screen['run'])
            lines = [f'{run["name"]}, {run["state"]}. {run["reason"]}. {run["explanation"]}']
            lines += [f'  {s["title"]}: {s["state"]}. {s["detail"][-300:]}' for s in run['steps'] if s['state'] not in SUCCESS][:8]
            found.append(Part('What the person is looking at', 'Run', '\n'.join(lines), 'run'))
        return found

    def _record(self, workspace: str, user: str, saved: SavedApp, ident: str) -> Part:
        """The record that a person chose. One that is gone, or that this person may not see, is told in the same words, so nothing is given away."""
        try:
            one = self.studio.data.one(saved, self.studio.data.people.member(user, workspace), ident)
        except (ValueError, PermissionError):
            return Part('What the person is looking at', 'Record', 'It no longer exists.', 'record')
        lines = [_line(name, value) for name, value in [('Status', one['state']), *one['fields']] if value]
        title = _cut(_one_line(clean(one['title'])), 100)
        text = f'{_one_line(one["label"])} “{title}”\n{_fitting(lines, MOST_RECORD)}'
        return Part('What the person is looking at', 'Record', text, 'record')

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
            value = part.more.get('place') or part.text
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
            held = [p.more['place'] for p in known.parts if p.kind == kind]
            if held and re.search(rf'\b(?:{words})\b', request, re.IGNORECASE):
                return held
        return []


def _held(known: Known) -> dict[str, dict[str, Any]]:
    """The repositories of the project by their folder: name, and the branches if somebody entered them."""
    return {str(Path(p.more['place'])).casefold(): p.more for p in known.parts if p.kind == 'repository'}


def _listed(names: list[str]) -> str:
    quoted = [f'“{n}”' for n in names]
    return f'{", ".join(quoted[:-1])} and {quoted[-1]}' if len(quoted) > 1 else quoted[0]


def branches(
    known: Known, values: dict[str, Any], request: str, look: Callable[[list[str]], dict[str, dict[str, Any]]], before: dict[str, Any] | None = None
) -> tuple[dict[str, Any], list[str]]:
    """The settings of an app with the branches that nobody named, and what has to be said about them.

    What the project says counts first, then what the repository has now. Only repositories that the project holds are looked at, never a path
    that somebody wrote. What is filled in already stays, and so does what before, the draft until now, has for a repository.
    """
    held = _held(known)
    # “main” is the default of the setting, unless the person said it.
    standard = ('',) if re.search(r'\bmain\b', request, re.IGNORECASE) else ('', 'main')
    notes: list[str] = []
    taken: dict[tuple[str, str, str], list[str]] = {}

    def ours(row: Any) -> dict[str, Any] | None:
        """What the project says about this row, if it is one with the branches of a repository."""
        fits = isinstance(row, dict) and {'folder', 'source', 'target'} <= row.keys() and row['folder'] and isinstance(row['folder'], str)
        return held.get(str(Path(row['folder'])).casefold()) if fits else None

    def by_project(row: dict[str, Any], more: dict[str, Any]) -> dict[str, Any]:
        return row | {k: more[k] for k in ('source', 'target') if more.get(k) and (row[k] or '') in standard}

    def filled(row: Any) -> Any:
        if (more := ours(row)) is None or (row['folder'], row['source'], row['target']) in settled:
            return row
        name, given, row = more['name'], row, by_project(row, more)
        how = 'as the project says' if row != given else ''
        nobodys = not more.get('source') and (given['source'] or '') in standard
        found = seen.get(row['folder'])
        there = {*found['branches'], *found['remote']} if found else set()
        if not there:
            unread = f'“{name}” could not be read. Look whether its folder is still there and holds a repository.'
            notes.append(f'“{name}” has no commits yet.' if found and found['current'] else unread)
            return row
        if row['source'] not in there:
            if nobodys and (other := next((b for b in ('main', 'master') if b in there), '')):
                how = how or (f'because there is no “main” in {_listed([name])}' if other == 'master' else 'the usual one')
                row['source'] = other
            elif nobodys and not (given['source'] and given['target']):
                row['source'] = ''
                notes.append(f'“{name}” has neither “main” nor “master”. Choose where the changes come from.')
            else:
                notes.append(f'I do not see a branch “{row["source"]}” in “{name}”. Look whether the name is right.')
        now = found['current'] if found else ''
        if row['target']:
            if row['target'] not in there:
                notes.append(f'I do not see a branch “{row["target"]}” in “{name}”. Look whether the name is right.')
        elif not now:
            notes.append(f'“{name}” is on no branch now. Choose the one that the changes go into.')
        elif now == row['source']:
            notes.append(f'“{name}” has “{now}” open now, which is where the changes come from. Choose your own branch.')
        elif not valid_ref(now):
            notes.append(f'An app cannot use the name of the branch that is open in “{name}” now. Choose another one.')
        else:
            row['target'], how = now, 'the branch that is open there now'
        if how and row['source'] and row['target']:
            taken.setdefault((row['source'], row['target'], how), []).append(name)
        return row

    def rows(of: dict[str, Any]) -> list[Any]:
        return [of, *(r for v in of.values() if isinstance(v, list) for r in v)]

    settled = {(r['folder'], r['source'], r['target']) for r in rows(before or {}) if ours(r) is not None and r['source'] and r['target']}
    # A row that stays as it was has been spoken of.
    known_rows = {(r['folder'], r['source'], r['target']) for r in rows(before or {}) if ours(r) is not None}
    seen = look([r['folder'] for r in rows(values) if ours(r) is not None and (r['folder'], r['source'], r['target']) not in settled])

    def quietly(row: Any) -> Any:
        said = len(notes)
        new = filled(row)
        if ours(row) is not None and new == row and (row['folder'], row['source'], row['target']) in known_rows:
            del notes[said:]
        return new

    done = quietly({k: [quietly(r) for r in v] if isinstance(v, list) else v for k, v in values.items()})
    said = [f'In {_listed(names)}, changes from “{source}” go into “{target}”, {how}.' for (source, target, how), names in taken.items()]
    return done, said + list(dict.fromkeys(notes))
