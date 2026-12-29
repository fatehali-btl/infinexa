"""Makes the lists of settings and shortcuts from the code, so that they cannot differ from it.

python scripts/catalogue.py write
python scripts/catalogue.py check        fail when a list is not up to date
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
MADE = '<!-- Made by scripts/catalogue.py. Change the code, then run: python scripts/catalogue.py write -->'
SETTINGS = ROOT / 'docs/sdlc/SETTINGS_CATALOGUE.md'
SHORTCUTS = ROOT / 'docs/architecture/SHORTCUTS.md'
SCOPES = {'user': 'person', 'workspace': 'workspace', 'device': 'computer', 'project': 'project'}


def settings() -> str:
    from infinexa.domain.preferences import BY_KEY, PREFERENCES

    lines = [
        '# Settings', '', MADE, '', 'Source: `domain/preferences.py`. Order of values: project, then person, then workspace, then computer or default. A test fails when nothing uses one.', '',
        '| Key | Group | Name | Default | Values | Set for | Needs |', '|---|---|---|---|---|---|---|',
    ]  # fmt: skip
    for p in PREFERENCES:
        values = (
            ', '.join(o[1] for o in p.options)
            if p.options
            else f'{p.low} to {p.high}'
            if p.kind == 'number'
            else {'flag': 'on, off', 'time': 'a time'}.get(p.kind, p.kind)
        )
        default = (
            {True: 'on', False: 'off'}.get(p.default, p.default)
            if isinstance(p.default, bool)
            else dict(p.options).get(p.default, p.default)
            if p.options
            else p.default
        )
        needs = f'{BY_KEY[p.needs[0]].label}: {"on" if p.needs[1] is True else p.needs[1]}' if p.needs else ''
        name = p.label + (' (kept by the interface, not on the page)' if p.hidden else '')
        lines.append(f'| `{p.key}` | {p.group}, {p.section} | {name} | {default} | {values} | {", ".join(SCOPES[s] for s in p.scopes)} | {needs} |')
    return '\n'.join(lines) + '\n' + OTHERS


OTHERS = """
Other settings are not preferences, because they concern the computer, the workspace or money, and have their own controls:

| Where | What |
|---|---|
| Settings, Shortcuts | Own keys for each command. Conflicts and keys of the browser are refused |
| Settings, Privacy | Entries of the memory, and where a person is signed in |
| Settings, Assistant | Provider, model, key (vault), consent for paid providers |
| Settings, People | Name, password, workspaces, members and roles |
| Settings, Records | List of approvals, changes and installations |
| Settings, General | Order of the places in the navigation, and which are shown |
| Settings, System | Way to the background process, end of the interface |
| Settings, About | Version and place of the data |
| Devices | Start with Windows |
| Connections, Extensions | Addresses and keys of services |
| Automations | Pause all, stop all |

Protections are not settings: approval, checks of origin and the emergency stop cannot be switched off.
"""


def shortcuts() -> str:
    text = (ROOT / 'web/src/commands.ts').read_text(encoding='utf-8')
    found = re.findall(r"\{ id: '([^']+)', title: '([^']+)', group: '([^']+)', keys: '([^']*)'([^}]*)\}", text)
    lines = [
        '# Commands and shortcuts', '', MADE, '',
        'Source: `web/src/commands.ts`. Every command is in the search of commands (Ctrl+Shift+P). Each person can choose other keys in Settings, Shortcuts.',
        'On a Mac the Command key takes the place of Ctrl. No command approves, deletes or confirms anything.', '',
        '| Group | Command | Keys | While typing |', '|---|---|---|---|',
    ]  # fmt: skip
    lines += [
        f'| {group} | {title} | {keys or "none to begin with"} | {"belongs to the text" if "field: true" in more else "works"} |'
        for _, title, group, keys, more in found
    ]
    return '\n'.join(lines) + '\n' + KEYS


KEYS = """
Inside a part of the page, as everywhere on the web:

| Where | Keys |
|---|---|
| Navigation, lists of chats and apps, menus, tabs | Arrows move, Enter opens, Home and End jump, Escape closes |
| Search of commands | Arrows, Page Up, Page Down, Enter, Escape |
| Line between two panels | Left, Right, Home, End change the width |
| Message | Enter sends and Shift+Enter makes a new line, or the other way round (Settings, Chat) |
| Cards of apps | Right click or the menu key opens the menu |
"""


def main(args: list[str]) -> int:
    wanted = {SETTINGS: settings(), SHORTCUTS: shortcuts()}
    if args == ['write']:
        for path, text in wanted.items():
            path.write_text(text, encoding='utf-8', newline='\n')
        return 0
    old = [p.name for p, text in wanted.items() if not p.is_file() or p.read_text(encoding='utf-8') != text]
    print(f'Not up to date: {", ".join(old)}. Run: python scripts/catalogue.py write' if old else 'The lists of settings and shortcuts fit the code')
    return 1 if old else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
