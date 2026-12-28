"""Opens the window of the built program on a desktop that nobody sees: python scripts/check_window.py

It proves that the window appears with its title and that the program ends, and that the setup file asks at its end whether to open the
program and does what was answered. It cannot prove how focus, the taskbar, several
screens or a screen reader behave. Those are in docs/testing/INTERACTIVE.md.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import check_install
import quiet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from infinexa import brand

# A browser that closes cuts its connection, and Python on Windows notes that. Nothing else may stand in the log as an error of Python.
CUT_OFF = re.compile(
    r'Exception in callback _ProactorBasePipeTransport\._call_connection_lost\(None\)\n.*\nTraceback.*\n(?:  .*\n)+ConnectionResetError: \[WinError 10054\].*\n'
)


def setup_asks() -> dict[str, bool]:
    """Installs with the setup file like a person, and answers its question with No and then with Yes."""
    import win32con
    import win32gui

    with (
        check_install.list_of_programs() as (_, registry),
        tempfile.TemporaryDirectory(prefix='setup-', dir=ROOT / '.work', ignore_cleanup_errors=True) as made,
    ):
        base = Path(made).resolve()
        target, menu, data = base / 'Program files ü/Studio', base / 'menu', base / 'data'
        menu.mkdir()
        env = {**os.environ, 'LOCALAPPDATA': str(base / 'local'), 'INFINEXA_HOME': str(data)}
        result = {}
        for answer in (win32con.IDNO, win32con.IDYES):
            process = subprocess.Popen([str(check_install.SETUP), '-Target', str(target), '-Shortcuts', str(menu), '-Registry', registry], env=env)
            began, window = time.monotonic(), 0
            while not window and process.poll() is None and time.monotonic() - began < 90:
                time.sleep(0.05)
                window = win32gui.FindWindow('#32770', f'{brand.NAME} Setup')
            assert window, 'The setup file did not ask.'
            win32gui.PostMessage(window, win32con.WM_COMMAND, answer, 0)
            assert process.wait(30) == 0
            began = time.monotonic()
            while not check_install.ready(data) and time.monotonic() - began < (40 if answer == win32con.IDYES else 4):
                time.sleep(0.05)
            result['opened after Yes' if answer == win32con.IDYES else 'opened after No'] = check_install.ready(data)
        check_install.leave(target / check_install.PROGRAM, data, env)
    assert result == {'opened after No': False, 'opened after Yes': True}, result
    return result


def main() -> None:
    import win32con
    import win32gui

    program = Path(json.loads((ROOT / 'dist/build.json').read_text(encoding='utf-8'))['program'])
    with tempfile.TemporaryDirectory(prefix='window-', dir=ROOT / '.work', ignore_cleanup_errors=True) as folder:
        env = {**os.environ, 'INFINEXA_HOME': folder}
        began, found = time.monotonic(), {}

        def look(window: int, _: object) -> None:
            title = win32gui.GetWindowText(window)
            if win32gui.GetWindowLong(window, win32con.GWL_STYLE) & win32con.WS_VISIBLE and brand.NAME in title:
                found[window] = title

        process = subprocess.Popen([str(program)], env=env)
        try:
            while not found and time.monotonic() - began < 40:
                time.sleep(0.05)
                win32gui.EnumWindows(look, None)
            assert found, 'No window appeared.'
            window, title = next(iter(found.items()))
            print(json.dumps({'seconds': round(time.monotonic() - began, 2), 'title': title, 'kind': win32gui.GetClassName(window)}, ensure_ascii=False))
            win32gui.PostMessage(window, win32con.WM_CLOSE, 0, 0)
        finally:
            assert subprocess.run([str(program), '--quit'], env=env, timeout=60, check=False).returncode == 0
        assert process.wait(20) == 0
        said = CUT_OFF.sub('', (Path(folder) / 'logs/web.log').read_text(encoding='utf-8'))
        assert 'Traceback' not in said, said[-4000:]
    # Last, because the browser may show the window that it opens for a moment longer than the program runs.
    print(json.dumps(setup_asks()))


if __name__ == '__main__':
    quiet.ensure(windows_ok=True)
    main()
