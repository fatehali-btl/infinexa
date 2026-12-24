"""Start a program so that it, and everything it starts, can be ended together."""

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


def _new_job():
    import win32job

    # The declared types of pywin32 say that this returns nothing.
    job: Any = win32job.CreateJobObject(None, '')
    kind = win32job.JobObjectExtendedLimitInformation
    limits = win32job.QueryInformationJobObject(job, kind)
    limits['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, kind, limits)
    return job
