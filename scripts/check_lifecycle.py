"""Ends what started the built program in every usual way, and looks whether it goes on: python scripts/check_lifecycle.py

The real window of the program, and Visual Studio Code with a profile of its own, on a desktop that nobody sees. Windows makes no console
window there, so closing one by hand is in docs/testing/INTERACTIVE.md. The terminal of the editor is a real one.
The background process is also killed while no interface runs, in the middle of a run, again and again, and right before the program is ended.
An automation is due every minute, and in each case it has to run on time afterwards. The cases run side by side, because each waits for that.
"""

import contextlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import check_install
import program_log
import quiet
from check_install import NOTE, WEB, Person, leave, ready

ROOT = Path(__file__).resolve().parents[1]
from infinexa import brand
from infinexa.agent import bindings
from infinexa.app.services import Services
from infinexa.domain.workflow import ScheduleTrigger, Step, Workflow
from infinexa.kernel.link import GUARD, LOCK
from infinexa.kernel.losses import LIMIT
from infinexa.kernel.single import Lock
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.database import FILE

PROGRAM = Path(check_install.MADE['program'])
CODE = Path(os.environ['LOCALAPPDATA']) / 'Programs/Microsoft VS Code/Code.exe'
# One minute is the shortest time between two starts.
DUE = 95


def until(true: Callable[[], Any], seconds: float, what: str) -> Any:
    end = time.monotonic() + seconds
    while not (found := true()):
        assert time.monotonic() < end, f'Waited {seconds} s for {what}'
        time.sleep(0.1)
    return found


def window(title: str, seconds: float = 60, kind: str = '') -> int:
    """The window with this in its title. Windows calls nothing visible here, so the style has to say it."""
    import win32con
    import win32gui

    def look() -> int:
        found: list[int] = []

        def one(handle: int, _: object) -> None:
            shown = win32gui.GetWindowLong(handle, win32con.GWL_STYLE) & win32con.WS_VISIBLE
            if shown and title in win32gui.GetWindowText(handle) and kind in win32gui.GetClassName(handle):
                found.append(handle)

        win32gui.EnumWindows(one, None)
        return found[0] if found else 0

    return until(look, seconds, f'a window with "{title}"')


def close(handle: int) -> None:
    import win32con
    import win32gui

    win32gui.PostMessage(handle, win32con.WM_CLOSE, 0, 0)


def held(data: Path, name: str) -> bool:
    return (data / name).exists() and Lock(data / name).held_elsewhere()


def worker(data: Path) -> int:
    return json.loads((data / NOTE).read_text(encoding='utf-8'))['pid']


