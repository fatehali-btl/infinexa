"""Runs a command where it cannot disturb the person at this computer: python scripts/quiet.py [--windows-ok] <command> …

On Windows the command and everything it starts get a window station of their own. That has its own desktop and its own
clipboard, and nobody sees it, so no window appears, no focus moves and nothing is copied over. The processes have a low
priority, belong to one job, and end with it. A window that opens there would have disturbed the person anywhere else,
so it is reported and counts as a failure, except with --windows-ok. Consoles never get a window there, so they cannot be
noticed in this way. tests/test_architecture.py looks at the places in the code that start programs instead.
"""

import contextlib
import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

INSIDE = 'AUTOPILOT_NEXT_QUIET'
OUT = Path(__file__).resolve().parents[1] / '.work' / 'checks'
WINDOWS = sys.platform == 'win32'
_ALL = 0x000F037F
_DESKTOP = 0x000F01FF
# Kilobytes for windows of the desktop. A desktop that nobody sees gets very little otherwise, and browsers fail then.
_HEAP = 20480


def isolated() -> bool:
    return os.environ.get(INSIDE) == 'desktop'


def _place() -> str:
    """Make the window station and its desktop. They live as long as this process holds them."""
    user = ctypes.WinDLL('user32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32')
    for name in ('GetProcessWindowStation', 'CreateWindowStationW', 'CreateDesktopExW'):
        getattr(user, name).restype = ctypes.c_void_p
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    user.SetProcessWindowStation.argtypes = [ctypes.c_void_p]
    user.GetUserObjectInformationW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    user.CreateDesktopExW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_void_p,
    ]
    before = user.GetProcessWindowStation()
    station = user.CreateWindowStationW(None, 0, _ALL, None)
    if not station:
        raise OSError(ctypes.get_last_error(), 'No separate window station could be made')
    name = ctypes.create_unicode_buffer(256)
    user.GetUserObjectInformationW(station, 2, name, ctypes.sizeof(name), None)
    # A desktop is always made in the station of the process.
    user.SetProcessWindowStation(station)
    desktop = f'quiet-{os.getpid()}'
    made = user.CreateDesktopExW(desktop, None, None, 0, _DESKTOP, None, _HEAP, None)
    error = ctypes.get_last_error()
    user.SetProcessWindowStation(before)
    if not made:
        raise OSError(error, 'No separate desktop could be made')
    return f'{name.value}\\{desktop}'


def _outside(args: list[str]) -> int:
    """Start this script again on the desktop that nobody sees, in a job with a low priority."""
    import win32api
    import win32con
    import win32event
    import win32job
    import win32process

    job = win32job.CreateJobObject(None, '')
    limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limits['BasicLimitInformation']['LimitFlags'] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | win32job.JOB_OBJECT_LIMIT_PRIORITY_CLASS
    limits['BasicLimitInformation']['PriorityClass'] = win32process.BELOW_NORMAL_PRIORITY_CLASS
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
    start = win32process.STARTUPINFO()
    start.lpDesktop = _place()
    start.dwFlags = win32con.STARTF_USESTDHANDLES
    handles = []
    for number, attribute in ((0, 'hStdInput'), (1, 'hStdOutput'), (2, 'hStdError')):
        import msvcrt

        source = os.open(os.devnull, os.O_RDONLY) if number == 0 else number
        me = win32api.GetCurrentProcess()
        handle = win32api.DuplicateHandle(me, msvcrt.get_osfhandle(source), me, 0, True, win32con.DUPLICATE_SAME_ACCESS)
        handles.append(handle)
        setattr(start, attribute, handle)
    flags = win32process.CREATE_NO_WINDOW | win32process.CREATE_SUSPENDED | win32process.BELOW_NORMAL_PRIORITY_CLASS | win32con.CREATE_UNICODE_ENVIRONMENT
    line = subprocess.list2cmdline([sys.executable, __file__, *args])
    process, thread, _, _ = win32process.CreateProcess(None, line, None, None, True, flags, {**os.environ, INSIDE: 'desktop'}, None, start)
    win32job.AssignProcessToJobObject(job, process)
    win32process.ResumeThread(thread)
    try:
        while win32event.WaitForSingleObject(process, 500) == win32event.WAIT_TIMEOUT:
            pass
        return win32process.GetExitCodeProcess(process)
    finally:
        # Also after Ctrl+C: closing the job ends whatever is left.
        job.Close()


