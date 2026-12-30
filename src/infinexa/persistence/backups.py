"""A backup that a person makes, and putting it back into a data folder that is still empty.

The file holds everything but keys and passwords. When it is put back, nothing in it is trusted: the rows are copied into a database that this program
makes itself, and every approval is withdrawn. So a file from somewhere else can start nothing. Existing data are never overwritten.

Putting back happens at the next start, before anything opens the data. Until then the checked file waits in `restore`.

With a password the same content is written into a sealed file (sealed.py). Readable copies are needed for a moment while one is made or looked at. They
are only in the data folder, where the data are readable anyway, and `tidy` removes what an interruption left.
"""

import errno
import json
import logging
import lzma
import os
import re
import shutil
import sqlite3
import struct
import tempfile
import threading
import time
import uuid
import zipfile
import zlib
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path, PurePosixPath
from typing import IO, Any

from infinexa import __version__, brand
from infinexa.domain import files, ids, preferences
from infinexa.extensions import manifest
from infinexa.persistence import sealed
from infinexa.persistence.database import COPIES, FILE, MIGRATIONS, WAIT, Database
from infinexa.persistence.record_files import RecordFiles
from infinexa.persistence.runs import Runs
from infinexa.persistence.sealed import DAMAGED, BadBackup, WrongPassword

log = logging.getLogger(__name__)

FORMAT = f'{brand.IDENTIFIER}-backup/1'
_ANY_FORMAT = re.compile(rf'{re.escape(brand.IDENTIFIER)}-backup/\d{{1,8}}')
LARGEST = 2_000_000_000
# Unpacked. A small file can hold an endless one.
LARGEST_DATA = 8_000_000_000
LARGEST_NOTE = 1_000_000
MOST_FILES = 5_000
RESTORE, AGREED, PROBLEM = 'restore', 'agreed', 'problem.txt'
# A sealed file that was chosen and waits for its password.
HELD = f'restore{sealed.ENDING}'
# Backups that stay on this computer, and the list of those that this program made itself.
KEPT, _LIST = f'{COPIES}/made', 'made.json'
# What an entry in the list of kept ones needs.
_ENTRY = {'made': int | float, 'version': str, 'holds': dict, 'sealed': bool, 'sha256': str}
_KEPT_NAME = re.compile(rf'{re.escape(brand.IDENTIFIER)}-backup-\d{{8}}-\d{{6}}-[0-9a-f]{{8}}(\.zip|{re.escape(sealed.ENDING)})')
# Not whole yet, whatever the rest of the name says.
PART = '.part'
# The background process empties folders that begin with studio- when it starts, and `tidy` those of a backup.
WORK = 'studio-backup-'
# Left free on the drive beyond what is needed.
SPARE = 20_000_000
_LATEST = 32_503_680_000  # The year 3000. A computer cannot show every number as a date.
_ABOUT, _DATA = 'about.json', 'data.sqlite'
_EXTENSION = re.compile(r'extensions/([a-z][a-z0-9.-]{0,79})/(\d{1,4}\.\d{1,4}\.\d{1,4})/(extension\.json|README\.md)')
# What belongs to one computer or was agreed to on it. The addresses go as well: a key that is still in the vault must not be sent to
# an address that came with a file.
_LEFT_OUT = (
    'agent_port', 'files_starting', 'geometry', 'n8n_address', 'n8n_credentials', 'openai_address', 'ollama_address', 'ollama_window', 'provider', 'model',
    'paid_agreed',
    'extension_settings',
)  # fmt: skip
_COUNTED = {
    'apps': 'select count(*) from apps where removed is null', 'runs': 'select count(*) from runs', 'chats': 'select count(*) from conversations',
    'projects': 'select count(*) from projects where removed is null', 'records': 'select count(*) from records',
    'people': "select count(*) from users where id<>'owner'", 'extensions': 'select count(*) from extensions',
    'memories': 'select count(*) from memories', 'files': 'select count(*) from record_files',
}  # fmt: skip
# What a person has to know before they decide.
LEFT_OUT = (
    'Stored keys, sign-in passwords and the addresses of services are not in a backup. Enter them again afterwards.',
    'Automations stay switched off until you approve them again.',
    'Extensions are switched off. What belongs to one computer, such as running in the background, has to be set up again.',
)
# A new data folder has these: the owner, their workspace, and what the program notes about itself.
_ALWAYS_THERE = {'settings', 'audit', 'notices', 'suggestions', 'users', 'workspaces', 'members'}