class Case:
    """The program with data of its own and an automation that is due every minute."""

    def __init__(self, base: Path, name: str):
        self.name, self.data, self.folder = name, base / name / 'data', base / name / 'files ü'
        self.folder.mkdir(parents=True)
        (self.folder / 'a.txt').write_text('a')
        self.env = {**os.environ, 'INFINEXA_HOME': str(self.data)}
        for variable in ('PYTHONPATH', 'PYTHONHOME'):
            self.env.pop(variable, None)
        self.app = ''

    def schedule(self) -> None:
        until(lambda: ready(self.data), 60, 'the program')
        person = Person(self.data)
        found = next(t for t in person.get('templates') if t['id'] == 'space')
        values = found['values'] | {'folder': str(self.folder), 'minimumGB': 1}
        values['schedule'] = values['schedule'] | {'cron': '* * * * *'}
        saved = person.send('POST', 'apps', {'definition': found['definition'], 'values': values})
        person.send('POST', f'apps/{saved["id"]}/approve', {'version': saved['version']})
        self.app = person.get(f'apps/{saved["id"]}')['workflow_id']

    def script(self, name: str, cron: str, seconds: int = 0, missed: str = 'run_once') -> str:
        """An approved automation that writes one line when it begins and one when it is done."""
        lines = ["open('begun.txt', 'a').write('x\\n')", 'import time', f'time.sleep({seconds})', "open('done.txt', 'a').write('x\\n')"]
        # A folder of its own, because two automations never work in the same one at once.
        (self.folder / name).mkdir()
        params = {'folder': str(self.folder / name), 'language': 'Python', 'program': sys.executable, 'script': '\n'.join(lines)}
        flow = Workflow(name=name, trigger=ScheduleTrigger(cron=cron, missed=missed), steps=(Step(id='write', capability='script.run', params=params),))
        flows = Services(self.data, MemoryVault()).workflows
        saved = flows.save(flow)
        flows.approve(saved.id, saved.version, flow.behaviour(), bindings.of_workflow(flow), [])
        return saved.id

    def lines(self, name: str, which: str) -> int:
        file = self.folder / name / f'{which}.txt'
        return len(file.read_text().splitlines()) if file.exists() else 0

    def started(self, workflow: str) -> list[tuple[str, str, str]]:
        """Key of the start, state and reason of each run, oldest first."""
        with contextlib.closing(sqlite3.connect(self.data / FILE, timeout=20)) as c:
            return c.execute('select start_key,state,reason from runs where workflow=? order by started', (workflow,)).fetchall()

    def end_interface(self) -> None:
        Person(self.data).send('POST', 'quit', {})
        until(lambda: not held(self.data, WEB), 20, 'the end of the interface')

    def lose_worker(self) -> int:
        lost = worker(self.data)
        subprocess.run(['taskkill', '/F', '/PID', str(lost)], capture_output=True, check=True)
        return lost

    def next_worker(self, lost: int, seconds: float = 30) -> int:
        def look() -> int:
            try:
                return 0 if (now := worker(self.data)) == lost or not held(self.data, LOCK) else now
            except (OSError, ValueError):
                return 0

        return until(look, seconds, f'the next background process ({self.name})')

    def runs(self) -> list[tuple[float, str, str]]:
        """Read from the data, because the interface may have ended on purpose."""
        from infinexa.persistence.database import FILE, Database
        from infinexa.persistence.runs import Runs

        return [(r.started, r.state.value, r.reason) for r in Runs(Database(self.data / FILE)).recent() if r.workflow == self.app]

    def goes_on(self) -> str:
        """The automation is started by its schedule after now and completes."""
        now = time.time()
        found = until(lambda: [r for r in self.runs() if r[0] > now and r[1] != 'Running'], DUE, f'the schedule ({self.name})')
        assert found[-1][1:] == ('Completed', 'Schedule'), found
        return time.strftime('%H:%M:%S', time.localtime(found[-1][0]))

    def end(self, closed: float | None = None) -> None:
        leave(PROGRAM, self.data, self.env)
        assert not held(self.data, GUARD), 'The guard ends with the program.'
        for name in ('web', 'agent', 'guard'):
            faults = program_log.faults((self.data / f'logs/{name}.log').read_text(encoding='utf-8'), closed)
            assert not faults, '\n'.join(faults)


def program_window(case: Case) -> dict[str, object]:
    """The window of the program is minimised and closed, and then the interface is ended."""
    import win32con
    import win32gui

    subprocess.Popen([str(PROGRAM)], env=case.env)
    shown = window(brand.NAME, kind='Chrome')
    case.schedule()
    before = worker(case.data)
    result: dict[str, object] = {}
    win32gui.ShowWindow(shown, win32con.SW_SHOWMINNOACTIVE)
    until(lambda: win32gui.IsIconic(shown), 10, 'the minimised window')
    time.sleep(1)
    assert Person(case.data).get('state')['agent']['ready']
    result['window minimised'] = 'interface and worker go on'
    closed = time.time()
    close(shown)
    until(lambda: not win32gui.IsWindow(shown), 20, 'the end of the window')
    time.sleep(1)
    assert Person(case.data).get('state')['agent']['ready']
    result['window closed'] = 'interface and worker go on'
    Person(case.data).send('POST', 'quit', {})
    until(lambda: not held(case.data, WEB), 20, 'the end of the interface')
    assert held(case.data, LOCK)
    result['interface ended, automation started by its schedule at'] = case.goes_on()
    assert worker(case.data) == before
    case.end(closed)
    return result


def tree(case: Case) -> dict[str, object]:
    """Ended together with all descendants, as terminals of coding agents do it."""
    keep = 'import subprocess, sys, time\nsubprocess.Popen(sys.argv[1:])\ntime.sleep(600)'
    terminal = subprocess.Popen([sys.executable, '-c', keep, str(PROGRAM)], env=case.env | {'INFINEXA_QUIET': '1'})
    case.schedule()
    before = worker(case.data)
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(terminal.pid)], capture_output=True, check=True)
    terminal.wait(10)
    time.sleep(1)
    assert held(case.data, WEB)
    assert held(case.data, LOCK)
    result: dict[str, object] = {'terminal ended with all descendants, automation started by its schedule at': case.goes_on()}
    assert worker(case.data) == before
    case.end()
    return result


def worker_restarts(case: Case) -> dict[str, object]:
    subprocess.Popen([str(PROGRAM)], env=case.env | {'INFINEXA_QUIET': '1'})
    case.schedule()
    before = worker(case.data)
    subprocess.run(['taskkill', '/F', '/PID', str(before)], capture_output=True, check=True)
    person = Person(case.data)
    until(lambda: person.get('state')['agent']['ready'] and worker(case.data) != before, 20, 'the next worker')
    result: dict[str, object] = {'worker killed, came back by itself, automation started by its schedule at': case.goes_on()}
    case.end()
    return result


