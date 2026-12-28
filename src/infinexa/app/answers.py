"""Answers that are being written now: their text so far, what is being done for them, and how they end.

Exactly one of three ends an answer: it is finished, the person stops it, or it breaks off. Whoever comes first wins, so an answer is
never kept twice, and nothing that arrives after a stop is shown or saved. What came is kept with the reason why it is not complete.
"""

import json
import logging
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from infinexa.ai.providers import Stop
from infinexa.kernel.redaction import clean
from infinexa.persistence.conversations import Conversations

log = logging.getLogger(__name__)
# Seconds between two copies of an answer that is not finished. They are for the case that the program ends in between.
COPY = 2
STOPPED, BROKEN, ENDED = 'stopped', 'broken', 'ended'


@dataclass
class Live:
    """One answer. number tells it from an earlier one in the same chat."""

    chat: str
    number: int
    owner: str
    by: str
    # Whether its text arrives in parts. Not every assistant can do that, and the person is told.
    streams: bool = True
    text: str = ''
    problem: str = ''
    steps: list[dict[str, Any]] = field(default_factory=list)
    stop: Stop = field(default_factory=Stop)
    began: float = field(default_factory=time.time)
    copied: float = 0

    def activity(self) -> list[dict[str, Any]]:
        """What was done, in the order in which it happened, with the seconds that each part took."""
        steps, now = list(self.steps), time.time()
        ends = [s['at'] for s in steps[1:]] + [now]
        return [{'text': s['text'], 'seconds': round(e - s['at'], 1)} for s, e in zip(steps, ends, strict=True)]


class Answers:
    def __init__(self, conversations: Conversations, folder: Path):
        self._conversations, self._folder = conversations, folder
        self._live: dict[str, Live] = {}
        self._lock = threading.RLock()
        self._number = int(time.time() * 1000)
        self._watching: set[Callable[[], object]] = set()

    # Who shows it.

    def watch(self, wake: Callable[[], object]) -> Callable[[], None]:
        """wake is called at every change, from any thread. The result ends that."""
        self._watching.add(wake)
        return lambda: self._watching.discard(wake)

    def _changed(self) -> None:
        for wake in list(self._watching):
            # A page that was closed a moment ago is no reason to break an answer.
            with suppress(RuntimeError):
                wake()

    def all(self) -> list[Live]:
        with self._lock:
            return list(self._live.values())

    def get(self, chat: str) -> Live | None:
        return self._live.get(chat)

    # While it is written.

    def begin(self, chat: str, owner: str, by: str, streams: bool) -> Live:
        with self._lock:
            self.free(chat)
            self._number += 1
            made = self._live[chat] = Live(chat, self._number, owner, by, streams)
        self._changed()
        return made

    def free(self, chat: str) -> None:
        if (there := self._live.get(chat)) and not there.problem:
            raise ValueError('The assistant is still answering. Stop it first.')

    def step(self, live: Live, text: str) -> None:
        """Something that really begins now."""
        if live.stop.is_set() or (live.steps and live.steps[-1]['text'] == text):
            return
        live.steps.append({'text': text, 'at': time.time()})
        self._changed()

    def tell(self, live: Live, text: str) -> None:
        if live.stop.is_set() or text == live.text:
            return
        live.text = text
        self._changed()
        if time.time() - live.copied > COPY:
            live.copied = time.time()
            self._copy(live)

    # How it ends.

    def finished(self, live: Live) -> None:
        self._remove(live)

    def stop(self, chat: str) -> bool:
        """The chat is free at once, whatever the provider still does. False when there was nothing left to stop."""
        live = self._live.get(chat)
        if live is None:
            return False
        if live.problem:
            self._remove(live)
            return False
        return self._break(live, STOPPED)

    def failed(self, live: Live, problem: str) -> None:
        """What came is kept. Without any text the reason alone stays until the person tries again."""
        if live.text.strip():
            self._break(live, BROKEN, problem)
        elif not live.stop.is_set():
            live.problem = problem
            self._uncopy(live.chat)
            self._changed()

    def drop(self, chat: str) -> None:
        """The chat is deleted, and with it everything that belongs to its answer."""
        if live := self._live.get(chat):
            live.stop.set()
            self._remove(live)
        self._uncopy(chat)

    def close(self) -> None:
        """The program ends."""
        for live in self.all():
            if not live.problem:
                self._break(live, ENDED)

    def recover(self) -> None:
        """What the program had written when it ended without a word."""
        for path in self._folder.glob('*.json') if self._folder.is_dir() else ():
            try:
                kept = json.loads(path.read_text(encoding='utf-8'))
                messages = self._conversations.messages(path.stem)
                if messages and messages[-1].role == 'user' and messages[-1].id == kept['question']:
                    self._conversations.add(path.stem, 'assistant', kept['text'], {'by': kept['by'], 'broken': ENDED})
            except (OSError, ValueError, KeyError):
                log.warning('An unfinished answer could not be read')
            path.unlink(missing_ok=True)

    def _break(self, live: Live, how: str, why: str = '') -> bool:
        if not live.stop.set():
            return False
        extra: dict[str, Any] = {'by': live.by, 'broken': how, 'activity': live.activity()}
        if why:
            extra['why'] = why
        if live.stop.used:
            extra['used'] = dict(live.stop.used)
        self._conversations.add(live.chat, 'assistant', live.text.strip(), extra)
        self._remove(live)
        return True

    def _remove(self, live: Live) -> None:
        with self._lock:
            if self._live.get(live.chat) is live:
                del self._live[live.chat]
        self._uncopy(live.chat)
        self._changed()

    def _copy(self, live: Live) -> None:
        messages = self._conversations.messages(live.chat)
        if not messages:
            return
        body = json.dumps({'question': messages[-1].id, 'by': live.by, 'text': clean(live.text)}, ensure_ascii=False)
        with self._lock, suppress(OSError):
            # Not after the answer has ended.
            if self._live.get(live.chat) is live:
                self._folder.mkdir(exist_ok=True)
                (self._folder / f'{live.chat}.json').write_text(body, encoding='utf-8')

    def _uncopy(self, chat: str) -> None:
        with self._lock, suppress(OSError):
            (self._folder / f'{chat}.json').unlink(missing_ok=True)
