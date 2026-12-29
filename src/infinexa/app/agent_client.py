"""How the window talks to the background process, and how it starts one."""

import contextlib
import json
import logging
import subprocess
import threading
import time
import uuid
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from infinexa.kernel import programs
from infinexa.kernel.itself import start_apart
from infinexa.kernel.link import ENDING, GUARD, HEADER, HOST, LOCK, NOTE
from infinexa.kernel.losses import LIMIT, Losses
from infinexa.kernel.sealed import unseal
from infinexa.kernel.single import Lock

if TYPE_CHECKING:
    import httpx

log = logging.getLogger(__name__)
START_WITHIN = 30


class AgentGone(ValueError):
    pass


class AgentClient:
    def __init__(self, root: Path):
        self._root = root
        self._child: programs.Apart | subprocess.Popen | None = None
        self._starting = threading.Lock()
        self._losses = Losses(root)

    @cached_property
    def _http(self) -> 'httpx.Client':
        import httpx

        return httpx.Client(timeout=httpx.Timeout(60, connect=3), trust_env=False)

    def alive(self) -> bool:
        return (self._root / NOTE).exists() and Lock(self._root / LOCK).held_elsewhere()

    def guarded(self) -> bool:
        """Whether a guard is there, who starts a lost background process again."""
        return Lock(self._root / GUARD).held_elsewhere()

    def _gone(self) -> str:
        if self._losses.given_up:
            return f'The background process ended {LIMIT + 1} times within an hour, so it was not started again. Details are in the logs folder.'
        return 'The background process is not running. Open the application again to restart it.'

    def _call(self, name: str, **body: object) -> dict:
        import httpx  # Takes a while to load, so not before the window is there.

        try:
            note = json.loads((self._root / NOTE).read_text(encoding='utf-8'))
            answer = self._http.post(f'http://{HOST}:{note["port"]}/control/{name}', headers={HEADER: unseal(note['key'])}, json=body)
        except (OSError, ValueError, KeyError, httpx.ConnectError) as error:
            raise AgentGone(self._gone()) from error
        except httpx.HTTPError as error:
            raise AgentGone('The background process did not answer. Look at Activity before you repeat this.') from error
        if answer.status_code == 401:
            # The note is still the one of a process that was killed. The new one writes its own in a moment.
            raise AgentGone('The background process is starting.')
        if not answer.is_success:
            raise ValueError(answer.json().get('message', 'The background process refused this.'))
        return answer.json()

    def ensure(self, *, again: bool = False) -> None:
        """Start the process unless it is there, and wait until it answers. again: it was lost, and no person asked for this."""
        with self._starting:
            if not again:
                self._losses.forget()
            self._ensure()

    def recover(self) -> int:
        """Start the process when it was lost together with its guard. Which new start this is, or 0 when there was none."""
        if self.alive() or self.guarded() or self._losses.given_up:
            return 0
        if not (count := self._losses.note()):
            log.error('The background process was lost too often. A person has to start it')
            return 0
        log.warning('The background process and its guard were lost. It is started again')
        self.ensure(again=True)
        return count

    def _ensure(self) -> None:
        self._child, end = None, time.monotonic() + START_WITHIN
        while time.monotonic() < end:
            if self.alive():
                try:
                    self.state()
                    return
                except AgentGone:
                    pass
            elif self._child is None:
                self._spawn()
            elif self._child.poll():
                break  # It says why in its log. Trying again at once would only repeat that.
            elif self._child.poll() == 0:
                self._child = None  # Another one was still ending.
            time.sleep(0.1)
        raise AgentGone('The background process could not be started. Details are in the logs folder.')

    def _spawn(self) -> None:
        self._child = start_apart('--agent')

    @property
    def starting(self) -> bool:
        return self._starting.locked()

    def state(self) -> dict:
        return self._call('state')

    def start(self, workflow: str, retry: str = '', plan: str = '') -> str:
        return self._call('start', workflow=workflow, key=uuid.uuid4().hex, retry=retry, plan=plan)['run']

    def publish(self, workflow: str) -> None:
        self._call('publish', workflow=workflow)

    def withdraw(self, workflow: str) -> None:
        self._call('withdraw', workflow=workflow)

    def cancel(self, run: str) -> None:
        self._call('cancel', run=run)

    def pause(self, paused: bool) -> None:
        self._call('pause', paused=paused)

    def stop_all(self) -> None:
        self._call('stop_all')

    def check_n8n(self) -> tuple[bool, str]:
        answer = self._call('n8n')
        return answer['ready'], answer['text']

    def quit(self, wait: float = 20) -> bool:
        """End the process and its guard. True when both are gone."""
        works, guard, ending = Lock(self._root / LOCK), Lock(self._root / GUARD), self._root / ENDING
        end, asked = time.monotonic() + wait, 0.0
        try:
            while works.held_elsewhere() or guard.held_elsewhere():
                now = time.monotonic()
                if now > end:
                    return False
                # The guard reads this before it starts anything. It is written again, because a new guard clears an old one.
                ending.touch()
                if now - asked > 0.5 and self.alive():
                    asked = now
                    with contextlib.suppress(AgentGone):  # Still starting, or ending already.
                        self._call('quit')
                time.sleep(0.05)
            return True
        finally:
            ending.unlink(missing_ok=True)
