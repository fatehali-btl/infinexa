"""What ties the application to the desktop. The names come from brand.json."""

import contextlib
import ctypes
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from infinexa import brand
from infinexa.kernel import legacy

# Set by tests. Nothing may then reach the desktop of the person who works here. "desktop" says that there is another
# one that nobody sees, so a window is possible, but only with a browser profile of its own.
QUIET = 'INFINEXA_QUIET'
# Windows groups windows and finds the taskbar picture by this.
TASKBAR_ID = brand.TASKBAR
_RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'
_ENTRY = brand.STORAGE


def identify() -> None:
    """Before the first window, or Windows shows the picture of Python."""
    if sys.platform == 'win32':
        ctypes.OleDLL('shell32').SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(TASKBAR_ID))


def open_at_sign_in(on: bool, command: list[str]) -> None:
    if sys.platform != 'win32':
        raise OSError('Starting at sign-in is supported only on Windows so far.')
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
        if on:
            winreg.SetValueEx(key, _ENTRY, 0, winreg.REG_SZ, subprocess.list2cmdline(command))
        else:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(key, _ENTRY)


def opens_at_sign_in() -> bool:
    """What Windows really has, not what a setting says."""
    if sys.platform != 'win32':
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
            return bool(winreg.QueryValueEx(key, _ENTRY)[0])
    except OSError:
        return False


def take_over_sign_in(command: list[str]) -> bool:
    """When the earlier name of this product starts at sign-in, this one does so in its place."""
    if sys.platform != 'win32':
        return False
    import winreg

    with contextlib.suppress(FileNotFoundError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN, access=winreg.KEY_READ | winreg.KEY_WRITE) as key:
        winreg.QueryValueEx(key, legacy.STORAGE)
        open_at_sign_in(True, command)
        winreg.DeleteValue(key, legacy.STORAGE)
        return True
    return False


def tell(text: str) -> None:
    """For a start that fails before there is any window. A program without a console would otherwise end without a word."""
    if os.environ.get(QUIET) or sys.platform != 'win32':
        print(text, file=sys.stderr, flush=True)
        return
    ctypes.WinDLL('user32').MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p(brand.NAME), 0x40)


def signed_in_at() -> float:
    """When the person signed in to this computer. The start of Windows is no use, because a fast start keeps the old one."""
    if sys.platform != 'win32':
        raise OSError('Starting an app after sign-in is supported only on Windows so far.')
    import win32api
    import win32security

    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32security.TOKEN_QUERY)
    ident = win32security.GetTokenInformation(token, win32security.TokenStatistics)['AuthenticationId']
    # The declared type is a tuple, but Windows answers with names.
    session: Any = win32security.LsaGetLogonSessionData(ident)
    return session['LogonTime'].timestamp()


def signing_out() -> bool:
    """Whether Windows is ending the session, and with it every program."""
    return sys.platform == 'win32' and bool(ctypes.WinDLL('user32').GetSystemMetrics(0x2000))


def show_folder(path: str | Path) -> None:
    """Open a folder, or the folder of a file with the file marked. The file itself is never opened."""
    place = Path(path)
    if not place.exists():
        raise FileNotFoundError(f'{place} is no longer there.')
    if os.environ.get(QUIET):
        return
    if sys.platform == 'win32':
        explorer = Path(os.environ.get('SYSTEMROOT', r'C:\Windows'), 'explorer.exe')
        # Explorer reads its arguments in its own way, so the line is written out.
        subprocess.Popen(f'"{explorer}" "{place}"' if place.is_dir() else f'"{explorer}" /select,"{place}"')
    else:
        subprocess.Popen(['/usr/bin/open' if sys.platform == 'darwin' else '/usr/bin/xdg-open', str(place if place.is_dir() else place.parent)])
