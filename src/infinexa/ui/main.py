"""Starts the window: one for each data folder, with a picture beside the clock while it is closed."""

import logging
import sys
import time

from PySide6.QtCore import QByteArray, QObject, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from infinexa import __version__, brand
from infinexa.app.services import Services
from infinexa.kernel import desktop, places
from infinexa.kernel.redaction import clean
from infinexa.kernel.single import Lock
from infinexa.persistence.older import NotNow, take_over
from infinexa.persistence.runs import RunState
from infinexa.ui.toolkit.design import app_icon, apply_theme
from infinexa.ui.toolkit.frame import bring_back
from infinexa.ui.toolkit.widgets import background, safe

log = logging.getLogger(__name__)
FOLLOW = 1500


def _channel(root) -> str:
    from infinexa.kernel.encoding import digest

    return f'{brand.IDENTIFIER}-' + digest(str(root).casefold())[:16]


def ask_other(root, what: bytes = b'show') -> bool:
    """Let the window that is already open come to the front, or end."""
    socket = QLocalSocket()
    socket.connectToServer(_channel(root))
    if not socket.waitForConnected(2000):
        return False
    socket.write(what)
    return socket.waitForBytesWritten(2000)


class Studio(QObject):
    """The window, the picture beside the clock and the background process, for as long as the application runs."""

    def __init__(self, services: Services, app: QApplication):
        super().__init__()
        from infinexa.ui.window import Window

        self.services, self.app = services, app
        self.window = Window(services)
        self.window.closing = self._closing
        self._ending = False
        if text := services.settings.get('geometry'):
            self.window.restoreGeometry(QByteArray.fromBase64(QByteArray(text.encode())))
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._called)
        if not self.server.listen(_channel(services.root)):
            # Left by a process that crashed. This one holds the lock, so nobody else uses it.
            QLocalServer.removeServer(_channel(services.root))
            self.server.listen(_channel(services.root))
        self.tray = QSystemTrayIcon(app_icon(), self)
        self.menu = QMenu()
        self.menu.addAction('Open', safe(self.show))
        self.pause = self.menu.addAction('Pause all', safe(self.window.pause))
        self.menu.addAction('Stop everything', safe(self.window.stop_everything))
        self.menu.addSeparator()
        self.menu.addAction('Quit', safe(self.quit))
        self.menu.aboutToShow.connect(lambda: self.pause.setText('Resume' if services.settings.get('paused') else 'Pause all'))
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip(brand.NAME)
        self.tray.activated.connect(lambda why: self.show() if why == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.messageClicked.connect(self._open_told)
        self.tray.show()
        self._told, self._since = '', time.time()
        self._timer = QTimer(self, interval=FOLLOW)
        self._timer.timeout.connect(self._follow)
        self._timer.start()
        self._start_agent()

    def show(self) -> None:
        bring_back(self.window)

    def _called(self) -> None:
        while socket := self.server.nextPendingConnection():
            socket.disconnected.connect(socket.deleteLater)
            socket.readyRead.connect(lambda s=socket: self._asked(s))
            if socket.bytesAvailable():
                # It came together with the connection, so readyRead was already sent.
                self._asked(socket)

    def _asked(self, socket: QLocalSocket) -> None:
        if said := bytes(socket.readAll().data()):
            self.quit() if said == b'quit' else self.show()

    # The background process.

    def _start_agent(self, *, again: bool = False) -> None:
        def work() -> str:
            agent = self.services.agent
            try:
                if again:
                    agent.recover()
                else:
                    agent.ensure()
                if agent.state()['version'] != __version__:
                    # An update replaced this program while the old process still ran.
                    agent.quit()
                    agent.ensure()
            except ValueError as error:
                return str(error)
            return ''

        background(work, self._agent_known, self)

    def _agent_known(self, problem: str) -> None:
        if problem:
            log.error('No background process: %s', problem)
            self.window.tell(problem)
            QTimer.singleShot(10_000, self, lambda: self._start_agent(again=True))
        elif not self._ending:
            self.window.tell('')

    def _follow(self) -> None:
        if self._ending:
            return
        if not self.services.agent.alive() and self.window.notice.isHidden():
            self.window.tell('The background process is being started again.')
            self._start_agent(again=True)
        self._notify()

    def _notify(self) -> None:
        wanted, now = self.services.settings.get('notify'), time.time()
        for run in reversed(self.services.runs.recent(20)):
            if not run.finished or run.finished <= self._since:
                continue
            bad = run.state in (RunState.ATTENTION, RunState.UNKNOWN)
            if wanted == 'All' or (wanted == 'Problems only' and bad):
                kind = QSystemTrayIcon.MessageIcon.Warning if bad else QSystemTrayIcon.MessageIcon.Information
                self._told = run.id
                self.tray.showMessage(clean(run.name), 'Needs your attention.' if bad else str(run.state), kind)
        self._since = now

    def _open_told(self) -> None:
        self.show()
        if self._told:
            self.window.go('run', run=self._told)

    # The end.

    def _closing(self) -> bool:
        """The cross only hides the window, because automations would stop otherwise."""
        if self._ending or not self.tray.isVisible():
            return True
        if not self.services.settings.get('told_about_tray'):
            self.services.settings.set('told_about_tray', True)
            self.tray.showMessage(brand.NAME, 'It keeps running here so that your automations can start. Right-click to quit.')
        return False

    def quit(self) -> None:
        running = len(self.services.runs.open())
        if running and not self.window.sure('Quit while automations run?', 'Steps that run now are stopped.', 'Quit'):
            return
        page = self.window.pages.get(self.window.current)
        if page and not page.leaving():
            return
        self._ending = True
        self._timer.stop()
        self.window.hide()
        self.tray.hide()
        background(self._end_agent, lambda _: self.app.quit(), self)

    def _end_agent(self) -> None:
        try:
            self.services.agent.quit()
        except ValueError:
            log.warning('The background process did not end', exc_info=True)


def leave(root) -> int:
    """End the application for an installer. 0 when nothing of it runs any more."""
    from infinexa.app.agent_client import AgentClient, AgentGone
    from infinexa.kernel.link import LOCK

    window, agent = Lock(root / 'window.lock'), Lock(root / LOCK)
    if not root.is_dir():
        return 0
    if window.held_elsewhere():
        ask_other(root, b'quit')
    elif agent.held_elsewhere():
        try:
            AgentClient(root).quit()
        except AgentGone:
            log.warning('The background process does not answer')
    end = time.monotonic() + 40
    while time.monotonic() < end:
        if not window.held_elsewhere() and not agent.held_elsewhere():
            return 0
        time.sleep(0.1)
    return 1


def main() -> int:
    root = places.data_folder()
    desktop.identify()
    app = QApplication(sys.argv[:1])
    if '--quit' in sys.argv[1:]:
        return leave(root)
    root.mkdir(parents=True, exist_ok=True)
    try:
        take_over(root)
    except NotNow as why:
        desktop.tell(str(why))
        return 1
    app.setApplicationName(brand.NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())
    lock = Lock(root / 'window.lock')
    if not lock.take():
        return 0 if ask_other(root) else 1
    places.start_log(root, 'window')
    try:
        services = Services(root)
        apply_theme(services.settings.get('theme'))
        studio = Studio(services, app)
        studio.window.go('home')
        if '--background' not in sys.argv[1:]:
            studio.window.show()
        # After the first picture was drawn.
        QTimer.singleShot(0, lambda: log.info('Window %s ready', __version__))
        return app.exec()
    except Exception:
        log.exception('The application stopped because of a fault')
        raise
    finally:
        lock.release()
