"""Measures this program and the earlier one under the same conditions: python scripts/benchmark.py [folder of the earlier one]

Both run from source, each with its own Python, in new empty folders, without a visible window, one after the other in
turns. The earlier program always uses the real data folder of the user when it is started normally, so only its window
is built here, on a temporary folder. Its automations then run inside the window's process, as they can there. This
program is started completely, with its background process, and both processes are counted.
"""

import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import quiet

HERE = Path(__file__).resolve()
ROOT = HERE.parents[1]
STARTS = 6
WEB, CHECKS = ROOT / 'web', ROOT / '.work/checks'
# At most, in milliseconds or megabytes. About three times what this computer needs, so that only a real loss is found and not a busy moment.
LIMITS = {
    'check 50 steps, ms': 8,
    'run one small step with its history, ms': 90,
    'open a conversation of 200 messages, ms': 45,
    'first words on screen after sending, ms': 300,
    'piece to screen, ms': 40,
    'open a chat of 400 messages, ms': 1500,
    'memory of that chat, MB': 45,
}

OLD = """
import os, sys, time, json
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
from autopilot_studio.app import Store, Window
w = Window(Store(Path(os.environ['BENCH_DATA']))); w.tray.hide(); w.resize(1366, 768); w.show(); app.processEvents()
pages = [lambda i=i: w.nav.setCurrentRow(i) for i in range(w.nav.count())]
"""
NEW = """
import os, sys, time, json
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
from infinexa.app.services import Services
from infinexa.ui.main import Studio
from infinexa.kernel import places
studio = Studio(Services(places.data_folder()), app); w = studio.window; studio.tray.hide(); w.resize(1366, 768); w.show(); app.processEvents()
pages = [lambda i=i: w.go(i) for i in RAIL]
"""
REST = """
def say(**k): print(json.dumps(k), flush=True)
say(ready=time.time(), pid=os.getpid())
def navigate():
    first, again = [], []
    for turn in range(6):
        for go in pages:
            t = time.perf_counter(); go(); app.processEvents(); (again if turn else first).append((time.perf_counter() - t) * 1000)
    say(first=first, again=again)
QTimer.singleShot(3600, navigate)

app.exec()
"""


def usage(pid: int) -> dict[str, float]:
    import win32api
    import win32process

    handle = win32api.OpenProcess(0x0410, False, pid)
    try:
        memory, times = win32process.GetProcessMemoryInfo(handle), win32process.GetProcessTimes(handle)
    finally:
        handle.Close()
    return {
        'working': memory['WorkingSetSize'] / 1e6,
        'private': memory['PagefileUsage'] / 1e6,
        'peak': memory['PeakWorkingSetSize'] / 1e6,
        'cpu': (times['KernelTime'] + times['UserTime']) / 1e7,
    }


def start(python: Path, source: Path, code: str) -> dict[str, float | list[float]]:
    with tempfile.TemporaryDirectory(prefix='benchmark-', ignore_cleanup_errors=True) as folder:
        env = {**os.environ, 'PYTHONPATH': str(source), 'PYTHONDONTWRITEBYTECODE': '1', 'QT_QPA_PLATFORM': 'offscreen'}
        env |= {'BENCH_DATA': folder, 'INFINEXA_HOME': folder, 'QT_QPA_FONTDIR': 'C:/Windows/Fonts'}
        began = time.time()
        process = subprocess.Popen([str(python), '-c', code + REST], env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        assert process.stdout
        ready = json.loads(process.stdout.readline())
        time.sleep(2)
        pids = [ready['pid']]
        note = Path(folder, 'agent.json')
        if note.exists():
            pids.append(json.loads(note.read_text(encoding='utf-8'))['pid'])
        idle = [usage(p) for p in pids]
        time.sleep(1.5)
        later = [usage(p) for p in pids]
        seen = json.loads(process.stdout.readline())
        result: dict[str, float | list[float]] = {
            'window ready, ms': (ready['ready'] - began) * 1000,
            'idle working set, MB': sum(u['working'] for u in idle),
            'idle private memory, MB': sum(u['private'] for u in idle),
            'idle CPU, % of one core': sum(b['cpu'] - a['cpu'] for a, b in zip(idle, later, strict=True)) / 1.5 * 100,
            'peak working set, MB': sum(usage(p)['peak'] for p in pids),
            'page shown first time, ms': seen['first'],
            'page shown again, ms': seen['again'],
            'processes': len(pids),
        }
        for pid in pids:  # The window first, because it starts a lost background process again.
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)], capture_output=True, check=False)
        process.wait(10)
        return result


def summary(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {'median': round(statistics.median(ordered), 1), 'p90': round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))], 1), 'n': len(ordered)}


