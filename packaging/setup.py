"""The installer: one file that unpacks the program and runs its install.ps1. scripts/package.py builds it.

Everything it is given goes on to install.ps1, for example -Uninstall or -Target. With --quiet it shows nothing and answers with its exit code.
"""

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
POWERSHELL = Path(os.environ['SYSTEMROOT']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'


def main() -> int:
    name = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))['name']
    given = [a for a in sys.argv[1:] if a != '--quiet']
    with tempfile.TemporaryDirectory(prefix='setup-', ignore_cleanup_errors=True) as folder:
        with zipfile.ZipFile(HERE / 'program.zip') as packed:
            packed.extractall(folder)
        done = subprocess.run(
            [POWERSHELL, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(Path(folder) / 'install.ps1'), *given],
            cwd=tempfile.gettempdir(), stdin=subprocess.DEVNULL, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, check=False,
        )  # fmt: skip
    said = (done.stderr if done.returncode else done.stdout).decode('oem', 'replace').strip()
    if '--quiet' in sys.argv:
        if sys.stderr:
            print(said, file=sys.stderr)
    else:
        text = f'{name} could not be installed.\n\n{said}' if done.returncode else said
        ctypes.WinDLL('user32').MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p(f'{name} Setup'), 0x10 if done.returncode else 0x40)
    return done.returncode


if __name__ == '__main__':
    sys.exit(main())
