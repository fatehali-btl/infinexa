"""Counts how often the background process was lost, so that a faulty one is not started again for ever.

Two processes may start it again, the guard and the server. They share this, so that both together keep to the limit.
"""

import json
import time
from pathlib import Path

# So many new starts within so many seconds. Then a person has to look.
LIMIT, WITHIN = 5, 3600
FILE = 'agent-lost.json'


class Losses:
    def __init__(self, root: Path):
        self._path = root / FILE

    def _read(self) -> dict:
        try:
            found = json.loads(self._path.read_text(encoding='utf-8'))
            return {'at': [float(t) for t in found['at']], 'given_up': bool(found['given_up'])}
        except (OSError, ValueError, KeyError, TypeError):
            return {'at': [], 'given_up': False}

    def note(self) -> int:
        """One more. Returns which one it is within the time, or 0 when it is one too many."""
        now = time.time()
        recent = [*(t for t in self._read()['at'] if 0 <= now - t < WITHIN), now][-LIMIT - 1 :]
        given_up = len(recent) > LIMIT
        part = self._path.with_suffix('.part')
        part.write_text(json.dumps({'at': recent, 'given_up': given_up}), encoding='utf-8')
        part.replace(self._path)
        return 0 if given_up else len(recent)

    @property
    def given_up(self) -> bool:
        """It stays so until a person starts the background process."""
        return self._read()['given_up']

    def forget(self) -> None:
        self._path.unlink(missing_ok=True)


def pause(count: int) -> int:
    """Seconds before the next start: 2, 4, 8 and so on."""
    return min(2**count, 60)
