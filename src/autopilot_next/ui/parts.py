"""What the pages share: a scrolling page that is rebuilt when its data change, cards, badges and the field for messages."""

from collections.abc import Callable, Hashable, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from autopilot_next.persistence.runs import RunState
from autopilot_next.ui.toolkit.icons import tile
from autopilot_next.ui.toolkit.widgets import button, label

if TYPE_CHECKING:
    from autopilot_next.ui.window import Window

WIDEST = 1080
STATES = {
    RunState.RUNNING: ('info', 'Running'),
    RunState.COMPLETED: ('success', 'Completed'),
    RunState.ATTENTION: ('danger', 'Needs attention'),
    RunState.CANCELLED: ('muted', 'Cancelled'),
    RunState.UNKNOWN: ('warning', 'Result unknown'),
}
STEP_STYLES = {
    'Completed': 'success', 'Up to date': 'success', 'Failed': 'danger', 'Conflict': 'danger', 'Unknown': 'warning', 'Skipped': 'warning', 'Running': 'info',
}  # fmt: skip


def clear(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if widget := item.widget():
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout():
            clear(item.layout())


def ago(at: float) -> str:
    then, now = datetime.fromtimestamp(at).astimezone(), datetime.now().astimezone()
    days = (now.date() - then.date()).days
    clock = then.strftime('%H:%M')
    if days == 0:
        return f'Today, {clock}'
    if days == 1:
        return f'Yesterday, {clock}'
    if days == -1:
        return f'Tomorrow, {clock}'
    return then.strftime('%a %d %b, %H:%M') if abs(days) < 300 else then.strftime('%d %b %Y')


def lasted(seconds: float) -> str:
    if seconds < 1:
        return 'under 1 s'
    if seconds < 90:
        return f'{seconds:.0f} s'
    return f'{seconds / 60:.0f} min' if seconds < 5400 else f'{seconds / 3600:.1f} h'


def picture(name: str, size: int = 34) -> QLabel:
    shown = QLabel()
    shown.setPixmap(tile(name, size, QApplication.primaryScreen().devicePixelRatio()))
    shown.setFixedSize(size, size)
    return shown


def state_label(state: RunState) -> QLabel:
    style, text = STATES[state]
    # The sign repeats the colour, for people who cannot tell colours apart.
    signs = {'success': '✓', 'danger': '!', 'warning': '?', 'info': '●', 'muted': '–'}
    return label(f'{signs[style]}  {text}', style)


class Card(QFrame):
    """A picture, a name with quieter lines below it, and controls at the right."""

    def __init__(
        self,
        title: str,
        lines: Sequence[str] | None = None,
        image: str = '',
        right: Sequence[QWidget] | None = None,
        act: Callable | None = None,
        *,
        top: bool = False,
    ):
        super().__init__()
        self.setObjectName('panel')
        self._act = act
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 11, 14, 11)
        outer.setSpacing(12)
        if image:
            outer.addWidget(picture(image), 0, Qt.AlignmentFlag.AlignTop)
        self.words = QVBoxLayout()
        self.words.setSpacing(3)
        name = label(title, 'section', True)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.words.addWidget(name)
        for line in lines or []:
            if line:
                text = label(line, 'muted', True)
                text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                self.words.addWidget(text)
        outer.addLayout(self.words, 1)
        for control in right or []:
            outer.addWidget(control, 0, Qt.AlignmentFlag.AlignTop if top else Qt.AlignmentFlag.AlignVCenter)
        if act:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            self.setAccessibleName(title)
            self.setAccessibleDescription('. '.join(lines or []))

    def mouseReleaseEvent(self, event) -> None:
        if self._act and event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self._act()

    def keyPressEvent(self, event) -> None:
        if self._act and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self._act()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self.hasFocus():
            from PySide6.QtGui import QPainter

            from autopilot_next.ui.toolkit.glass import ring

            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            ring(painter, self.rect(), 14)


