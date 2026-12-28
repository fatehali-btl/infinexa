"""Opens the window of the built program on a desktop that nobody sees: python scripts/check_window.py

It proves that the window appears with its title and that the program ends. It cannot prove how focus, the taskbar, several
screens or a screen reader behave. Those are in docs/testing/INTERACTIVE.md.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import quiet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from infinexa import brand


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
        assert 'Traceback' not in (Path(folder) / 'logs/web.log').read_text(encoding='utf-8')


if __name__ == '__main__':
    quiet.ensure(windows_ok=True)
    main()
