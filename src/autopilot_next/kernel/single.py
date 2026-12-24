"""A lock that ends with its process, however that ends."""

import os
import sys
from pathlib import Path


class Lock:
    def __init__(self, path: Path):
        self._path, self._file = path, None

    def take(self) -> bool:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        file = os.open(self._path, os.O_RDWR | os.O_CREAT)
        try:
            if sys.platform == 'win32':
                import msvcrt

                msvcrt.locking(file, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(file)
            return False
        self._file = file
        return True

    def release(self) -> None:
        if self._file is not None:
            os.close(self._file)
            self._file = None

    def held_elsewhere(self) -> bool:
        if self.take():
            self.release()
            return False
        return True
