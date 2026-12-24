"""Who is asking. A browser gets in with a ticket that works once, or with a name and password."""

import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from autopilot_next.kernel.encoding import digest

COOKIE = 'studio_session'
LASTS = 12 * 3600
_TICKET_LASTS = 120
_TRIES, _WINDOW = 5, 300


@dataclass
class Session:
    user: str
    workspace: str
    used: float
    # What the browser says it is, and when it came. For the list of active sessions.
    browser: str = ''
    since: float = 0


class Sessions:
    """Kept in memory only, so ending the server signs everybody out."""

    def __init__(self, lasts: Callable[[], float] = lambda: LASTS) -> None:
        self._lasts = lasts
        self._lock = threading.Lock()
        self._tickets: dict[str, float] = {}
        self._sessions: dict[str, Session] = {}
        self._failed: dict[str, list[float]] = {}

    def ticket(self) -> str:
        made = secrets.token_urlsafe(32)
        with self._lock:
            self._tickets[digest(made)] = time.monotonic() + _TICKET_LASTS
        return made

    def redeem(self, ticket: str) -> bool:
        with self._lock:
            return self._tickets.pop(digest(ticket), 0) > time.monotonic()

    def open(self, user: str, workspace: str, browser: str = '') -> str:
        key = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[digest(key)] = Session(user, workspace, time.monotonic(), browser[:300], time.time())
        return key

    def find(self, key: str) -> Session | None:
        lasts = self._lasts()
        with self._lock:
            found = self._sessions.get(digest(key))
            if found is None:
                return None
            if time.monotonic() - found.used > lasts:
                del self._sessions[digest(key)]
                return None
            found.used = time.monotonic()
            return found

    def close(self, key: str) -> None:
        with self._lock:
            self._sessions.pop(digest(key), None)

    def of(self, user: str, own: str) -> list[dict]:
        """The sessions of a person. Their names are the start of a hash, which lets nobody in."""
        lasts, now = self._lasts(), time.monotonic()
        with self._lock:
            return [
                {'id': name[:16], 'browser': s.browser, 'since': s.since, 'idle': round(now - s.used), 'this': name == digest(own)}
                for name, s in self._sessions.items()
                if s.user == user and now - s.used <= lasts
            ]

    def end(self, user: str, ident: str = '', but: str = '') -> None:
        """Sign out one session of a person, or all except the one with the key but."""
        with self._lock:
            for name in [n for n, s in self._sessions.items() if s.user == user and (n[:16] == ident if ident else n != digest(but))]:
                del self._sessions[name]

    def may_try(self, name: str) -> bool:
        """Slows down guessing of passwords."""
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._failed.get(name.casefold(), []) if now - t < _WINDOW]
            self._failed[name.casefold()] = recent
            return len(recent) < _TRIES

    def failed(self, name: str) -> None:
        with self._lock:
            self._failed.setdefault(name.casefold(), []).append(time.monotonic())
