"""Where answers come from. Every provider turns a conversation into pieces of text.

The user chooses the provider. Nothing here ever moves on to another one by itself, and one that charges for each use
answers only after the user agreed to that.
"""

import json
import re
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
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


class Billing(StrEnum):
    NONE = 'No cost'
    LOCAL = 'Runs on this computer, no cost'
    SUBSCRIPTION = 'Uses your Claude subscription'
    PAID = 'Charges your API account for each message'


class ProviderError(ValueError):
    """Text for the user."""


class ConsentNeeded(ProviderError):
    """The provider charges for use, and the user has not agreed to that yet."""


@dataclass(frozen=True)
class Turn:
    role: str
    text: str


@dataclass(frozen=True)
class Ready:
    ok: bool
    text: str


class Stop:
    """Ends an answer, also while the provider is silent."""

    def __init__(self) -> None:
        self._event, self._act = threading.Event(), None
        # Tokens that the provider reports for this answer. It stays empty when it reports none.
        self.used: dict[str, int] = {}

    def set(self) -> None:
        self._event.set()
        if act := self._act:
            with suppress(Exception):
                act()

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
            self.set()


class Provider(Protocol):
    name: str
    title: str
    # Name of the key in the vault, or ''.
    key_name: str

    @property
    def billing(self) -> Billing: ...
    def ready(self) -> Ready: ...
    def models(self) -> list[str]: ...
    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]: ...


class ClaudeApi:
    """The Claude API through the official SDK."""

    name, title, key_name = 'anthropic', 'Claude API', 'anthropic-api-key'
    default = 'claude-opus-5-6'
    billing = Billing.PAID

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


def _loopback(address: str) -> bool:
    return urlsplit(address).hostname in ('127.0.0.1', 'localhost', '::1')


class _Http:
    """What the two providers without a library share."""

    title = ''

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
        with httpx.Client(timeout=limits, follow_redirects=False) as http:
            stop.then(http.close)
            with http.stream('POST', address, json=body, headers=headers) as answer:
                # Once more, for a stop that came while the connection was made.
                stop.then(http.close)
                if not answer.is_success:
                    answer.read()
                    raise httpx.HTTPStatusError('', request=answer.request, response=answer)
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

            answer = httpx.get(self._address() + '/models', headers=self._headers(), timeout=20)
            answer.raise_for_status()
            found += [m['id'] for m in answer.json()['data']]
        return sorted(found)

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        if not model:
            raise ProviderError('Choose a model in Settings first.')
        messages = [{'role': 'system', 'content': system}, *({'role': t.role, 'content': t.text} for t in turns)]
        with self._errors(stop):
            for line in self._lines(self._address() + '/chat/completions', {'model': model, 'messages': messages, 'stream': True}, stop, self._headers()):
                if not line.startswith('data:'):
                    continue
                data = line[5:].strip()
                if data == '[DONE]':
                    return
                part = json.loads(data)
                if part.get('error'):
                    raise ProviderError(f'{self.title}: {clean(part["error"].get("message", "unknown error"))[:300]}')
                if used := part.get('usage'):
                    stop.count(used.get('prompt_tokens'), used.get('completion_tokens'))
                for choice in part.get('choices', []):
                    if text := (choice.get('delta') or {}).get('content'):
                        yield text


class Ollama(_Http):
    """Models that run on this computer."""

    name, title, key_name = 'ollama', 'Ollama', ''
    billing = Billing.LOCAL

    def __init__(self, address: Callable[[], str]):
        self._address = address

    def _place(self) -> str:
        address = self._address()
        if not _loopback(address):
            raise ProviderError('Only Ollama on this computer is supported.')
        return address

    def ready(self) -> Ready:
        try:
            found = self.models()
        except ProviderError as error:
            return Ready(False, str(error))
        return Ready(True, f'{len(found)} models') if found else Ready(False, 'Download a model in Ollama first.')

    def models(self) -> list[str]:
        found: list[str] = []
        with self._errors():
            import httpx

            answer = httpx.get(self._place() + '/api/tags', timeout=5, trust_env=False)
            answer.raise_for_status()
            # Models whose name ends in cloud run on servers of Ollama and may cost money.
            found += [m['name'] for m in answer.json()['models'] if not m['name'].endswith('cloud')]
        return sorted(found)

    def stream(self, system: str, turns: list[Turn], model: str, stop: Stop) -> Iterator[str]:
        if not model:
            raise ProviderError('Choose a model in Settings first.')
        if model.endswith('cloud'):
            raise ProviderError('This model does not run on this computer. Choose a local one.')
        messages = [{'role': 'system', 'content': system}, *({'role': t.role, 'content': t.text} for t in turns)]
        with self._errors(stop):
            for line in self._lines(self._place() + '/api/chat', {'model': model, 'messages': messages, 'stream': True}, stop):
                part = json.loads(line)
                if part.get('error'):
                    raise ProviderError(f'Ollama: {clean(part["error"])[:300]}')
                if text := (part.get('message') or {}).get('content'):
                    yield text
                if part.get('done'):
                    stop.count(part.get('prompt_eval_count'), part.get('eval_count'))
                    return


class ClaudeCode:
    """The official Claude Code program with the sign-in it already has. This application never sees that sign-in."""

    name, title, key_name = 'claude_code', 'Claude Code', ''
    billing = Billing.SUBSCRIPTION

    def __init__(self, program: Callable[[], str] = lambda: installed('claude')):
        self._program = program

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
        state = self.ready()
        if not state.ok:
            raise ProviderError(state.text)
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
            quiet = threading.Timer(QUIET * 2, process.kill)
            quiet.start()
            try:
                yield from self._read(process, stop, Path(folder, 'errors.txt'))
            finally:
                quiet.cancel()
                stop.then(None)
                process.kill()

    @staticmethod
    def _read(process: Program, stop: Stop, errors: Path) -> Iterator[str]:
        ended = False
        for raw in process.output:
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
        Ollama(lambda: settings.get('ollama_address')),
        ClaudeApi(lambda: secret(ClaudeApi.key_name)),
        OpenAi(lambda: secret(OpenAi.key_name), lambda: settings.get('openai_address').rstrip('/')),
    )
    return {p.name: p for p in all_of_them}
