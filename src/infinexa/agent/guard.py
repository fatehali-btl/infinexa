"""Starts the background process again when it was lost, also while no server and no window runs.

Each background process has one. It waits for the end of that process, which costs no time of the processor, and reads how it ended.
Whoever ends the program on purpose ends both. Nothing is entered into Windows, so after signing out it starts nothing: that is decided by
the switch under Devices alone. Why it is not a task or a service of Windows is in docs/decisions/ADR-013-guard.md.
"""

import json
import logging
import os
import time
from pathlib import Path

from infinexa.kernel import desktop, places
from infinexa.kernel.itself import start_apart
from infinexa.kernel.link import ENDING, GUARD, LOCK, NOTE
from infinexa.kernel.losses import LIMIT, Losses, pause
from infinexa.kernel.programs import Running
from infinexa.kernel.single import Lock

log = logging.getLogger(__name__)
# Seconds until a new background process has to be there.
START_WITHIN = 60


class Guard:
    def __init__(self, root: Path):
        self._root, self._losses = root, Losses(root)

    def run(self) -> None:
        found = self._found()
        if not found and self._lost_before_the_first_look():
            log.warning('The background process %s ended before the guard first looked at it', self._noted())
            found = self._replaced()
        while found:
            pid, worker = found
            log.info('Guard %s looks after the background process %s', os.getpid(), pid)
            code = worker.poll(None)
            # It takes its note away when it ends by itself. A fault ends it with another code.
            if code == 0 and self._noted() != pid:
                log.info('The background process ended as it was asked to')
                return
            log.warning('The background process %s was lost, with code %s', pid, code)
            found = self._replaced()

    def _noted(self) -> int:
        try:
            return int(json.loads((self._root / NOTE).read_text(encoding='utf-8'))['pid'])
        except (OSError, ValueError, KeyError):
            return 0

    def _found(self) -> tuple[int, Running] | None:
        """The background process that works now, whoever started it."""
        if not (pid := self._noted()):
            return None
        try:
            worker = Running(pid)
        except ProcessLookupError:
            return None
        # A note may be older than its process, and Windows gives numbers again. The lock is held only by a living one.
        if worker.poll() is not None or not Lock(self._root / LOCK).held_elsewhere() or self._noted() != pid:
            return None
        return pid, worker

    def _lost_before_the_first_look(self) -> bool:
        """A note is still there, so the process did not end by itself, and no end was asked for: it was lost in the seconds after the guard was started.

        The guard is started after the note is written, and a process that is started takes away what an earlier one left. So a note at the first look
        is the one of the process that started this guard, also when its number is held by another program now (that one holds no lock).
        """
        return bool(self._noted()) and self._wanted()

    def _wanted(self) -> bool:
        return not (self._root / ENDING).exists() and not desktop.signing_out()

    def _replaced(self) -> tuple[int, Running] | None:
        while count := self._losses.note():
            until = time.monotonic() + pause(count)
            while time.monotonic() < until:
                if not self._wanted():
                    return None
                if found := self._found():
                    return found  # Somebody opened the program or pressed “Start it”.
                time.sleep(0.2)
            log.info('Starting the background process again, number %s of at most %s within an hour', count, LIMIT)
            try:
                started = start_apart('--agent')
            except OSError:
                log.exception('It could not be started')
                continue
            until = time.monotonic() + START_WITHIN
            while time.monotonic() < until:
                if found := self._found():
                    return found
                if started.poll() is not None:
                    break  # Its own log says why.
                time.sleep(0.1)
            if not self._wanted():
                return None
        log.error('The background process was lost too often. A person has to start it')
        return None


def main(args: list[str]) -> int:
    root = places.data_folder()
    lock = Lock(root / GUARD)
    if not lock.take_soon():
        return 0
    try:
        places.start_log(root, 'guard')
        # Left by somebody who ended the program and was killed meanwhile. Who is doing it now writes it again.
        (root / ENDING).unlink(missing_ok=True)
        Guard(root).run()
    except Exception:
        log.exception('The guard stopped because of a fault')
        return 1
    finally:
        lock.release()
    return 0