_NONE = 'This file is damaged, or it is no backup.'
_NEWER = f'A newer version made this backup. Update {brand.NAME} first.'
# What the libraries say about a file that is not as it should be.
_BROKEN = (
    zipfile.BadZipFile, sqlite3.Error, zlib.error, lzma.LZMAError, struct.error, EOFError, KeyError, TypeError, ValueError, OverflowError, RecursionError,
    NotImplementedError, RuntimeError,
)  # fmt: skip


class NoRoom(ValueError):
    pass


class Busy(ValueError):
    pass


_turn = threading.RLock()


@contextmanager
def _alone() -> Iterator[None]:
    """Two at the same time would write into the same places."""
    if not _turn.acquire(blocking=False):
        raise Busy('Another backup is being made or read. Try it again when it is done.')
    try:
        yield
    finally:
        _turn.release()


def need_room(folder: Path, size: int) -> None:
    free = shutil.disk_usage(folder).free
    if free < size + SPARE:
        need = (size + SPARE) // 1_000_000 + 1
        raise NoRoom(f'There is not enough room on the drive of the data. {need:,} MB are needed and {free // 1_000_000:,} MB are free. Nothing was changed.')


@contextmanager
def enough_room() -> Iterator[None]:
    """A full drive is no damaged file, and its message must not name a path."""
    try:
        yield
    except (OSError, sqlite3.Error) as error:
        if getattr(error, 'errno', 0) == errno.ENOSPC or getattr(error, 'sqlite_errorcode', 0) == sqlite3.SQLITE_FULL:
            raise NoRoom('The drive is full. Nothing was changed. Make room and try it again.') from error
        raise


def _tables(c: sqlite3.Connection) -> list[str]:
    return [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]


def _columns(c: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in c.execute(f'pragma table_info("{table}")')]


# Making one.


@_alone()
def make(root: Path, target: Path, password: str | None = None) -> dict[str, Any]:
    """Write a backup of the data as they are now, sealed when there is a password. Others may go on working meanwhile.
    An empty password is refused and is not the same as none, so that nobody gets a readable file by mistake.

    It gets its name only after all of it was read back. Until then, and after any failure, there is nothing under this name that was not there before.
    """
    if password is not None:
        sealed.usable(password)
    work, part = root / 'work', target.with_name(target.name + PART)
    work.mkdir(mode=0o700, exist_ok=True)
    with enough_room(), tempfile.TemporaryDirectory(prefix=WORK, dir=work, ignore_cleanup_errors=True) as folder:
        data = Path(folder) / _DATA
        about, versions = _copy(root, data)
        try:
            with part.open('wb') as out:
                if password is not None:
                    inside = sealed.Writer(out, password)
                    _pack(root, inside, about, data, versions)
                    inside.finish()
                else:
                    _pack(root, out, about, data, versions)
                out.flush()
                os.fsync(out.fileno())
            if part.stat().st_size > LARGEST or data.stat().st_size > LARGEST_DATA:
                raise ValueError('There are too many data for one backup. Delete old runs or chats first.')
            data.unlink()
            if _unpack(part, None, password or '')['id'] != about['id']:
                raise BadBackup(DAMAGED)
            part.replace(target)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
    return about


def _copy(root: Path, data: Path) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """The database without what belongs to this computer, and which extensions belong to it."""
    whole = data.with_name('whole.sqlite')
    with closing(sqlite3.connect(whole, isolation_level=None)) as c:
        with closing(sqlite3.connect(root / FILE, timeout=WAIT)) as now:
            need_room(data.parent, 2 * now.execute('pragma page_count').fetchone()[0] * now.execute('pragma page_size').fetchone()[0])
            now.backup(c)
        c.execute('pragma journal_mode=delete')
        c.execute('update users set password=null')
        c.executemany('delete from settings where name=?', [(n,) for n in _LEFT_OUT])
        about = {
            'format': FORMAT, 'id': uuid.uuid4().hex, 'made': time.time(), 'version': __version__, 'schema': len(MIGRATIONS),
            'holds': {name: c.execute(sql).fetchone()[0] for name, sql in _COUNTED.items()},
        }  # fmt: skip
        versions = [(r[0], v) for r in c.execute('select id,version,previous from extensions') for v in (r[1], *json.loads(r[2]))]
        # Deleted text stays in the file until it is written anew.
        c.execute('vacuum into ?', (str(data),))
    whole.unlink()
    with closing(sqlite3.connect(data)) as c:
        if c.execute('pragma integrity_check').fetchone()[0] != 'ok':
            raise ValueError('The data here are damaged, so this would be a backup that cannot be put back. None was made.')
    with data.open('rb') as file:
        about['sha256'] = _digest(file)
    return about, versions


