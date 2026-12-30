"""Pictures of the real program, always only the newest: python scripts/gallery.py [test …] [--pages chat,home] [--before]

Without a name it takes every picture anew and removes those of screens that are gone. With names, for example
`streaming moments`, only the pictures of these browser tests are replaced. --pages limits the test `sizes` to these pages.
--before keeps what a changed picture showed earlier in .work/screenshots-before until the next run, to compare the two.

The tests take the pictures, so each of them shows a state that was also checked. They are written to a folder beside and
replace the earlier ones only when every test passed and every picture is good. The gallery is .work/screenshots/index.html.
"""

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import parallel
import quiet
from check import jobs

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '.work'
KEPT, FRESH, BEFORE = WORK / 'screenshots', WORK / 'screenshots-new', WORK / 'screenshots-before'
WEB, LOG = ROOT / 'web', WORK / 'checks' / 'gallery.txt'
PLACES = [f'{device}/{theme}' for device in ('desktop', 'tablet', 'mobile') for theme in ('light', 'dark')] + ['interactions']
TESTS = (
    'sizes',
    'moments',
    'states',
    'streaming',
    'journey',
    'records',
    'chat',
    'looks',
    'monitoring',
    'nested',
    'rows',
    'corrections',
    'backup',
    'sealed',
    'long',
    'starts',
    'recovery',
    'place',
    'localmodel',
)
WIDTHS = {'desktop': (1360, 2560), 'tablet': (820, 820), 'mobile': (360, 400)}
# Less than this is a clock or a cursor and no change of the screen.
SAME = 0.0008


def git(*args: str) -> str:
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=False).stdout.strip()


def capture(tests: list[str], pages: str) -> bool:
    npx = shutil.which('npx') or 'npx'
    env = {**os.environ, 'SHOTS': str(FRESH), 'SHOTS_PAGES': pages, 'NO_COLOR': '1', 'PYTHONPATH': str(ROOT / 'src')}
    env.pop('FORCE_COLOR', None)
    with LOG.open('w', encoding='utf-8') as out:
        for command in (
            [npx, 'tsc', '--noEmit'],
            [npx, 'vite', 'build'],
            [npx, 'playwright', 'test', f'--workers={min(jobs(0), 8)}', *(f'--project={t}' for t in tests)],
        ):
            if subprocess.run(command, cwd=WEB, env=env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, check=False).returncode:
                return False
    return True


def faults(name: str, seen: dict) -> str:
    if seen.get('problem'):
        return 'cannot be read'
    low, high = WIDTHS.get(name.split('/')[0], (360, 2560))
    if not low <= seen['width'] <= high or seen['height'] < 400:
        return f'has the size {seen["width"]} × {seen["height"]}'
    return 'shows nothing' if seen['colours'] < 6 else ''


def state() -> dict:
    """What the gallery knows about its pictures. It is a script, because a page from a file may not read a JSON file."""
    path = KEPT / 'gallery.js'
    return json.loads(path.read_text(encoding='utf-8').partition('=')[2].rstrip('; \n')) if path.exists() else {'files': {}}


def main() -> int:
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument('tests', nargs='*', help=', '.join(TESTS))
    given.add_argument('--pages', default='')
    given.add_argument('--before', action='store_true')
    args = given.parse_args()
    if unknown := set(args.tests) - set(TESTS):
        given.error(f'{", ".join(sorted(unknown))} takes no pictures. These do: {", ".join(TESTS)}')
    quiet.ensure()
    sys.stdout.reconfigure(encoding='utf-8')  # type: ignore[union-attr]
    # The folder of the example data is one for all worktrees, and browsers are heavy.
    with parallel.locked('heavy'):
        return take(args)


