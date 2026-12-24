"""The window: the bar at the top, the pages at the left and one page at a time."""

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from autopilot_next.app.services import Services
from autopilot_next.kernel.desktop import NAME
from autopilot_next.ui.parts import Page
from autopilot_next.ui.toolkit.certain import shortcut
from autopilot_next.ui.toolkit.design import apply_theme, icon, larger, mark
from autopilot_next.ui.toolkit.frame import OWN, WindowButtons, keep_inside, own
from autopilot_next.ui.toolkit.glass import TOP, Backdrop, Toast
from autopilot_next.ui.toolkit.widgets import background, button, confirm, label

log = logging.getLogger(__name__)
LOOK = 700
PAGES = (
    ('home', 'Home', 'home'), ('chat', 'Assistant', 'chat'), ('automations', 'My automations', 'bolt'), ('approvals', 'Approvals', 'shield'),
    ('activity', 'Activity', 'pulse'), ('templates', 'Templates', 'template'), ('integrations', 'Integrations', 'cloud'),
    ('credentials', 'Credentials', 'key'), ('settings', 'Settings', 'settings'), ('diagnostics', 'Diagnostics', 'info'),
)  # fmt: skip
# Pages that are opened from another one, and where they belong.
INSIDE = {'builder': 'automations', 'run': 'activity', 'review': 'approvals'}


def _make(name: str, shell: 'Window') -> Page:
    """A page is loaded when it is opened first, which keeps the start short."""
    from autopilot_next.ui import pages

    return pages.make(name, shell)


