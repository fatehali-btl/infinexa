"""A backup that a person makes, and putting it back into a data folder that is still empty.

The file holds everything but keys and passwords. When it is put back, nothing in it is trusted: the rows are copied into a database that this program
makes itself, and every approval is withdrawn. So a file from somewhere else can start nothing. Existing data are never overwritten.

Putting back happens at the next start, before anything opens the data. Until then the checked file waits in `restore`.
"""

import json
import logging
import re
import shutil
import sqlite3
import time
import uuid
import zipfile
from collections.abc import Iterator
from contextlib import closing
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import IO, Any

from infinexa import __version__, brand
from infinexa.extensions import manifest
from infinexa.persistence.database import COPIES, FILE, MIGRATIONS, WAIT, Database
from infinexa.persistence.runs import Runs

log = logging.getLogger(__name__)

FORMAT = f'{brand.IDENTIFIER}-backup/1'
LARGEST = 2_000_000_000
# Unpacked. A small file can hold an endless one.
LARGEST_DATA = 8_000_000_000
LARGEST_NOTE = 1_000_000
MOST_FILES = 5_000
RESTORE, AGREED, PROBLEM = 'restore', 'agreed', 'problem.txt'
_ABOUT, _DATA = 'about.json', 'data.sqlite'
_EXTENSION = re.compile(r'extensions/([a-z][a-z0-9.-]{0,79})/(\d{1,4}\.\d{1,4}\.\d{1,4})/(extension\.json|README\.md)')
# What belongs to one computer or was agreed to on it. The addresses go as well: a key that is still in the vault must not be sent to
# an address that came with a file.
_LEFT_OUT = (
    'agent_port', 'files_starting', 'geometry', 'n8n_address', 'n8n_credentials', 'openai_address', 'ollama_address', 'provider', 'model', 'paid_agreed',
    'extension_settings',
)  # fmt: skip
_COUNTED = {
    'apps': 'select count(*) from apps where removed is null', 'runs': 'select count(*) from runs', 'chats': 'select count(*) from conversations',
    'projects': 'select count(*) from projects where removed is null', 'records': 'select count(*) from records',
    'people': "select count(*) from users where id<>'owner'", 'extensions': 'select count(*) from extensions',
}  # fmt: skip
# A new data folder has these: the owner, their workspace, and what the program notes about itself.
_ALWAYS_THERE = {'settings', 'audit', 'notices', 'suggestions', 'users', 'workspaces', 'members'}


class BadBackup(ValueError):
    pass


def _tables(c: sqlite3.Connection) -> list[str]:
    return [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]


def _columns(c: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in c.execute(f'pragma table_info("{table}")')]


# Making one.


def make(root: Path, target: Path) -> dict[str, Any]:
    """Write a backup of the data as they are now. Others may go on working meanwhile."""
    copy = target.with_suffix('.sqlite')
    copy.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(copy, isolation_level=None)) as c:
            with closing(sqlite3.connect(root / FILE, timeout=WAIT)) as now:
                now.backup(c)
            c.execute('pragma journal_mode=delete')
            c.execute('update users set password=null')
            c.executemany('delete from settings where name=?', [(n,) for n in _LEFT_OUT])
            # Deleted text stays in the file until it is written anew.
            c.execute('vacuum')
            about = {
                'format': FORMAT, 'id': uuid.uuid4().hex, 'made': time.time(), 'version': __version__, 'schema': len(MIGRATIONS),
                'holds': {name: c.execute(sql).fetchone()[0] for name, sql in _COUNTED.items()},
            }  # fmt: skip
            versions = [(r[0], v) for r in c.execute('select id,version,previous from extensions') for v in (r[1], *json.loads(r[2]))]
        with copy.open('rb') as file:
            about['sha256'] = _digest(file)
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as pack:
            pack.writestr(_ABOUT, json.dumps(about, indent=1))
            pack.write(copy, _DATA)
            for ident, version in versions:
                for name in ('extension.json', 'README.md'):
                    if (path := root / 'extensions' / ident / version / name).is_file():
                        pack.write(path, f'extensions/{ident}/{version}/{name}')
    finally:
        copy.unlink(missing_ok=True)
    return about


