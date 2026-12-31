"""Several tasks at the same time, each in a worktree of its own: python scripts/parallel.py <command>

new <ID>          a branch and a worktree beside the project, in <project>-Worktrees/<ID>, with the dependencies linked
board             who has which task, how far it is, its reviews, times and what the computer has free
report            how long tasks took, side by side and one after the other, from what was recorded
release <ID>      free a task whose session is gone for good. Its worktree and files stay
remove <ID>       take a worktree away once its work is on main
integrate <ID>    in the worktree of the task: bring it onto main, check again if main moved, and push. A bundle goes as a whole

What all worktrees share lies in the folder of Git that they have in common: who has which task, the next free numbers and the
locks. Each worktree has its own files, gate, review marks, test data and pictures, so no task can pass on another one's evidence.

The scripts note there what happened to a task and how long it took: names, numbers and times only, never a text, path or value.
"""

import contextlib
import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import IO, TypedDict

import budget
import rules

# Too large to install again for each task. A task never installs into them; tools keep small caches there.
LINKS = ('.venv', 'web/node_modules', '.runtime')
BACKLOG = 'docs/sdlc/BACKLOG.md'
# What Git ignores and a run makes again. Anything else that is ignored may exist only in the worktree.
THROWAWAY = {'.work', '.venv', '.runtime', 'node_modules', 'build', 'dist', '__pycache__', '.pytest_cache', '.ruff_cache', '.coverage', 'screenshots'}
# Full checks take turns (the lock “heavy”), so a task mostly waits for a model. The memory of each kind is in scripts/budget.py.
GB_FREE_DISK = 5
# All that a record can hold: these events, these numbers, and these names of checks and locks. Anything else is left out.
EVENTS = {'claim', 'start', 'part', 'wait', 'check', 'done', 'integrate', 'block', 'release'}
NUMBERS = {'seconds', 'passed', 'free_gb', 'files', 'main', 'bundle'}
NAMES = {
    'style', 'format', 'types', 'rules', 'team', 'tasks', 'catalogue', 'web types', 'web style', 'web units', 'web build', 'unit', 'integration',
    'tests', 'browser', 'live n8n', 'build', 'install', 'window', 'lifecycle', 'speed', 'heavy', 'state',
}  # fmt: skip


class Claim(TypedDict):
    where: str
    paths: list[str]
    at: float


def main_checkout() -> Path:
    found = rules.git('rev-parse', '--git-common-dir')[0].strip()
    return (rules.ROOT / found).resolve().parent


def shared() -> Path:
    """The folder that every worktree sees."""
    folder = main_checkout() / '.git' / 'infinexa'
    folder.mkdir(exist_ok=True)
    return folder


if sys.platform == 'win32':
    import msvcrt

    def _take(handle: IO[bytes]) -> bool:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True

    def _give(handle: IO[bytes]) -> None:
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _take(handle: IO[bytes]) -> bool:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        return True

    def _give(handle: IO[bytes]) -> None:
        fcntl.flock(handle, fcntl.LOCK_UN)


@contextlib.contextmanager
def locked(name: str, wait: bool = True) -> Iterator[None]:
    """One at a time, across all worktrees. The lock belongs to the process, so a session that ends in the middle holds nothing."""
    with (shared() / f'{name}.lock').open('a+b') as handle:
        told, begun = False, time.monotonic()
        while not _take(handle):
            if not wait:
                raise ValueError(f'Another worktree runs “{name}” now.')
            # Records are written by many at once, and none of them is worth a word or a long wait.
            if not told and name != 'events':
                print(f'Waiting: another worktree runs “{name}” now.', flush=True)
                told = True
            time.sleep(0.05 if name == 'events' else 2)
        # A moment is not waiting: the board takes a lock that briefly to see whether it is free.
        if told and (seconds := time.monotonic() - begun) > 3:
            note(mine(), 'wait', name=name, seconds=round(seconds, 1))
        try:
            yield
        finally:
            _give(handle)


def _patient[T](do: Callable[[], T]) -> T:
    """Windows refuses for a moment while another process replaces the file or reads it."""
    for _ in range(40):
        try:
            return do()
        except PermissionError:
            time.sleep(0.05)
    return do()


