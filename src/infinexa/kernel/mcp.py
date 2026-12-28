"""A small client for servers of the Model Context Protocol over Streamable HTTP: it lists tools and calls one.

It speaks revision 2026-07-28 and falls back to the earlier handshake (2025-06-18). A server is only ever reached over HTTP:
no program is started for it. Everything it sends back is data from outside.
"""

import itertools
import json
import re
import time
import urllib.error
import urllib.request
from typing import Any

from infinexa import brand
from infinexa.kernel.network import NoRedirect
from infinexa.kernel.redaction import clean

CURRENT, EARLIER = '2026-07-28', '2025-06-18'
_CLIENT = {'name': brand.NAME, 'version': '1'}
# Answers of a server of the current revision that refuses a request. Falling back would not help with these.
_MODERN = {-32020, -32021, -32022}
_LARGEST = 1_000_000
_PAGES = 10
_HEADER_SAFE = re.compile(r'[!-~][ -~]*')


class McpError(RuntimeError):
    """The server refused or could not be understood. Nothing took effect."""


class Unknown(ValueError):
    """A tool was called and no answer came, so it may have taken effect."""


class _Refused(McpError):
    def __init__(self, text: str, status: int = 0, code: int = 0):
        super().__init__(text)
        self.status, self.code = status, code


class Client:
    def __init__(self, url: str, key: str = '', timeout: float = 30):
        self._url, self._key, self._deadline = url, key, time.monotonic() + timeout
        self._ids = itertools.count(1)
        self._version = ''
        self._session = ''

    def tools(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        cursor = None
        for _ in range(_PAGES):
            result = self._request('tools/list', {'cursor': cursor} if cursor else {})
            found += [t for t in result.get('tools', []) if isinstance(t, dict) and isinstance(t.get('name'), str)]
            cursor = result.get('nextCursor')
            if not cursor:
                return found
        raise McpError('The server lists more tools than can be shown.')

    def call(self, name: str, arguments: dict[str, Any]) -> str:
        """The text that the tool answers with. A tool that reports a failure raises."""
        if not self._version:
            self.tools()  # Finds out which revision the server speaks, without any effect.
        try:
            result = self._request('tools/call', {'name': name, 'arguments': arguments}, name)
        except (TimeoutError, ConnectionError, urllib.error.URLError) as error:
            raise Unknown('The server did not answer. Look there first, because the tool may have taken effect.') from error
        if result.get('resultType', 'complete') != 'complete':
            raise McpError('The tool asks for further input, which is not supported.')
        parts = [p['text'] for p in result.get('content', []) if isinstance(p, dict) and p.get('type') == 'text' and isinstance(p.get('text'), str)]
        if not parts and result.get('structuredContent') is not None:
            parts = [json.dumps(result['structuredContent'], ensure_ascii=False)]
        text = '\n'.join(parts)
        if result.get('isError'):
            raise McpError(f'The tool reports a failure: {clean(text[:500])}')
        return text

    def _request(self, method: str, params: dict[str, Any], name: str = '') -> dict[str, Any]:
        if self._version:
            return self._send(method, params, name)
        try:
            self._version = CURRENT
            return self._send(method, params, name)
        except _Refused as error:
            if error.status not in (400, 404, 405) or error.code in _MODERN:
                raise
        self._version = EARLIER
        hello = {'protocolVersion': EARLIER, 'capabilities': {}, 'clientInfo': _CLIENT}
        self._version = str(self._send('initialize', hello, first=True).get('protocolVersion') or EARLIER)
        self._post({'jsonrpc': '2.0', 'method': 'notifications/initialized'}, self._headers('notifications/initialized', ''))
        return self._send(method, params, name)

    def _headers(self, method: str, name: str, first: bool = False) -> dict[str, str]:
        headers = {'Accept': 'application/json, text/event-stream', 'Content-Type': 'application/json', 'User-Agent': _CLIENT['name']}
        if self._key:
            headers['Authorization'] = f'Bearer {self._key}'
        if not first:
            headers['MCP-Protocol-Version'] = self._version
        if self._session:
            headers['Mcp-Session-Id'] = self._session
        if self._version == CURRENT:
            headers['Mcp-Method'] = method
            if name:
                if not _HEADER_SAFE.fullmatch(name):
                    raise McpError('The name of the tool cannot be sent to the server.')
                headers['Mcp-Name'] = name
        return headers

    def _send(self, method: str, params: dict[str, Any], name: str = '', first: bool = False) -> dict[str, Any]:
        number = next(self._ids)
        if self._version == CURRENT:
            meta = {'protocolVersion': CURRENT, 'clientInfo': _CLIENT, 'clientCapabilities': {}}
            params = params | {'_meta': {f'io.modelcontextprotocol/{k}': v for k, v in meta.items()}}
        message = {'jsonrpc': '2.0', 'id': number, 'method': method, 'params': params}
        answer = self._post(message, self._headers(method, name, first), number)
        if 'error' in answer:
            error = answer['error'] if isinstance(answer['error'], dict) else {}
            raise _Refused(f'The server refused: {clean(str(error.get("message", ""))[:300])}', 200, int(error.get('code') or 0))
        result = answer.get('result')
        if not isinstance(result, dict):
            raise McpError('The server sent an answer without a result.')
        return result

    def _post(self, message: dict[str, Any], headers: dict[str, str], number: int | None = None) -> dict[str, Any]:
        left = self._deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError('The server did not answer in time.')
        data = json.dumps(message, ensure_ascii=False).encode()
        request = urllib.request.Request(self._url, data, headers, method='POST')  # noqa: S310  The caller checks the address.
        try:
            with urllib.request.build_opener(NoRedirect()).open(request, timeout=left) as answer:
                self._session = answer.headers.get('Mcp-Session-Id') or self._session
                if number is None:
                    return {}
                if 'text/event-stream' in (answer.headers.get('Content-Type') or ''):
                    return self._stream(answer, number)
                sent = answer.read(_LARGEST + 1)
        except urllib.error.HTTPError as error:
            raw = error.read(2000)
            try:
                code = int(json.loads(raw)['error']['code'])
            except (ValueError, KeyError, TypeError):
                code = 0
            raise _Refused(f'The server answered with status {error.code}. {clean(raw.decode(errors="replace")[:300])}', error.code, code) from None
        if len(sent) > _LARGEST:
            raise McpError('The server sent more than 1 MB.')
        try:
            body = json.loads(sent)
        except ValueError:
            body = None
        if not isinstance(body, dict):
            raise McpError('The server did not answer as a Model Context Protocol server does.')
        return body

    def _stream(self, answer: Any, number: int) -> dict[str, Any]:
        """The message of an event stream that answers this request. Others are passed over."""
        read, lines = 0, []
        while time.monotonic() < self._deadline:
            line = answer.readline(_LARGEST + 1)
            read += len(line)
            if read > _LARGEST:
                raise McpError('The server sent more than 1 MB.')
            text = line.decode(errors='replace').rstrip('\r\n')
            if text.startswith('data:'):
                lines.append(text[5:].removeprefix(' '))
            elif not text and lines:
                try:
                    body = json.loads('\n'.join(lines))
                except ValueError:
                    body = None
                lines = []
                if isinstance(body, dict) and body.get('id') == number and 'method' not in body:
                    return body
            if not line:
                break
        raise TimeoutError('The server did not send its answer.')
