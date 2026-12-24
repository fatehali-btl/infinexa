"""Steps that read, copy and sort files."""

import errno
import fnmatch
import os
import re
import shutil
import stat
import time
from contextlib import suppress
from datetime import datetime
from pathlib import Path

from autopilot_next.agent.operations.base import Field, Step


def walk_files(root):
    with os.scandir(root) as entries:
        for entry in entries:
            path = Path(entry.path)
            yield path
            if not path.is_symlink() and not path.is_junction() and path.is_dir():
                yield from walk_files(path)


def folder_size(task, root):
    """Total bytes of the regular files under root, and how many entries could not be read.

    Links and junctions are never followed, so a loop cannot make the walk run forever.
    An unreadable entry is counted instead of aborting the step, and the caller reports
    the count so a partial total is never presented as complete.
    """
    total = missed = 0
    stack = [Path(root)]
    while stack:
        task.check()
        try:
            with os.scandir(stack.pop()) as entries:
                children = list(entries)
        except OSError:
            missed += 1
            continue
        for entry in children:
            path = Path(entry.path)
            if path.is_symlink() or path.is_junction():
                continue
            try:
                if entry.is_dir():
                    stack.append(path)
                elif entry.is_file():
                    total += entry.stat().st_size
            except OSError:
                missed += 1
    return total, missed


# What Windows answers when a drive has no room left.
FULL = (39, 112)


def many(n, word):
    return f'{n:,} {word}' + ('' if n == 1 else 's')


def amount(size):
    """A file size that is never shown as 0.0 MB while there is something in the file."""
    return f'{size / 1e6:,.1f} MB' if size >= 1e6 else f'{size / 1e3:,.1f} KB' if size >= 1e3 else many(size, 'byte')


def left_out(task, links):
    """Windows keeps links such as My Music in Documents. They lead elsewhere, so they are named and never followed."""
    if links:
        task.log(f'{many(len(links), "link")} to other places left out: {", ".join(links[:3])}' + (' and more' if len(links) > 3 else ''))


def each_file(task, paths, use):
    """Call use for every file and log its note. Links are left out instead of followed."""
    count = 0
    links = []
    task.output = []
    for p in paths:
        task.check()
        if p.is_symlink() or p.is_junction():
            links.append(p.name)
            continue
        note = use(p)
        if not p.is_file() and note is None:
            continue
        count += 1
        task.output.append(p)
        if count <= 25:
            task.log(p.name + (note or ''))
    task.file_count = count
    left_out(task, links)
    task.log(many(count, 'file'))


def list_files(task, a, dry):
    each_file(task, task.folder.iterdir(), lambda p: None)


def any_length(path):
    """The same path in the form that Windows accepts beyond 260 characters."""
    text = str(path)
    if os.name != 'nt' or text.startswith('\\\\?\\') or not path.is_absolute():
        return path
    return Path('\\\\?\\UNC\\' + text[2:] if text.startswith('\\\\') else '\\\\?\\' + text)


def new_copy(parent, name, dry):
    """A new folder for one copy, named after its source and the local time so that a person can find it."""
    name = f'{name} {datetime.now():%Y-%m-%d %H-%M-%S}'
    n = 1
    while True:
        dest = parent / (name if n == 1 else f'{name} ({n})')
        try:
            if not dry:
                dest.mkdir()
            if not dry or not dest.exists():
                return dest
        except FileExistsError:
            pass
        n += 1


def copy_complete(task, p, q):
    """Copy one file. A half written copy never stays behind, because it would look like a good one."""
    created = done = False
    try:
        with p.open('rb') as src, q.open('xb') as dst:
            created = True
            while chunk := src.read(1024 * 1024):
                task.check()
                dst.write(chunk)
        done = True
    finally:
        if created and not done:
            with suppress(OSError):
                q.unlink()
    # The contents are safe. Some drives cannot keep dates and attributes.
    with suppress(OSError):
        shutil.copystat(p, q)


def destination_problem(error, dest, dry):
    """Why every other file would fail as well, or '' when the problem is this file alone."""
    if error.errno in (errno.ENOSPC, getattr(errno, 'EDQUOT', None)) or getattr(error, 'winerror', None) in FULL:
        return 'The destination is full.'
    return '' if dry or dest.is_dir() else 'The destination is no longer there.'


