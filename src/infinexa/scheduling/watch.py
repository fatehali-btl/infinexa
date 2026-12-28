"""Notice files that arrive, change, get another name or disappear in a watched folder.

A name is compared with what was handled before, so nothing is started twice and nothing that arrived
while Studio was closed is lost. A file is handed over once it has stopped changing.
"""

import fnmatch
import os
import stat
import sys
from pathlib import Path

EVENTS = ('New file', 'Changed file', 'Renamed file', 'Deleted file')
# Only these leave a file that a step can use.
GIVING = EVENTS[:3]
# A file must stay as it is for this long. A name that is still in use waits longer, but not for ever.
SETTLE = 1.5
LOCKED = 60
GATHER = 30
LIMIT = 20000
# Programs write under these names first. They count only when the pattern asks for them.
PARTIAL = ('.tmp', '.temp', '.part', '.partial', '.crdownload', '.download', '.opdownload')


def patterns(text):
    return [part.strip() for part in text.split(';') if part.strip()]


def matching(name, wanted):
    low = name.casefold()
    if low.startswith(('~$', '.~')):
        return False
    if low.endswith(PARTIAL) and not any(p.casefold().endswith(PARTIAL) for p in wanted):
        return False
    return any(fnmatch.fnmatch(name, p) for p in wanted)


def snapshot(trigger, known=()):
    """Every matching file as {name below the folder: [time, size, number of the file]}.

    known is an earlier result. Its entries stand in for a subfolder that cannot be read just now.
    """
    root = Path(trigger['folder'])
    wanted = patterns(trigger['pattern'])
    entries = {}
    stack = ['']
    while stack:
        below = stack.pop()
        try:
            with os.scandir(root / below) as found:
                children = list(found)
        except OSError:
            if not below:
                raise
            entries.update({n: known[n] for n in known if n.startswith(below + '/')})
            continue
        for entry in children:
            name = below + '/' + entry.name if below else entry.name
            try:
                info = os.lstat(entry.path)
                if stat.S_ISDIR(info.st_mode):
                    if trigger.get('subfolders') and not Path(entry.path).is_junction():
                        stack.append(name)
                elif stat.S_ISREG(info.st_mode) and matching(entry.name, wanted):
                    entries[name] = [info.st_mtime_ns, info.st_size, info.st_ino]
            except FileNotFoundError:
                continue  # A temporary file disappeared between listing and stat.
        if len(entries) > LIMIT:
            raise ValueError(f'More than {LIMIT:,} files match in the watched folder. Choose a smaller folder or a narrower pattern.')
    return entries


def present(folder: str, pattern: str, subfolders: bool) -> dict | None:
    """What is there at this moment. None when the folder cannot be read; the scheduler then says why."""
    try:
        return snapshot({'folder': folder, 'pattern': pattern, 'subfolders': subfolders})
    except (OSError, ValueError):
        return None


def happened(kind, before, now):
    """The names this event is about, each with its earlier name when it was renamed."""
    left = [name for name in before if name not in now]
    gone = {tuple(before[name]): name for name in left}
    added = [name for name in now if name not in before]
    # A file that only got another name keeps its number, time and size.
    renamed = {name: gone[tuple(now[name])] for name in added if now[name][2] and tuple(now[name]) in gone}
    if kind == 'Renamed file':
        return renamed
    if kind == 'Deleted file':
        return {name: None for name in left if name not in renamed.values()}
    if kind == 'Changed file':
        # Another number alone is a program that saved its file by replacing it with the same content.
        return {name: None for name in now if name in before and now[name][:2] != before[name][:2]}
    return {name: None for name in added if name not in renamed}


def in_use(path):
    """True while another program keeps the file to itself, as during a download."""
    if sys.platform != 'win32':
        return False
    try:
        with Path(path).open('rb'):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


class Watch:
    """What one automation has handled, and what is waiting to be handed over."""

    def __init__(self, trigger, handled=None):
        self.trigger = trigger
        self.handled = handled
        self.waiting = {}
        self.current = {}

    def look(self, now):
        """Read the folder. True when what has to be remembered changed."""
        kind = self.trigger['kind']
        self.current = current = snapshot(self.trigger, self.handled or {})
        before = self.handled
        if before is None:
            # What is there on the first look is not an event.
            self.handled = dict(current)
            return True
        fresh = happened(kind, before, current)
        waiting = {}
        for name, source in fresh.items():
            entry = current.get(name)
            old = self.waiting.get(name)
            waiting[name] = dict(
                entry=entry,
                source=source,
                since=old['since'] if old and old['entry'] == entry else now,
                first=old['first'] if old else now,
            )
        self.waiting = waiting
        handled = {name: entry for name, entry in current.items() if name not in fresh}
        for name, source in fresh.items():
            for kept in (name, source):
                if kept in before:
                    handled[kept] = before[kept]
        changed = handled != before
        self.handled = handled
        return changed

    def ready(self, now):
        """The names to hand over together, or an empty list while they are still changing."""
        root = Path(self.trigger['folder'])
        result = []
        for name, item in self.waiting.items():
            age = now - item['since']
            if age >= SETTLE and (item['entry'] is None or age >= LOCKED or not in_use(root / name)):
                result.append(name)
        if len(result) < len(self.waiting) and now - min(i['first'] for i in self.waiting.values()) < GATHER:
            return []
        return sorted(result)

    def after(self, names):
        """What will have been handled once these names are."""
        handled = dict(self.handled or {})
        for name in names:
            handled.pop(self.waiting[name]['source'], None)
            handled.pop(name, None)
            if name in self.current:
                handled[name] = self.current[name]
        return handled

    def done(self, names):
        self.handled = self.after(names)
        for name in names:
            del self.waiting[name]

    def paths(self, names):
        root = Path(self.trigger['folder'])
        return [root / name for name in names if name in self.current]
