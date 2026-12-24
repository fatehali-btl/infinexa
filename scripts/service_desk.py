"""A simulated business application for the example extension: python scripts/service_desk.py [port]

It keeps tickets in memory and accepts the access key demo-key. It is no real service desk.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = 'demo-key'


class Desk(BaseHTTPRequestHandler):
    tickets: list[dict] = []

    def _answer(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _known(self) -> bool:
        if self.headers.get('Authorization') == f'Bearer {KEY}':
            return True
        self._answer(401, {'error': 'unknown key'})
        return False

    def do_GET(self) -> None:
        if self._known():
            self._answer(200, {'open': len(self.tickets)}) if self.path == '/tickets/summary' else self._answer(200, {'tickets': self.tickets})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
        if not self._known():
            return
        if self.path != '/tickets' or not body.get('title'):
            self._answer(400, {'error': 'a title is needed'})
            return
        ticket = {'number': f'T-{len(self.tickets) + 1}', **{k: body.get(k, '') for k in ('title', 'text', 'priority')}}
        self.tickets.append(ticket)
        self._answer(201, ticket)

    def log_message(self, *args: object) -> None:
        pass


def serve(port: int = 0) -> ThreadingHTTPServer:
    kind = type('Desk', (Desk,), {'tickets': []})
    return ThreadingHTTPServer(('127.0.0.1', port), kind)


if __name__ == '__main__':
    server = serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8099)
    print(f'Simulated service desk at http://127.0.0.1:{server.server_address[1]}, access key {KEY}')
    server.serve_forever()