def in_order(folder):
    """What is in a folder, by name, or None when it cannot be opened."""
    try:
        with os.scandir(folder) as entries:
            return sorted(entries, key=lambda e: e.name.casefold())
    except OSError:
        return None


def sum_up(task, count, links, failed, dry):
    """Say what was copied and what was not. Raises when something is missing from the copy."""
    task.file_count = count
    left_out(task, links)
    if count > 25:
        task.log(f'{count - 25:,} more not listed.')
    task.log(many(count, 'file') + (' would be copied' if dry else ' copied'))
    if not failed:
        return
    more = f' and {len(failed) - 5:,} more' if len(failed) > 5 else ''
    raise ValueError(
        f'Not copied: {", ".join(failed[:5])}{more}. Another program may be using them, or your account may not open them. Everything else is in the new copy.'
    )


def backup(task, a, dry):
    """Copy everything that can be read. One locked file must not cost the user the rest of the copy."""
    root = task.folder
    parent = Path(a['destination'])
    dest = new_copy(parent, root.name or root.drive.strip(':\\/') or 'Drive', dry)
    task.log(('New copy: ' if not dry else 'Would copy to: ') + str(dest))
    task.made = dest
    # A copy lies deeper than its source, so a long path can become too long only there.
    root, dest = any_length(root), any_length(dest)
    count, links, failed, stack = 0, [], [], [root]
    while stack:
        folder = stack.pop()
        task.check()
        children = in_order(folder)
        if children is None:
            if folder == root:
                raise ValueError('The folder to copy cannot be opened. Nothing was copied.')
            failed.append(folder)
            continue
        for entry in children:
            task.check()
            p = Path(entry.path)
            q = dest / p.relative_to(root)
            try:
                if p.is_symlink() or p.is_junction():
                    links.append(str(p.relative_to(root)))
                elif entry.is_dir():
                    if not dry:
                        q.mkdir()
                    stack.append(p)
                elif entry.is_file():
                    if not dry:
                        copy_complete(task, p, q)
                    count += 1
                    if count <= 25:
                        task.log(str(p.relative_to(root)))
            except TimeoutError:
                raise
            except OSError as ex:
                if reason := destination_problem(ex, dest, dry):
                    raise ValueError(f'{reason} {many(count, "file")} copied, so this copy is not complete.') from None
                failed.append(p)
    sum_up(task, count, links, [str(p.relative_to(root)) for p in failed], dry)


def check_backup(a, folder, check_resources):
    dest = Path(a['destination'])
    if not dest.is_absolute() or (check_resources and (not dest.is_dir() or dest.resolve().is_relative_to(folder.resolve()))):
        raise ValueError('Select an existing destination outside the source.')


def organise(task, a, dry):
    root = task.folder

    def move(p):
        if not p.is_file():
            return None
        ext = p.suffix[1:].lower()
        group = ext if re.fullmatch('[a-z0-9]{1,12}', ext) else 'other'
        q = root / group / p.name
        if q.parent.is_symlink() or q.parent.is_junction() or q.exists():
            raise ValueError('Cannot safely move ' + p.name + '. Check for duplicates or links.')
        if not dry:
            q.parent.mkdir(exist_ok=True)
            if os.name == 'nt':
                p.rename(q)
            else:
                os.link(p, q)
                p.unlink()
        # The file has moved, so the note is what tells each_file to count it.
        return ' → ' + group

    each_file(task, root.iterdir(), move)


def folder_sizes(task, a, dry):
    threshold = a['minimumGB'] * 1e9
    found = unreadable = 0
    for p in sorted(task.folder.iterdir()):
        task.check()
        if p.is_symlink() or p.is_junction() or not p.is_dir():
            continue
        size, missed = folder_size(task, p)
        unreadable += missed
        if size >= threshold:
            found += 1
            if found <= 200:
                task.log(f'{p.name}  {size / 1e9:.2f} GB')
    if found > 200:
        task.log(f'{found - 200} more not listed. Raise the minimum size to narrow the list.')
    task.log(f'{many(found, "subfolder")} of at least {a["minimumGB"]} GB')
    if unreadable:
        task.log(f'{unreadable} entries could not be read. The totals above are a lower bound.')