def _said(window: int) -> str:
    """The texts inside a message box of another program."""
    import ctypes

    import win32con
    import win32gui

    texts: list[str] = []

    def read(part: int, _: object) -> None:
        text = ctypes.create_unicode_buffer(2000)
        ctypes.windll.user32.SendMessageTimeoutW(part, win32con.WM_GETTEXT, len(text), text, win32con.SMTO_ABORTIFHUNG, 500, None)
        if text.value:
            texts.append(text.value)

    win32gui.EnumChildWindows(window, read, None)
    return ' | '.join(texts)


class Watcher(threading.Thread):
    """Notes every visible window of this desktop."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.found: dict[tuple[str, str], str] = {}
        self.end = threading.Event()

    def run(self) -> None:
        import win32api
        import win32con
        import win32gui
        import win32process

        def look(window: int, _: object) -> None:
            # Windows calls nothing visible on a desktop that nobody sees. The style says what the program wanted.
            if not win32gui.GetWindowLong(window, win32con.GWL_STYLE) & win32con.WS_VISIBLE:
                return
            with contextlib.suppress(Exception):
                left, top, right, bottom = win32gui.GetWindowRect(window)
                if right - left < 2 or bottom - top < 2:
                    return
                number = win32process.GetWindowThreadProcessId(window)[1]
                program = Path(win32process.GetModuleFileNameEx(win32api.OpenProcess(0x0410, False, number), 0)).name
                kind, title = win32gui.GetClassName(window), win32gui.GetWindowText(window)
                # A message box is of use only with what it says.
                if kind == '#32770' and (program, kind) not in self.found:
                    title = f'{title}: {_said(window)}'
                self.found.setdefault((program, kind), title)

        while not self.end.wait(0.05):
            with contextlib.suppress(Exception):
                win32gui.EnumWindows(look, None)


def _inside(command: list[str], windows_ok: bool) -> int:
    watcher = Watcher()
    watcher.start()
    try:
        code = subprocess.run(command, check=False).returncode
    finally:
        time.sleep(0.1)
        watcher.end.set()
        watcher.join(5)
    windows = [{'program': p, 'kind': k, 'title': t} for (p, k), t in watcher.found.items()]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'windows.json').write_text(json.dumps(windows, indent=1, ensure_ascii=False), encoding='utf-8')
    if windows and not windows_ok:
        print(
            'FAILED: these windows would have opened on the desktop:', *[f'  {w["program"]}  {w["kind"]}  {w["title"]}' for w in windows], sep='\n', flush=True
        )
        return code or 3
    return code


def ensure(windows_ok: bool = False) -> None:
    """For a script that always works out of sight: it starts again there, unless it is already there."""
    if WINDOWS and not isolated():
        sys.exit(main(['--windows-ok'] * windows_ok + [sys.executable, *sys.argv]))


def main(args: list[str]) -> int:
    windows_ok = args[:1] == ['--windows-ok']
    command = args[1:] if windows_ok else args
    if not command:
        print(__doc__)
        return 2
    # Windows looks for a program beside Python first, and does not know the ending .cmd.
    command = [shutil.which(command[0]) or command[0], *command[1:]]
    if not WINDOWS:
        return subprocess.run(command, env={**os.environ, INSIDE: '1'}, check=False).returncode
    if isolated():
        return _inside(command, windows_ok)
    return _outside(['--windows-ok'] * windows_ok + command)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
