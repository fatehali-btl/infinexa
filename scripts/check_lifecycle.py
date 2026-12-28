"""Ends what started the built program in every usual way, and looks whether it goes on: python scripts/check_lifecycle.py

The real window of the program, and Visual Studio Code with a profile of its own, on a desktop that nobody sees. Windows makes no console
window there, so closing one by hand is in docs/testing/INTERACTIVE.md. The terminal of the editor is a real one.
An automation is due every minute, and in each case it has to run on time afterwards. The cases run side by side, because each waits for that.
"""

import json
import os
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
from infinexa.kernel.link import LOCK
from infinexa.kernel.single import Lock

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
        for name in ('web', 'agent'):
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
    cases = {'window': program_window, 'tree': tree, 'worker': worker_restarts, 'editor': editor}
    chosen = sys.argv[1:] or list(cases)
    failed = False
    with tempfile.TemporaryDirectory(prefix='life-', dir=ROOT / '.work', ignore_cleanup_errors=True) as folder, ThreadPoolExecutor(4) as pool:
        base = Path(folder).resolve()
        waiting = {name: pool.submit(cases[name], Case(base, name)) for name in chosen}
        for name, one in waiting.items():
            try:
                print(json.dumps({name: one.result()}, ensure_ascii=False), flush=True)
            except Exception as error:  # noqa: BLE001  The other cases still tell something.
                failed = True
                print(f'FAILED {name}: {type(error).__name__}: {error}', flush=True)
                for log in (base / name / 'data/logs').glob('*.log'):
                    print(f'{log.name}:\n{log.read_text(encoding="utf-8")[-1500:]}', flush=True)
                subprocess.run([str(PROGRAM), '--quit'], env={**os.environ, 'INFINEXA_HOME': str(base / name / 'data')}, timeout=60, check=False)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    quiet.ensure(windows_ok=True)
    main()