SCOPES = ('This folder', 'Include subfolders')


def hidden(entry, info):
    flags = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM
    return entry.name.startswith('.') or bool(getattr(info, 'st_file_attributes', 0) & flags)


def find_files(task, a, dry):
    """Find files without changing them. Links and hidden entries are left out."""
    found, unreadable, stack = [], 0, [task.folder]
    while stack:
        task.check()
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                children = list(entries)
        except OSError:
            if folder == task.folder:
                raise
            unreadable += 1
            continue
        for entry in children:
            path = Path(entry.path)
            try:
                info = entry.stat(follow_symlinks=False)
                if path.is_symlink() or path.is_junction() or hidden(entry, info):
                    continue
                if entry.is_dir():
                    if a['scope'] == SCOPES[1]:
                        stack.append(path)
                elif stat.S_ISREG(info.st_mode) and info.st_size >= a['minimumMB'] * 1e6 and fnmatch.fnmatch(entry.name, a['pattern']):
                    found.append((info.st_size, path))
            except OSError:
                unreadable += 1
    found.sort(key=lambda item: (-item[0], str(item[1])))
    task.data['files'] = len(found)
    for size, path in found[:25]:
        task.log(f'{path.relative_to(task.folder)}  {amount(size)}')
    if len(found) > 25:
        task.log(f'{len(found) - 25} more not listed.')
    if unreadable:
        task.log(f'{unreadable} entries could not be read and are not included.')
    task.output = [path for _, path in found]
    task.file_count = len(found)
    task.log(many(len(found), 'file'))


def check_find(a, folder, check_resources):
    if not a['pattern'].strip() or any(s in a['pattern'] for s in ('/', '\\', '\x00')):
        raise ValueError('Enter a filename pattern, for example *.pdf.')
    if a['scope'] not in SCOPES:
        raise ValueError('Choose whether to include subfolders.')


def incoming(task):
    """The files given to this step. Check them again, because they may have changed since."""
    for p in task.files:
        task.check()
        # Files picked by hand have no common folder. They must still be where they were when they were found.
        inside = p.resolve().is_relative_to(task.files_root) if task.files_root else p.resolve() == p
        if p.is_symlink() or p.is_junction() or not p.is_file() or not inside:
            raise ValueError(f'{p.name} has changed or is no longer there. This step did not start.')
    return list(task.files)


def selected_files(task, a, dry):
    """Hand the chosen files, and the files in the chosen folders, to later steps. Changes nothing."""
    missing = [Path(p).name or p for p in a['paths'] if not Path(p).exists()]
    if missing:
        raise ValueError(
            'No longer there: '
            + ', '.join(missing[:5])
            + (f' and {len(missing) - 5} more' if len(missing) > 5 else '')
            + '. Choose the files again, or bring them back.'
        )

    def found():
        for name in a['paths']:
            path = Path(name).resolve()
            if path.is_dir():
                yield from (p for p in (walk_files(path) if a['scope'] == SCOPES[1] else path.iterdir()) if p.is_file())
            else:
                yield path

    each_file(task, dict.fromkeys(found()), lambda p: None)


def counted(paths):
    names = ', '.join(Path(p).name or p for p in paths[:3])
    return names + (f' and {len(paths) - 3} more' if len(paths) > 3 else '') or 'Nothing chosen yet'


def check_selected(a, folder, check_resources):
    paths = a['paths']
    if not isinstance(paths, list) or len(paths) > 2000 or not all(isinstance(p, str) and Path(p).is_absolute() for p in paths):
        raise ValueError('Choose up to 2,000 files and folders.')
    if not paths:
        raise ValueError('Choose the files and folders to work on.')
    if len({os.path.normcase(p) for p in paths}) != len(paths):
        raise ValueError('A file or folder was chosen twice.')
    if a['scope'] not in SCOPES:
        raise ValueError('Choose whether to include subfolders.')
    if check_resources:
        missing = [Path(p).name or p for p in paths if not Path(p).exists()]
        if missing:
            raise ValueError('Not found: ' + ', '.join(missing[:5]) + '. Choose the files again.')


