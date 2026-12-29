"""Keeps only what is newest: python scripts/clean.py [--delete] [--hours N]

It removes results of tests, probes and logs below .work in which nothing changed for N hours (2 when nothing is said). Without --delete it only
shows them. What may be the only copy is listed as “ask”, and a person decides. Links are never followed, and what a program still uses stays.
"""

import argparse
import io
import os
import shutil
import stat
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import rules

ROOT = rules.ROOT
# The newest pictures, who writes what, what the owner wrote, and scripts that repeat the tries with a real model.
KEPT = ('screenshots', 'team', 'briefs', 'live', 'accept')
ASK = {'.work/builds': 'builds to update from and to go back to', '.work/infinexa': 'the state before the change of the name'}
# Here each part has its own age.
SHARED = ('tests', 'checks', 'qa')
BUILT = ('Infinexa', 'Infinexa-Setup.exe', 'build.json', 'install-check.json')


def is_link(path: Path | os.DirEntry) -> bool:
    return path.is_symlink() or path.is_junction()


def long(path: Path) -> Path:
    """Paths can have more than 260 letters."""
    return Path(f'\\\\?\\{path}') if os.name == 'nt' else path


def look(path: Path) -> tuple[int, float]:
    """The size, and when something in it changed last."""
    path = long(path)
    own = path.lstat()
    if is_link(path) or not path.is_dir():
        return own.st_size, own.st_mtime
    total, last, todo = 0, own.st_mtime, [str(path)]
    while todo:
        with os.scandir(todo.pop()) as inside:
            for one in inside:
                now = one.stat(follow_symlinks=False)
                last = max(last, now.st_mtime)
                if one.is_dir(follow_symlinks=False) and not is_link(one):
                    todo.append(one.path)
                else:
                    total += now.st_size
    return total, last


def old(root: Path, hours: float) -> Iterator[tuple[Path, int]]:
    work = root / '.work'
    if is_link(work):
        return
    for one in sorted(work.glob('*')):
        if one.name in KEPT or f'.work/{one.name}' in ASK or is_link(one):
            continue
        for part in sorted(one.glob('*')) if one.name in SHARED else [one]:
            size, last = look(part)
            if last < time.time() - hours * 3600 and not is_link(part):
                yield part, size


def undecided(root: Path) -> Iterator[tuple[Path, str]]:
    yield from ((root / name, why) for name, why in ASK.items() if (root / name).exists())
    yield from ((one, 'an earlier build') for one in sorted((root / 'dist').glob('*')) if one.name not in BUILT)


def remove(path: Path) -> None:
    """As a whole or not at all: what a program still uses stays."""
    for folder, folders, files in os.walk(long(path)):
        folders[:] = [f for f in folders if not is_link(Path(folder, f))]
        for file in (Path(folder, f) for f in files if f.lower().endswith(('.exe', '.dll', '.pyd'))):
            # Windows does not open a program for writing while it runs.
            file.chmod(stat.S_IWRITE)
            file.open('r+b').close()
    # And it does not rename a folder in which a file is open.
    going = long(path.with_name(f'{path.name}.going'))
    long(path).rename(going)
    if not going.is_dir():
        going.chmod(stat.S_IWRITE)
        going.unlink()
        return

    def writable(again, name, _error):
        Path(name).chmod(stat.S_IWRITE)
        again(name)

    shutil.rmtree(going, onexc=writable)


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument('--delete', action='store_true')
    given.add_argument('--hours', type=float, default=2)
    args = given.parse_args()
    total = 0
    for one, size in list(old(ROOT, args.hours)):
        name = one.relative_to(ROOT).as_posix()
        try:
            if args.delete:
                remove(one)
        except OSError as error:
            print(f'stays {name}: {error.strerror}')
            continue
        total += size
        print(f'{"removed" if args.delete else "would go"} {size / 2**20:8.1f} MB  {name}')
    for one, why in undecided(ROOT):
        print(f'ask      {look(one)[0] / 2**20:8.1f} MB  {one.relative_to(ROOT).as_posix()}: {why}')
    print(f'{total / 2**20:.1f} MB in all')
    return 0


if __name__ == '__main__':
    sys.exit(main())