def _load(name: str) -> dict:
    path = shared() / f'{name}.json'
    try:
        return json.loads(_patient(lambda: path.read_text(encoding='utf-8')))
    except FileNotFoundError:
        return {}
    except ValueError:
        # Taking it for empty would give away what others hold.
        raise ValueError(f'{path} cannot be read, so nobody knows who holds what. Ask the owner to look at it.') from None


def _save(name: str, value: dict) -> None:
    path = shared() / f'{name}.json'
    fresh = path.with_suffix('.new')
    fresh.write_text(json.dumps(value, indent=1), encoding='utf-8')
    _patient(lambda: fresh.replace(path))


def claims() -> dict[str, Claim]:
    return _load('claims')


def mine() -> str:
    """The task that this worktree holds, or ''."""
    with contextlib.suppress(Exception):
        return next((task for task, one in claims().items() if one['where'] == str(rules.ROOT)), '')
    return ''


def note(task: str, event: str, **facts: float | str) -> None:
    """What happened to a task and when, for the board and the report. Only what EVENTS, NUMBERS and NAMES list gets in, so that a record
    holds no text, path or secret. A record that cannot be written never stops the work."""
    if event not in EVENTS or not re.fullmatch(r'(TASK|BUG)-\d{3,}', task):
        return
    kept = {k: v for k, v in facts.items() if (k in NUMBERS and isinstance(v, int | float)) or (k == 'name' and v in NAMES)}
    with contextlib.suppress(Exception), locked('events'), (shared() / 'events.jsonl').open('a+b') as out:
        line = json.dumps({'at': round(time.time(), 1), 'task': task, 'event': event, **kept}) + '\n'
        # A line that a crash cut off must not swallow this one too.
        if out.seek(0, os.SEEK_END):
            out.seek(-1, os.SEEK_END)
            line = line if out.read(1) == b'\n' else '\n' + line
        out.write(line.encode())


def events() -> list[dict]:
    try:
        lines = (shared() / 'events.jsonl').read_text(encoding='utf-8', errors='replace').splitlines()
    except FileNotFoundError:
        return []
    found = []
    for line in lines:
        # A line that was cut off by a crash, or that something else wrote, is left out.
        with contextlib.suppress(ValueError, TypeError, KeyError):
            one = json.loads(line)
            numbers = (one['at'], one.get('seconds', 0), one.get('free_gb', 0))
            if isinstance(one['task'], str) and isinstance(one['event'], str) and all(isinstance(n, int | float) for n in numbers):
                found.append(one)
    return found


def live(claim: Claim) -> bool:
    """A claim whose worktree is gone holds nothing any more."""
    return Path(claim['where']).is_dir()


def overlap(one: list[str], other: list[str]) -> list[str]:
    """What both name, also a folder and a file in it."""

    def within(a: str, b: str) -> bool:
        a, b = a.casefold(), b.casefold()
        return a == b or a.startswith(b + '/')

    return sorted({a for a in one for b in other if within(a, b) or within(b, a)})


def spelled(path: str) -> str:
    """One spelling for a path of the project, however it was typed."""
    found = Path(path.replace('\\', '/'))
    if found.is_absolute() and found.is_relative_to(rules.ROOT):
        found = found.relative_to(rules.ROOT)
    name = posixpath.normpath(found.as_posix())
    if found.is_absolute() or name == '.' or name.split('/')[0] == '..':
        raise ValueError(f'{path} is not a file or folder inside the project.')
    return name


def claim(task: str, paths: list[str], where: str = '', most: int = 0) -> None:
    """Take a task for a worktree. It refuses a task that another one holds, and files that another task works on."""
    here = where or str(rules.ROOT)
    paths = [spelled(p) for p in paths]
    with locked('state'):
        now = claims()
        held = now.get(task)
        if held and held['where'] != here and live(held):
            raise ValueError(f'{task} is held by {held["where"]}. See python scripts/parallel.py board')
        busy = [other for other, one in now.items() if other != task and live(one)]
        # The tasks of one bundle share a worktree and count once.
        if most and len({now[other]['where'] for other in busy}) >= most:
            raise ValueError(f'This computer takes {most} tasks at the same time, and {", ".join(busy)} are in work.')
        wanted = paths or (held['paths'] if held else [])
        for other, one in now.items():
            if other != task and one['where'] != here and live(one) and (both := overlap(wanted, one['paths'])):
                raise ValueError(f'{other} works on {", ".join(both)} already ({one["where"]}). Take another task, or wait for it.')
        same = bool(held) and held['where'] == here
        # The time is that of the first claim, or nothing could say how long a task took.
        now[task] = {'where': here, 'paths': wanted, 'at': held['at'] if held and same else time.time()}
        _save('claims', now)
    if not same:
        note(task, 'claim')