def move_file(task, p, q):
    """Move one file without ever replacing another. The original goes only after a complete copy."""
    try:
        if os.name == 'nt':
            p.rename(q)
        else:
            os.link(p, q)
            p.unlink()
        return
    except OSError as ex:
        if ex.errno != errno.EXDEV and getattr(ex, 'winerror', None) != 17:
            raise
    # Another drive. Copy, check, then remove the original.
    before = p.stat()
    created = False
    try:
        with p.open('rb') as src, q.open('xb') as dst:
            created = True
            while chunk := src.read(1024 * 1024):
                task.check()
                dst.write(chunk)
            dst.flush()
            os.fsync(dst.fileno())
        after = p.stat()
        if (after.st_size, after.st_mtime_ns) != (
            before.st_size,
            before.st_mtime_ns,
        ) or q.stat().st_size != before.st_size:
            raise ValueError(p.name + ' changed while it was copied. The original was kept.')
        shutil.copystat(p, q)
        p.unlink()
    except BaseException:
        if created and p.exists():
            q.chmod(stat.S_IWRITE | stat.S_IREAD)
            q.unlink()
        raise


def move_files(task, a, dry):
    if task.files is None:
        if not dry:
            raise ValueError('This step needs files from an earlier step or a file event.')
        task.log('The files are known only when the automation runs.')
        return
    target = task.folder.resolve()
    pairs, names, there = [], set(), 0
    for p in incoming(task):
        if p.parent.resolve().is_relative_to(target):
            there += 1
            continue
        q = task.folder / p.name
        if p.name.casefold() in names or os.path.lexists(q):
            raise ValueError(f'{p.name} is already in the destination, or two files share this name. Nothing was moved.')
        names.add(p.name.casefold())
        pairs.append((p, q))
    task.output = []
    try:
        for p, q in pairs:
            task.check()
            if not dry:
                move_file(task, p, q)
            task.output.append(p if dry else q)
            if len(task.output) <= 25:
                task.log(p.name)
    finally:
        # Also after an error, so the log says how far it got.
        if there:
            task.log(f'{there} files were already in this folder.')
        task.file_count = len(task.output)
        task.log(f'{len(task.output)} of {len(pairs)} files {"would move" if dry else "moved"}')


def free_name(folder, name):
    """The name itself, or name (2), name (3) and so on while it is taken."""
    path = folder / name
    n = 1
    while os.path.lexists(path):
        n += 1
        path = folder / f'{Path(name).stem} ({n}){Path(name).suffix}'
    return path


def copied_before(task, p, folder):
    """The file in folder that already has this name, or its numbered form, and exactly this content."""
    size = p.stat().st_size
    n = 1
    q = folder / p.name
    while os.path.lexists(q):
        if q.is_file() and not q.is_symlink() and q.stat().st_size == size:
            with p.open('rb') as one, q.open('rb') as two:
                while (chunk := one.read(1024 * 1024)) == two.read(1024 * 1024):
                    task.check()
                    if not chunk:
                        return q
        n += 1
        q = folder / f'{p.stem} ({n}){p.suffix}'
    return None


