"""The installer: one file that unpacks the program and runs its install.ps1. scripts/package.py builds it.

Everything it is given goes on to install.ps1, for example -Uninstall or -Target. With --quiet it shows nothing and answers with its exit code.
After an installation it asks whether to open the program.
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


ERROR, INFORMATION, YES_NO, YES = 0x10, 0x40, 0x04, 6


def show(text: str, title: str, kind: int) -> int:
    return ctypes.WinDLL('user32').MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p(title), kind)


def installed(given: list[str], executable: str) -> Path | None:
    """The program that was installed. None after going back or removing."""
    names = [a.lower() for a in given]
    if '-uninstall' in names or '-rollback' in names:
        return None
    folder = Path(given[names.index('-target') + 1]) if '-target' in names else Path(os.environ['LOCALAPPDATA']) / 'Programs' / executable
    program = folder / f'{executable}.exe'
    return program if program.is_file() else None


def launch(program: Path) -> None:
    # This file unpacked itself. The program must not take those files for its own.
    ctypes.WinDLL('kernel32').SetDllDirectoryW(None)
    subprocess.Popen([str(program)], cwd=program.parent, env={**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}, close_fds=True)


def main() -> int:
    brand = json.loads((HERE / 'brand.json').read_text(encoding='utf-8'))
    name = brand['name']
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
        title = f'{name} Setup'
        if done.returncode:
            show(f'{name} could not be installed.\n\n{said}', title, ERROR)
        elif program := installed(given, brand['executable']):
            if show(f'{name} is installed. You find it in the Start menu.\n\nOpen {name} now?', title, INFORMATION | YES_NO) == YES:
                launch(program)
        else:
            show(said, title, INFORMATION)
    return done.returncode


if __name__ == '__main__':
    sys.exit(main())
