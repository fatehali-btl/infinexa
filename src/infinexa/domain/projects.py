"""What a project may hold, and what a person may do in it."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from infinexa.domain.roles import ALLOWED, May, Role

# What people see of each kind. All of them are references or texts. None may hold a secret.
KINDS = {'folder': 'Folder', 'file': 'File', 'repository': 'Repository', 'extension': 'Extension', 'variable': 'Variable', 'note': 'Knowledge'}
LONGEST = {'note': 20_000}
MOST = 200


def rights(role: Role, private: bool, archived: bool, inside: Role | None) -> frozenset[May]:
    """A role in a project narrows what the workspace allows and never widens it. An archived project can only be looked at."""
    allowed = ALLOWED[role]
    if inside is not None and May.MANAGE not in allowed:
        allowed &= ALLOWED[inside]
    elif private and inside is None and May.MANAGE not in allowed:
        return frozenset()
    return allowed & {May.VIEW, May.MANAGE} if archived else allowed


def item(kind: str, name: str, value: str, more: dict[str, Any], secret: Callable[[str], bool], extensions: set[str]) -> tuple[str, str, dict[str, Any]]:
    """The entry as it is kept, or a ValueError that says what is wrong with it."""
    name, value = ' '.join(name.split())[:80], value.strip()
    if kind not in KINDS:
        raise ValueError('A project cannot hold this.')
    if not name or not value:
        raise ValueError('Enter a name and what it stands for.')
    if len(value) > LONGEST.get(kind, 1000):
        raise ValueError(f'This is longer than {LONGEST.get(kind, 1000):,} characters.')
    if secret(name) or secret(value):
        raise ValueError('Passwords, keys and other secrets are not kept in a project. Put them into the settings of the connection.')
    kept: dict[str, Any] = {}
    if kind in ('folder', 'file', 'repository'):
        path = Path(value).expanduser()
        if not path.is_absolute():
            raise ValueError('Enter the whole path, beginning with the drive.')
        if not (path.is_file() if kind == 'file' else path.is_dir()):
            raise ValueError(f'{value} is not there.')
        if kind == 'repository':
            if not (path / '.git').exists():
                raise ValueError(f'{value} is not a Git repository.')
            kept = {k: str(more.get(k, '')).strip()[:200] for k in ('source', 'target')}
            if any(v.startswith('-') or any(c.isspace() for c in v) for v in kept.values()):
                raise ValueError('This is not the name of a branch.')
        value = str(path)
    if kind == 'extension' and value not in extensions:
        raise ValueError('This extension is not installed.')
    return name, value, kept