class Mark(QWidget):
    def __init__(self, width: int):
        super().__init__()
        self.setFixedSize(width, width // 2)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:
        QPainter(self).drawPixmap(0, 0, mark(self.width(), self.devicePixelRatioF()))


class TopBar(QWidget):
    def __init__(self, shell: 'Window'):
        super().__init__()
        self.setObjectName('topbar')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(round(52 * larger()))
        line = QHBoxLayout(self)
        line.setContentsMargins(16, 0, 0 if OWN else 14, 0)
        line.setSpacing(10)
        line.addWidget(Mark(46))
        line.addWidget(label(NAME, 'brand'))
        line.addStretch(1)
        self.state = label('', 'muted')
        self.state.setAccessibleName('State')
        self.pause = button('Pause all', shell.pause)
        self.pause.setIcon(icon('pause'))
        self.pause.setToolTip('No automation starts while everything is paused. What runs is finished.')
        self.halt = button('Stop everything', shell.stop_everything)
        self.halt.setObjectName('danger')
        self.halt.setIcon(icon('stop', 'danger'))
        self.halt.setToolTip('Stops all running steps now and pauses everything (Ctrl+Shift+S)')
        for item in (self.state, self.pause, self.halt):
            line.addWidget(item)
        self.controls = WindowButtons(self.height())
        if OWN:
            line.addSpacing(6)
            line.addWidget(self.controls)
        else:
            self.controls.setParent(self)
            self.controls.hide()


class Rail(QWidget):
    """The pages. Below a certain width only their pictures stay."""

    def __init__(self, shell: 'Window'):
        super().__init__()
        self.setObjectName('rail')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._group, self.buttons, self._names = QButtonGroup(self), {}, {}
        self._counts: dict[str, int] = {}
        self.narrow = False
        column = QVBoxLayout(self)
        column.setContentsMargins(10, 14, 10, 14)
        column.setSpacing(3)
        for n, (name, title, symbol) in enumerate(PAGES):
            if name == 'integrations':
                column.addSpacing(14)
            made = QPushButton(title)
            made.setObjectName('preferenceTab')
            made.setCheckable(True)
            made.setAutoDefault(False)
            made.setIcon(icon(symbol))
            made.setIconSize(QSize(17, 17))
            made.setCursor(Qt.CursorShape.PointingHandCursor)
            made.setAccessibleName(title)
            made.setToolTip(f'{title} (Ctrl+{(n + 1) % 10})')
            made.clicked.connect(lambda _=False, page=name: shell.go(page))
            self._group.addButton(made)
            self.buttons[name], self._names[name] = made, (title, symbol)
            column.addWidget(made)
        column.addStretch(1)
        self.fit(False)

    def fit(self, narrow: bool) -> None:
        self.narrow = narrow
        self.setFixedWidth(round((60 if narrow else 196) * (1 if narrow else larger())))
        self._write()

    def count(self, **numbers: int) -> None:
        if numbers != self._counts:
            self._counts = numbers
            self._write()

    def _write(self) -> None:
        for name, made in self.buttons.items():
            title, _ = self._names[name]
            number = self._counts.get(name, 0)
            made.setText('' if self.narrow else f'{title}   {number}' if number else title)
            made.setAccessibleName(f'{title}, {number} open' if number else title)

    def select(self, name: str) -> None:
        for page, made in self.buttons.items():
            made.setChecked(page == name)
            made.setIcon(icon(self._names[page][1], 'white' if page == name else 'secondary'))


class Window(QMainWindow):
    def __init__(self, services: Services):
        super().__init__()
        self.services = services
        self.closing: Callable[[], bool] = lambda: True
        self.setWindowTitle(NAME)
        self.setMinimumSize(760, 520)
        self.resize(1240, 800)
        self.backdrop = Backdrop()
        self.setCentralWidget(self.backdrop)
        whole = QVBoxLayout(self.backdrop)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        self.topbar = TopBar(self)
        whole.addWidget(self.topbar)
        # Said above the pages while something needs to be known, for example that the background process is missing.
        self.notice = QLabel()
        self.notice.setObjectName('warning')
        self.notice.setWordWrap(True)
        self.notice.setContentsMargins(20, 8, 20, 8)
        self.notice.hide()
        whole.addWidget(self.notice)
        line = QHBoxLayout()
        line.setSpacing(0)
        whole.addLayout(line, 1)
        self.rail = Rail(self)
        self.stack = QStackedWidget()
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        line.addWidget(self.rail)
        line.addWidget(self.stack, 1)
        self.pages: dict[str, Page] = {}
        self.current = ''
        # The status bar is not shown. It only carries short messages to the toast.
        self.statusBar().hide()
        self._toast = Toast(self.backdrop, self.statusBar())
        own(self)
        for n, (name, _, _) in enumerate(PAGES):
            shortcut(f'Ctrl+{(n + 1) % 10}', self, lambda page=name: self.go(page))
        shortcut('Ctrl+N', self, lambda: self.go('chat', new=True))
        shortcut('Ctrl+Shift+S', self, self.stop_everything)
        shortcut('Alt+Left', self, self.back)
        self._before: list[tuple[str, dict]] = []
        self._pulse: tuple = ()
        self._timer = QTimer(self, interval=LOOK)
        self._timer.timeout.connect(self.look)
        self._timer.start()

    # Moving between pages.

    def go(self, name: str, **about: Any) -> None:
        page = self.pages.get(self.current)
        if page and name != self.current and hasattr(page, 'leaving') and not page.leaving():
            self.rail.select(INSIDE.get(self.current, self.current))
            return
        if self.current and (name, about) != (self.current, {}):
            self._before = [*self._before[-20:], (self.current, getattr(page, 'about', {}))]
        if name not in self.pages:
            self.pages[name] = _make(name, self)
            self.stack.addWidget(self.pages[name])
        self.current = name
        page = self.pages[name]
        page.opened(**about)
        page.refresh()
        self.stack.setCurrentWidget(page)
        self.rail.select(INSIDE.get(name, name))
        self.look(force=True)

    def back(self) -> None:
        if self._before:
            name, about = self._before.pop()
            self.go(name, **about)
            self._before = self._before[:-1]

    # What is shown everywhere.

    def look(self, force: bool = False) -> None:
        """Follow what the background process writes."""
        if not (self.isVisible() or force):
            return
        now = self.services.pulse()
        if now == self._pulse and not force:
            return
        self._pulse = now
        paused, running = self.services.settings.get('paused'), len(self.services.runs.open())
        self.topbar.state.setText('Everything is paused' if paused else f'{running} running' if running else 'Ready')
        self.topbar.state.setObjectName('warning' if paused else 'muted')
        self.topbar.state.style().polish(self.topbar.state)
        self.topbar.pause.setText('Resume' if paused else 'Pause all')
        self.topbar.pause.setIcon(icon('play' if paused else 'pause'))
        self.rail.count(approvals=len(self.services.waiting()), activity=len(self.services.runs.unseen_problems()))
        if page := self.pages.get(self.current):
            page.refresh()

    def toast(self, text: str) -> None:
        self.statusBar().showMessage(text, 4500)

    def run(self, work: Callable[[], Any], done: Callable[[Any], object] | None = None, said: str = '') -> None:
        """Do something slow without stopping the window. A failure is shown."""

        def finish(value: object) -> None:
            self._pulse = ()
            if done:
                done(value)
            if said:
                self.toast(said)
            self.look(force=True)

        background(work, finish, self)

    # Acts of the bar.

    def pause(self) -> None:
        paused = not self.services.settings.get('paused')
        self.run(lambda: self.services.agent.pause(paused), said='Everything is paused.' if paused else 'Automations start again.')

    def stop_everything(self) -> None:
        # Without a question, because every second can count.
        self.run(self.services.agent.stop_all, said='Everything was stopped and is paused.')

    def tell(self, text: str) -> None:
        self.notice.setText(text)
        self.notice.setVisible(bool(text))

    def set_theme(self, mode: str) -> None:
        self.services.settings.set('theme', mode)
        apply_theme(mode)

    def sure(self, title: str, text: str, accept: str) -> bool:
        return confirm(self, title, text, accept)

    # The window itself.

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, 'topbar'):
            self.topbar.controls.refresh()
            keep_inside(self)
        elif event.type() == QEvent.Type.PaletteChange and hasattr(self, 'rail'):
            QTimer.singleShot(0, self, self._recolour)

    def _recolour(self) -> None:
        self.rail.select(INSIDE.get(self.current, self.current))
        if page := self.pages.get(self.current):
            page.refresh(force=True)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        narrow = self.width() < 980 * larger()
        if narrow != self.rail.narrow:
            self.rail.fit(narrow)
        self._toast.place()

    def closeEvent(self, event) -> None:
        page = self.pages.get(self.current)
        if page and not page.leaving():
            event.ignore()
            return
        self.services.settings.set('geometry', bytes(self.saveGeometry().toBase64().data()).decode())
        if self.closing():
            event.accept()
        else:
            event.ignore()
            self.hide()


__all__ = ['TOP', 'Window']