def _digest(file: IO[bytes]) -> str:
    made = sha256()
    while part := file.read(1_000_000):
        made.update(part)
    return made.hexdigest()


# Looking at one, and keeping it for the next start.


def empty(path: Path) -> bool:
    """Whether nothing was made here yet, so that nothing can be lost."""
    with closing(sqlite3.connect(path, timeout=WAIT)) as c:
        if any(c.execute(f'select 1 from "{t}" limit 1').fetchone() for t in _tables(c) if t not in _ALWAYS_THERE):
            return False
        return c.execute("select (select count(*) from users where id<>'owner') + (select count(*) from workspaces)").fetchone()[0] <= 1


def waiting(root: Path) -> dict[str, Any] | None:
    """The backup that was looked at and can be put back."""
    try:
        return json.loads((root / RESTORE / _ABOUT).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def problem(root: Path) -> str:
    """Why the last attempt to put one back did not work."""
    try:
        return (root / RESTORE / PROBLEM).read_text(encoding='utf-8')
    except OSError:
        return ''


def drop(root: Path) -> None:
    shutil.rmtree(root / RESTORE, ignore_errors=True)


def agree(root: Path) -> None:
    if waiting(root) is None:
        raise ValueError('Choose the backup again.')
    if not empty(root / FILE):
        raise ValueError(NOT_EMPTY)
    (root / RESTORE / AGREED).touch()


NOT_EMPTY = 'There are already data here, and a backup never overwrites them. Put it back on a computer or into a data folder where nothing was made yet.'


def check(root: Path, file: Path) -> dict[str, Any]:
    """Read a backup completely and keep what can be used of it. Nothing of it counts before `apply`."""
    if not empty(root / FILE):
        raise ValueError(NOT_EMPTY)
    drop(root)
    place = root / RESTORE
    place.mkdir(parents=True)
    try:
        about = _unpack(file, place)
        _rebuild(place / _DATA, place / FILE, about, place)
        (place / _DATA).unlink()
        with closing(sqlite3.connect(place / FILE)) as c:
            # Counted here and not taken from the file.
            about['holds'] = {name: c.execute(sql).fetchone()[0] for name, sql in _COUNTED.items()}
        (place / _ABOUT).write_text(json.dumps(about), encoding='utf-8')
    except BaseException as error:
        drop(root)
        if isinstance(error, (zipfile.BadZipFile, sqlite3.Error, KeyError, TypeError, OverflowError, RecursionError, NotImplementedError, RuntimeError)):
            raise BadBackup('This file is damaged, or it is no backup.') from error
        raise
    return about


def _unpack(file: Path, place: Path) -> dict[str, Any]:
    with zipfile.ZipFile(file) as pack:
        names = pack.namelist()
        if len(names) > MOST_FILES or len(set(names)) != len(names) or not {_ABOUT, _DATA} <= set(names):
            raise BadBackup(f'This is no backup of {brand.NAME}.')
        with pack.open(_ABOUT) as note:
            try:
                about = json.loads(note.read(LARGEST_NOTE))
            except ValueError:
                raise BadBackup('This file is damaged, or it is no backup.') from None
        if not isinstance(about, dict) or about.get('format') != FORMAT:
            raise BadBackup(f'This is no backup of {brand.NAME}, or a newer version made it.')
        schema, made, ident = about.get('schema'), about.get('made'), about.get('id')
        if not isinstance(schema, int) or not isinstance(made, (int, float)) or not re.fullmatch('[0-9a-f]{32}', str(ident)):
            raise BadBackup('This file is damaged, or it is no backup.')
        if schema > len(MIGRATIONS):
            raise BadBackup(f'A newer version made this backup. Update {brand.NAME} first.')
        for name in names:
            if name in (_ABOUT, _DATA):
                continue
            if not _EXTENSION.fullmatch(name):
                raise BadBackup('This backup holds a file that does not belong there.')
            target = place.joinpath(*PurePosixPath(name).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with pack.open(name) as inside:
                data = inside.read(LARGEST_NOTE + 1)
            if len(data) > LARGEST_NOTE:
                raise BadBackup('This backup holds a file that is too large.')
            target.write_bytes(data)
        size = 0
        with pack.open(_DATA) as inside, (place / _DATA).open('wb') as out:
            while part := inside.read(1_000_000):
                size += len(part)
                if size > LARGEST_DATA:
                    raise BadBackup('This backup is too large.')
                out.write(part)
        with (place / _DATA).open('rb') as written:
            if _digest(written) != about.get('sha256'):
                raise BadBackup('This backup is damaged. Use another copy of it.')
    return {k: about[k] for k in ('id', 'made', 'schema')} | {'version': str(about.get('version', ''))[:20]}


def _rebuild(source: Path, target: Path, about: dict[str, Any], place: Path) -> None:
    """A database of our own with the rows of the file. Triggers, views and conditions that somebody put into the file stay behind."""
    schema = about['schema']
    with closing(sqlite3.connect(f'{source.as_uri()}?mode=ro&immutable=1', uri=True)) as old, closing(sqlite3.connect(target, isolation_level=None)) as new:
        old.execute('pragma trusted_schema=off')
        old.execute('pragma cell_size_check=on')
        if old.execute('pragma user_version').fetchone()[0] != schema or schema < 1:
            raise BadBackup('This file is damaged, or it is no backup.')
        if old.execute("select 1 from sqlite_master where type not in ('table','index') or sql like 'create virtual%'").fetchone():
            raise BadBackup('This backup holds something that does not belong there.')
        if old.execute('pragma integrity_check').fetchone()[0] != 'ok':
            raise BadBackup('This backup is damaged. Use another copy of it.')
        new.execute('begin')
        for statements in MIGRATIONS[:schema]:
            for statement in statements:
                new.execute(statement)
        there = set(_tables(old))
        for table in _tables(new):
            columns = _columns(new, table)
            if table not in there or set(columns) - set(_columns(old, table)):
                raise BadBackup('This backup is not complete.')
            names, marks = ','.join(f'"{c}"' for c in columns), ','.join('?' * len(columns))
            new.execute(f'delete from "{table}"')
            new.executemany(f'insert into "{table}"({names}) values({marks})', _rows(old, f'select {names} from "{table}"'))
        new.execute(f'pragma user_version={schema:d}')
        if new.execute('pragma foreign_key_check').fetchone():
            raise BadBackup('This backup is not complete.')
        new.execute('commit')
    # From here on it is converted like the data of any earlier version.
    made = Database(target)
    made._open.close()
    _disarm(target, place)
    runs = Runs(made)
    for run in runs.open():
        runs.finish(run.id)
    with closing(sqlite3.connect(target, isolation_level=None)) as c:
        c.execute('pragma journal_mode=delete')
        if not c.execute("select 1 from members where user='owner' and role='owner'").fetchone():
            raise BadBackup('This backup is not complete.')
    shutil.rmtree(place / COPIES, ignore_errors=True)


def _rows(c: sqlite3.Connection, sql: str) -> Iterator[tuple]:
    yield from c.execute(sql)


def _disarm(target: Path, place: Path) -> None:
    """Nothing starts by itself or counts as agreed to only because a file says so."""
    now = time.time()
    with closing(sqlite3.connect(target, isolation_level=None)) as c:
        c.execute('begin immediate')
        c.execute('update approvals set revoked=? where revoked is null', (now,))
        c.execute('update workflows set active=0')
        c.execute('delete from watching')
        # A workflow in n8n belongs to the computer that made it.
        c.execute('delete from engine_links')
        c.execute('update users set password=null')
        c.executemany('delete from settings where name=?', [(n,) for n in _LEFT_OUT])
        for ident, version, digest, previous in c.execute('select id,version,sha256,previous from extensions').fetchall():
            kept = [v for v in json.loads(previous) if _there(place, ident, v)]
            found = _there(place, ident, version)
            if found is None or found[1] != digest:
                c.execute('delete from extensions where id=?', (ident,))
                continue
            c.execute(
                'update extensions set enabled=0,permissions=?,previous=? where id=?', (json.dumps(manifest.permissions(found[0])), json.dumps(kept), ident)
            )
        c.execute('commit')


def _there(place: Path, ident: str, version: str) -> tuple[manifest.Manifest, str] | None:
    """The description of an extension that came with the backup. The names are checked, because they become a path."""
    if not _EXTENSION.fullmatch(f'extensions/{ident}/{version}/extension.json'):
        return None
    try:
        data = (place / 'extensions' / ident / version / 'extension.json').read_bytes()
        made = manifest.read(data.decode('utf-8'))
    except (OSError, ValueError):
        return None
    return (made, sha256(data).hexdigest()) if (made.id, made.version) == (ident, version) else None


# Putting it back, at the start of the program.


def agreed(root: Path) -> bool:
    return (root / RESTORE / AGREED).exists()


def apply(root: Path) -> bool:
    """Only while nothing else has the data open. True when they are back. Otherwise nothing was changed, and `problem` says why."""
    about, place = waiting(root), root / RESTORE
    try:
        if about is None or not (place / FILE).is_file():
            raise BadBackup('The backup that was chosen is no longer there. Choose it again.')
        if not _done(root, about['id']):
            if (root / FILE).exists() and not empty(root / FILE):
                raise ValueError(NOT_EMPTY)
            if (place / 'extensions').is_dir():
                # Nothing is installed here, so what is left in this folder belongs to nothing.
                shutil.rmtree(root / 'extensions', ignore_errors=True)
                shutil.copytree(place / 'extensions', root / 'extensions')
            when = time.strftime('%d %b %Y %H:%M', time.localtime(about['made']))
            with closing(sqlite3.connect(root / FILE, timeout=WAIT)) as now, closing(sqlite3.connect(place / FILE)) as back:
                back.execute('insert into audit(at,event,detail) values(?,?,?)', (time.time(), 'Backup put back', f'Made on {when}. {about["id"]}'))
                back.commit()
                # The settings and the history of the empty folder are replaced as well, so a copy of them is kept.
                (root / COPIES).mkdir(exist_ok=True)
                with closing(sqlite3.connect(root / COPIES / f'before-a-backup-{time.strftime("%Y%m%d-%H%M%S")}.sqlite')) as aside:
                    now.backup(aside)
                # One transaction: either all of it is there afterwards, or nothing changed.
                back.backup(now)
    except (ValueError, OSError, sqlite3.Error) as error:
        log.exception('The backup was not put back')
        failed(root, str(error))
        return False
    drop(root)
    log.info('A backup was put back')
    return True


def failed(root: Path, why: str) -> None:
    """The person reads this in the settings and decides again."""
    place = root / RESTORE
    place.mkdir(exist_ok=True)
    (place / PROBLEM).write_text(why, encoding='utf-8')
    (place / AGREED).unlink(missing_ok=True)


def _done(root: Path, ident: str) -> bool:
    """The program was ended after the data were back and before the waiting file was gone."""
    if not (root / FILE).exists():
        return False
    with closing(sqlite3.connect(root / FILE, timeout=WAIT)) as c:
        if 'audit' not in _tables(c):
            return False
        return c.execute("select 1 from audit where event='Backup put back' and detail like ?", (f'%{ident}',)).fetchone() is not None
