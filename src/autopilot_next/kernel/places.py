"""Where this application keeps its data. Never the folder of the earlier AutoPilot Studio."""

import logging
import os
import shutil
import sys
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path

from autopilot_next.kernel.redaction import clean

# Another folder for tests and second profiles.
VARIABLE = 'AUTOPILOT_NEXT_HOME'
NAME = 'AutoPilotStudioNext'
log = logging.getLogger(__name__)


def data_folder() -> Path:
    if chosen := os.environ.get(VARIABLE):
        return Path(chosen).resolve()
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData/Local') / NAME
    if sys.platform == 'darwin':
        return Path.home() / 'Library/Application Support' / NAME
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / NAME.lower()


def profile(root: Path) -> str:
    """Keeps the secrets of different data folders apart."""
    if VARIABLE not in os.environ:
        return 'default'
    from autopilot_next.kernel.encoding import digest

    return digest(os.path.normcase(str(root)))[:16]


def use_work_folder(root: Path) -> None:
    """Merges and scripts work beside the data. The Temp folder of Windows can be emptied by others at any time."""
    work = root / 'work'
    try:
        work.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=work):
            pass
    except OSError:
        log.warning('The work folder cannot be used. The Temp folder of the system is used instead.', exc_info=True)
        return
    tempfile.tempdir = str(work)


def clear_work_folder(root: Path) -> None:
    """Remove what a crash left behind. Only for the agent, before it starts anything."""
    work = root / 'work'
    if work.is_symlink() or work.is_junction() or not work.is_dir():
        return
    for left in work.glob('studio-*'):
        if left.is_dir() and not left.is_symlink() and not left.is_junction():
            shutil.rmtree(left, ignore_errors=True)


class _Clean(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return clean(super().format(record))


def start_log(root: Path, name: str) -> None:
    folder = root / 'logs'
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / f'{name}.log', maxBytes=1_000_000, backupCount=3, encoding='utf-8', delay=True)
    handler.setFormatter(_Clean('%(asctime)s %(levelname)s %(name)s %(threadName)s %(message)s'))
    top = logging.getLogger()
    top.addHandler(handler)
    top.setLevel(logging.INFO)
    # It logs every request with its address.
    logging.getLogger('httpx').setLevel(logging.WARNING)
