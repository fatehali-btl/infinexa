"""Where answers come from. Every provider turns a conversation into pieces of text.

The user chooses the provider. Nothing here ever moves on to another one by itself, and one that charges for each use
answers only after the user agreed to that.
"""

import json
import os
import re
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

from infinexa.kernel.environment import without_keys
from infinexa.kernel.programs import Program, installed
from infinexa.kernel.redaction import clean
from infinexa.persistence.settings import Settings

LONGEST_ANSWER = 16_000
# Seconds without any sign of life. Local models can take long to load.
QUIET = 180
# Seconds for which a sign-in with a subscription counts without asking again. A failure ends this at once.
SIGNED_IN_FOR = 120


class Billing(StrEnum):
    NONE = 'No cost'
    LOCAL = 'Runs on this computer, no cost'
    SUBSCRIPTION = 'Uses your Claude subscription'
    PAID = 'Charges your API account for each message'


class ProviderError(ValueError):
    """Text for the user."""


class ConsentNeeded(ProviderError):
    """The provider charges for use, and the user has not agreed to that yet."""


# Of a message that a person keeps in mind: how long one may be, and all of them of one chat together. More would not all reach the model.
PINNED_EACH, PINNED_ALL = 1_000, 5_000


@dataclass(frozen=True)
class Turn:
    role: str
    text: str
    # The person wants it kept in mind, however long the chat becomes.
    pinned: bool = False


@dataclass(frozen=True)
class Ready:
    ok: bool
    text: str


class Stop:
    """Ends an answer, also while the provider is silent."""

    def __init__(self) -> None:
        self._event, self._act = threading.Event(), None
        self._finished, self._lock = False, threading.Lock()
        # Tokens that the provider reports for this answer. It stays empty when it reports none.
        self.used: dict[str, int] = {}
        # The provider sent everything at once, although it was asked for parts.
        self.whole = False

    def set(self) -> bool:
        """False when the answer was finished already, or stopped before."""
        with self._lock:
            if self._finished or self._event.is_set():
                return False
            self._event.set()
        if act := self._act:
            # On a thread of its own: closing a connection or a program can take a moment, and the person does not wait for that.
            threading.Thread(target=self._break, args=(act,), name='stop', daemon=True).start()
        return True

    @staticmethod
    def _break(act: Callable[[], object]) -> None:
        with suppress(Exception):
            act()

    def finish(self) -> bool:
        """The answer is complete and is kept now. False when it was stopped before. After this it cannot be stopped any more."""
        with self._lock:
            if self._event.is_set():
                return False
            self._finished = True
            return True

    def count(self, read: object, written: object) -> None:
        for name, more in (('read', read), ('written', written)):
            if isinstance(more, int):
                self.used[name] = self.used.get(name, 0) + more

    def is_set(self) -> bool:
        return self._event.is_set()

    def then(self, act: Callable[[], object] | None) -> None:
        """What breaks the connection. Called at once when the user was faster."""
        self._act = act
        if act and self.is_set():
            self._break(act)


class Provider(Protocol):
    name: str
    title: str
    # Name of the key in the vault, or ''.
    key_name: str
    # Whether an answer arrives in parts while it is written.
    streams: bool

    @property
    def billing(self) -> Billing: ...
    def ready(self) -> Ready: ...
    def models(self) -> list[str]: ...
    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]: ...