def alone(case: Case) -> dict[str, object]:
    """No interface runs, and the background process is killed in the middle of a run."""
    subprocess.Popen([str(PROGRAM)], env=case.env | {'INFINEXA_QUIET': '1'})
    until(lambda: ready(case.data) and held(case.data, GUARD), 60, 'the program and its guard')
    quick, slow = case.script('quick', '* * * * *'), case.script('slow', '* * * * *', 12)
    case.end_interface()
    until(lambda: case.lines('slow', 'begun') == 1 and case.started(quick) and case.started(quick)[-1][1] == 'Completed', DUE, 'the first runs')
    began = time.monotonic()
    lost = case.lose_worker()
    now = case.next_worker(lost)
    result: dict[str, object] = {'killed during a run without an interface, back after, s': round(time.monotonic() - began, 1)}
    until(lambda: case.started(slow)[0][1] == 'Unknown', 10, 'the word about the run that was cut off')
    # The next minute has to be started once by the new one. What was cut off stays cut off.
    until(lambda: case.started(slow)[-1][1] == 'Completed' and len(case.started(quick)) > 1, DUE + 15, 'the next runs')
    case.end()
    for name, runs in (('quick', case.started(quick)), ('slow', case.started(slow))):
        minutes = [int(key.rsplit(':', 1)[1]) for key, _, _ in runs]
        assert minutes == list(range(minutes[0], minutes[-1] + 60, 60)), f'One run for each minute: {runs}'
        assert case.lines(name, 'begun') == len(runs), f'Nothing was begun twice: {runs}'
        assert case.lines(name, 'done') == sum(state == 'Completed' for _, state, _ in runs), runs
        assert all(reason == 'Schedule' for _, _, reason in runs), runs
        result[f'{name} runs'] = [state for _, state, _ in runs]
    assert [state for _, state, _ in case.started(slow)].count('Unknown') == 1
    log = (case.data / 'logs/guard.log').read_text(encoding='utf-8')
    watched = re.findall(r'Guard (\d+) looks after the background process (\d+)', log)
    assert [int(w) for _, w in watched] == [lost, now], watched
    assert len({g for g, _ in watched}) == 1, watched
    time.sleep(6)
    assert not held(case.data, LOCK), 'Ending the program is no loss.'
    result['ended by a person'] = 'interface, background process and guard ended, nothing came back'
    return result


def limit(case: Case) -> dict[str, object]:
    """Killed again and again. It must stop at some time, and a person can start it again."""
    env = case.env | {'INFINEXA_QUIET': '1'}
    subprocess.Popen([str(PROGRAM)], env=env)
    until(lambda: ready(case.data) and held(case.data, GUARD), 60, 'the program and its guard')
    case.end_interface()
    waited = []
    for _ in range(LIMIT):
        began = time.monotonic()
        case.next_worker(case.lose_worker(), 60)
        waited.append(round(time.monotonic() - began, 1))
        time.sleep(1)
    case.lose_worker()
    until(lambda: not held(case.data, GUARD), 20, 'the guard to give up')
    time.sleep(5)
    assert not held(case.data, LOCK)
    subprocess.Popen([str(PROGRAM)], env=env)
    until(lambda: ready(case.data) and held(case.data, GUARD), 60, 'the program that a person opened again')
    assert Person(case.data).get('state')['agent']['ready']
    # Ended while the next one is awaited.
    case.lose_worker()
    until((case.data / 'agent-lost.json').exists, 10, 'the guard to notice')
    leave(PROGRAM, case.data, case.env)
    time.sleep(6)
    assert not held(case.data, LOCK)
    assert not held(case.data, GUARD)
    return {'back after, s': waited, 'then': 'given up, and works again after a person opened it', 'ended during the pause': 'stays ended'}


