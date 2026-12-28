"""Installs, updates, rolls back and removes the built program in a folder of its own: python scripts/check_install.py

It uses the last build, runs the real program and touches neither the start menu nor the data of the user.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx

import quiet

ROOT = Path(__file__).resolve().parents[1]
# The last build. It lies beside dist/AutoPilotStudioNext when somebody was using that one.
BUILT = Path(json.loads((ROOT / 'dist/build.json').read_text(encoding='utf-8'))['program']).parent
sys.path.insert(0, str(ROOT / 'src'))
from autopilot_next.kernel.link import LOCK, NOTE
from autopilot_next.kernel.single import Lock
from autopilot_next.server.main import LOCK as WEB
from autopilot_next.server.main import _ask


def main() -> None:
    with tempfile.TemporaryDirectory(prefix='install-', dir=ROOT / '.work', ignore_cleanup_errors=True) as folder:
        base = Path(folder).resolve()
        target, menu, data = base / 'Program files/Studio', base / 'menu', base / 'data'
        menu.mkdir()
        env = {**os.environ, 'AUTOPILOT_NEXT_HOME': str(data), 'QT_QPA_PLATFORM': 'offscreen'}
        for name in ('PYTHONPATH', 'PYTHONHOME'):
            env.pop(name, None)
        program, link = target / 'AutoPilotStudioNext.exe', menu / 'AutoPilot Studio Next.lnk'

        def install(*args: str) -> None:
            script = BUILT / 'install.ps1'
            done = subprocess.run(
                ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Target', str(target), '-Shortcuts', str(menu), *args],
                env=env, capture_output=True, text=True, timeout=120, check=False,
            )  # fmt: skip
            assert done.returncode == 0, done.stdout + done.stderr

        def answers() -> bool:
            try:
                return bool(_ask(data, 'ticket'))
            except (OSError, ValueError, httpx.HTTPError):
                return False

        def start() -> float:
            began = time.monotonic()
            # Without its window, because this would be a real one on the screen of whoever works here.
            subprocess.Popen([str(program), '--no-window'], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            while not (answers() and (data / NOTE).exists()):
                if time.monotonic() - began > 45:
                    logs = '\n'.join(f'{f.name}:\n{f.read_text(encoding="utf-8")[-3000:]}' for f in (data / 'logs').glob('*.log'))
                    raise SystemExit(f'The program did not start.\n{logs}\n{[f.name for f in data.iterdir()]}')
                time.sleep(0.02)
            return round((time.monotonic() - began) * 1000)

        def running() -> bool:
            return Lock(data / WEB).held_elsewhere() or Lock(data / LOCK).held_elsewhere()

        result: dict[str, object] = {}
        # Half a program is refused, and nothing is put into use.
        partial = base / 'partial'
        shutil.copytree(BUILT, partial)
        (partial / '_internal/base_library.zip').unlink()
        refused = subprocess.run(
            ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(partial / 'install.ps1'), '-Target', str(target), '-Shortcuts', str(menu)],
            env=env, capture_output=True, text=True, timeout=120, check=False,
        )  # fmt: skip
        assert refused.returncode != 0, 'An incomplete program must not be installed.'
        assert not target.exists()
        result['incomplete program refused'] = True
        # What an earlier try left behind is removed, also when a virus scanner still holds a file of it for some seconds.
        left = target.with_name('Studio-new')
        (left / '_internal').mkdir(parents=True)
        (left / program.name).write_bytes(b'')
        held = (left / '_internal/held.dll').open('wb')
        threading.Timer(4, held.close).start()
        install()
        assert held.closed
        result['installed over a rest that was still held'] = True
        assert program.exists()
        assert link.exists()
        result['installed'] = True
        starts = [start()]
        (target / 'version-one.txt').write_text('one')
        assert running()
        install()
        assert not running(), 'An update ends the program first.'
        assert not (target / 'version-one.txt').exists()
        result['updated while it was running'] = True
        ends = []
        for _ in range(4):
            starts.append(start())
            began = time.monotonic()
            assert subprocess.run([str(program), '--quit'], env=env, timeout=60, check=False).returncode == 0
            ends.append(round((time.monotonic() - began) * 1000))
            assert not running()
        result['packaged start until both processes are ready, ms'] = starts
        result['quit until both processes ended, ms'] = ends
        install('-Rollback')
        assert (target / 'version-one.txt').exists()
        result['rolled back'] = True
        install('-Uninstall')
        assert not target.exists()
        assert not link.exists()
        assert (data / 'studio-next.sqlite').exists(), 'Data stay.'
        result['removed, data kept'] = True
        assert 'Traceback' not in (data / 'logs/web.log').read_text(encoding='utf-8')
    (ROOT / 'dist/install-check.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    quiet.ensure()
    main()