class ClaudeApi:
    """The Claude API through the official SDK."""

    name, title, key_name = 'anthropic', 'Claude API', 'anthropic-api-key'
    default = 'claude-opus-5-6'
    billing, streams = Billing.PAID, True

    def __init__(self, key: Callable[[], str], address: str | None = None):
        self._key, self._address = key, address

    def _client(self) -> Any:
        # Loaded late, because most starts of the application never need it.
        import anthropic

        if not (key := self._key()):
            raise ProviderError('Add your Claude API key in Credentials first.')
        return anthropic.Anthropic(api_key=key, base_url=self._address, timeout=QUIET)

    def ready(self) -> Ready:
        return Ready(True, 'Key saved') if self._key() else Ready(False, 'Needs an API key')

    def models(self) -> list[str]:
        found: list[str] = []
        with self._errors():
            found += [m.id for m in self._client().models.list(limit=100)]
        return sorted(found, key=lambda m: (m != self.default, m))

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        messages = [{'role': t.role, 'content': t.text} for t in turns]
        with self._errors(stop):
            client = self._client()
            # Before the question is sent, because the provider may be silent for long before its first sign.
            stop.then(client.close)
            with client.messages.stream(
                model=model or self.default, max_tokens=LONGEST_ANSWER, messages=messages,
                system=[{'type': 'text', 'text': system, 'cache_control': {'type': 'ephemeral'}}],
            ) as answer:  # fmt: skip
                stop.then(answer.close)
                for piece in answer.text_stream:
                    if stop.is_set():
                        return
                    yield piece
                if stop.is_set():
                    return
                last = answer.get_final_message()
            why, u = last.stop_reason, last.usage
            stop.count(u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0), u.output_tokens)
            if why == 'refusal':
                raise ProviderError('Claude declined to answer this. Describe the task differently.')
            if why == 'max_tokens':
                raise ProviderError('The answer was too long and was cut off. Ask for a smaller part.')

    @staticmethod
    def _errors(stop: Stop | None = None) -> '_Translate':
        import anthropic

        def text(error: Exception) -> str:
            match error:
                case anthropic.AuthenticationError() | anthropic.PermissionDeniedError():
                    return 'The Claude API did not accept the key. Check it in Credentials.'
                case anthropic.NotFoundError():
                    return 'This model is not available with your key. Choose another in Settings.'
                case anthropic.RateLimitError():
                    return 'The Claude API is limiting your requests. Wait a little and try again.'
                case anthropic.APIConnectionError():
                    return 'The Claude API could not be reached. Check your internet connection.'
                case anthropic.APIStatusError():
                    return f'The Claude API answered with an error: {clean(error.message)[:300]}'
            return ''

        return _Translate(text, stop)


class _Translate:
    """Turns errors of a library into text for the user. After a stop, a broken connection is expected."""

    def __init__(self, text: Callable[[Exception], str], stop: Stop | None = None):
        self._text, self._stop = text, stop

    def __enter__(self) -> '_Translate':
        return self

    def __exit__(self, kind: object, error: BaseException | None, trace: object) -> bool:
        if self._stop:
            self._stop.then(None)
        if not isinstance(error, Exception) or isinstance(error, ProviderError):
            return False
        if self._stop and self._stop.is_set():
            return True
        if text := self._text(error):
            raise ProviderError(text) from error
        return False


@cache
def certificates() -> Any:
    """Reading the certificates of the computer takes a quarter of a second, so it is done once and not for every message."""
    import httpx

    return httpx.create_ssl_context()


def _loopback(address: str) -> bool:
    return urlsplit(address).hostname in ('127.0.0.1', 'localhost', '::1')


class _Http:
    """What the two providers without a library share."""

    title = ''
    streams = True

    def _errors(self, stop: Stop | None = None) -> _Translate:
        def text(error: Exception) -> str:
            import httpx

            match error:
                case httpx.HTTPStatusError():
                    code = error.response.status_code
                    if code in (401, 403):
                        return f'{self.title} did not accept the key. Check it in Credentials.'
                    if code == 404:
                        return f'{self.title} does not know this model or address. Check both in Settings.'
                    if code == 429:
                        return f'{self.title} is limiting your requests, or the account has no credit left.'
                    return f'{self.title} answered with error {code}.'
                case httpx.TimeoutException():
                    return f'{self.title} did not answer in time.'
                case httpx.TransportError() | httpx.InvalidURL():
                    return f'{self.title} could not be reached. Check that it runs and that the address is right.'
                case ValueError() | KeyError():
                    return f'{self.title} sent an answer that cannot be read.'
            return ''

        return _Translate(text, stop)

    def _lines(self, address: str, body: dict, stop: Stop, headers: dict[str, str] | None = None) -> Iterator[str]:
        import httpx  # Loaded with the first question, not with the window.

        # A redirect could take the key to another server, so none is followed.
        limits = httpx.Timeout(QUIET, connect=10)
        # A model on this computer is reached directly: a proxy of the system would carry the conversation away.
        with httpx.Client(timeout=limits, follow_redirects=False, verify=certificates(), trust_env=not _loopback(address)) as http:
            stop.then(http.close)
            with http.stream('POST', address, json=body, headers=headers) as answer:
                # Once more, for a stop that came while the connection was made.
                stop.then(http.close)
                if not answer.is_success:
                    answer.read()
                    raise httpx.HTTPStatusError('', request=answer.request, response=answer)
                if 'application/json' in answer.headers.get('content-type', ''):
                    # A service that does not know how to send parts. Its one answer is taken as it is, and the person is told.
                    stop.whole = True
                    answer.read()
                    yield json.dumps(answer.json())
                    return
                for line in answer.iter_lines():
                    if stop.is_set():
                        return
                    if line:
                        yield line


