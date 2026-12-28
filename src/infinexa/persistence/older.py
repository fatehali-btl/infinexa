"""Takes over the data of AutoPilot Studio Next, which was the name of this product up to version 0.4.

It happens once, at the first start, before anything opens the data. The database appears under its new name as the very last act, so that an
interrupted attempt leaves nothing behind that counts, and the next start begins again. The earlier data stay where they are. Only their
switch "pause all" is turned on, so that two background processes never start the same automation. That is also the way back: start the
earlier version and resume.
"""

import http.client
import json
import logging
import shutil
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path

from infinexa import brand
from infinexa.kernel import legacy, places
from infinexa.kernel.link import HOST
from infinexa.kernel.link import LOCK as AGENT_LOCK
from infinexa.kernel.link import NOTE as AGENT_NOTE
from infinexa.kernel.sealed import unseal
from infinexa.kernel.single import Lock
from infinexa.persistence.database import FILE, MIGRATIONS, WAIT

log = logging.getLogger(__name__)
WEB_LOCK, WEB_NOTE, WINDOW_LOCK = 'web.lock', 'web.json', 'window.lock'
# In the settings of the earlier data while they are held: whether they were paused before.
_HELD = 'held_by_successor'
_MOVING, _BACKUP = 'moving', 'before-the-new-name.sqlite'
# Seconds: how long the earlier program may take to end, and how long a second start waits for the first.
ENDS, WAITS = 40, 120


class NotNow(ValueError):
    """The data were left as they are. The text says what a person can do."""


def take_over(root: Path) -> bool:
    """Bring the earlier data into root, unless root has data of its own. True when it did."""
    source = _source(root)
    if source is None:
        return False
    root.mkdir(parents=True, exist_ok=True)
    lock, until = Lock(root / 'moving.lock'), time.monotonic() + WAITS
    while not lock.take():
        if time.monotonic() > until:
            raise NotNow(f'Another start of {brand.NAME} is still taking over your data. Try again in a moment.')
        time.sleep(0.1)
    try:
        # Another start may have done it in the meantime.
        if (source := _source(root)) is None:
            return False
        with _held(source):
            _move(source, root)
        log.info('The data of %s were taken over from %s', legacy.PRODUCT, source)
        return True
    except (sqlite3.Error, OSError) as error:
        raise NotNow(f'The data in {source} could not be taken over: {error}. They are still there and complete.') from error
    finally:
        lock.release()


def _source(root: Path) -> Path | None:
    if (root / FILE).exists():
        return None  # Never over data that are in use, and never twice.
    here, usual = root, places.earlier_folder()
    return next((f for f in (here, usual) if f and (f / legacy.DATABASE).is_file()), None)


# The earlier program.


@contextmanager
def _held(source: Path) -> Iterator[None]:
    """The earlier program has ended and cannot start again meanwhile. When something fails, it may go on as before."""
    _pause(source)
    locks = [Lock(source / name) for name in (WEB_LOCK, AGENT_LOCK, WINDOW_LOCK)]
    taken: list[Lock] = []
    try:
        _end(source)
        until = time.monotonic() + ENDS
        for lock in locks:
            while not lock.take():
                if time.monotonic() > until:
                    raise NotNow(f'{legacy.PRODUCT} is still open. Close it, then start {brand.NAME} again. Your data were not changed.')
                time.sleep(0.1)
            taken.append(lock)
        yield
    except BaseException:
        _resume(source)
        raise
    finally:
        for lock in taken:
            lock.release()


@contextmanager
def _open(path: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(path, timeout=WAIT, isolation_level=None)) as c:
        yield c


def _setting(c: sqlite3.Connection, name: str) -> object:
    row = c.execute('select value from settings where name=?', (name,)).fetchone()
    return json.loads(row[0]) if row else None


def _set(c: sqlite3.Connection, name: str, value: object) -> None:
    c.execute('insert or replace into settings values(?,?)', (name, json.dumps(value)))


def _pause(source: Path) -> None:
    """The scheduler of the earlier program looks at this switch before every start."""
    with _open(source / legacy.DATABASE) as c:
        if (version := c.execute('pragma user_version').fetchone()[0]) > len(MIGRATIONS) or not version:
            raise NotNow(f'The data in {source} cannot be read by this version of {brand.NAME}. They were not changed.')
        c.execute('begin immediate')
        if _setting(c, _HELD) is None:
            _set(c, _HELD, {'paused': bool(_setting(c, 'paused'))})
        _set(c, 'paused', True)
        c.execute('commit')