def copy_files(task, a, dry):
    """Copy the received files. A copy appears under its name only once it is complete."""
    if task.files is None:
        if not dry:
            raise ValueError('This step needs files from an earlier step or a file event.')
        task.log('The files are known only when the automation runs.')
        return
    task.output, there = [], 0
    try:
        for p in incoming(task):
            info = p.stat()
            q = copied_before(task, p, task.folder)
            if q:
                there += 1
                task.output.append(q)
                continue
            if not dry:
                part = task.folder / f'.studio-{time.time_ns()}.part'
                try:
                    with p.open('rb') as src, part.open('xb') as dst:
                        while chunk := src.read(1024 * 1024):
                            task.check()
                            dst.write(chunk)
                    shutil.copystat(p, part)
                    after = p.stat()
                    if (after.st_size, after.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
                        raise ValueError(p.name + ' changed while it was copied. Try again once it is complete.')
                    q = free_name(task.folder, p.name)
                    move_file(task, part, q)
                finally:
                    if part.exists():
                        part.chmod(stat.S_IWRITE | stat.S_IREAD)
                        part.unlink()
            task.output.append(p if dry else q)
            if len(task.output) <= 25:
                task.log(p.name + (f' → {q.name}' if q is not None and q.name != p.name else ''))
    finally:
        if there:
            task.log(f'{there} files were already copied before.')
        task.file_count = len(task.output)
        task.log(f'{len(task.output) - there} of {len(task.files)} files {"would be copied" if dry else "copied"}')


BACKUP = Step(
    'Backup',
    'cloud',
    'Files',
    'Copy a folder. Every copy gets its own folder with the date and time.',
    'Source and destination folders',
    'Reads the folder with its subfolders and writes a new copy.',
    backup,
    fields=(Field('destination', 'Backup destination', 'path'),),
    check=check_backup,
    summary=lambda a: a['destination'],
)

ORGANISE = Step(
    'Organise',
    'tray',
    'Files',
    'Group files by extension.',
    'Folder to organise',
    'Move files into extension folders. Existing files are never replaced.',
    organise,
    target='Group by extension',
    sensitive=True,
)

LIST_FILES = Step(
    'List files',
    'list',
    'Files',
    'Create an inventory of a folder.',
    'Folder to inspect',
    'Read filenames in this folder.',
    list_files,
    target='Folder contents',
    read_only=True,
    gives_files=True,
)

FIND_FILES = Step(
    'Find files',
    'search',
    'Files',
    'Find files by name and size for a later step.',
    'Folder, name pattern and minimum size',
    'Read file names and sizes in this folder, and below it if you include subfolders.',
    find_files,
    fields=(
        Field('pattern', 'File pattern', 'pattern', '*', 'optional'),
        Field('minimumMB', 'Minimum file size (MB)', 'size', 0, 'optional'),
        Field('scope', 'Search in', 'choice', SCOPES[0], 'optional', SCOPES),
    ),
    check=check_find,
    read_only=True,
    gives_files=True,
    summary=lambda a: a['pattern'] + (f' of at least {a["minimumMB"]} MB' if a['minimumMB'] else '') + (', with subfolders' if a['scope'] == SCOPES[1] else ''),
)

MOVE_FILES = Step(
    'Move files',
    'export',
    'Files',
    'Move the files found by an earlier step.',
    'Destination folder, and an earlier step or file event that supplies the files',
    'Move the files it receives into this folder. Existing files are never replaced.',
    move_files,
    target='Move into this folder',
    folder_label='Destination folder',
    sensitive=True,
    gives_files=True,
    takes_files='required',
)

SELECTED_FILES = Step(
    'Selected files',
    'file',
    'Files',
    'Work with files and folders that you pick.',
    'Any number of files and folders',
    'Read the names of the chosen files and of the files in the chosen folders.',
    selected_files,
    fields=(
        Field('paths', 'Files and folders', 'files', []),
        Field('scope', 'In chosen folders', 'choice', SCOPES[0], 'optional', SCOPES),
    ),
    check=check_selected,
    summary=lambda a: counted(a['paths']),
    read_only=True,
    gives_files=True,
    shares_folder=True,
    at_home=True,
)


COPY_FILES = Step(
    'Copy files',
    'files',
    'Files',
    'Copy the files found by an earlier step or a file event.',
    'Destination folder, and an earlier step or file event that supplies the files',
    'Copy the files it receives into this folder. Existing files are never replaced. A second file with the same name gets a number.',
    copy_files,
    target='Copy into this folder',
    folder_label='Destination folder',
    gives_files=True,
    takes_files='required',
)

FOLDER_SIZES = Step(
    'Folder sizes',
    'chart',
    'Files',
    'List subfolders at or above a size.',
    'Folder and minimum size in GB',
    'Read file sizes in this folder and every subfolder below it.',
    folder_sizes,
    fields=(Field('minimumGB', 'Minimum folder size (GB)', 'size', 2, 'optional'),),
    summary=lambda a: f'Subfolders of at least {a["minimumGB"]} GB',
    read_only=True,
)
