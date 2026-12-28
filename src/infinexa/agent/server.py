"""The door of the desktop agent: HTTP on the loopback address, with two keys for two kinds of callers.

control  the window of this application. Its key lives as long as this process.
hook     another program on this computer. Each app that waits for one has a key of its own, which can only start that app.
gateway  n8n. It can report an execution and ask for one approved step by name. It cannot send settings or commands.
"""

import hmac
import json
import logging
import re
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from infinexa.kernel import legacy
from infinexa.kernel.link import HEADER, HOST
from infinexa.kernel.redaction import clean

log = logging.getLogger(__name__)
# Bytes of a request. Every valid one is far smaller.
LARGEST = 1_000_000

type Route = Callable[[dict], Any]


class AgentServer(ThreadingHTTPServer):
    daemon_threads = True
    # Another program must not be able to share the port.
    allow_reuse_address = False

    def __init__(
        self,
        port: int,
        keys: Mapping[str, Callable[[], str]],
        routes: Mapping[str, Route],
        hook: tuple[Callable[[str], str], Callable[[str, dict], Any]] | None = None,
    ):
        """keys give the secret of each scope. routes are by path, and the first part of a path is its scope.

        hook gives the key of one app and starts it. Its paths end with the id of the app.
        """
        self.keys, self.routes, self.hook = keys, routes, hook
        super().__init__((HOST, port), _Handler)

    @property
    def address(self) -> str:
        return f'http://{HOST}:{self.server_address[1]}'

    def handle_error(self, request, client_address) -> None:
        log.debug('A connection broke off', exc_info=True)


class _Handler(BaseHTTPRequestHandler):
    server: AgentServer  # pyright: ignore[reportIncompatibleVariableOverride]  Only AgentServer creates it.
    protocol_version = 'HTTP/1.1'
    timeout = 60

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _answer(self, status: int, body: object) -> None:
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        if status >= 400:
            self.close_connection = True
            self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        try:
            self._post()
        except (ConnectionError, TimeoutError):
            log.debug('The caller went away', exc_info=True)

    def _body(self) -> bytes | None:
        """All that was sent, or None when the size is missing or too large."""
        try:
            size = int(self.headers.get('Content-Length', ''))
        except ValueError:
            return None
        return self.rfile.read(size) if 0 <= size <= LARGEST else None

    def _post(self) -> None:
        # Read before anything is refused. Windows drops the answer when a connection closes with unread data.
        sent = self._body()
        # A web page could reach this port through the browser of the user. It sends these headers, n8n does not.
        port = self.server.server_address[1]
        if self.headers.get('Origin') or self.headers.get('Host') not in (f'{HOST}:{port}', f'localhost:{port}'):
            return self._answer(403, {'message': 'Not allowed.'})
        scope = self.path.strip('/').split('/')[0]
        key = self.server.keys[scope]() if scope in self.server.keys else ''
        route = self.server.routes.get(self.path)
        if self.server.hook and (named := re.fullmatch(r'/hook/([0-9a-f]{32})', self.path)):
            find, start = self.server.hook
            key, route = find(named[1]), lambda body: start(named[1], body)
        # Workflows that are in n8n already, and programs of other people, still send the header of the earlier name.
        given = self.headers.get(HEADER) or self.headers.get(legacy.TOKEN_HEADER, '')
        if not key or not hmac.compare_digest(given.encode(), key.encode()):
            return self._answer(401, {'message': 'Not allowed.'})
        if route is None:
            return self._answer(404, {'message': 'Unknown request.'})
        try:
            body = json.loads(sent or b'{}') if sent is not None else None
            if not isinstance(body, dict):
                raise TypeError
        except (ValueError, TypeError):
            return self._answer(400, {'message': 'The request cannot be read.'})
        try:
            return self._answer(200, route(body))
        except KeyError as error:
            return self._answer(400, {'message': f'{error} is missing.'})
        except (ValueError, OSError) as error:
            return self._answer(409, {'message': clean(str(error)), 'kind': type(error).__name__})
        except Exception:
            log.exception('A request failed: %s', self.path)
            return self._answer(500, {'message': 'The agent met a fault. Details are in its log.'})