def release(task: str, anywhere: bool = False) -> None:
    """Free a task. Another worktree's claim is only freed when somebody says so: release and remove."""
    with locked('state'):
        now = claims()
        held = now.get(task)
        if held and not anywhere and held['where'] != str(rules.ROOT) and live(held):
            raise ValueError(f'{task} is held by {held["where"]}. Only python scripts/parallel.py release {task} frees it.')
        if now.pop(task, None):
            _save('claims', now)


def in_main() -> bool:
    return rules.ROOT.resolve() == main_checkout()


def held_elsewhere() -> set[str]:
    return {task for task, one in claims().items() if live(one) and one['where'] != str(rules.ROOT)}


def number(kind: str, at_least: int) -> int:
    """A number for a new task that no other worktree gets. at_least is what the backlog of this one says."""
    with locked('state'):
        given = _load('numbers')
        found = max(at_least, int(given.get(kind, 0)))
        _save('numbers', given | {kind: found + 1})
    return found


def holding(gb: float) -> None:
    """Said by the check that holds the lock heavy: the memory that its workers may take. 0 when it ends."""
    # A record that cannot be written never ends a check.
    with contextlib.suppress(OSError, ValueError):
        _save('check', {'gb': gb})


def checking() -> float:
    """What a running full check holds. A lock that nobody holds means that a left record is stale and counts for nothing."""
    try:
        with locked('heavy', wait=False):
            return 0.0
    except ValueError:
        # Whatever else stands in the file (damaged, forged, left by an older version) counts for nothing.
        try:
            found = _load('check')
            value = found.get('gb', 0) if isinstance(found, dict) else 0
        except (ValueError, RecursionError):
            return 0.0
        # The range test is exact for any integer and false for NaN and infinity, so no conversion can fail.
        ok = isinstance(value, int | float) and not isinstance(value, bool) and 0 <= value <= budget.MOST_CHECK_GB
        return float(value) if ok else 0.0


def capacity() -> int:
    """How many tasks this computer can work on at the same time without getting in the way of the person who works at it. The memory of a
    running check is the room of the tests and counts as free here, so that a task develops while a full check runs."""
    free = 99.0
    if sys.platform == 'win32':
        import win32api

        free = win32api.GlobalMemoryStatusEx()['AvailPhys'] / 2**30
    return budget.development_capacity(free, os.cpu_count() or 4, checking())


