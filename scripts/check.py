"""All checks of the project, out of sight of the person who works here: python scripts/check.py [mode] [--live] [--jobs N]

  all           everything that can run in the background; the only mode for "done". This is the default
  unit          style, types, rules and the tests that start no process and no browser
  integration   the tests with whole processes, Git, a web server and the first interface
  ui            the tests in a browser that has no window
  package       build, install, update, roll back, remove, and open the window of the built program where nobody sees it
  speed         running, storing, drawing, memory and streaming against the limits in scripts/benchmark.py. Alone, so that nothing disturbs it
  interactive   what only a person at a real desktop can judge. It is listed and never run

--live adds the tests with a real n8n. --jobs, or INFINEXA_JOBS, limits how much runs at the same time.
Everything runs through scripts/quiet.py: a desktop and clipboard of its own, a low priority, and no window.
"""

import argparse
import contextlib
import io
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dev_n8n
import metrics
import parallel
import quiet

ROOT = Path(__file__).resolve().parents[1]
WEB, OUT = ROOT / 'web', ROOT / '.work' / 'checks'
PY = [sys.executable, '-m']
NPX = shutil.which('npx') or 'npx'
# These start whole processes, a server or the first interface. The rest needs no more than files.
WHOLE = ('test_server', 'test_process', 'test_lifecycle', 'test_product', 'test_ui')
LIVE = 'tests/test_n8n_live.py'


def jobs(wanted: int) -> int:
    """At most half of the processors, and one gigabyte of free memory for each job, so that the computer stays usable."""
    if wanted:
        return max(1, wanted)
    most = min(12, (os.cpu_count() or 4) // 2)
    if sys.platform == 'win32':
        import win32api

        most = min(most, win32api.GlobalMemoryStatusEx()['AvailPhys'] // 2**30)
    return max(2, most)


def run(name: str, command: list[str], where: Path = ROOT) -> bool:
    begun = time.monotonic()
    env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src'), 'PYTHONUTF8': '1', 'NO_COLOR': '1'}
    # Playwright sets it for its helpers, and Node then complains about both.
    env.pop('FORCE_COLOR', None)
    with (OUT / f'{name}.txt').open('w', encoding='utf-8') as out:
        code = subprocess.run(command, cwd=where, env=env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, check=False).returncode
    text = (OUT / f'{name}.txt').read_text(encoding='utf-8', errors='replace')
    lines = [x for x in text.splitlines() if x.strip() and 'NO_COLOR' not in x and 'trace-warnings' not in x]
    seconds = time.monotonic() - begun
    parallel.note(parallel.mine(), 'part', name=name, seconds=round(seconds, 1), passed=code == 0, free_gb=metrics.free_gb())
    print(f'{"ok    " if code == 0 else "FAILED"} {name:14} {seconds:5.1f} s  {lines[-1].strip("= ")[:110] if lines else ""}', flush=True)
    if code:
        print('\n'.join(lines[-60:]), flush=True)
    return code == 0


def together(work: dict[str, tuple], most: int) -> bool:
    with ThreadPoolExecutor(max(1, min(most, len(work)))) as pool:
        started = [pool.submit(run, name, *job) for name, job in work.items()]
    # Every part has ended here, so every result was shown, also after a failure.
    return all(one.result() for one in started)


def static(most: int) -> bool:
    return together(
        {
            'style': ([*PY, 'ruff', 'check', '.'],),
            'format': ([*PY, 'ruff', 'format', '--check', '.'],),
            'types': ([*PY, 'pyright'],),
            'rules': ([sys.executable, 'scripts/rules.py', 'check'],),
            'team': ([sys.executable, 'scripts/team.py', 'check'],),
            'tasks': ([sys.executable, 'scripts/task.py', 'verify'],),
            'catalogue': ([sys.executable, 'scripts/catalogue.py', 'check'],),
            'web types': ([NPX, 'tsc', '--noEmit'], WEB),
            'web style': ([NPX, 'eslint', 'src', 'e2e', '--max-warnings', '0'], WEB),
            'web units': ([NPX, 'vitest', 'run', 'src'], WEB),
            'web build': ([NPX, 'vite', 'build'], WEB),
        },
        most,
    )


def python(name: str, files: list[str], workers: int) -> dict[str, tuple]:
    return {name: ([*PY, 'pytest', *files, '-q', '-n', str(workers)],)}


def browser(workers: int) -> dict[str, tuple]:
    return {'browser': ([NPX, 'playwright', 'test', f'--workers={workers}'], WEB)}


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument('mode', nargs='?', default='all', choices=('all', 'unit', 'integration', 'ui', 'package', 'speed', 'interactive'))
    given.add_argument('--live', action='store_true')
    given.add_argument('--jobs', type=int, default=int(os.environ.get('INFINEXA_JOBS', '0')))
    args = given.parse_args()
    if args.mode == 'interactive':
        print((ROOT / 'docs/testing/INTERACTIVE.md').read_text(encoding='utf-8'))
        print('Nothing was run. These need a person at a real desktop who agreed to it.')
        return 0
    quiet.ensure(windows_ok=args.mode == 'package')
    # Tests with many processes, browsers and n8n of two worktrees would slow each other down and fail for that alone.
    with contextlib.nullcontext() if args.mode == 'unit' else parallel.locked('heavy'):
        return checks(args)


def checks(args: argparse.Namespace) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    most = jobs(args.jobs)
    half = max(1, most // 2)
    units = [f'tests/{p.name}' for p in sorted((ROOT / 'tests').glob('test_*.py')) if p.stem not in WHOLE and f'tests/{p.name}' != LIVE]
    whole = [f'tests/{n}.py' for n in WHOLE]
    if args.mode == 'package':
        # The last part opens the window of the program on purpose, so the watcher judges the parts one by one.
        out_of_sight = [sys.executable, 'scripts/quiet.py']
        good = run('build', [*out_of_sight, sys.executable, 'scripts/package.py'])
        good = good and run('install', [*out_of_sight, sys.executable, 'scripts/check_install.py'])
        good = good and run('window', [sys.executable, 'scripts/check_window.py'])
        good = good and run('lifecycle', [sys.executable, 'scripts/check_lifecycle.py'])
        return 0 if good else 1
    if args.mode == 'speed':
        return 0 if run('speed', [sys.executable, 'scripts/benchmark.py', 'check']) else 1
    if args.live and not dev_n8n.installed():
        print('BLOCKED live n8n: it is not installed, so nothing was verified with it. python scripts/dev_n8n.py install')
        return 1
    if args.mode == 'integration':
        good = together(python('integration', whole, most), 1)
    elif args.mode == 'ui':
        good = run('web build', [NPX, 'vite', 'build'], WEB) and together(browser(min(most, 8)), 1)
    else:
        good = static(most)
        if good and args.mode == 'unit':
            good = together(python('unit', units, most), 1)
        elif good:
            good = together(python('tests', [*units, *whole], half) | browser(min(half, 8)), 2)
    if good and args.live:
        good = run('live n8n', [*PY, 'pytest', LIVE, '-n', str(min(3, most)), '-q'])
    return 0 if good else 1


if __name__ == '__main__':
    sys.exit(main())
