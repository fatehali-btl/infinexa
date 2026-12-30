"""The public API of n8n, and nothing beside it. Written against the OpenAPI file of n8n 2.49.9."""

import time
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

import httpx

from infinexa.engine.port import EngineUnavailable, OutcomeUnknown

TIMEOUT = httpx.Timeout(20, connect=4)
# Seconds within which n8n puts a published trigger in place. Measured: 0.2 to 0.5.
SETTLE = 10


def _part(ident: object) -> str:
    """One part of an address. What n8n gave, or a backup brought, never changes where the request goes."""
    text = str(ident)
    if text in ('', '.', '..'):
        raise ValueError('This id is not one that n8n gives.')
    return quote(text, safe='')


class N8nError(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(f'n8n answered {status}: {message}')
        self.status = status


class N8nClient:
    def __init__(self, address: str, key: str, transport: httpx.BaseTransport | None = None):
        self.address = address.rstrip('/')
        self._http = httpx.Client(timeout=TIMEOUT, transport=transport, trust_env=False, follow_redirects=False)
        self._headers = {'X-N8N-API-KEY': key, 'accept': 'application/json'}

    def close(self) -> None:
        self._http.close()

    def _send(self, method: str, url: str, headers: dict[str, str], **kw: Any) -> httpx.Response:
        try:
            answer = self._http.request(method, url, headers=headers, **kw)
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise EngineUnavailable(f'n8n does not answer at {self.address}. Start it, or check the address.') from error
        except httpx.HTTPError as error:
            raise OutcomeUnknown(f'The connection to n8n broke off. {type(error).__name__}') from error
        if answer.is_success:
            return answer
        try:
            message = str(answer.json().get('message', ''))
        except (ValueError, AttributeError):
            message = answer.text
        raise N8nError(answer.status_code, message[:300])

    def api(self, method: str, path: str, *, once: str = '', **kw: Any) -> Any:
        """once is an Idempotency-Key: a repeated POST gives the first answer instead of a second effect."""
        headers = {**self._headers, **({'Idempotency-Key': once} if once else {})}
        answer = self._send(method, f'{self.address}/api/v1{path}', headers, **kw)
        return answer.json() if answer.content else None

    def alive(self) -> bool:
        try:
            return self._http.get(self.address + '/healthz').is_success
        except httpx.HTTPError:
            return False

    def openapi(self) -> str:
        return self._send('GET', self.address + '/api/v1/openapi.yml', {}).text

    # Workflows.

    def workflows(self) -> list[dict]:
        return self.api('GET', '/workflows', params={'limit': 100})['data']

    def create_workflow(self, body: dict, once: str) -> dict:
        return self.api('POST', '/workflows', json=body, once=once)

    def update_workflow(self, ident: str, body: dict) -> dict:
        return self.api('PUT', f'/workflows/{_part(ident)}', json=body)

    def publish(self, ident: str) -> None:
        """n8n answers before the triggers are in place. That takes a moment longer."""
        self.api('POST', f'/workflows/{_part(ident)}/publish')

    def unpublish(self, ident: str) -> None:
        self.api('POST', f'/workflows/{_part(ident)}/unpublish')

    def delete_workflow(self, ident: str) -> None:
        # 409 means that the workflow is still being unpublished.
        _patiently(lambda: self.api('DELETE', f'/workflows/{_part(ident)}'), 409)

    # Credentials. n8n keeps the values. They cannot be read back.

    def create_credential(self, name: str, kind: str, data: dict) -> str:
        return self.api('POST', '/credentials', json={'name': name, 'type': kind, 'data': data})['id']

    def credentials(self) -> list[dict]:
        return self.api('GET', '/credentials', params={'limit': 100})['data']

    def delete_credential(self, ident: str) -> None:
        self.api('DELETE', f'/credentials/{_part(ident)}')

    # Executions.

    def execution(self, ident: str, data: bool = False) -> dict:
        return self.api('GET', f'/executions/{_part(ident)}', params={'includeData': str(data).lower()})

    def executions(self, workflow: str, limit: int = 20) -> list[dict]:
        return self.api('GET', '/executions', params={'workflowId': workflow, 'limit': limit})['data']

    def stop(self, ident: str) -> None:
        self.api('POST', f'/executions/{_part(ident)}/stop')

    def webhook(self, path: str, header: str, token: str, body: dict) -> dict:
        """Start a workflow. An error after the connection stood may still mean that it started."""
        # 404 means that the trigger is not in place yet, so nothing has started and asking again is safe.
        return _patiently(lambda: self._send('POST', f'{self.address}/webhook/{path}', {header: token}, json=body), 404).json()


def _patiently[T](ask: Callable[[], T], status: int) -> T:
    """Ask again for a few seconds while n8n answers with this one status."""
    end = time.monotonic() + SETTLE
    while True:
        try:
            return ask()
        except N8nError as error:
            if error.status != status or time.monotonic() > end:
                raise
            time.sleep(0.1)
