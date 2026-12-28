"""Start a program so that it, and everything it starts, can be ended together, or so that it is not ended together with this one."""

import contextlib
import ctypes
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any

WINDOWS = sys.platform == 'win32'
# The first thread waits until the program belongs to its group.
_CREATE_SUSPENDED = 0x4


def installed(name: str) -> str:
    """The full path of a program on the search path, or ''.

    Windows also looks in the current folder, even first. A program somebody put there must never run instead.
    """
    folders = [p for p in os.environ.get('PATH', '').split(os.pathsep) if p and Path(p).is_absolute()]
    for folder in folders:
        found = shutil.which(str(Path(folder) / name))
        if found:
            return found
    return ''


class Program:
    """A running program with its descendants.

    On Windows they share a job object, which also ends them when Studio itself is killed. On other systems they share
    a process group.
    """

    def __init__(self, args: list[str], **options: Any):
        self._job: Any = None
        options.setdefault('stdin', subprocess.DEVNULL)
        if not WINDOWS:
            self._process = subprocess.Popen(args, start_new_session=True, **options)
            return
        self._job = _new_job()
        try:
            self._process = subprocess.Popen(
                args,
                creationflags=subprocess.CREATE_NO_WINDOW | _CREATE_SUSPENDED,
                **options,
            )
            self._join_and_resume()
        except BaseException:
            self.close()
            raise

    def _join_and_resume(self) -> None:
        """Put the waiting program into the job before its first instruction.

        A program that already runs could start others outside the job, and one that has already ended cannot be
        added at all: Windows then answers "Access is denied".
        """
        import win32job

        handle = int(self._process._handle)  # type: ignore[attr-defined]  subprocess has no public name for it.
        try:
            win32job.AssignProcessToJobObject(self._job, handle)
            # subprocess closes the handle of the first thread, so the process is resumed as a whole.
            status = ctypes.WinDLL('ntdll').NtResumeProcess(ctypes.c_void_p(handle))
            if status:
                raise OSError(f'The program could not be started ({status & 0xFFFFFFFF:#x}).')
        except BaseException:
            self._process.kill()
            self._process.wait()
            raise

    @property
    def output(self) -> Any:
        """What the program writes, when stdout was a pipe."""
        return self._process.stdout

    def wait(self) -> int:
        return self._process.wait()

    def ended(self) -> bool:
        return self._process.poll() is not None

    @property
    def returncode(self) -> int:
        return self._process.returncode

    def kill(self) -> None:
        """End the program and its descendants, and wait until it is gone."""
        if sys.platform == 'win32':
            self.close()
            self._process.kill()
        else:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(self._process.pid, signal.SIGKILL)
        self._process.wait()

    def close(self) -> None:
        """Let go of the group. On Windows this ends descendants that are still running."""
        if self._job is not None:
            self._job.Close()
            self._job = None


class Running:
    """A process of this user that somebody else may have started. While this is kept, Windows gives its number to no other one."""

    def __init__(self, pid: int):
        import win32api
        import win32con

        try:
            self._handle: Any = win32api.OpenProcess(win32con.SYNCHRONIZE | win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        except win32api.error as error:
            raise ProcessLookupError(f'There is no process {pid}.') from error

    def poll(self, seconds: float | None = 0) -> int | None:
        """Its exit code, or None when it still runs after so many seconds. With None it waits for the end, and Windows wakes it."""
        import win32event
        import win32process

        wait = win32event.INFINITE if seconds is None else int(seconds * 1000)
        if win32event.WaitForSingleObject(self._handle, wait) == win32event.WAIT_TIMEOUT:
            return None
        return win32process.GetExitCodeProcess(self._handle)


class Apart:
    """A program that is no descendant of this one, so that nobody ends it by ending this one or what started this one.

    Terminals of development tools end a program with all its descendants, and find those by their parents. So a short-lived
    process starts the program and ends. After that no parent leads to it any more.
    """

    def __init__(self, relay: list[str], env: dict[str, str]):
        """relay is a command that calls pass_on."""
        self._program: Running | None = None
        between = subprocess.Popen(
            relay, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, env=env
        )
        try:
            assert between.stdout  # noqa: S101
            said = between.stdout.readline().strip()
            if not said.isdigit():
                raise OSError('The program could not be started.')
            # It holds the program until its input ends, so the number cannot belong to another one yet.
            self._program = Running(int(said))
        finally:
            between.communicate()

    def poll(self) -> int | None:
        """Its exit code, or None while it runs."""
        assert self._program  # noqa: S101
        return self._program.poll()


def start_apart(args: list[str], relay: list[str], env: dict[str, str]) -> Apart | subprocess.Popen:
    if WINDOWS:
        return Apart(relay, env)
    nothing = subprocess.DEVNULL
    return subprocess.Popen(args, stdin=nothing, stdout=nothing, stderr=nothing, env=env, start_new_session=True)


def pass_on(args: list[str]) -> int:
    """The short-lived process of Apart."""
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    options: dict[str, Any] = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    try:
        program = subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except PermissionError:
        # The job that this process belongs to lets nobody go, like the one of the tests.
        program = subprocess.Popen(args, creationflags=flags, **options)
    os.write(1, b'%d\n' % program.pid)
    os.read(0, 1)
    return 0


def opened_by_windows() -> bool:
    """Whether the start menu, the desktop or the start of Windows opened this program, and no terminal or tool."""
    import win32api
    import win32con
    import win32process

    try:
        parent = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, os.getppid())
        name = win32process.GetModuleFileNameEx(parent, 0)
    except Exception:  # noqa: BLE001  pywin32 has an error of its own. Who has ended or may not be asked is not the desktop.
        return False
    return os.path.normcase(name) == os.path.normcase(Path(os.environ['SYSTEMROOT']) / 'explorer.exe')


def _new_job():
    import win32job

    # The declared types of pywin32 say that this returns nothing.
    job: Any = win32job.CreateJobObject(None, '')
    kind = win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job, kind)
    limits['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, kind, limits)
    return job
