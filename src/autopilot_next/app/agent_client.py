"""How the window talks to the background process, and how it starts one."""

import json
import os
import subprocess
import sys
import threading
import time
import uuid
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from autopilot_next.kernel.link import HEADER, HOST, LOCK, NOTE
from autopilot_next.kernel.sealed import unseal
from autopilot_next.kernel.single import Lock

if TYPE_CHECKING:
    import httpx

START_WITHIN = 30


class AgentGone(ValueError):
    pass


def command(*args: str) -> list[str]:
    """The command that starts this same application."""
    if getattr(sys, 'frozen', False):
        return [sys.executable, *args]
    return [sys.executable, '-m', 'autopilot_next', *args]


class AgentClient:
    def __init__(self, root: Path):
        self._root = root
        self._child: subprocess.Popen | None = None
        self._starting = threading.Lock()

    @cached_property
    def _http(self) -> 'httpx.Client':
        import httpx

        return httpx.Client(timeout=httpx.Timeout(60, connect=3), trust_env=False)

    def alive(self) -> bool:
        return (self._root / NOTE).exists() and Lock(self._root / LOCK).held_elsewhere()

    def _call(self, name: str, **body: object) -> dict:
        import httpx  # Takes a while to load, so not before the window is there.

        try:
            note = json.loads((self._root / NOTE).read_text(encoding='utf-8'))
            answer = self._http.post(f'http://{HOST}:{note["port"]}/control/{name}', headers={HEADER: unseal(note['key'])}, json=body)
        except (OSError, ValueError, KeyError, httpx.ConnectError) as error:
            raise AgentGone('The background process is not running. Open the application again to restart it.') from error
        except httpx.HTTPError as error:
            raise AgentGone('The background process did not answer. Look at Activity before you repeat this.') from error
        if answer.status_code == 401:
            # The note is still the one of a process that was killed. The new one writes its own in a moment.
            raise AgentGone('The background process is starting.')
        if not answer.is_success:
            raise ValueError(answer.json().get('message', 'The background process refused this.'))
        return answer.json()

    def ensure(self) -> None:
        """Start the process unless it is there, and wait until it answers."""
        with self._starting:
            self._ensure()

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
        flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == 'win32' else 0
        # A packaged program must not take the new process for a part of this one.
        env = {**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}
        self._child = subprocess.Popen(
            command('--agent'), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=flags, env=env, start_new_session=sys.platform != 'win32',
        )  # fmt: skip

    @property
    def starting(self) -> bool:
        return self._starting.locked()

    def state(self) -> dict:
        return self._call('state')

    def start(self, workflow: str, retry: str = '') -> str:
        return self._call('start', workflow=workflow, key=uuid.uuid4().hex, retry=retry)['run']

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
        """End the process. True when it is gone."""
        lock = Lock(self._root / LOCK)
        if not lock.held_elsewhere():
            return True
        self._call('quit')
        end = time.monotonic() + wait
        while time.monotonic() < end:
            if not lock.held_elsewhere():
                return True
            time.sleep(0.05)
        return False
