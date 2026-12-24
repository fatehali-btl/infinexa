"""What a browser cannot see by itself: folders, repositories, branches and installed programs of this computer."""

import os
import string
import sys
import threading
from pathlib import Path
from typing import Any

from autopilot_next.agent.task import Task

_MOST = 500


def places(path: str, kind: str) -> dict[str, Any]:
    """The folders in a folder. With kind "app" also the programs in it. Contents of files are never read."""
    if not path:
        home = Path.home()
        known = [home / n for n in ('Desktop', 'Documents', 'Downloads', 'Pictures') if (home / n).is_dir()]
        drives = [Path(f'{d}:\\') for d in string.ascii_uppercase if os.path.exists(f'{d}:\\')] if sys.platform == 'win32' else [Path('/')]  # noqa: PTH110
        return {'path': '', 'parent': None, 'entries': [_entry(p, str(p) if p in drives else p.name) for p in [home, *known, *drives]]}
    folder = Path(path)
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError(f'{path} is not a folder on this computer.')
    found = []
    try:
        for entry in sorted(folder.iterdir(), key=lambda p: p.name.casefold()):
            try:
                if entry.name.startswith(('.', '$')):
                    continue
                if entry.is_dir() or (kind == 'app' and entry.suffix.lower() == '.exe'):
                    found.append(_entry(entry, entry.name))
            except OSError:
                continue
            if len(found) == _MOST:
                break
    except PermissionError:
        raise ValueError(f'You may not open {folder}.') from None
    return {'path': str(folder), 'parent': str(folder.parent) if folder.parent != folder else '', 'entries': found}


def listing(path: str) -> str:
    folder = Path(path)
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError(f'{path} is not a folder on this computer.')
    names = sorted((p.name + ('\\' if p.is_dir() else '') for p in folder.iterdir() if not p.name.startswith(('.', '$'))), key=str.casefold)
    more = f'\n… and {len(names) - _MOST} more' if len(names) > _MOST else ''
    return f'Names in the folder {folder}:\n' + '\n'.join(names[:_MOST]) + more


def _entry(path: Path, name: str) -> dict[str, Any]:
    return {'path': str(path), 'name': name, 'folder': path.is_dir(), 'repository': (path / '.git').exists()}


def repositories(path: str, depth: int = 3) -> list[dict[str, str]]:
    """Git repositories below a folder."""
    root = Path(path)
    if not root.is_absolute() or not root.is_dir():
        raise ValueError(f'{path} is not a folder on this computer.')
    found, level = [], [root]
    for _ in range(depth):
        below = []
        for folder in level:
            if (folder / '.git').exists():
                found.append({'path': str(folder), 'name': folder.name, **branches(str(folder))})
                continue
            try:
                below += [p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(('.', '$')) and p.name != 'node_modules' and not p.is_symlink()]
            except OSError:
                continue
        level = below[:2000]
        if len(found) >= 100:
            break
    return sorted(found, key=lambda r: r['name'].casefold())[:100]


def branches(folder: str) -> dict[str, Any]:
    task = Task(folder, threading.Event(), 10, lambda text: None)
    try:
        local = task.git('for-each-ref', '--format=%(refname:short)', '--sort=-committerdate', 'refs/heads').splitlines()
        remote = task.git('for-each-ref', '--format=%(refname:lstrip=3)', 'refs/remotes').splitlines()
        current = task.git('branch', '--show-current')
    except (RuntimeError, OSError, ValueError):
        return {'current': '', 'branches': [], 'remote': []}
    return {'current': current, 'branches': local[:200], 'remote': sorted({r for r in remote if r and r != 'HEAD'})[:200]}


def programs() -> list[dict[str, str]]:
    """Programs that Windows can start by name, with their full paths."""
    if sys.platform != 'win32':
        return []
    import winreg

    found = {}
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, r'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths') as key:
                for n in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        value = os.path.expandvars(str(winreg.QueryValue(key, winreg.EnumKey(key, n)))).strip('"')
                    except OSError:
                        continue
                    path = Path(value)
                    if path.suffix.lower() == '.exe' and path.is_file():
                        found.setdefault(str(path).casefold(), {'path': str(path), 'name': path.stem})
        except OSError:
            continue
    return sorted(found.values(), key=lambda p: p['name'].casefold())
