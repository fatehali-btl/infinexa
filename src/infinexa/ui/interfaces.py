"""What the A2UI mixins expect of each other. Only for the type checker, with no cost at run time."""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    class SurfaceParts:
        def __init__(
            self,
            message: dict[str, Any],
            folders: Any = (),
            *,
            slots: dict[str, QWidget] | None = None,
            handlers: dict[str, Callable[..., object]] | None = None,
            compact: bool = False,
        ) -> None: ...

        id: str
        root: QWidget
        nodes: dict[str, dict[str, Any]]
        data: dict[str, Any]
        inputs: dict[str, Any]
        outputs: dict[str, Any]
        controls: dict[str, Any]
        slots: dict[str, QWidget]
        handlers: dict[str, Callable[..., object]]
        folders: Any
        compact: bool
        closed: bool
        presentation: bool
        definitions: dict[str, dict[str, Any]]
        revision: int
        dispatching: set[str]
        last_action: Any

        def _changed(self, key: str, value: object) -> None: ...
        def receive(self, message: dict[str, Any], *, expected_revision: int | None = None) -> None: ...
        def bind(self, node: dict[str, Any], widget: Any) -> None: ...
        def make(self, node: dict[str, Any], parent: QWidget | None = None) -> QWidget: ...
        def dispose(self) -> None: ...
else:

    class SurfaceParts:
        pass