def _resume(source: Path) -> None:
    with _open(source / legacy.DATABASE) as c:
        c.execute('begin immediate')
        _put_back(c)
        c.execute('commit')


def _put_back(c: sqlite3.Connection) -> None:
    held = _setting(c, _HELD)
    if isinstance(held, dict):
        _set(c, 'paused', held['paused'])
        c.execute('delete from settings where name=?', (_HELD,))


def _end(source: Path) -> None:
    """Ask the earlier server and background process to end, in the way that program offers. It is never killed."""
    if Lock(source / WINDOW_LOCK).held_elsewhere():
        raise NotNow(f'{legacy.PRODUCT} is still open. Close it, then start {brand.NAME} again. Your data were not changed.')
    works = Lock(source / AGENT_LOCK).held_elsewhere()
    if works:
        with _open(source / legacy.DATABASE) as c:
            running = c.execute('select count(*) from runs where finished is null').fetchone()[0]
        if running:
            raise NotNow(f'{legacy.PRODUCT} is running an automation. Wait until it is done, then start {brand.NAME} again. Your data were not changed.')
    if Lock(source / WEB_LOCK).held_elsewhere():
        _ask(source / WEB_NOTE, '/finish', 'X-Key')
    if works:
        _ask(source / AGENT_NOTE, '/control/quit', legacy.TOKEN_HEADER)


def _ask(note: Path, path: str, header: str) -> None:
    try:
        found = json.loads(note.read_text(encoding='utf-8'))
        base = f'{HOST}:{found["port"]}'
        headers = {header: unseal(found['key']), 'Content-Type': 'application/json'}
        if header == 'X-Key':
            headers |= {legacy.PAGE_HEADER: '1', 'Origin': f'http://{base}'}
        with closing(http.client.HTTPConnection(base, timeout=10)) as connection:
            connection.request('POST', path, b'{}', headers)
            connection.getresponse().read()
    except (OSError, ValueError, KeyError, http.client.HTTPException) as error:
        # Whether it ended shows in its locks.
        log.info('The earlier program did not answer: %s', error)


# The data.


def _move(source: Path, root: Path) -> None:
    moving = root / _MOVING
    # Left by an attempt that was cut off. Nothing ever uses it.
    shutil.rmtree(moving, ignore_errors=True)
    moving.mkdir()
    made = moving / FILE
    with _open(source / legacy.DATABASE) as before, _open(made) as after:
        before.backup(after)
        counted = _facts(before)
        # A single file without a log beside it, so that renaming it is the whole step.
        after.execute('pragma journal_mode=delete')
        if after.execute('pragma integrity_check').fetchone()[0] != 'ok' or after.execute('pragma foreign_key_check').fetchone():
            raise NotNow(f'The data in {source} are damaged. They were not changed. Restore a copy of them first.')
        if _facts(after) != counted:
            raise NotNow(f'The copy of the data in {source} is not complete. Nothing was changed. Try again.')
        after.execute('begin immediate')
        _put_back(after)
        after.execute('insert into audit(at,event,detail) values(?,?,?)', (time.time(), f'Data of {legacy.PRODUCT} taken over', str(source)))
        after.execute('commit')
    (root / 'backups').mkdir(exist_ok=True)
    shutil.copyfile(made, root / 'backups' / _BACKUP)
    if source != root and (source / 'extensions').is_dir():
        shutil.copytree(source / 'extensions', moving / 'extensions')
        if _files(source / 'extensions') != _files(moving / 'extensions'):
            raise NotNow(f'The copy of the extensions in {source} is not complete. Nothing was changed. Try again.')
        # Without a database beside it this folder can only come from an attempt that was cut off.
        shutil.rmtree(root / 'extensions', ignore_errors=True)
        (moving / 'extensions').rename(root / 'extensions')
    said = {'from': str(source), 'at': time.time(), 'rows': {name: count for name, (count, _) in counted.items()}}
    (root / places.TAKEN_OVER).write_text(json.dumps(said, indent=1), encoding='utf-8')
    made.replace(root / FILE)
    shutil.rmtree(moving, ignore_errors=True)


def _facts(c: sqlite3.Connection) -> dict[str, tuple[int, str]]:
    """How many rows each table has, and a sum over their content."""
    found = {}
    for (name,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name").fetchall():
        rows = sorted(repr(row) for row in c.execute(f'select * from "{name}"'))
        found[name] = (len(rows), sha256('\n'.join(rows).encode()).hexdigest())
    return found


def _files(folder: Path) -> dict[str, str]:
    return {f.relative_to(folder).as_posix(): sha256(f.read_bytes()).hexdigest() for f in folder.rglob('*') if f.is_file()}
