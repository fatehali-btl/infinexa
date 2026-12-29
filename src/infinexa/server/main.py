"""Starts the web server for this computer and opens the interface.

A second start does not start a second server. It asks the one that runs for a new ticket and opens another window.
"""

import json
import logging
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any

from infinexa.app.agent_client import AgentClient
from infinexa.app.services import Services
from infinexa.domain import preferences
from infinexa.kernel import places
from infinexa.kernel.desktop import QUIET, take_over_sign_in, tell
from infinexa.kernel.itself import command, start_apart
from infinexa.kernel.link import HOST, PAGE_HEADER
from infinexa.kernel.link import LOCK as AGENT_LOCK
from infinexa.kernel.losses import pause
from infinexa.kernel.programs import opened_by_windows
from infinexa.kernel.sealed import seal, unseal
from infinexa.kernel.single import Lock
from infinexa.persistence import backups
from infinexa.persistence.older import WINDOW_LOCK, NotNow, take_over
from infinexa.server.sessions import Sessions

log = logging.getLogger(__name__)
LOCK, NOTE = 'web.lock', 'web.json'
PORT = 8765
# Seconds between looks at the background process.
LOOK = 2


def interface() -> Path:
    """The built interface: beside the code in a package, in web/dist in the project."""
    inside = Path(__file__).with_name('interface')
    return inside if inside.is_dir() else Path(__file__).resolve().parents[3] / 'web' / 'dist'


def show(address: str, how: str, root: Path) -> None:
    """window opens the same interface without the bars of a browser. It is the browser of the system, nothing of our own."""
    quiet = os.environ.get(QUIET)
    if how == 'none' or quiet == '1':
        return
    if how == 'window' and sys.platform == 'win32':
        folders = [os.environ.get(n, '') for n in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA')]
        found = [Path(f) / p for p in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe') for f in folders if f]
        browser = next((p for p in found if p.is_file()), None)
        if browser:
            own = [f'--user-data-dir={root / "browser"}', '--no-first-run', '--no-default-browser-check'] if quiet else []
            subprocess.Popen([str(browser), f'--app={address}', *own], close_fds=True)
            return
    if not quiet:
        webbrowser.open(address)


def _ask(root: Path, what: str) -> dict:
    """A request to the server that already runs. Only this account can read the key."""
    import httpx

    note = json.loads((root / NOTE).read_text(encoding='utf-8'))
    base = f'http://{HOST}:{note["port"]}'
    headers = {'X-Key': unseal(note['key']), PAGE_HEADER: '1', 'Origin': base}
    answer = httpx.post(f'{base}/{what}', headers=headers, timeout=5, trust_env=False)
    answer.raise_for_status()
    return answer.json() | {'base': base}


def _device(services: Services, key: str) -> Any:
    return preferences.device(services.settings.get('preferences'), key)


def _tidy(services: Services) -> None:
    """Once a day, delete what the user does not want to keep."""
    while True:
        days = [_device(services, k) for k in ('privacy.keep_runs', 'privacy.keep_chats')]
        try:
            services.tidy(*(0 if d == 'always' else int(d) for d in days))
        except Exception:
            log.exception('Old entries could not be deleted')
        time.sleep(86400)


def run(root: Path, how: str = 'window', port: int = 0, ready: threading.Event | None = None) -> int:
    root.mkdir(parents=True, exist_ok=True)
    places.start_log(root, 'web')
    try:
        if take_over(root) and places.earlier_folder():
            _sign_in()
    except NotNow as why:
        log.warning('The earlier data were not taken over: %s', why)
        tell(str(why))
        return 1
    lock = Lock(root / LOCK)
    if not lock.take():
        until = time.monotonic() + 15
        while time.monotonic() < until:
            try:
                found = _ask(root, 'ticket')
                show(f'{found["base"]}/open?ticket={found["ticket"]}', how, root)
                return 0
            except Exception as error:  # noqa: BLE001  It may still be starting, whatever is missing.
                log.info('Waiting for the server that runs: %s', error)
                time.sleep(0.3)
        return 1
    import secrets

    import uvicorn
    from fastapi import Request
    from fastapi.responses import JSONResponse

    from infinexa.server.api import Host, create

    _put_back(root)
    backups.tidy(root)
    services = Services(root)
    sessions, key = Sessions(lambda: 3600 * _device(services, 'security.hours')), secrets.token_urlsafe(32)
    threading.Thread(target=_tidy, args=(services,), name='tidy', daemon=True).start()
    sock, port = _listen(port or PORT)
    server: uvicorn.Server | None = None
    ending = threading.Event()

    def end() -> None:
        assert server  # noqa: S101
        ending.set()
        # Pages listen for changes without an end. Tell them first, or the server waits for them.
        app.state.answers.close()
        app.state.ending = True
        server.should_exit = True

    app = create(Host(services, sessions, port, interface(), end))

    async def ticket(request: Request) -> JSONResponse:
        """For a second start of this program. The key is sealed for the account of the user."""
        if not secrets.compare_digest(request.headers.get('x-key', ''), key):
            return JSONResponse({'message': 'No.'}, 401)
        return JSONResponse({'ticket': sessions.ticket()})

    async def finish(request: Request) -> JSONResponse:
        if not secrets.compare_digest(request.headers.get('x-key', ''), key):
            return JSONResponse({'message': 'No.'}, 401)
        end()
        return JSONResponse({})

    app.router.routes.insert(0, _route('/ticket', ticket))
    app.router.routes.insert(0, _route('/finish', finish))
    server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False, server_header=False, timeout_graceful_shutdown=2))
    (root / NOTE).write_text(json.dumps({'port': port, 'key': seal(key)}), encoding='utf-8')
    starting = threading.Thread(target=_agent, args=(services, ending), name='agent-start', daemon=True)
    starting.start()
    address = f'http://{HOST}:{port}/open?ticket={sessions.ticket()}'
    show(address, how, root)
    if how == 'none':
        # For a terminal or a test: the only place where the address with the ticket is shown.
        print(address, flush=True)
    try:
        server.run(sockets=[sock])
    finally:
        ending.set()
        # Who ends the program right after its start must also find the background process to end.
        starting.join(25)
        (root / NOTE).unlink(missing_ok=True)
        lock.release()
    return 0