def _pack(root: Path, out: Any, about: dict[str, Any], data: Path, versions: list[tuple[str, str]]) -> None:
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as pack:
        pack.writestr(_ABOUT, json.dumps(about, indent=1))
        pack.write(data, _DATA)
        for ident, version in versions:
            for name in ('extension.json', 'README.md'):
                if (path := root / 'extensions' / ident / version / name).is_file():
                    pack.write(path, f'extensions/{ident}/{version}/{name}')


def _digest(file: IO[bytes], write: Callable[[bytes], object] | None = None) -> str:
    """Of the whole file. Meanwhile it can be written somewhere, up to the size that is allowed."""
    made, size = sha256(), 0
    while part := file.read(1_000_000):
        size += len(part)
        if size > LARGEST_DATA:
            raise BadBackup('This backup is too large.')
        made.update(part)
        if write:
            write(part)
    return made.hexdigest()


# Those that stay on this computer. Only what is in the list, and still is what was written then, is ever removed by itself.


def _complete(entry: dict[str, Any]) -> bool:
    named = _KEPT_NAME.fullmatch(str(entry.get('name'))) and type(entry.get('size')) is int
    return bool(named) and all(isinstance(entry.get(k), kind) for k, kind in _ENTRY.items())


def _listed(root: Path) -> list[dict[str, Any]]:
    try:
        found = json.loads((root / KEPT / _LIST).read_text(encoding='utf-8'))
        # An entry that is not complete counts for nothing, and the others stay.
        return [e for e in found if isinstance(e, dict) and _complete(e)]
    except FileNotFoundError:
        return []
    except (ValueError, KeyError, TypeError):
        # Then nothing counts as made here, and nothing is removed. A list that only cannot be read at the moment is not written over: the error goes on.
        log.exception('The list of the backups cannot be read')
        return []


def _list(root: Path, entries: list[dict[str, Any]]) -> None:
    part = root / KEPT / (_LIST + PART)
    part.write_text(json.dumps(entries, indent=1), encoding='utf-8')
    part.replace(root / KEPT / _LIST)


def _present(root: Path, entry: dict[str, Any]) -> bool:
    path = root / KEPT / entry['name']
    return path.is_file() and not path.is_symlink() and path.stat().st_size == entry['size']


def kept(root: Path) -> list[dict[str, Any]]:
    """The newest first."""
    try:
        entries = _listed(root)
    except OSError:
        log.exception('The list of the backups cannot be read')
        return []
    return [{k: v for k, v in e.items() if k != 'sha256'} for e in reversed(entries) if _present(root, e)]


def keep(root: Path, password: str | None = None, newest: int = 0) -> dict[str, Any]:
    """Make one that stays here. Older ones beyond this number go afterwards. 0 keeps all."""
    with _alone(), enough_room():
        folder = root / KEPT
        try:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        except FileExistsError:
            raise ValueError('Backups cannot be kept here, because a file stands where their folder should be: backups/made in the data folder.') from None
        name = f'{brand.IDENTIFIER}-backup-{time.strftime("%Y%m%d-%H%M%S")}-{uuid.uuid4().hex[:8]}{".zip" if password is None else sealed.ENDING}'
        ready = folder / (name + PART)
        try:
            about = make(root, ready, password)
            with ready.open('rb') as file:
                digest = _digest(file)
            entry = {k: about[k] for k in ('made', 'version', 'holds')} | {'name': name, 'size': ready.stat().st_size, 'sealed': password is not None}
            # The list is first. A file that is not in it would never be shown or removed.
            _list(root, [*_listed(root), entry | {'sha256': digest}])
            ready.replace(folder / name)
        except BaseException:
            ready.unlink(missing_ok=True)
            raise
        return entry | {'removed': _fewer(root, newest)}


def _fewer(root: Path, newest: int) -> list[str]:
    entries = [e for e in _listed(root) if _present(root, e)]
    old, stay, removed = entries[:-newest] if newest > 0 else [], [], []
    for entry in old:
        path = root / KEPT / entry['name']
        try:
            with path.open('rb') as file:
                same = _digest(file) == entry['sha256']
            if same:
                path.unlink()
                removed.append(entry['name'])
        except OSError:
            log.exception('An old backup could not be removed')
            stay.append(entry)
    if old:
        _list(root, stay + entries[-newest:])
    return removed


