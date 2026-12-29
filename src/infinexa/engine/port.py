"""What the application needs from an engine. Nothing outside engine/ knows more about one."""

from dataclasses import dataclass
from typing import Any, Protocol

from infinexa.persistence.workflows import Saved


class EngineUnavailable(ValueError):
    """The engine cannot be reached. Nothing was started."""


class OutcomeUnknown(ValueError):
    """The engine may or may not have accepted a request."""


@dataclass(frozen=True)
class Health:
    ready: bool
    text: str


class Engine(Protocol):
    def health(self) -> Health: ...

    def publish(self, saved: Saved) -> None:
        """Make an approved workflow ready to run, with its schedule when the engine owns it."""
        ...

    def withdraw(self, ident: str) -> None:
        """Take care that nothing starts by itself any more."""
        ...

    def start(self, saved: Saved, reason: str, start_key: str, files: list[str], retry: str = '', given: dict[str, Any] | None = None) -> str:
        """Start an approved workflow and return its run. retry is an earlier run whose good results are taken over. given is the record that starts it."""
        ...

    def cancel(self, run: str) -> None: ...

    def reconcile(self) -> None:
        """Compare open runs with what the engine knows about them."""
        ...
