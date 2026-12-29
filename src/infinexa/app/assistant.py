"""Conversations with the assistant: keeps them, asks the chosen provider and remembers the draft."""

from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

from infinexa.ai.providers import PINNED_ALL, PINNED_EACH, Billing, ConsentNeeded, Provider, ProviderError, Stop, Turn, providers
from infinexa.domain.workflow import Workflow
from infinexa.kernel.redaction import clean
from infinexa.kernel.vault import Vault
from infinexa.persistence.conversations import Conversations, Message
from infinexa.persistence.settings import Settings

LARGEST_FILE = 200_000


def attachment(path: Path) -> dict[str, str]:
    """A text file for the conversation. Keys and passwords in it are hidden before anybody sees them."""
    if path.stat().st_size > LARGEST_FILE:
        raise ValueError(f'{path.name} is larger than 200 KB. Attach a smaller text file.')
    data = path.read_bytes()
    if b'\0' in data:
        raise ValueError(f'{path.name} is not a text file.')
    return {'name': path.name, 'text': clean(data.decode('utf-8', 'replace'))}


class Assistant:
    def __init__(self, conversations: Conversations, settings: Settings, vault: Vault):
        self._conversations, self._settings = conversations, settings
        self.providers = providers(settings, vault.get)
        self._planner: Any = None

    @property
    def provider(self) -> Provider:
        return self.providers.get(self._settings.get('provider')) or self.providers['guide']

    def agree_to_cost(self, name: str, agreed: bool = True) -> None:
        """The user accepts that this provider charges for each message."""
        names = [n for n in self._settings.get('paid_agreed') if n != name]
        self._settings.set('paid_agreed', [*names, name] if agreed else names)

    def choose(self, name: str, model: str = '') -> None:
        if name not in self.providers:
            raise ValueError('This provider is not available.')
        self._settings.set('provider', name)
        self._settings.set('model', model)

    def draft(self, conversation: str) -> Workflow | None:
        body = self._conversations.draft(conversation)
        return Workflow.model_validate(body['workflow']) if body and 'workflow' in body else None

    def saved_as(self, conversation: str) -> str:
        """The automation that this conversation became, or ''."""
        return (self._conversations.draft(conversation) or {}).get('ident', '')

    def set_draft(self, conversation: str, workflow: Workflow, ident: str = '') -> None:
        ident = ident or self.saved_as(conversation)
        self._conversations.set_draft(conversation, {'workflow': workflow.model_dump(mode='json'), 'ident': ident})

    def say(self, conversation: str, text: str, files: list[dict[str, str]] | None = None, screen: dict[str, str] | None = None) -> int:
        if not text.strip():
            raise ValueError('Write what you would like to do.')
        return self._conversations.add(conversation, 'user', text.strip(), ({'files': files} if files else {}) | ({'screen': screen} if screen else {}))

    def pin(self, conversation: str, message: int, on: bool) -> None:
        """Keep a message of the person in mind for the whole chat, or no longer. Never one that would not arrive whole."""
        if on:
            mine = {m.id: len(m.text) for m in self._conversations.messages(conversation) if m.role == 'user' and (m.extra.get('pinned') or m.id == message)}
            if mine.get(message, 0) > PINNED_EACH:
                raise ValueError(f'Only {PINNED_EACH:,} letters of a message can be kept in mind. Say it shorter, or save it as a memory.')
            if sum(mine.values()) > PINNED_ALL:
                raise ValueError('Too much is kept in mind in this chat already. Take another message out first.')
        self._conversations.pin(conversation, message, on)

    def edit(self, conversation: str, message: int, text: str, screen: dict[str, str] | None = None) -> None:
        """Replace a request. Everything after it is forgotten, because it answered something else. screen is what is open now, if a page says so."""
        if not text.strip():
            raise ValueError('Write what you would like to do.')
        old = next(m for m in self._conversations.messages(conversation) if m.id == message)
        gone = [m for m in self._conversations.messages(conversation) if m.id >= message]
        self._conversations.cut(conversation, message)
        # A draft that only the forgotten answers had made holds their words. One that was saved as an app is that app.
        kept = self._conversations.messages(conversation)
        if any(m.extra.get('draft') for m in gone) and not any(m.extra.get('draft') for m in kept) and not self.saved_as(conversation):
            self._conversations.set_draft(conversation, None)
        new = self.say(conversation, text, old.extra.get('files'), screen or old.extra.get('screen'))
        if old.extra.get('pinned') and len(text.strip()) <= PINNED_EACH:
            with suppress(ValueError):
                self.pin(conversation, new, True)

    def again(self, conversation: str) -> None:
        """Forget the last answer, so that it can be asked for once more."""
        messages = self._conversations.messages(conversation)
        last = max((m.id for m in messages if m.role == 'user'), default=0)
        for message in messages:
            if message.id > last:
                self._conversations.cut(conversation, message.id)
                return

    def answer(self, conversation: str, tell: Callable[[str], None], stop: Stop) -> Message:
        """Ask the provider and keep its answer. Runs on a thread of its own. What was stopped is kept as far as it came."""
        provider = self.provider
        if provider.billing is Billing.PAID and provider.name not in self._settings.get('paid_agreed'):
            raise ConsentNeeded(f'{provider.title} charges your account for each message.')
        if self._planner is None:
            # LangGraph takes a moment to load, so only a first question pays for it.
            from infinexa.ai.planner import Planner

            self._planner = Planner()
        turns = [
            Turn(m.role, with_files(m), bool(m.extra.get('pinned'))) for m in self._conversations.messages(conversation) if m.role in ('user', 'assistant')
        ]
        if not turns or turns[-1].role != 'user':
            raise ProviderError('Write a message first.')
        so_far = ''

        def heard(text: str) -> None:
            nonlocal so_far
            so_far = text
            tell(text)

        answer = self._planner.answer(provider, self._settings.get('model'), turns, self.draft(conversation), heard, stop)
        if stop.is_set():
            text = (so_far + '\n\n*Stopped.*').strip()
            extra: dict[str, Any] = {'stopped': True}
        else:
            text, extra = answer.text, {}
            if answer.workflow:
                extra['draft'] = True
                self.set_draft(conversation, answer.workflow)
        extra['by'] = provider.title
        ident = self._conversations.add(conversation, 'assistant', text, extra)
        return Message(ident, 'assistant', text, extra)


def with_files(message: Message) -> str:
    parts = [message.text]
    parts += [f'<attached_file name="{f["name"]}">\n{f["text"]}\n</attached_file>' for f in message.extra.get('files', [])]
    return '\n\n'.join(parts)
