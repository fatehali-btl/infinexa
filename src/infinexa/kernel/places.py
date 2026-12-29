"""Where this application keeps its data. Never the folder of AutoPilotStudio, which is another product."""

import ctypes
import logging
import os
import shutil
import sys
import tempfile
from logging.handlers import RotatingFileHandler
from pathlib import Path

from infinexa import brand
from infinexa.kernel import legacy
from infinexa.kernel.redaction import clean
from infinexa.kernel.vault import Vault

# Another folder for tests and second profiles.
VARIABLE = 'INFINEXA_HOME'
NAME = brand.STORAGE
# Says what was taken over from the earlier name of this product, and when. See persistence/older.py.
TAKEN_OVER = 'taken-over.json'
log = logging.getLogger(__name__)


def _chosen() -> str:
    return os.environ.get(VARIABLE) or os.environ.get(legacy.VARIABLE, '')


def data_folder() -> Path:
    if chosen := _chosen():
        return Path(chosen).resolve()
    return _usual(NAME)


def earlier_folder() -> Path | None:
    """Where the data of the earlier name are. A folder that somebody chose stays the same one."""
    return None if _chosen() else _usual(legacy.STORAGE)


def _usual(name: str) -> Path:
    if sys.platform == 'win32':
        return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData/Local') / name
    if sys.platform == 'darwin':
        return Path.home() / 'Library/Application Support' / name
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / name.lower()


def profile(root: Path) -> str:
    """Keeps the secrets of different data folders apart."""
    if not _chosen():
        return 'default'
    from infinexa.kernel.encoding import digest

    return digest(os.path.normcase(str(root)))[:16]


def vault(root: Path) -> Vault:
    """The secrets of a data folder. When its data were taken over, keys that were saved under the earlier name are still found."""
    return Vault(profile(root), earlier=(root / TAKEN_OVER).exists())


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


def on_network(path: Path) -> bool:
    """Whether looking at the path would ask another computer: a share, or a drive that stands for one. The path itself is not touched."""
    if str(path).startswith(('\\\\', '//')):
        return True
    if os.name != 'nt' or not path.drive:
        return False
    return ctypes.windll.kernel32.GetDriveTypeW(f'{path.drive}\\') == 4  # DRIVE_REMOTE