def kept_file(root: Path, name: str) -> Path:
    """The name comes from outside, so only one that is in the list becomes a path."""
    if not any(e['name'] == name and _present(root, e) for e in _listed(root)):
        raise ValueError('This backup is no longer there.')
    return root / KEPT / name


def remove(root: Path, name: str) -> None:
    with _alone():
        try:
            kept_file(root, name).unlink()
        except PermissionError:
            raise ValueError('This backup is being used. Try it again in a moment.') from None
        _list(root, [e for e in _listed(root) if e['name'] != name])


def tidy(root: Path) -> None:
    """At the start of the program, when no backup can be going on: remove what an interruption left. Readable data of a sealed backup do not wait for long."""
    left = [f for f in (root / 'work').glob(f'{WORK}*') if not f.is_symlink() and not f.is_junction()]
    left += [f for f in (root / KEPT).glob(f'*{PART}') if _KEPT_NAME.fullmatch(f.name.removesuffix(PART).removesuffix(PART))]
    found = waiting(root)
    if not agreed(root) and (found.get('sealed') if found else not problem(root)):
        left.append(root / RESTORE)
    left.append(root / HELD)
    for path in left:
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)
        except OSError:
            log.exception('Something that a backup left could not be removed')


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


def locked(root: Path) -> dict[str, Any] | None:
    """The sealed file that waits for its password."""
    try:
        return {'size': (root / HELD).stat().st_size}
    except OSError:
        return None


def drop(root: Path) -> None:
    with _alone():
        shutil.rmtree(root / RESTORE, ignore_errors=True)
        (root / HELD).unlink(missing_ok=True)


def agree(root: Path) -> None:
    with _alone():
        if waiting(root) is None:
            raise ValueError('Choose the backup again.')
        if not empty(root / FILE):
            raise ValueError(NOT_EMPTY)
        (root / RESTORE / AGREED).touch()


NOT_EMPTY = 'There are already data here, and a backup never overwrites them. Put it back on a computer or into a data folder where nothing was made yet.'


def receive(root: Path, file: Path) -> dict[str, Any]:
    """A file that a person chose. A sealed one is taken away and waits for its password, so that it is sent only once."""
    if not sealed.is_sealed(file):
        return check(root, file) | {'locked': False}
    with _alone():
        if not empty(root / FILE):
            raise ValueError(NOT_EMPTY)
        sealed.check_head(file)
        drop(root)
        file.replace(root / HELD)
        return {'locked': True, 'size': (root / HELD).stat().st_size}


def unlock(root: Path, password: str) -> dict[str, Any]:
    """Look into the file that waits. After a wrong password it goes on waiting, and a damaged one is of no use."""
    with _alone():
        held = root / HELD
        if not held.is_file():
            raise ValueError('Choose the backup again.')
        try:
            about = check(root, held, password)
        except BadBackup:
            held.unlink()
            raise
        held.unlink()
        return about | {'locked': False}


def check(root: Path, file: Path, password: str = '') -> dict[str, Any]:
    """Read a backup completely and keep what can be used of it. Nothing of it counts before `apply`."""
    with _alone():
        if not empty(root / FILE):
            raise ValueError(NOT_EMPTY)
        place = root / RESTORE
        shutil.rmtree(place, ignore_errors=True)
        place.mkdir(mode=0o700, parents=True)
        try:
            with enough_room():
                about = _unpack(file, place, password)
                about['off'] = _rebuild(place / _DATA, place / FILE, about, place)
                (place / _DATA).unlink()
                with closing(sqlite3.connect(place / FILE)) as c:
                    # Counted here and not taken from the file.
                    about['holds'] = {name: c.execute(sql).fetchone()[0] for name, sql in _COUNTED.items()}
                about |= {'size': file.stat().st_size, 'sealed': sealed.is_sealed(file), 'left_out': LEFT_OUT}
                (place / _ABOUT).write_text(json.dumps(about), encoding='utf-8')
        except BaseException as error:
            shutil.rmtree(place, ignore_errors=True)
            if isinstance(error, _BROKEN) and not isinstance(error, (BadBackup, WrongPassword, NoRoom, sealed.Unavailable)):
                # Only its kind. The text of such an error can hold a part of the file.
                log.warning('A backup could not be read: %s', type(error).__name__)
                raise BadBackup(_NONE) from error
            raise
        return about