def git(*args: str, at: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(['git', *args], cwd=at or rules.ROOT, env=env, capture_output=True, text=True, encoding='utf-8', check=False)


def _done(done: subprocess.CompletedProcess[str]) -> str:
    if done.returncode:
        raise ValueError((done.stderr or done.stdout).strip())
    return done.stdout.strip()


def link(source: Path, target: Path) -> None:
    if not source.is_dir() or target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'win32':
        import _winapi

        _winapi.CreateJunction(str(source), str(target))
    else:
        target.symlink_to(source, target_is_directory=True)


def unlink(target: Path) -> None:
    """Takes a link away, never what it leads to."""
    if target.is_junction():
        target.rmdir()
    elif target.is_symlink():
        target.unlink()


def links(folder: Path) -> list[Path]:
    """Every junction and link below a folder, none of them entered."""
    found = []
    with os.scandir(folder) as entries:
        for entry in entries:
            path = Path(entry.path)
            if entry.is_symlink() or path.is_junction():
                found.append(path)
            elif entry.is_dir(follow_symlinks=False):
                # 0x400: something else that leads elsewhere. Nobody here knows what deleting it would delete.
                if getattr(entry.stat(follow_symlinks=False), 'st_file_attributes', 0) & 0x400:
                    raise ValueError(f'{path} leads elsewhere in a way that is not known. Nothing was removed.')
                found += links(path)
    return found


def known(task: str) -> None:
    if not re.fullmatch(r'(TASK|BUG)-\d{3,}', task):
        raise ValueError(f'{task} is not the ID of a task.')


def new(task: str) -> str:
    known(task)
    main = main_checkout()
    _done(git('fetch', 'origin', 'main'))
    backlog = _done(git('show', 'origin/main:docs/sdlc/BACKLOG.md'))
    if f'| {task} |' not in backlog:
        raise ValueError(f'{task} is not in the backlog of main. Commit and push it first.')
    if shutil.disk_usage(main).free < GB_FREE_DISK * 2**30:
        raise ValueError(f'Less than {GB_FREE_DISK} GB are free on this drive.')
    where = main.parent / f'{main.name}-Worktrees' / task
    # The folder is there before the claim: a claim whose folder is missing holds nothing.
    made = not where.is_dir()
    where.mkdir(parents=True, exist_ok=True)
    branch = f'{"fix" if task.startswith("BUG") else "feature"}/{task}'
    try:
        claim(task, [], str(where), most=capacity())
        if not (where / '.git').exists():
            exists = git('rev-parse', '--verify', f'refs/heads/{branch}').returncode == 0
            _done(git('worktree', 'add', *([str(where), branch] if exists else ['-b', branch, str(where), 'origin/main'])))
    except ValueError:
        if made and not any(where.iterdir()):
            where.rmdir()
        raise
    for name in LINKS:
        link(main / name, where / name)
    # Two tasks write to the backlog. Git joins them by their numbers: see task.py merge-backlog.
    _done(git('config', 'merge.backlog.driver', '.venv/Scripts/python.exe scripts/task.py merge-backlog %O %A %B'))
    _done(git('config', 'core.hooksPath', 'scripts/hooks'))
    return f'{where}\nBranch {branch}. Start the session there, then: python scripts/task.py start {task} <paths it will change>'


def _only_here(where: Path) -> list[str]:
    """Ignored files that nothing makes again."""
    listed = _done(git('status', '--porcelain', '--ignored', '--untracked-files=normal', '-z', at=where)).split('\0')
    names = [x[3:].rstrip('/') for x in listed if x.startswith('!! ')]
    return [n for n in names if not THROWAWAY & {*n.split('/')} and not n.endswith(('.pyc', '.pyo', '.tsbuildinfo'))]


def _empty(where: Path) -> None:
    """Takes the worktree away. Git would delete what a junction leads to, so every link goes first, never its target."""
    aside = where.with_name(f'{where.name}.removing')
    try:
        # Renaming fails while a program stands in the folder or holds a file open. Removing would then stop halfway.
        where.rename(aside)
    except OSError:
        raise ValueError(f'Something still uses {where}. End its session, terminals and programs, then remove it. Nothing was removed.') from None
    try:
        _patient(lambda: aside.rename(where))
    except OSError:
        raise ValueError(f'The folder is now {aside}. Name it {where.name} again. Nothing was removed.') from None
    try:
        for found in links(where):
            unlink(found)
        left = links(where)
    except OSError as error:
        raise ValueError(f'{where} cannot be looked through ({error}), so it is not removed.') from None
    if left:
        raise ValueError(f'{left[0]} is still there, so the worktree is not removed.')
    _done(git('worktree', 'remove', str(where)))


def remove(task: str) -> str:
    known(task)
    one = claims().get(task)
    where = Path(one['where']) if one else main_checkout().parent / f'{main_checkout().name}-Worktrees' / task
    if where.resolve() in (main_checkout(), rules.ROOT.resolve()):
        raise ValueError('The main checkout and the worktree that this runs in are never removed. Run it in the main checkout.')
    if not where.is_dir():
        if not one:
            raise ValueError(f'{task} has no worktree and nobody holds it.')
    else:
        if not (where / '.git').exists():
            raise ValueError(f'{where} is not a worktree any more. Ask the owner to look at what is in it. Nothing was removed.')
        if _done(git('status', '--porcelain', '--untracked-files=normal', at=where)):
            raise ValueError(f'{where} has changes that are not committed. Nothing was removed.')
        _done(git('fetch', 'origin', 'main'))
        if git('merge-base', '--is-ancestor', 'HEAD', 'origin/main', at=where).returncode:
            raise ValueError(f'The work of {where} is not on main yet. Nothing was removed.')
        if only := _only_here(where):
            raise ValueError(f'These files are only in {where}: {", ".join(only[:10])}. Move or delete them first. Nothing was removed.')
        branch = _done(git('rev-parse', '--abbrev-ref', 'HEAD', at=where))
        _empty(where)
        git('branch', '-d', branch)
    release(task, anywhere=True)
    return f'{task} is free and its worktree is gone.'


def _blocked_line(task: str) -> str:
    found = re.search(rf'^\| {task} \|.*\| Blocked: [^|]*\|$', (rules.ROOT / BACKLOG).read_text(encoding='utf-8'), re.M)
    return found[0] if found else ''


def _publish_blocked(task: str, line: str) -> str:
    """Only the line of the backlog goes onto main. Unfinished files stay in the worktree, committed or not, and do not go."""
    with locked('integrate'), tempfile.TemporaryDirectory() as scratch:
        _done(git('fetch', 'origin', 'main'))
        main = _done(git('rev-parse', 'origin/main'))
        shown = git('show', f'{main}:{BACKLOG}')
        _done(shown)
        text, found = re.subn(rf'^\| {task} \|.*$', lambda _: line, shown.stdout, flags=re.M)
        if not found:
            raise ValueError(f'{task} is not in the backlog of main.')
        if text != shown.stdout:
            # An index of its own: nothing of this worktree is in the commit.
            env = os.environ | {'GIT_INDEX_FILE': str(Path(scratch) / 'index')}
            changed = Path(scratch) / 'backlog'
            changed.write_text(text, encoding='utf-8', newline='\n')
            blob = _done(git('hash-object', '-w', '--no-filters', str(changed)))
            _done(git('read-tree', main, env=env))
            _done(git('update-index', '--cacheinfo', f'100644,{blob},{BACKLOG}', env=env))
            tree = _done(git('write-tree', env=env))
            sha = _done(git('commit-tree', tree, '-p', main, '-m', f'{task} is blocked'))
            _done(git('push', 'origin', f'{sha}:main'))
    release(task)
    return f'{task} is blocked on main too. What was begun stays in {rules.ROOT}.'


def _only_records(checked: str, main: str) -> bool:
    """Whether main moved since the checks by records alone. Decided by the files that differ between the two commits, never by a message.
    What git cannot answer counts as code."""
    import task as gate

    if not checked or git('merge-base', '--is-ancestor', checked, main).returncode:
        return False
    shown = git('diff', '--name-only', '--no-renames', '-z', checked, main)
    return not shown.returncode and all(map(gate.record, filter(None, shown.stdout.split('\0'))))


def integrate(task: str) -> str:
    """One task at a time goes onto main. When main moved since its checks by anything but records, the whole is checked again in this state."""
    import task as gate

    one = claims().get(task)
    if not one or one['where'] != str(rules.ROOT):
        raise ValueError(f'{task} is not held by this worktree.')
    line = _blocked_line(task)
    if line:
        return _publish_blocked(task, line)
    if _done(git('status', '--porcelain', '--untracked-files=normal')):
        raise ValueError('Commit first. Integration only takes what is committed.')
    members, lead = gate.members_of(task), gate.anchor(task)
    if len(members) > 1 and (working := [m for m in members if any(r[0] == m for r in gate.rows())]):
        raise ValueError(
            f'{", ".join(working)} of the bundle are not done yet (open, in work or blocked). A bundle goes onto main as a whole, with one commit for each task.'
        )
    if len(members) > 1 and (missing := [m for m in members if m not in claims() or claims()[m]['where'] != str(rules.ROOT)]):
        raise ValueError(f'{", ".join(missing)} of the bundle is not held by this worktree.')
    begun = time.monotonic()
    with locked('integrate'):
        _done(git('fetch', 'origin', 'main'))
        main = _done(git('rev-parse', 'origin/main'))
        if _done(git('rev-list', '--count', f'{main}..HEAD')) == '0':
            raise ValueError(f'There is nothing to integrate: every commit here is on main. Was {task} committed?')
        if git('merge-base', '--is-ancestor', main, 'HEAD').returncode and git('rebase', main).returncode:
            git('rebase', '--abort')
            raise ValueError('It does not fit onto main by itself. Nothing was changed. Run git rebase origin/main, join it, then integrate again.')
        if gate.pushed(main, 'HEAD', gate.kept('done') or 'none'):
            if 'Gate: ' not in _done(git('log', '--format=%B', f'{main}..HEAD')):
                raise ValueError('The commit has no gate lines. Add the lines that task.py done printed. Nothing was pushed.')
            gate.reopen(task, main)
            raise ValueError(
                f'What passed the gate is not what would go onto main. {task} is in work again, its changes are not committed. '
                'Look at them, have them reviewed and checked, then done, commit and integrate. Nothing was pushed.'
            )
        last, passed = gate.kept('checks'), gate.kept('done')
        sha = _done(git('rev-parse', 'HEAD'))
        if not (last.get('passed') and last.get('mark') == passed and (last.get('on') == main or _only_records(last.get('on', ''), main))):
            modes, blocked = gate.modes(_done(git('diff', '--name-only', f'{main}...HEAD')).split())
            if unseen := set(blocked) - set(last.get('blocked', [])):
                raise ValueError(f'Blocked and not verified on what is on main now: {", ".join(unseen)}. Nothing was pushed.')
            checking = time.monotonic()
            good = all(subprocess.run([sys.executable, 'scripts/check.py', *m], cwd=rules.ROOT).returncode == 0 for m in modes)
            note(task, 'check', passed=good, seconds=round(time.monotonic() - checking, 1), bundle=len(members))
            if not good:
                gate.reopen(task, main)
                raise ValueError(
                    f'The checks fail together with what is on main now. {task} is in work again, its changes are not committed. '
                    'Repair, review, check, done, commit and integrate. Nothing was pushed.'
                )
            # Recorded only after a pass, so a failed or interrupted run is run again.
            gate.keep('checks', {'mark': passed, 'passed': True, 'blocked': blocked, 'on': main})
        if _done(git('rev-parse', 'HEAD')) != sha:
            raise ValueError('Somebody committed here while the checks ran. Integrate again. Nothing was pushed.')
        # What was looked at is what goes, not whatever HEAD is by now.
        _done(git('push', 'origin', f'{sha}:main'))
    for member in members:
        note(member, 'integrate', seconds=round(time.monotonic() - begun, 1))
        release(member)
    if len(members) > 1:
        gate.keep('bundle', {})
    return f'{", ".join(members)} {"are" if len(members) > 1 else "is"} on main. In the main checkout: git pull --ff-only, then python scripts/parallel.py remove {lead}'


def board() -> str:
    import metrics  # It imports this module.

    return metrics.board()


def stage(task: str, where: Path) -> str:
    """How far the task of a worktree is."""
    if not (where / '.git').exists():
        return 'not a worktree any more'
    try:
        notes = json.loads((where / '.work/team/gate.json').read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        notes = {}
    try:
        backlog = (where / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8')
    except FileNotFoundError:
        backlog = ''
    if notes.get('done') and f'| {task} |' not in backlog:
        return 'gated, ready to integrate'
    if (notes.get('checks') or {}).get('passed'):
        return 'checks passed, waiting for done'
    changed = len(_done(git('--no-optional-locks', 'status', '--porcelain', at=where)).splitlines())
    return f'in development, {changed} files' if changed else 'taken, nothing changed'


def main(args: list[str]) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        match args:
            case ['new', task]:
                print(new(task))
            case ['board']:
                print(board())
            case ['report']:
                import metrics

                print(metrics.report())
            case ['release', task]:
                release(task, anywhere=True)
                note(task, 'release')
                print(f'{task} is free. Its worktree stays.')
            case ['remove', task]:
                print(remove(task))
            case ['integrate', task]:
                print(integrate(task))
            case _:
                print(__doc__)
                return 2
    except ValueError as error:
        print(error)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
