"""Open an application and leave it open. Other steps end every program they start."""

import os
import subprocess
import sys
import time
from pathlib import Path

from autopilot_next.agent.operations.base import Field, Step
from autopilot_next.kernel.environment import for_applications
from autopilot_next.kernel.status import Status

# How long an application is watched for an immediate failure.
SETTLE = 1.5


def programs_running():
    """Full paths of the running programs that this user may see."""
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes

        import win32process

        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.QueryFullProcessImageNameW.argtypes = (
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        )
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        for pid in win32process.EnumProcesses():
            handle = kernel.OpenProcess(0x1000, False, pid)
            if handle:
                try:
                    name = ctypes.create_unicode_buffer(32768)
                    size = wintypes.DWORD(len(name))
                    if kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
                        yield name.value
                finally:
                    kernel.CloseHandle(handle)
    elif sys.platform == 'darwin':
        yield from subprocess.run(['/bin/ps', '-Axo', 'comm='], capture_output=True, text=True, timeout=10, check=False).stdout.splitlines()
    else:
        for link in Path('/proc').glob('[0-9]*/exe'):
            try:
                yield str(link.readlink())
            except OSError:
                continue


def is_running(app):
    def same(path):
        return os.path.normcase(os.path.realpath(path))

    wanted = same(app)
    if app.suffix == '.app':
        return any(same(p).startswith(wanted + os.sep) for p in programs_running())
    return any(same(p) == wanted for p in programs_running())


def open_app(task, a, dry):
    app = Path(a['app'])
    if is_running(app):
        task.log(app.name + ' is already open')
        return Status.NOT_APPLICABLE
    if dry:
        task.log('Would open ' + app.name)
        return None
    windows = sys.platform == 'win32'
    try:
        process = subprocess.Popen(
            ['open', str(app)] if app.suffix == '.app' else [str(app)],
            cwd=task.folder,
            env=for_applications(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=not windows,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if windows else 0,
        )
    except OSError as error:
        if getattr(error, 'winerror', 0) == 740:
            raise ValueError(app.name + ' asks for administrator rights. Open it yourself, or choose another app.') from None
        raise ValueError(app.name + ' could not be opened. Check that it still works when you open it yourself.') from None
    task.log('Opened ' + app.name)
    end = time.monotonic() + max(SETTLE, a['waitSeconds'])
    while time.monotonic() < end:
        task.check()
        # Some programs hand over to a running part of themselves and end with 0.
        if process.poll():
            raise ValueError(f'{app.name} closed at once with code {process.returncode}.')
        task.stop.wait(0.1)
    return None


def check_app(a, folder, check_resources):
    app = Path(a['app'])
    kind = dict(win32=('.exe',), darwin=('.app', '')).get(sys.platform, None)
    if not app.is_absolute() or (check_resources and not (app.is_dir() if app.suffix == '.app' else app.is_file())):
        raise ValueError('Choose the application to open.')
    if kind and app.suffix.lower() not in kind:
        raise ValueError(
            'Choose an application, not a document or script.' if sys.platform != 'win32' else 'Choose the program file of the application. It ends in .exe.'
        )
    if a['waitSeconds'] > 3600:
        raise ValueError('Wait at most 3600 seconds before the next step.')


OPEN_APP = Step(
    'Open app',
    'grid',
    'Applications',
    'Open an application and leave it open.',
    'The application',
    'Opens the application with your account. It stays open after the run. It is not opened twice. A later update of it needs no new approval.',
    open_app,
    fields=(
        Field('app', 'Application', 'app'),
        Field('waitSeconds', 'Wait before the next step (seconds)', 'size', 0, 'optional'),
    ),
    check=check_app,
    summary=lambda a: Path(a['app']).stem,
    folder_label='Start in folder',
    sensitive=True,
    shares_folder=True,
    at_home=True,
)
