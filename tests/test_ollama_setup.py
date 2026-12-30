"""Which of the four states of Ollama a person is in (TASK-411). A simulated Ollama answers; nothing is downloaded or started."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infinexa.ai.providers import OLLAMA_DOWNLOAD, Ollama
from test_server import Server


@pytest.fixture
def tags():
    """A simulated Ollama whose list of models the test sets. Closed at once by `stop` to mean 'not running'."""

    class Handler(BaseHTTPRequestHandler):
        models: list = []

        def log_message(self, *a):
            pass

        def do_GET(self):
            payload = json.dumps({'models': self.models}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(payload)

    Handler.models = []
    http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{http.server_address[1]}', Handler, http
    http.shutdown()
    http.server_close()


def closed_address(tags):
    _, _, http = tags
    port = http.server_address[1]
    http.shutdown()
    http.server_close()
    return f'http://127.0.0.1:{port}'


def test_not_installed(tags):
    seen = Ollama(lambda: closed_address(tags), program=lambda: '').setup()
    assert seen.state == 'missing' and seen.models == []
    assert seen.download == OLLAMA_DOWNLOAD
    assert 'not installed' in seen.title
    assert any('Download Ollama' in s for s in seen.steps)


def test_installed_but_not_running(tags):
    seen = Ollama(lambda: closed_address(tags), program=lambda: 'C:/x/ollama.exe').setup()
    assert seen.state == 'stopped' and 'not running' in seen.title
    assert any('Open Ollama' in s for s in seen.steps)


def test_running_without_a_model(tags):
    address, _, _ = tags
    seen = Ollama(lambda: address, program=lambda: '').setup()
    assert seen.state == 'empty' and seen.models == [] and 'no model' in seen.title
    assert any('library' in s for s in seen.steps)


def test_ready_lists_models_with_sizes_and_hides_cloud_ones(tags):
    address, handler, _ = tags
    handler.models = [{'name': 'small:1b', 'size': 1_300_000_000}, {'name': 'big', 'size': True}, {'name': 'x-cloud', 'size': 5}]
    seen = Ollama(lambda: address, program=lambda: '').setup()
    assert seen.state == 'ready'
    assert seen.models == [('big', 0), ('small:1b', 1_300_000_000)]


def test_an_address_that_is_not_this_computer_is_not_asked():
    seen = Ollama(lambda: 'http://example.invalid:11434', program=lambda: '').setup()
    assert seen.state == 'missing' and 'this computer' in seen.problem


def test_the_route_answers_for_each_state(root, monkeypatch, tags):
    address, handler, _ = tags
    server = Server(root)
    client = server.client()
    server.services.settings.set('ollama_address', address)
    monkeypatch.setattr('infinexa.ai.providers.ollama_program', lambda: '')
    server.services.assistant.providers['ollama']._program = lambda: ''
    assert client.get('/api/local-model').json()['state'] == 'empty'
    handler.models = [{'name': 'm', 'size': 10}]
    seen = client.get('/api/local-model').json()
    assert seen['state'] == 'ready' and seen['models'] == [{'name': 'm', 'size': 10}] and seen['download'] == OLLAMA_DOWNLOAD
    assert server.client(user='').get('/api/local-model').status_code in (401, 403)