def _put_back(root: Path) -> None:
    """A backup that a person chose before the last end. The background process has the data open, so it ends first and is started again afterwards."""
    if not backups.agreed(root):
        return
    if Lock(root / WINDOW_LOCK).held_elsewhere():
        backups.failed(root, 'The first interface is open. Close it, then choose the backup again.')
        return
    ended, works = AgentClient(root).quit(), Lock(root / AGENT_LOCK)
    if not ended or not works.take_soon():
        works.release()
        backups.failed(root, 'The background process did not end in time. Try it again when no automation is running.')
        return
    try:
        backups.apply(root)
    finally:
        works.release()


def _sign_in() -> None:
    if os.environ.get(QUIET):
        return  # A test must not change how this computer starts.
    try:
        take_over_sign_in(command('--agent'))
    except OSError:
        log.exception('Starting at sign-in was not taken over. It can be switched on under Devices')


def _route(path: str, call):
    from starlette.routing import Route

    return Route(path, call, methods=['POST'])


def _listen(port: int):
    import socket

    for wanted in (port, 0):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform == 'win32':
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((HOST, wanted))
            # From here on a browser may already connect. It waits until the server answers.
            sock.listen(128)
            return sock, sock.getsockname()[1]
        except OSError:
            sock.close()
    raise OSError('No port is free on this computer.')


def _agent(services: Services, ending: threading.Event) -> None:
    """Start the background process. When it is lost, its guard starts it again, and this one does when both are lost."""
    again = False
    while True:
        wait = LOOK
        try:
            if not again:
                services.agent.ensure()
            elif count := services.agent.recover():
                wait = pause(count)
        except ValueError:
            log.exception('The background process did not start')
        again = True
        if ending.wait(wait):
            return


def finish(root: Path) -> int:
    """End the web server and the background process."""
    lock = Lock(root / LOCK)
    if lock.held_elsewhere():
        _ask(root, 'finish')
        until = time.monotonic() + 30
        while lock.held_elsewhere() and time.monotonic() < until:
            time.sleep(0.05)
    if Lock(root / 'window.lock').held_elsewhere():
        # The first interface looks after the background process itself, so it has to end first.
        from infinexa.ui.main import main as classic

        return classic()
    return 0 if AgentClient(root).quit() and not lock.held_elsewhere() else 1


def main(args: list[str]) -> int:
    if '--quit' in args:
        return finish(places.data_folder())
    if sys.platform == 'win32' and not {'--no-window', '--stay'} & set(args) and not opened_by_windows():
        # A terminal or an editor may end with everything that it started. --no-window stays with its terminal on purpose.
        start_apart(*args, '--stay')
        return 0
    how = 'browser' if '--browser' in args else 'none' if '--no-window' in args else 'window'
    return run(places.data_folder(), how)
