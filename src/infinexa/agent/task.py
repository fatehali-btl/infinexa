"""What a step can do while it runs: start programs, use Git, write to the log and notice a stop."""

import os
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

from infinexa.kernel.environment import without_keys
from infinexa.kernel.outcomes import Cancelled
from infinexa.kernel.programs import Program, installed
from infinexa.kernel.redaction import clean
from infinexa.persistence.database import Database

OUTPUT_LIMIT = 60000
# Bytes that Studio reads from a tool it uses itself, such as Git.
READ_LIMIT = 4_000_000
PRINTED = '\nOutput: '
PROBLEMS = '\nError output: '


class Output(str):
    """What a program printed. It is the result the user asked for, so it is kept longer than a log line."""

    __slots__ = ()


def printed(detail: str) -> str | None:
    """What the program of one step printed, taken from its log. None when it was not kept."""
    _, found, text = detail.partition(PRINTED)
    if not found:
        return None
    end = text.rfind(PROBLEMS)
    return (text if end < 0 else text[:end]).strip()


def reported(detail: str, step: str) -> str:
    """What a ready step found or did, taken from its log, without the name of the step in front."""
    first, _, rest = detail.partition('\n')
    return (rest if first.strip() == step else detail).strip()


def decoded(data: bytes) -> str:
    """Programs write UTF-8 or, on Windows, often the older console encoding."""
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError as error:
        # The last character may be cut in half at the limit.
        if error.start >= len(data) - 3:
            return data[: error.start].decode('utf-8-sig')
        return data.decode('oem' if sys.platform == 'win32' else 'utf-8', errors='replace')


class Task:
    """One step at work."""

    def __init__(self, folder: str | Path, stop: threading.Event, timeout: float, log: Callable[[object], None]):
        self.folder = Path(folder)
        self.stop = stop
        self.deadline = time.monotonic() + timeout
        self.log = log
        # Files from an earlier step or the trigger, and the folder they must still be in.
        self.files: tuple[Path, ...] | None = None
        self.files_root: Path | None = None
        # What this step hands to later ones: its files, and how many there were.
        self.output: list[Path] = []
        self.file_count: int | None = None
        # Whether what a program of the user prints is kept.
        self.capture = False
        self.env: dict[str, str] = {}
        # Only a look, before anybody approved something: Git fetches nothing for it and runs no hook.
        self.looks = False
        # Asked once before Git is used, whoever uses it: an action of ours or one of an extension.
        self.before_git: Callable[[Task], None] | None = None
        # Values handed on, by the names that the capability declares.
        self.data: dict[str, Any] = {}
        # The run and step this belongs to. Empty in a preview.
        self.run, self.step, self.workflow = '', '', ''
        self.database: Database | None = None
        # Reads a key that the user entered for an extension: (extension, name) -> value.
        self.secrets: Callable[[str, str], str] | None = None
        # Start another approved app for this step and return its run, and stop such a run.
        self.begin: Callable[[], str] | None = None
        self.halt: Callable[[str], None] | None = None
        # The new folder that a backup made.
        self.made: Path | None = None

    def check(self) -> None:
        """Call this often. Raises when the user stopped the step or its time is up."""
        if self.stop.is_set():
            raise Cancelled('Stopped. Inspect any partially completed changes before retrying.')
        if time.monotonic() > self.deadline:
            raise TimeoutError('Time limit reached. Check the result before retrying.')

    def command(self, args: list[str], cwd: str | Path | None = None, allowed: tuple[int, ...] = (0,), custom: bool = False) -> str:
        """Run a program to its end and return what it printed.

        custom marks a program of the user. Its output goes to the log when the user allowed that, never into an
        error message.
        """
        self.check()
        env = without_keys()
        env.update(GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never', GIT_OPTIONAL_LOCKS='0', **self.env)
        hide = custom and not self.capture
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            program = Program(
                args,
                cwd=cwd or self.folder,
                stdout=subprocess.DEVNULL if hide else out,
                stderr=subprocess.DEVNULL if hide else err,
                env=env,
            )
            try:
                while not program.ended():
                    self.check()
                    self.stop.wait(0.08)
            except BaseException:
                program.kill()
                if custom and not hide:
                    self._report(out, err)
                raise
            finally:
                program.close()
            if custom and not hide:
                self._report(out, err)
            if program.returncode not in allowed:
                err.seek(0)
                reason = 'Review the command and inputs.' if custom else clean(err.read(1800).decode(errors='replace'))
                raise RuntimeError(f'Exit {program.returncode}. {reason}')
            if custom:
                return ''
            out.seek(0)
            data = out.read(READ_LIMIT + 1)
            if len(data) > READ_LIMIT:
                raise ValueError('Output too large for safe inspection.')
            return data.decode(errors='replace').strip()

    def _report(self, out: IO[bytes], err: IO[bytes]) -> None:
        for label, stream in (('Output', out), ('Error output', err)):
            stream.seek(0)
            sample = stream.read(OUTPUT_LIMIT + 1)
            if sample or label == 'Output':
                cut = '\n[truncated]' if len(sample) > OUTPUT_LIMIT else ''
                self.log(Output(f'{label}: {clean(decoded(sample[:OUTPUT_LIMIT]))}{cut}'))

    def git(self, *args, **kw):
        binary = installed('git')
        if not binary:
            raise ValueError('Git is unavailable. Install Git from git-scm.com.')
        if ask := self.before_git:
            self.before_git = None
            try:
                ask(self)
            except BaseException:
                self.before_git = ask
                raise
        look = []
        if self.looks:
            look = ['-c', f'core.hooksPath={os.devnull}']
            # A repository can be set up so that Git fetches a missing commit by itself, and starts a program of the repository's choice for it.
            # An old Git knows only the first name. A remote that is a folder is not asked either: Git would read that folder's settings and run what they name.
            self.env |= {'GIT_ALLOW_PROTOCOL': 'http:https:ssh:git' if args[0] == 'ls-remote' else 'none', 'GIT_NO_LAZY_FETCH': '1'}
        return self.command(
            [
                binary,
                '-c',
                'protocol.ext.allow=never',
                '-c',
                'core.fsmonitor=false',
                '-c',
                'submodule.recurse=false',
                *look,
                *args,
            ],
            **kw,
        )