def take(args: argparse.Namespace) -> int:
    begun = time.time()
    whole = not args.tests and not args.pages
    for folder in (FRESH, BEFORE):
        shutil.rmtree(folder, ignore_errors=True)
    for place in PLACES:
        (FRESH / place).mkdir(parents=True)
        (KEPT / place).mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(exist_ok=True)
    try:
        if not capture(args.tests or (['sizes'] if args.pages else list(TESTS)), args.pages):
            print('\n'.join(LOG.read_text(encoding='utf-8').splitlines()[-60:]))
            print(f'The types, the build or a test failed, so no picture was replaced. All of it: {LOG}')
            return 1
        node = shutil.which('node') or 'node'
        seen = json.loads(
            subprocess.run([node, 'e2e/compare.mjs', str(FRESH), str(KEPT)], cwd=WEB, capture_output=True, text=True, encoding='utf-8', check=True).stdout
        )
        bad = [f'{name} {why}' for name, x in seen.items() if (why := faults(name, x))]
        if bad or not seen:
            print('\n'.join(bad) or 'There are no new pictures.')
            print('No picture was replaced.')
            return 1
        report(replace(seen, whole, args.before), begun)
        return 0
    finally:
        shutil.rmtree(FRESH, ignore_errors=True)
        # The place of the example data, only when every test has cleared its part of it.
        with contextlib.suppress(OSError):
            Path(os.environ.get('PUBLIC', ''), 'Example').rmdir()


def replace(seen: dict, whole: bool, before: bool) -> dict:
    was, now = state(), time.time()
    files: dict = {} if whole else dict(was['files'])
    for path in sorted(p for p in FRESH.rglob('*') if p.is_file() and p.suffix in ('.png', '.webm')):
        name = path.relative_to(FRESH).as_posix()
        earlier, content = was['files'].get(name, {}), path.read_bytes()
        look = seen.get(name, {})
        # A recording never has the same bytes twice, so nothing is said about whether it changed.
        changed = path.suffix == '.png' and look['changed'] > SAME
        if before and changed and (KEPT / name).exists():
            (BEFORE / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(KEPT / name, BEFORE / name)
        path.replace(KEPT / name)
        files[name] = {
            'taken': now, 'changed': now if changed or not earlier else earlier['changed'], 'new': not earlier, 'width': look.get('width'), 'height': look.get('height'),
            'key': hashlib.sha256(content).hexdigest()[:12], 'size': len(content),
        }  # fmt: skip
    # Only what this script made earlier. Anything a person put there stays.
    gone = sorted(set(was['files']) - set(files))
    for name in gone:
        (KEPT / name).unlink(missing_ok=True)
    built = sorted((ROOT / 'web/dist/assets').glob('index-*.js'))
    found = {
        'updated': now, 'last': [n for n, x in files.items() if x['taken'] == now], 'removed': gone, 'whole': now if whole else was.get('whole'),
        'version': subprocess.run([sys.executable, '-c', 'import infinexa; print(infinexa.__version__)'], cwd=ROOT / 'src', capture_output=True, text=True, check=False).stdout.strip(),
        'commit': git('rev-parse', '--short', 'HEAD'), 'changes': len(git('status', '--porcelain').splitlines()),
        'build': built[-1].stem.removeprefix('index-') if built else '', 'files': dict(sorted(files.items())),
    }  # fmt: skip
    (KEPT / 'gallery.js.new').write_text(f'window.gallery = {json.dumps(found)};\n', encoding='utf-8', newline='\n')
    (KEPT / 'gallery.js.new').replace(KEPT / 'gallery.js')
    shutil.copyfile(ROOT / 'scripts/gallery.html', KEPT / 'index.html')
    return found


def report(found: dict, begun: float) -> None:
    now = [n for n in found['last'] if found['files'][n]['changed'] == found['updated']]
    print(
        f'{len(found["last"])} pictures and recordings taken in {time.time() - begun:.0f} s, {len(found["files"])} in the gallery, {len(found["removed"])} removed'
    )
    print(f'{len(now)} are new or changed{": " + ", ".join(now[:40]) if now else ""}')
    others = [p for p in KEPT.rglob('*') if p.is_file() and p.relative_to(KEPT).as_posix() not in {*found['files'], 'index.html', 'gallery.js'}]
    if others:
        print(f'{len(others)} files in this folder were put there by somebody else and stay: {", ".join(p.name for p in others[:10])}')
    print(f'Gallery: {KEPT / "index.html"}')


if __name__ == '__main__':
    sys.exit(main())