@contextmanager
def _opened(file: Path, password: str) -> Iterator[zipfile.ZipFile]:
    if sealed.is_sealed(file):
        with sealed.opened(file, password) as inside, zipfile.ZipFile(inside) as pack:
            yield pack
    else:
        with zipfile.ZipFile(file) as pack:
            yield pack


def _unpack(file: Path, place: Path | None, password: str = '') -> dict[str, Any]:
    """Read all of it, and put it into this folder. Without one it is only looked whether it is whole."""
    with _opened(file, password) as pack:
        names = pack.namelist()
        if _ABOUT not in names:
            raise BadBackup(f'This is no backup of {brand.NAME}.')
        with pack.open(_ABOUT) as note:
            try:
                about = json.loads(note.read(LARGEST_NOTE))
            except ValueError:
                raise BadBackup(_NONE) from None
        if not isinstance(about, dict) or about.get('format') != FORMAT:
            newer = isinstance(about, dict) and _ANY_FORMAT.fullmatch(str(about.get('format')))
            raise BadBackup(_NEWER if newer else f'This is no backup of {brand.NAME}.')
        if len(names) > MOST_FILES or len(set(names)) != len(names) or _DATA not in names:
            raise BadBackup(_NONE)
        schema, made, ident = about.get('schema'), about.get('made'), about.get('id')
        if not isinstance(schema, int) or not isinstance(made, (int, float)) or not 0 <= made < _LATEST or not re.fullmatch('[0-9a-f]{32}', str(ident)):
            raise BadBackup(_NONE)
        if schema > len(MIGRATIONS):
            raise BadBackup(_NEWER)
        for name in names:
            if name in (_ABOUT, _DATA):
                continue
            if not _EXTENSION.fullmatch(name):
                raise BadBackup('This backup holds a file that does not belong there.')
            with pack.open(name) as inside:
                data = inside.read(LARGEST_NOTE + 1)
            if len(data) > LARGEST_NOTE:
                raise BadBackup('This backup holds a file that is too large.')
            if place:
                target = place.joinpath(*PurePosixPath(name).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        if place:
            # The file, the database that is made from it, and what is written while that is converted.
            need_room(place, 3 * min(pack.getinfo(_DATA).file_size, LARGEST_DATA))
        with pack.open(_DATA) as inside:
            if place:
                with (place / _DATA).open('wb') as out:
                    digest = _digest(inside, out.write)
            else:
                digest = _digest(inside)
        if digest != about.get('sha256'):
            raise BadBackup(DAMAGED)
    return {k: about[k] for k in ('id', 'made', 'schema')} | {'version': str(about.get('version', ''))[:20]}


def _rebuild(source: Path, target: Path, about: dict[str, Any], place: Path) -> dict[str, int]:
    """A database of our own with the rows of the file. Triggers, views and conditions that somebody put into the file stay behind.
    Gives what was on before."""
    schema = about['schema']
    with closing(sqlite3.connect(f'{source.as_uri()}?mode=ro&immutable=1', uri=True)) as old, closing(sqlite3.connect(target, isolation_level=None)) as new:
        old.execute('pragma trusted_schema=off')
        old.execute('pragma cell_size_check=on')
        if old.execute('pragma user_version').fetchone()[0] != schema or schema < 1:
            raise BadBackup(_NONE)
        if old.execute("select 1 from sqlite_master where type not in ('table','index') or sql like 'create virtual%'").fetchone():
            raise BadBackup('This backup holds something that does not belong there.')
        if old.execute('pragma integrity_check').fetchone()[0] != 'ok':
            raise BadBackup(DAMAGED)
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
        _fitting_ids(new)
        if new.execute('pragma foreign_key_check').fetchone():
            raise BadBackup('This backup is not complete.')
        if 'record_files' in _tables(new):
            _fitting_files(new)
        new.execute('commit')
    # From here on it is converted like the data of any earlier version.
    made = Database(target)
    made._open.close()
    off = _disarm(target, place)
    runs = Runs(made)
    for run in runs.open():
        runs.finish(run.id)
    with closing(sqlite3.connect(target, isolation_level=None)) as c:
        c.execute('pragma journal_mode=delete')
        if not c.execute("select 1 from members where user='owner' and role='owner'").fetchone():
            raise BadBackup('This backup is not complete.')
    shutil.rmtree(place / COPIES, ignore_errors=True)
    return off


def _fitting_ids(c: sqlite3.Connection) -> None:
    """Every id of a backup has the form of its table. Ids go into addresses and paths, so one that is not as the program makes it is refused."""
    there = set(_tables(c))
    for table in ids.OWN_IDS:
        if table in there and any(not ids.is_id_of(table, i) for (i,) in c.execute(f'select id from "{table}"')):
            raise BadBackup('This backup holds an entry that is not as this program makes it.')
    for table, column in ids.HELD_IDS:
        if (
            table in there
            and column in _columns(c, table)
            and any(i is not None and not (ids.is_ident(i) or i in ids.FIXED.values()) for (i,) in c.execute(f'select "{column}" from "{table}"'))
        ):
            raise BadBackup('This backup holds an entry that is not as this program makes it.')


def _fitting_files(c: sqlite3.Connection) -> None:
    """The files of a backup are held to the same limits and kinds as one that a person adds."""
    refused = BadBackup('This backup holds a file of a record that does not belong there or is not allowed.')
    wrong = f"""select 1 from record_files f left join records r on r.id=f.record and r.app=f.app
        where r.id is null or r.removed is not null or typeof(f.content)<>'blob' or typeof(f.name)<>'text' or typeof(f.size)<>'integer'
            or f.size<>length(f.content) or f.size>{files.LARGEST} or length(f.name)>{5 * files.LONGEST_NAME}"""
    many = f'select 1 from record_files group by record having count(*)>{files.MOST_PER_RECORD}'
    if c.execute(wrong).fetchone() or c.execute(many).fetchone() or RecordFiles.total(c) > files.MOST_IN_ALL:
        raise refused
    for ident, record, name, content in c.execute('select id,record,name,content from record_files'):
        try:
            if not (ids.is_ident(ident) and ids.is_ident(record)) or files.name_of(name) != name:
                raise refused
            files.check(name, content)
        except ValueError:
            raise refused from None


def _rows(c: sqlite3.Connection, sql: str) -> Iterator[tuple]:
    yield from c.execute(sql)


_ON = {
    'automations': 'select count(*) from workflows where active<>0 and removed is null',
    'approvals': 'select count(distinct workflow) from approvals where revoked is null',
    'extensions': 'select count(*) from extensions where enabled<>0',
}


def _disarm(target: Path, place: Path) -> dict[str, int]:
    """Nothing starts by itself or counts as agreed to only because a file says so. Gives how many of each were on."""
    now = time.time()
    with closing(sqlite3.connect(target, isolation_level=None)) as c:
        c.execute('begin immediate')
        on = {name: c.execute(sql).fetchone()[0] for name, sql in _ON.items()}
        c.execute('update approvals set revoked=? where revoked is null', (now,))
        c.execute('update workflows set active=0')
        c.execute('delete from watching')
        for (stored,) in c.execute("select value from settings where name='preferences'").fetchall():
            c.execute("update settings set value=? where name='preferences'", (json.dumps(preferences.fitting(json.loads(stored))),))
        # A workflow in n8n belongs to the computer that made it.
        c.execute('delete from engine_links')
        # What a run holds about this computer is not true on another one, and a path or an address from outside is never followed:
        # the program of n8n of the run, and the files that it made.
        # Such a run cannot be gone on from, because what it made is not known any more: the plan says so.
        held = {r for (r,) in c.execute("select id from runs where files<>'[]' union select run from run_steps where files<>'[]'")}
        if 'run_rows' in _tables(c):
            held |= {r for (r,) in c.execute("select run from run_rows where files<>'[]'")}
            c.execute("update run_rows set files='[]'")
        c.execute("update runs set external=null, files='[]'")
        c.execute("update run_steps set files='[]'")
        before = c.execute("select value from settings where name='runs_without_files'").fetchone()
        held |= {r for r in json.loads(before[0]) if isinstance(r, str)} if before else set()
        c.execute("insert or replace into settings values('runs_without_files',?)", (json.dumps(sorted(held)),))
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
    return on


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
            # Two copies of the data, and a third while SQLite writes.
            need_room(root, 3 * (place / FILE).stat().st_size)
            if (place / 'extensions').is_dir():
                # Nothing is installed here, so what is left in this folder belongs to nothing.
                shutil.rmtree(root / 'extensions', ignore_errors=True)
                shutil.copytree(place / 'extensions', root / 'extensions')
            when = time.strftime('%d %b %Y %H:%M', time.localtime(about['made']))
            with enough_room(), closing(sqlite3.connect(root / FILE, timeout=WAIT)) as now, closing(sqlite3.connect(place / FILE)) as back:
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
    place, found = root / RESTORE, waiting(root)
    if found and found.get('sealed'):
        # They would lie there readable. The file is opened again with its password.
        shutil.rmtree(place, ignore_errors=True)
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