class Page(QWidget):
    """A heading and a column that scrolls. build() fills it and runs again only when signature() has changed."""

    title = ''
    subtitle = ''

    def __init__(self, shell: 'Window'):
        super().__init__()
        self.shell, self.services = shell, shell.services
        self._shown: Hashable = None
        self.setAccessibleName(self.title)
        outer = self.outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area = self.area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        outer.addWidget(area)
        holder = QWidget()
        area.setWidget(holder)
        line = QHBoxLayout(holder)
        line.setContentsMargins(28, 22, 28, 26)
        inner = QWidget()
        inner.setMaximumWidth(WIDEST)
        line.addStretch(1)
        line.addWidget(inner, 1000)
        line.addStretch(1)
        self.column = QVBoxLayout(inner)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(12)
        # Only a page with a title gets a heading. Layouts that are in no window crash Python when it tidies up.
        if self.title:
            self.head = QHBoxLayout()
            self.head.setSpacing(8)
            words = QVBoxLayout()
            words.setSpacing(2)
            words.addWidget(label(self.title, 'heading'))
            if self.subtitle:
                words.addWidget(label(self.subtitle, 'muted', True))
            self.head.addLayout(words, 1)
            self.column.addLayout(self.head)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        self.column.addLayout(self.body)
        self.column.addStretch(1)

    def signature(self) -> Hashable:
        return 0

    def build(self) -> None: ...

    def opened(self, **about: Any) -> None:
        """The user came to this page. about says what to show."""

    def leaving(self) -> bool:
        """Asked before another page is shown. False stays here."""
        return True

    def refresh(self, force: bool = False) -> None:
        now = self.signature()
        if now == self._shown and not force and self._shown is not None:
            return
        self._shown = now
        held = self._focused()
        self.setUpdatesEnabled(False)
        try:
            clear(self.body)
            self.build()
        finally:
            self.setUpdatesEnabled(True)
        if held:
            # Whoever works with the keyboard stays where they were.
            for widget in self.findChildren(QWidget):
                if widget.accessibleName() == held and widget.isEnabled() and not widget.isHidden():
                    widget.setFocus()
                    break

    def _focused(self) -> str:
        widget = QApplication.focusWidget()
        return widget.accessibleName() if widget and self.body.parentWidget() and self.isAncestorOf(widget) else ''

    def section(self, text: str) -> None:
        name = label(text, 'section')
        name.setContentsMargins(2, 8, 0, 0)
        self.body.addWidget(name)

    def empty(self, text: str, hint: str = '', action: tuple[str, Callable] | None = None) -> None:
        card = Card(text, [hint] if hint else [], right=[button(action[0], action[1], True)] if action else [])
        self.body.addWidget(card)


def quiet(text: str, act: Callable, danger: bool = False) -> QWidget:
    made = button(text, act)
    if danger:
        made.setObjectName('danger')
    return made


class Entry(QPlainTextEdit):
    """Grows with its text. Enter sends, and Shift+Enter starts a new line."""

    submitted = Signal()

    def __init__(self, hint: str = 'Describe what you would like to automate…', least: int = 2):
        super().__init__()
        self._least = least
        self.setObjectName('entry')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAccessibleName('Message')
        self.setTabChangesFocus(True)
        self.setPlaceholderText(hint)
        self.textChanged.connect(self.fit)
        self.fit()

    def fit(self) -> None:
        lines, block = 0, self.document().firstBlock()
        while block.isValid() and lines < 8:
            lines += max(1, block.layout().lineCount())
            block = block.next()
        self.setFixedHeight(min(8, max(self._least, lines)) * self.fontMetrics().lineSpacing() + 12)

    def sizeHint(self) -> QSize:
        return QSize(300, self.height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.fit()

    def keyPressEvent(self, event) -> None:
        plain = not event.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.AltModifier)
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and plain:
            self.submitted.emit()
            return
        super().keyPressEvent(event)