class OpenAi(_Http):
    """OpenAI, or any service that offers the same chat interface."""

    name, title, key_name = 'openai', 'OpenAI or compatible', 'openai-api-key'

    def __init__(self, key: Callable[[], str], address: Callable[[], str]):
        self._key, self._address = key, address

    @property
    def billing(self) -> Billing:
        return Billing.LOCAL if _loopback(self._address()) else Billing.PAID

    def _headers(self) -> dict[str, str]:
        address, key = self._address(), self._key()
        if not address.startswith('https://') and not _loopback(address):
            raise ProviderError('Use an HTTPS address, so that nobody can read your key on the way.')
        return {'Authorization': f'Bearer {key}'} if key else {}

    def ready(self) -> Ready:
        if self.billing is Billing.LOCAL or self._key():
            return Ready(True, 'Ready')
        return Ready(False, 'Needs an API key')

    def models(self) -> list[str]:
        found: list[str] = []
        with self._errors():
            import httpx

            answer = httpx.get(self._address() + '/models', headers=self._headers(), timeout=20, verify=certificates())
            answer.raise_for_status()
            found += [m['id'] for m in answer.json()['data']]
        return sorted(found)

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        if not model:
            raise ProviderError('Choose a model in Settings first.')
        messages = [{'role': 'system', 'content': system}, *({'role': t.role, 'content': t.text} for t in turns)]
        ended = False
        with self._errors(stop):
            for line in self._lines(self._address() + '/chat/completions', {'model': model, 'messages': messages, 'stream': True}, stop, self._headers()):
                if not line.startswith(('data:', '{')):
                    continue
                data = line.removeprefix('data:').strip()
                if data == '[DONE]':
                    return
                part = json.loads(data)
                if part.get('error'):
                    raise ProviderError(f'{self.title}: {clean(part["error"].get("message", "unknown error"))[:300]}')
                if used := part.get('usage'):
                    stop.count(used.get('prompt_tokens'), used.get('completion_tokens'))
                for choice in part.get('choices', []):
                    if text := (choice.get('delta') or choice.get('message') or {}).get('content'):
                        yield text
                    ended = ended or bool(choice.get('finish_reason'))
            if not ended and not stop.is_set():
                raise ProviderError(f'The connection to {self.title} ended before the answer was complete.')


OLLAMA_WINDOW = 32768  # The most that a request may use unless the person allows more.
OLLAMA_WINDOW_LEAST = 4096
OLLAMA_ANSWER = 1024  # Room that stays for the answer.


