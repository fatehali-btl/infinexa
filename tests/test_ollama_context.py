"""The window of a local model is set from the prompt (BUG-141). A simulated Ollama records what it is asked."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infinexa.ai.providers import OLLAMA_WINDOW_LEAST, Ollama, ProviderError, Stop, Turn

CHAT = [json.dumps({'message': {'content': 'ok'}, 'done': False}) + '\n', '{"done":true}\n']


@pytest.fixture
def simulated():
    class Handler(BaseHTTPRequestHandler):
        shows: dict = {}
        asked: list = []

        def log_message(self, *a):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or '{}')
            self.asked.append((self.path, body))
            if self.path == '/api/show' and body.get('model') in self.shows:
                payload = json.dumps({'model_info': {'general.architecture': 'x', 'x.context_length': self.shows[body['model']]}})
            elif self.path == '/api/chat':
                payload = ''.join(CHAT)
            else:
                self.send_response(404)
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/x-ndjson' if self.path == '/api/chat' else 'application/json')
            self.end_headers()
            self.wfile.write(payload.encode())

    Handler.shows, Handler.asked = {'m': 8192, 'huge': 131072}, []
    http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{http.server_address[1]}', Handler
    http.shutdown()
    http.server_close()


def ask(address, model, text, system='rules', largest=32768):
    ollama = Ollama(lambda: address, lambda: largest)
    return ''.join(ollama.stream(system, [Turn('user', text)], model, Stop()))


def window(handler):
    return [body for path, body in handler.asked if path == '/api/chat'][-1]['options']['num_ctx']


def test_a_short_prompt_gets_the_least_window(simulated):
    address, handler = simulated
    assert ask(address, 'm', 'hello') == 'ok'
    assert window(handler) == OLLAMA_WINDOW_LEAST


def test_the_window_grows_with_the_prompt_and_is_a_multiple_of_1024(simulated):
    address, handler = simulated
    ask(address, 'm', 'word ' * 3000)
    size = window(handler)
    assert size % 1024 == 0 and OLLAMA_WINDOW_LEAST < size <= 8192
    assert size >= 3000 * 5 // 4 + 1024  # more than the characters divided by four, plus room for the answer


def test_a_prompt_larger_than_the_model_is_refused_and_not_sent(simulated):
    address, handler = simulated
    with pytest.raises(ProviderError, match='too long for m'):
        ask(address, 'm', 'word ' * 20000)
    assert not [1 for path, _ in handler.asked if path == '/api/chat']


def test_the_setting_caps_the_window(simulated):
    address, handler = simulated
    with pytest.raises(ProviderError, match='too long'):
        ask(address, 'huge', 'word ' * 6000, largest=4096)
    ask(address, 'huge', 'word ' * 6000, largest=0)  # 0: as much as the model allows
    assert window(handler) > 4096


def test_a_text_in_another_script_is_not_undercounted(simulated):
    address, handler = simulated
    ask(address, 'huge', 'नमस्ते ' * 3000)
    assert window(handler) >= 3000 * 7 // 3 + 1024  # one token per three bytes at least, which is more than the characters alone give


def test_without_the_size_of_the_model_the_setting_alone_caps(simulated):
    address, _ = simulated
    assert ask(address, 'unknown', 'hello') == 'ok'
    with pytest.raises(ProviderError, match='too long'):
        ask(address, 'unknown', 'word ' * 20000, largest=8192)


def test_figures_are_counted_one_token_each(simulated):
    address, _ = simulated
    with pytest.raises(ProviderError, match='too long'):
        ask(address, 'm', '1 ' * 9000)  # 9000 digits do not fit in 8192


def test_a_failed_question_about_the_model_is_asked_again(simulated):
    address, handler = simulated
    handler.shows.pop('m')
    ollama = Ollama(lambda: address)
    list(ollama.stream('r', [Turn('user', 'hi')], 'm', Stop()))
    handler.shows['m'] = 8192
    with pytest.raises(ProviderError, match='too long'):
        list(ollama.stream('r', [Turn('user', 'word ' * 20000)], 'm', Stop()))


@pytest.mark.parametrize('bad', ['big', None, True, -5])
def test_a_setting_that_is_not_a_count_means_the_usual_window(simulated, bad):
    address, _ = simulated
    assert ask(address, 'huge', 'hello', largest=bad) == 'ok'
    with pytest.raises(ProviderError, match='too long'):
        ask(address, 'huge', 'word ' * 20000, largest=bad)


def test_a_model_on_this_computer_is_not_reached_through_a_proxy(simulated, monkeypatch):
    address, _ = simulated
    monkeypatch.setenv('HTTP_PROXY', 'http://127.0.0.1:9')
    monkeypatch.setenv('http_proxy', 'http://127.0.0.1:9')
    monkeypatch.delenv('NO_PROXY', raising=False)
    monkeypatch.delenv('no_proxy', raising=False)
    assert ask(address, 'm', 'hello') == 'ok'


def test_the_size_of_a_model_is_asked_once(simulated):
    address, handler = simulated
    ollama = Ollama(lambda: address)
    for _ in range(2):
        list(ollama.stream('r', [Turn('user', 'hi')], 'm', Stop()))
    assert [p for p, _ in handler.asked].count('/api/show') == 1