def inside() -> dict[str, dict[str, float]]:
    """Costs that only this program is measured for."""
    os.environ |= {'QT_QPA_PLATFORM': 'offscreen', 'QT_QPA_FONTDIR': 'C:/Windows/Fonts'}
    sys.path.insert(0, str(ROOT / 'src'))
    from PySide6.QtWidgets import QApplication

    from infinexa.agent import bindings
    from infinexa.agent.executor import Executor
    from infinexa.app.services import Services
    from infinexa.domain import validation
    from infinexa.domain.workflow import Step, Workflow
    from infinexa.engine.local import LocalEngine
    from infinexa.kernel.vault import MemoryVault
    from infinexa.persistence.database import Database
    from infinexa.ui.diagram import Diagram
    from infinexa.ui.window import Window

    app = QApplication.instance() or QApplication([])

    def timed(work, times: int) -> dict[str, float]:
        work()
        found = []
        for _ in range(times):
            began = time.perf_counter()
            work()
            app.processEvents()
            found.append((time.perf_counter() - began) * 1000)
        return summary(found)

    with tempfile.TemporaryDirectory(prefix='benchmark-', ignore_cleanup_errors=True) as folder:
        root = Path(folder)
        place = root / 'files'
        place.mkdir()
        steps = tuple(Step(id=f's{n}', capability='files.find', params={'folder': str(place)}, after=(f's{n - 1}',) if n else ()) for n in range(50))
        large = Workflow(name='Large', steps=steps)
        diagram = Diagram()
        diagram.resize(1200, 700)
        diagram.show()
        found = {'check 50 steps, ms': timed(lambda: validation.problems(large), 40)}
        found['draw 50 steps, ms'] = timed(lambda: diagram.show_workflow(large, set(), {}), 40)
        services = Services(root / 'data', MemoryVault())
        window = Window(services)
        window.resize(1366, 768)
        window.show()
        talk = services.conversations.create()
        for n in range(100):
            services.conversations.add(talk, 'user', f'Question {n}')
            services.conversations.add(talk, 'assistant', f'**Answer {n}**\n\n- one\n- two\n\n```python\nprint({n})\n```')

        def show() -> None:
            window.go('home')
            window.go('chat', conversation=talk)

        found['open a conversation of 200 messages, ms'] = timed(show, 10)
        executor = Executor(Database(root / 'work.sqlite'))
        engine = LocalEngine(executor)
        saved = executor.workflows.save(Workflow(name='One', steps=steps[:1]))
        executor.workflows.approve(saved.id, saved.version, saved.workflow.behaviour(), bindings.of_workflow(saved.workflow), [])
        saved = executor.workflows.get(saved.id)
        number = iter(range(1000))

        def run() -> None:
            ident = engine.start(saved, 'benchmark', f'k{next(number)}', [])
            while not executor.runs.get(ident).finished:
                time.sleep(0.001)

        found['run one small step with its history, ms'] = timed(run, 30)
        window._timer.stop()
        window.close()
    return found


def measured() -> dict[str, float]:
    done = subprocess.run([sys.executable, str(HERE), '--inside'], capture_output=True, text=True, check=True)
    found = {name: one['median'] for name, one in json.loads(done.stdout).items()}
    subprocess.run([shutil.which('npx') or 'npx', 'playwright', 'test', '--project=measure', '--workers=1'], cwd=WEB, check=True)
    talk, long = (json.loads((CHECKS / f'{name}.json').read_text(encoding='utf-8')) for name in ('streaming', 'long'))
    return found | {
        'first words on screen after sending, ms': talk['steady']['first words on screen after sending, ms'],
        'piece to screen, ms': talk['steady']['piece to screen, ms, median and 95 %'][0],
        'open a chat of 400 messages, ms': long['open, ms'],
        'memory of that chat, MB': long['memory of the page, MB, empty, full, after the answer'][1],
    }


def check() -> int:
    found = measured()
    if any(found[name] > most for name, most in LIMITS.items()):
        # A busy moment is not a loss. What is slow twice is.
        again = measured()
        found = {name: min(value, again[name]) for name, value in found.items()}
    slow = [name for name, most in LIMITS.items() if found[name] > most]
    print('\n'.join(f'{"SLOW" if name in slow else "ok  "} {found[name]:8.1f} of {most:5} {name}' for name, most in LIMITS.items()))
    return 1 if slow else 0


def main() -> None:
    if sys.argv[1:] == ['check']:
        raise SystemExit(check())
    if '--inside' in sys.argv:
        print(json.dumps(inside()))
        return
    old = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / 'AutoPilotStudio'
    sys.path.insert(0, str(ROOT / 'src'))
    from infinexa.ui.window import PAGES

    names = [name for name, _, _ in PAGES]
    sides = {
        'earlier': (old / '.venv/Scripts/python.exe', old / 'src', OLD),
        'next': (ROOT / '.venv/Scripts/python.exe', ROOT / 'src', f'RAIL = {names!r}\n' + NEW),
    }
    raw: dict[str, list[dict]] = {name: [] for name in sides}
    for n in range(STARTS):
        for name in sorted(sides, reverse=bool(n % 2)):
            raw[name].append(start(*sides[name]))
    result: dict[str, object] = {'starts': STARTS, 'first start of each, ms': {k: round(v[0]['window ready, ms']) for k, v in raw.items()}}
    for name, runs in raw.items():
        result[name] = {
            key: summary([v for r in runs for v in (r[key] if isinstance(r[key], list) else [r[key]])]) for key in runs[0] if key != 'processes'
        } | {'processes': runs[0]['processes']}
    done = subprocess.run([sys.executable, str(HERE), '--inside'], capture_output=True, text=True, check=True)
    result['only next'] = json.loads(done.stdout)
    target = ROOT / 'docs/testing/performance.json'
    target.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    quiet.ensure()
    main()