def missed(case: Case) -> dict[str, object]:
    """Starts that fell into a time without the program."""
    env = case.env | {'INFINEXA_QUIET': '1'}

    def once() -> None:
        subprocess.Popen([str(PROGRAM)], env=env)
        until(lambda: ready(case.data), 60, 'the program')
        time.sleep(4)
        leave(PROGRAM, case.data, case.env)

    once()
    now = time.time()
    hour, day = time.localtime(now - 600), time.localtime(now - 2 * 86400)
    weekly = f'{day.tm_min} {day.tm_hour} * * {day.tm_wday + 1 if day.tm_wday < 6 else 0}'
    made = {
        'ten minutes ago, catch up': (case.script('caught', f'{hour.tm_min} * * * *'), now - 900, 1),
        'ten minutes ago, skip': (case.script('skipped', f'{hour.tm_min} * * * *', missed='skip'), now - 900, 0),
        'two days ago, weekly, catch up': (case.script('week', weekly), now - 3 * 86400, 1),
    }
    with contextlib.closing(sqlite3.connect(case.data / FILE, timeout=20)) as c, c:
        c.executemany('update watching set cursor=? where workflow=?', [(cursor, ident) for ident, cursor, _ in made.values()])
    once()
    once()
    result: dict[str, object] = {}
    for name, (ident, _, count) in made.items():
        runs = case.started(ident)
        assert len(runs) == count, (name, runs)
        assert all(run[1:] == ('Completed', 'Schedule, after a missed start') for run in runs), runs
        result[name] = f'{len(runs)} runs after two starts of the program'
    assert (case.lines('caught', 'done'), case.lines('skipped', 'done'), case.lines('week', 'done')) == (1, 0, 1)
    return result


def editor(case: Case) -> dict[str, object]:
    """Opened in the terminal of Visual Studio Code, which is then closed."""
    if not CODE.is_file():
        return {'Visual Studio Code': 'NOT CHECKED, it is not installed here'}
    base = case.data.parent
    project, profile = base / f'project-{case.name}', base / 'profile'
    (project / '.vscode').mkdir(parents=True)
    (profile / 'User').mkdir(parents=True)
    task = {'label': 'open', 'type': 'process', 'command': 'cmd.exe', 'args': ['/k', str(PROGRAM)], 'runOptions': {'runOn': 'folderOpen'}}
    (project / '.vscode/tasks.json').write_text(json.dumps({'version': '2.0.0', 'tasks': [task]}), encoding='utf-8')
    settings = {
        'task.allowAutomaticTasks': 'on', 'security.workspace.trust.enabled': False, 'telemetry.telemetryLevel': 'off', 'update.mode': 'none',
        'extensions.autoUpdate': False, 'extensions.autoCheckUpdates': False, 'workbench.enableExperiments': False, 'window.confirmBeforeClose': 'never',
        'terminal.integrated.confirmOnExit': 'never', 'terminal.integrated.enablePersistentSessions': False,
    }  # fmt: skip
    (profile / 'User/settings.json').write_text(json.dumps(settings), encoding='utf-8')
    env = {k: v for k, v in case.env.items() if not k.startswith(('VSCODE_', 'ELECTRON_'))} | {'INFINEXA_QUIET': '1'}
    options = ['--user-data-dir', str(profile), '--extensions-dir', str(base / 'extensions'), '--disable-extensions', '--disable-gpu', '--skip-welcome']
    code = subprocess.Popen([str(CODE), *options, '--new-window', str(project)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shown = window(project.name)
    case.schedule()
    before = worker(case.data)
    close(shown)
    try:
        code.wait(30)
    except subprocess.TimeoutExpired:
        raise AssertionError('Visual Studio Code did not close.') from None
    time.sleep(2)
    assert held(case.data, WEB)
    assert held(case.data, LOCK)
    result: dict[str, object] = {'Visual Studio Code closed, automation started by its schedule at': case.goes_on()}
    assert worker(case.data) == before
    case.end()
    return result


def main() -> None:
    cases = {'window': program_window, 'tree': tree, 'worker': worker_restarts, 'editor': editor, 'alone': alone, 'limit': limit, 'missed': missed}
    chosen = sys.argv[1:] or list(cases)
    failed = False
    with tempfile.TemporaryDirectory(prefix='life-', dir=ROOT / '.work', ignore_cleanup_errors=True) as folder, ThreadPoolExecutor(7) as pool:
        base = Path(folder).resolve()
        waiting = {name: pool.submit(cases[name], Case(base, name)) for name in chosen}
        for name, one in waiting.items():
            try:
                print(json.dumps({name: one.result()}, ensure_ascii=False), flush=True)
            except Exception as error:  # noqa: BLE001  The other cases still tell something.
                failed = True
                print(f'FAILED {name}: {type(error).__name__}: {error}', flush=True)
                with contextlib.suppress(sqlite3.Error), contextlib.closing(sqlite3.connect(base / name / 'data' / FILE)) as c:
                    print(c.execute("select state,detail from run_steps where state<>'Completed'").fetchmany(5), flush=True)
                for log in (base / name / 'data/logs').glob('*.log'):
                    print(f'{log.name}:\n{log.read_text(encoding="utf-8")[-1500:]}', flush=True)
                subprocess.run([str(PROGRAM), '--quit'], env={**os.environ, 'INFINEXA_HOME': str(base / name / 'data')}, timeout=60, check=False)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    quiet.ensure(windows_ok=True)
    main()
