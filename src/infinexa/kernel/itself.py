"""Starts this same application again."""

import os
import subprocess
import sys
from pathlib import Path

from infinexa.kernel import programs


def command(*args: str) -> list[str]:
    """The command that starts this same application."""
    if getattr(sys, 'frozen', False):
        return [sys.executable, *args]
    return [sys.executable, '-m', 'infinexa', *args]


def build() -> str:
    """Which build of its version this is. Empty when it runs from its source."""
    try:
        return Path(sys.executable).with_name('BUILD.txt').read_text(encoding='utf-8').strip() if getattr(sys, 'frozen', False) else ''
    except OSError:
        return ''


def start_apart(*args: str) -> 'programs.Apart | subprocess.Popen':
    """Start this same application again, so that it does not end with this process or with what started this one."""
    # A packaged program must not take the new process for a part of this one.
    env = {**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}
    return programs.start_apart(command(*args), command('--apart', *args), env)
