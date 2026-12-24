import json
import logging
import threading
from html import escape

from PySide6.QtCore import QIODevice, QObject, QSaveFile, QSize, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from autopilot_next.kernel.redaction import clean
from autopilot_next.ui.toolkit.certain import box
from autopilot_next.ui.toolkit.design import icon
from autopilot_next.ui.toolkit.glass import Button

log = logging.getLogger(__name__)


def tooltip(text):
    """Escape untrusted rich text before Qt interprets tooltip markup."""
    text = clean(text)
    return '<span>' + escape(text).replace('\n', '<br>') + '</span>' if '<' in text else text


# Errors that explain themselves to the user. Any other is a fault, whose place in the code belongs into the log.
EXPECTED = (ValueError, TimeoutError, OSError)


def _message(parent, title, text, picture):
    """A message box with a picture of Studio instead of the one of the system."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText(text)
    box.setIconPixmap(icon(picture, 'warning' if picture == 'warning' else 'info').pixmap(QSize(28, 28)))
    return box


def ask(parent, title, text, *choices, cancel='Cancel', picture='warning'):
    """The number of the chosen answer, or None. The buttons say what happens, and Enter and Esc change nothing."""
    # The question stands in the box, because a title bar cuts off a long name.
    box = _message(parent, 'Please confirm', title, picture)
    box.setInformativeText(text)
    # In the order they are written, from left to right, with the one that changes nothing at the end.
    role = QMessageBox.ButtonRole
    buttons = [box.addButton(name, role.DestructiveRole if n else role.AcceptRole) for n, name in enumerate(choices)]
    no = box.addButton(cancel, role.RejectRole)
    box.setDefaultButton(no)
    box.setEscapeButton(no)
    try:
        return _answer(box, buttons)
    finally:
        box.deleteLater()


def _answer(box, buttons):
    box.exec()
    return next((n for n, button in enumerate(buttons) if button is box.clickedButton()), None)


def confirm(parent, title, text, accept, *, cancel='Cancel', picture='warning'):
    """Ask before something that is hard to take back."""
    return ask(parent, title, text, accept, cancel=cancel, picture=picture) == 0


def warn(ex):
    if not isinstance(ex, EXPECTED):
        log.error('Unexpected error', exc_info=ex)
    message = clean(ex)
    if isinstance(ex, PermissionError):
        summary = 'Access denied. Choose a folder you can access or check its permissions.'
    elif isinstance(ex, FileNotFoundError):
        summary = 'The file or program could not be found. Check its location and try again.'
    elif isinstance(ex, json.JSONDecodeError):
        summary = f'Check the JSON near line {ex.lineno}, column {ex.colno}.'
    elif isinstance(ex, (ValueError, TimeoutError)) and len(message) < 350:
        summary = message
    else:
        summary = 'The action could not finish. Check your settings and open details for the cause.'
    box = _message(QApplication.activeWindow(), 'Check this item', summary, 'warning')
    if summary != message:
        box.setDetailedText(message[:5000])
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()
    box.deleteLater()


def safe(fn):
    def call(*args):
        try:
            fn()
        except Exception as ex:  # noqa: BLE001  warn() shows it and logs what is unexpected.
            warn(ex)

    return call


class Bridge(QObject):
    done = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.done.connect(self.finish)

    @Slot(object, object)
    def finish(self, fn, result):
        safe(lambda: fn(result))()


def background(fn, callback, owner=None):
    """Run fn on a thread of its own and hand the result to callback on the thread of the window.

    owner is the widget that asked. When it is gone by then, nobody waits for the result, so it is dropped. For a
    method of a widget that is the widget itself.
    """
    if owner is None and isinstance(getattr(callback, '__self__', None), QObject):
        owner = callback.__self__

    def deliver(outcome):
        value, error = outcome
        if owner is not None and not isValid(owner):
            if error is not None:
                log.error('An action failed after its window was closed', exc_info=error)
        elif error is not None:
            warn(error)
        else:
            callback(value)

    def work():
        try:
            outcome = fn(), None
        except Exception as ex:  # noqa: BLE001  deliver() reports it on the thread of the window.
            outcome = None, ex
        if isValid(bridge) and not QApplication.closingDown():
            bridge.done.emit(deliver, outcome)

    threading.Thread(target=work, daemon=True).start()


bridge = Bridge()


def button(title, fn, primary=False):
    b = Button(title)
    b.setAutoDefault(False)
    b.setAccessibleName(title)
    b.clicked.connect(safe(fn))
    if primary:
        b.setObjectName('primary')
    return b


def label(text, style='muted', wrap=False):
    """Text that is never read as markup. style is a name of the style sheet."""
    field = QLabel(text)
    field.setTextFormat(Qt.TextFormat.PlainText)
    field.setWordWrap(wrap)
    field.setObjectName(style)
    return field


def row(*items):
    box = QWidget()
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(QLabel(item) if isinstance(item, str) else item)
    return box


def combo(items, value='', editable=False):
    c = QComboBox()
    c.addItems(list(items))
    c.setEditable(editable)
    if value:
        c.setCurrentText(value)
    return c


def number(lo, hi, value):
    c = QSpinBox()
    c.setRange(lo, hi)
    c.setValue(value)
    return c


def progress(done, total, bar=None):
    """A share is shown only when it is known. One step alone has no known share."""
    bar = bar or QProgressBar()
    bar.setTextVisible(False)
    bar.setFixedHeight(4)
    bar.setRange(0, total if total > 1 else 0)
    bar.setValue(done)
    bar.setAccessibleName(f'{done} of {total} steps finished' if total > 1 else 'Working')
    return bar


def pick(field, file=False):
    path = QFileDialog.getOpenFileName()[0] if file else QFileDialog.getExistingDirectory()
    if path:
        field.setText(path)


def write_text(path, text):
    """Write a file as a whole. When that fails, an earlier file of this name is still complete."""
    file = QSaveFile(str(path))
    # Some folders allow changing a file but not adding one beside it.
    file.setDirectWriteFallback(True)
    if not file.open(QIODevice.OpenModeFlag.WriteOnly) or file.write(text.encode('utf-8')) < 0 or not file.commit():
        raise OSError(f'The file could not be saved. {file.errorString()}')


def preview(title, body, accept=''):
    dlg = QDialog(QApplication.activeWindow())
    dlg.resize(740, 530)
    dlg.setWindowTitle(title)
    v = QVBoxLayout(dlg)
    from autopilot_next.ui.toolkit.layout import Layout

    ui = Layout('reviewDialog')
    view = QPlainTextEdit(body)
    view.setAccessibleName(title)
    view.setObjectName('code')
    view.setReadOnly(True)
    actions = [ui.space(), ui.command('back', 'Back' if accept else 'Close', dlg.reject)]
    if accept:
        actions.append(ui.command('confirm', accept, dlg.accept, True))
    surface = ui.mount(ui.column(ui.text('heading', title, True), ui.native('body', view), ui.row(*actions)))
    box(surface.root).setStretch(1, 1)
    v.addWidget(surface.root)
    result = dlg.exec()
    dlg.deleteLater()
    return result