def tokens_of(*texts: str) -> int:
    """An upper estimate of tokens for any script: one per three bytes, and never fewer than one per four characters."""
    return sum(max(len(t.encode()) // 3, len(t) // 4) + sum(c.isdigit() for c in t) + 8 for t in texts)


OLLAMA_DOWNLOAD = 'https://ollama.com/download'
OLLAMA_LIBRARY = 'https://ollama.com/library'


def ollama_program() -> str:
    """Where the program of Ollama is on this computer, or ''. Its own installer puts it in the folder of the user, outside the search path."""
    if found := installed('ollama'):
        return found
    if base := os.environ.get('LOCALAPPDATA'):
        own = Path(base, 'Programs', 'Ollama', 'ollama.exe')
        if own.is_file():
            return str(own)
    return ''


@dataclass(frozen=True)
class LocalSetup:
    """Where a person stands with Ollama, in four states: missing (not installed), stopped (installed, not running), empty (running, no model), ready."""

    state: str
    title: str
    steps: list[str]
    models: list[tuple[str, int]]  # Name and size in bytes of each model that is here.
    download: str
    library: str
    problem: str = ''


_STEPS = {
    'missing': [
        'Download Ollama from its own website. It is free and runs on this computer only.',
        'Install it, then open it once.',
        'Come back here and choose Check again.',
    ],
    'stopped': [
        'Open Ollama from the Start menu. A small llama appears beside the clock when it runs.',
        'If you start it from a terminal instead, type: ollama serve',
        'Come back here and choose Check again.',
    ],
    'empty': [
        'Choose a model in the Ollama library. A small one is enough to start, and it needs no graphics card. Its page says how big the download is.',
        'Download it in the Ollama window, or type in a terminal: ollama pull and the name of the model.',
        'Come back here and choose Check again.',
    ],
    'ready': ['Choose Use for Ollama, then pick a model.'],
}
_TITLES = {
    'missing': 'Ollama is not installed',
    'stopped': 'Ollama is installed but not running',
    'empty': 'Ollama is running, but it has no model yet',
    'ready': 'Ollama is ready',
}


class Ollama(_Http):
    """Models that run on this computer."""

    name, title, key_name = 'ollama', 'Ollama', ''
    billing = Billing.LOCAL

    def __init__(self, address: Callable[[], str], largest: Callable[[], int] = lambda: OLLAMA_WINDOW, program: Callable[[], str] = ollama_program):
        self._address = address
        self._program = program
        # The most that this person lets a request use, in tokens. A larger window needs more memory.
        self._largest = largest
        self._limits: dict[tuple[str, str], int] = {}

    def _place(self) -> str:
        address = self._address()
        if not _loopback(address):
            raise ProviderError('Only Ollama on this computer is supported.')
        return address

    def _limit(self, model: str, stop: Stop) -> int:
        """The window that the model was made for, in tokens. 0 when Ollama does not say."""
        place = self._place()
        if (place, model) not in self._limits:
            import httpx

            found = 0
            try:
                with httpx.Client(timeout=5, trust_env=False, verify=certificates()) as http:
                    stop.then(http.close)
                    answer = http.post(place + '/api/show', json={'model': model})
                    answer.raise_for_status()
                    for key, value in (answer.json().get('model_info') or {}).items():
                        if key.endswith('.context_length') and isinstance(value, int) and not isinstance(value, bool) and value > 1:
                            found = value
            except (httpx.HTTPError, ValueError, AttributeError, RecursionError):
                return 0
            if found:
                self._limits[place, model] = found
        return self._limits.get((place, model), 0)

    def _window(self, system: str, turns: list[Turn], model: str, stop: Stop) -> int:
        """The context size to ask for. Without it Ollama uses a small default and drops the beginning of a long prompt without a word."""
        need = tokens_of(system, *(t.text for t in turns)) + OLLAMA_ANSWER
        largest = self._largest()
        # A value that is not a count (a hand-made change of the data) means the usual one, not no limit.
        if isinstance(largest, bool) or not isinstance(largest, int) or largest < 0:
            largest = OLLAMA_WINDOW
        top = min((n for n in (largest, self._limit(model, stop)) if n > 0), default=1 << 30)
        if stop.is_set():
            return 0
        if need > top:
            raise ProviderError(
                f'This conversation is too long for {model} ({need} of {top} tokens). '
                'Start a new chat, shorten the message, or choose a model with a larger window.'
            )
        return min(max(OLLAMA_WINDOW_LEAST, -(-need // 1024) * 1024), top)

    def ready(self) -> Ready:
        try:
            found = self.models()
        except ProviderError as error:
            return Ready(False, str(error))
        return Ready(True, f'{len(found)} models') if found else Ready(False, 'Download a model in Ollama first.')

    def _tags(self) -> list[tuple[str, int]]:
        """Name and size in bytes of each model that is here."""
        found: list[tuple[str, int]] = []
        with self._errors():
            import httpx

            answer = httpx.get(self._place() + '/api/tags', timeout=5, trust_env=False, verify=certificates())
            answer.raise_for_status()
            for m in answer.json()['models']:
                # Models whose name ends in cloud run on servers of Ollama and may cost money.
                if not m['name'].endswith('cloud'):
                    size = m.get('size')
                    found.append((m['name'], size if isinstance(size, int) and not isinstance(size, bool) and size > 0 else 0))
        return sorted(found)

    def models(self) -> list[str]:
        return [name for name, _ in self._tags()]

    def setup(self) -> LocalSetup:
        """Which of the four states holds, with the plain next steps. It looks and downloads nothing."""
        problem = ''
        try:
            found = self._tags()
            state = 'ready' if found else 'empty'
        except (ProviderError, ValueError, KeyError, TypeError, AttributeError) as error:
            found, problem = [], str(error)
            state = 'stopped' if self._program() else 'missing'
        # What a person can do about a program that is there, or one that is not.
        return LocalSetup(state, _TITLES[state], _STEPS[state], found, OLLAMA_DOWNLOAD, OLLAMA_LIBRARY, problem if state in ('missing', 'stopped') else '')

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        if not model:
            raise ProviderError('Choose a model in Settings first.')
        if model.endswith('cloud'):
            raise ProviderError('This model does not run on this computer. Choose a local one.')
        messages = [{'role': 'system', 'content': system}, *({'role': t.role, 'content': t.text} for t in turns)]
        with self._errors(stop):
            window = self._window(system, turns, model, stop)
            if stop.is_set():
                return
            body = {'model': model, 'messages': messages, 'stream': True, 'options': {'num_ctx': window}}
            for line in self._lines(self._place() + '/api/chat', body, stop):
                part = json.loads(line)
                if part.get('error'):
                    raise ProviderError(f'Ollama: {clean(part["error"])[:300]}')
                if text := (part.get('message') or {}).get('content'):
                    yield text
                if part.get('done'):
                    stop.count(part.get('prompt_eval_count'), part.get('eval_count'))
                    return
            if not stop.is_set():
                raise ProviderError(f'The connection to {self.title} ended before the answer was complete.')


class ClaudeCode:
    """The official Claude Code program with the sign-in it already has. This application never sees that sign-in."""

    name, title, key_name = 'claude_code', 'Claude Code', ''
    billing, streams = Billing.SUBSCRIPTION, True

    def __init__(self, program: Callable[[], str] = lambda: installed('claude')):
        self._program = program
        # When it last said that it is signed in with a subscription. Asking takes half a second, which every answer would wait for.
        self._signed_in = 0.0

    def _run(self, args: list[str], folder: str, **more: Any) -> Program:
        program = self._program()
        if not program:
            raise ProviderError('Claude Code is not installed. Get it from claude.com/claude-code.')
        if Path(program).suffix.lower() in ('.cmd', '.bat', '.ps1'):
            raise ProviderError('This installation of Claude Code cannot be used. Install the native version.')
        # Without the keys of the environment, so that it cannot charge an API account by surprise.
        env = without_keys()
        # A file instead of a pipe, because nobody would empty the pipe.
        with Path(folder, 'errors.txt').open('wb') as errors:
            return Program([program, *args], cwd=folder, env=env, stdout=-1, stderr=errors, **more)

    def ready(self) -> Ready:
        state = self._ask_ready()
        self._signed_in = time.monotonic() if state.ok else 0.0
        return state

    def _ask_ready(self) -> Ready:
        try:
            with tempfile.TemporaryDirectory(prefix='studio-ai-', ignore_cleanup_errors=True) as folder:
                process = self._run(['auth', 'status'], folder)
                timer = threading.Timer(20, process.kill)
                timer.start()
                try:
                    state = json.loads(process.output.read().decode('utf-8', 'replace') or '{}')
                    process.wait()
                finally:
                    timer.cancel()
                    process.close()
        except ProviderError as error:
            return Ready(False, str(error))
        except (OSError, ValueError):
            return Ready(False, 'Claude Code did not say whether you are signed in.')
        if not state.get('loggedIn'):
            return Ready(False, 'Run “claude” in a terminal and sign in.')
        if state.get('authMethod') != 'claude.ai':
            return Ready(False, 'Claude Code is signed in with an API account, which charges for each use. Sign in with your subscription.')
        return Ready(True, 'Signed in with your Claude subscription')

    def models(self) -> list[str]:
        return ['opus', 'sonnet', 'haiku']

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        if not self._signed_in or time.monotonic() - self._signed_in > SIGNED_IN_FOR:
            state = self.ready()
            if not state.ok:
                raise ProviderError(state.text)
        if stop.is_set():
            return
        with tempfile.TemporaryDirectory(prefix='studio-ai-', ignore_cleanup_errors=True) as folder:
            rules, question = Path(folder, 'system.txt'), Path(folder, 'conversation.txt')
            rules.write_text(system, encoding='utf-8')
            question.write_text(_as_text(turns), encoding='utf-8')
            args = [
                '-p', '--output-format', 'stream-json', '--include-partial-messages', '--verbose', '--no-session-persistence',
                # It answers with text only: no tools, no MCP servers, no hooks and no settings of the user.
                '--tools', '', '--strict-mcp-config', '--safe-mode', '--system-prompt-file', str(rules),
            ]  # fmt: skip
            if model:
                args += ['--model', model]
            with question.open('rb') as source:
                process = self._run(args, folder, stdin=source)
            stop.then(process.kill)
            heard = _Silence(QUIET * 2, process.kill)
            try:
                yield from self._read(process, stop, Path(folder, 'errors.txt'), heard)
            except ProviderError:
                self._signed_in = 0.0
                raise
            finally:
                heard.end()
                stop.then(None)
                process.kill()

    @staticmethod
    def _read(process: Program, stop: Stop, errors: Path, heard: '_Silence') -> Iterator[str]:
        ended = False
        for raw in process.output:
            heard.now()
            if stop.is_set():
                return
            try:
                part = json.loads(raw)
            except ValueError:
                continue
            if part.get('type') == 'stream_event':
                delta = (part.get('event') or {}).get('delta') or {}
                if delta.get('type') == 'text_delta':
                    yield delta['text']
            elif part.get('type') == 'result':
                ended = True
                if part.get('is_error'):
                    raise ProviderError(_said_failure(str(part.get('result') or '')))
        if not ended and not stop.is_set():
            said = clean(errors.read_text(encoding='utf-8', errors='replace')).strip()[-300:]
            raise ProviderError(f'Claude Code stopped without an answer. {said}'.strip())


class _Silence:
    """Acts when nothing was heard for some seconds. A long answer may take as long as it needs while its parts arrive."""

    def __init__(self, seconds: float, act: Callable[[], object]):
        self._seconds, self._act, self._last, self._over = seconds, act, time.monotonic(), threading.Event()
        threading.Thread(target=self._wait, name='silence', daemon=True).start()

    def now(self) -> None:
        self._last = time.monotonic()

    def end(self) -> None:
        self._over.set()

    def _wait(self) -> None:
        while (left := self._last + self._seconds - time.monotonic()) > 0:
            if self._over.wait(left):
                return
        self._act()


def _said_failure(text: str) -> str:
    """What a person should do about a failure that Claude Code reported. The words of the program are kept out of the message."""
    lower = text.lower()
    if re.search(r'\b(?:usage|rate|session|weekly|hour|opus|sonnet) limit|\blimit (?:reached|exceeded)|\b(?:hit|reached|exceeded) your\b.*\blimit', lower):
        return 'Your Claude subscription limit is reached for now. It resets on its own schedule. Try again later, or choose another assistant.'
    if re.search(r'/login\b|\blog ?in\b|\bsign(?:ed)? in\b|\bnot logged\b|\bauthenticat|\b401\b|\btoken\b.*\bexpired\b', lower):
        return 'Claude Code is not signed in any more. Run “claude” in a terminal, sign in with your subscription, then try again.'
    return f'Claude Code could not answer. {clean(text)[:200]}'.strip()


def _as_text(turns: list[Turn]) -> str:
    """Claude Code takes one prompt, so the earlier turns are written before the last one."""
    if len(turns) == 1:
        return turns[0].text
    earlier = json.dumps([{'role': t.role, 'text': t.text} for t in turns[:-1]], ensure_ascii=False)
    return f'The conversation so far, as JSON:\n{earlier}\n\nAnswer this last message:\n{turns[-1].text}'


def providers(settings: Settings, secret: Callable[[str], str]) -> dict[str, Provider]:
    from infinexa.ai.guide import Guide

    all_of_them: tuple[Provider, ...] = (
        Guide(),
        ClaudeCode(),
        Ollama(lambda: settings.get('ollama_address'), lambda: settings.get('ollama_window')),
        ClaudeApi(lambda: secret(ClaudeApi.key_name)),
        OpenAi(lambda: secret(OpenAi.key_name), lambda: settings.get('openai_address').rstrip('/')),
    )
    return {p.name: p for p in all_of_them}
