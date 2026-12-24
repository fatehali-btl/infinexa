"""Studio's own window header, in place of the title bar of Windows.

Windows still moves, sizes, snaps and animates the window. It only asks here which part of the window is the header.
Elsewhere the system keeps its own title bar.
"""

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QEvent, QPoint, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)
from shiboken6 import isValid

from autopilot_next.ui.toolkit.certain import application
from autopilot_next.ui.toolkit.design import app_icon, larger, tokens

OWN = sys.platform == 'win32'
# The strip along the edge that sizes the window.
EDGE = 6
CAPTION, SIZE_BOX, SYSTEM_MENU, MINIMIZE_BOX, MAXIMIZE_BOX = 0xC00000, 0x40000, 0x80000, 0x20000, 0x10000
SETTINGCHANGE, NCDESTROY, NCCALCSIZE, NCHITTEST = 0x1A, 0x82, 0x83, 0x84
NCMOUSEMOVE, NCLBUTTONDOWN, NCLBUTTONUP, NCLBUTTONDBLCLK, NCMOUSELEAVE = 0xA0, 0xA1, 0xA2, 0xA3, 0x2A2
ASKED = {
    SETTINGCHANGE,
    NCDESTROY,
    NCCALCSIZE,
    NCHITTEST,
    NCMOUSEMOVE,
    NCLBUTTONDOWN,
    NCLBUTTONUP,
    NCLBUTTONDBLCLK,
    NCMOUSELEAVE,
}
IN_HEADER, ON_MAXIMIZE = 2, 9
MAXIMIZE, RESTORE = 3, 9
# Which edge or corner: (left or right, top or bottom).
EDGES = {(-1, 0): 10, (1, 0): 11, (0, -1): 12, (-1, -1): 13, (1, -1): 14, (0, 1): 15, (-1, 1): 16, (1, 1): 17}


class WindowButton(QAbstractButton):
    """Minimise, maximise or close. The whole area up to the edge of the window can be clicked."""

    def __init__(self, kind, act, high):
        super().__init__()
        self.kind = kind
        self.over = False
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(44, high)
        self.clicked.connect(act)
        self.refresh()

    def refresh(self):
        text = 'Restore' if self.kind == 'Maximise' and self.window().isMaximized() else self.kind
        self.setAccessibleName(text)
        # Windows shows its choice of places over the middle button.
        self.setToolTip('' if self.kind == 'Maximise' else text)
        self.update()

    def hover(self, over):
        if over != self.over:
            self.over = over
            self.update()

    def enterEvent(self, event):
        self.hover(True)

    def leaveEvent(self, event):
        self.hover(False)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colours = tokens()
        middle = QPointF(self.width() // 2, self.height() // 2)
        ink = QColor(colours['ink'])
        if self.over:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colours['close' if self.kind == 'Close' else 'pressed' if self.isDown() else 'hover']))
            painter.drawRoundedRect(QRectF(middle.x() - 18, middle.y() - 15, 36, 30), 8, 8)
            if self.kind == 'Close':
                ink = QColor('white')
        painter.setPen(QPen(ink, 1.1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.translate(middle + QPointF(0.5, 0.5))
        if self.kind == 'Close':
            painter.drawLine(QPointF(-5, -5), QPointF(5, 5))
            painter.drawLine(QPointF(-5, 5), QPointF(5, -5))
        elif self.kind == 'Minimise':
            painter.drawLine(QPointF(-5, 0), QPointF(5, 0))
        elif self.window().isMaximized():
            painter.drawRoundedRect(QRectF(-5, -3, 8, 8), 1.5, 1.5)
            painter.drawPolyline([QPointF(-2, -5), QPointF(4, -5), QPointF(5, -4), QPointF(5, 2)])
        else:
            painter.drawRoundedRect(QRectF(-5, -5, 10, 10), 1.5, 1.5)


class WindowButtons(QWidget):
    """The buttons at the right end of a header."""

    def __init__(self, high, kinds=('Minimise', 'Maximise', 'Close')):
        super().__init__()
        # The window is looked up when it is needed. Kept here, it could never be freed.
        acts = {
            'Minimise': lambda: self.window().showMinimized(),
            'Maximise': lambda: toggle(self.window()),
            'Close': lambda: self.window().close(),
        }
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.buttons = {}
        for kind in kinds:
            # Nothing of the click is passed on to the window.
            self.buttons[kind] = WindowButton(kind, lambda _=False, act=acts[kind]: act(), high)
            layout.addWidget(self.buttons[kind])
        self.setFixedSize(44 * len(kinds), high)

    def refresh(self):
        for button in self.buttons.values():
            button.refresh()


def toggle(window):
    """Windows does it, as for a double click on the header. Qt would only imitate it for a window without a title bar."""
    big = window.isMaximized()
    if QGuiApplication.platformName() == 'windows':
        _filter().user.ShowWindow(int(window.winId()), RESTORE if big else MAXIMIZE)
    else:
        window.showNormal() if big else window.showMaximized()


def bring_back(window):
    """Show a hidden or minimised window the way it was."""
    big, native = window.isMaximized(), OWN and QGuiApplication.platformName() == 'windows'
    if native and window.isVisible():
        _filter().user.ShowWindow(int(window.winId()), RESTORE)
        return
    window.showMaximized() if big else window.showNormal()
    if native and big and not _filter().user.IsZoomed(int(window.winId())):
        _filter().user.ShowWindow(int(window.winId()), MAXIMIZE)


def keep_inside(window):
    """Windows lets a maximised window hang over the edges of the screen. Its content stays inside."""
    if OWN and QGuiApplication.platformName() == 'windows' and window.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
        window.setContentsMargins(*_filter().hidden_edges(window))


class DialogHeader(QWidget):
    """The name of a dialog and its close button."""

    def __init__(self, dialog):
        super().__init__(dialog)
        self.setObjectName('dialogHeader')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        high = round(38 * larger())
        self.setFixedHeight(high)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 0, 0)
        layout.setSpacing(9)
        self.picture = QLabel()
        self.picture.setPixmap(app_icon().pixmap(QSize(16, 16), dialog.devicePixelRatioF()))
        self.name = QLabel(dialog.windowTitle())
        self.name.setObjectName('dialogName')
        self.name.setTextFormat(Qt.TextFormat.PlainText)
        dialog.windowTitleChanged.connect(self.rename)
        self.controls = WindowButtons(high, ('Close',))
        layout.addWidget(self.picture)
        layout.addWidget(self.name, 1)
        layout.addWidget(self.controls)
        self.rename(dialog.windowTitle())

    def rename(self, title):
        """The dialog is wide enough for its name. Only a very long one is cut off."""
        self.name.setText(title)
        self.name.setMinimumWidth(min(340, self.name.sizeHint().width()))


def own(window):
    """A window that was not shown yet goes without the title bar of Windows."""
    if OWN:
        flags = window.windowFlags() | Qt.WindowType.FramelessWindowHint
        window.overrideWindowFlags(flags)
        # Qt creates the window of a dialog before it asks for the look.
        if window.windowHandle():
            window.windowHandle().setFlags(flags)


def header_of(window):
    """The header stays with its window. A question box of Qt has no lasting object here that could remember it."""
    if isinstance(window, QDialog):
        layout = window.layout()
        bar = layout.menuBar() if layout else None
        return bar if isinstance(bar, DialogHeader) else None
    return getattr(window, 'topbar', None)


def watch(widget, kind):
    """Called for every window that is prepared or shown. Gives each dialog of Studio the header."""
    if not OWN:
        return
    if kind == QEvent.Type.Polish:
        if (
            isinstance(widget, QDialog)
            and not isinstance(widget, QFileDialog)
            and (layout := widget.layout())
            and not header_of(widget)
            and not widget.isVisible()
        ):
            header = DialogHeader(widget)
            own(widget)
            layout.setMenuBar(header)
            if widget.testAttribute(Qt.WidgetAttribute.WA_Resized):
                widget.resize(widget.width(), widget.height() + header.height())
    elif kind == QEvent.Type.Show and QGuiApplication.platformName() == 'windows' and widget.windowFlags() & Qt.WindowType.FramelessWindowHint:
        header = header_of(widget)
        if header is not None:
            _filter().take(widget, header)


class _Monitor(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('whole', wintypes.RECT), ('work', wintypes.RECT), ('flags', wintypes.DWORD)]


class _Leave(ctypes.Structure):
    _fields_ = [
        ('size', wintypes.DWORD),
        ('flags', wintypes.DWORD),
        ('window', wintypes.HWND),
        ('time', wintypes.DWORD),
    ]


class _Bar(ctypes.Structure):
    _fields_ = [
        ('size', wintypes.DWORD),
        ('window', wintypes.HWND),
        ('message', wintypes.UINT),
        ('edge', wintypes.UINT),
        ('area', wintypes.RECT),
        ('extra', wintypes.LPARAM),
    ]


class Frames(QAbstractNativeEventFilter):
    """Answers what Windows asks about the windows that have a header of their own."""

    def __init__(self):
        super().__init__()
        self.headers = {}
        # Own copies of the functions, so that their types do not reach other users of the libraries.
        self.user, self.shell, self.dwm = (ctypes.WinDLL(name) for name in ('user32', 'shell32', 'dwmapi'))
        for name, result, *types in (
            ('GetWindowLongPtrW', ctypes.c_ssize_t, wintypes.HWND, ctypes.c_int),
            ('SetWindowLongPtrW', ctypes.c_ssize_t, wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t),
            ('SetWindowPos', wintypes.BOOL, wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT),
            ('GetWindowRect', wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.RECT)),
            ('MonitorFromWindow', wintypes.HANDLE, wintypes.HWND, wintypes.DWORD),
            ('GetMonitorInfoW', wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(_Monitor)),
            ('IsZoomed', wintypes.BOOL, wintypes.HWND),
            ('ShowWindow', wintypes.BOOL, wintypes.HWND, ctypes.c_int),
            ('TrackMouseEvent', wintypes.BOOL, ctypes.POINTER(_Leave)),
        ):
            function = getattr(self.user, name)
            function.restype, function.argtypes = result, types
        self.dwm.DwmExtendFrameIntoClientArea.argtypes = [wintypes.HWND, ctypes.POINTER(ctypes.c_int * 4)]
        self.shell.SHAppBarMessage.argtypes = [wintypes.DWORD, ctypes.POINTER(_Bar)]
        self.shell.SHAppBarMessage.restype = ctypes.c_size_t
        self.hides = self.hides_taskbar()

    def take(self, window, header):
        handle = int(window.winId())
        if self.headers.get(handle) is header:
            return
        self.headers[handle] = header
        style = self.user.GetWindowLongPtrW(handle, -16) | CAPTION | SYSTEM_MENU
        if self.sizable(window):
            style |= SIZE_BOX
        if not isinstance(window, QDialog):
            style |= MINIMIZE_BOX | MAXIMIZE_BOX
        self.user.SetWindowLongPtrW(handle, -16, style)
        # Windows draws its shadow only around a window that has a part of the frame left.
        self.dwm.DwmExtendFrameIntoClientArea(handle, (ctypes.c_int * 4)(0, 0, 1, 0))
        # Only the frame changed: not the size, place, order or the active window.
        self.user.SetWindowPos(handle, None, 0, 0, 0, 0, 0x37)

    def sizable(self, window):
        return window.minimumSize() != window.maximumSize()

    def nativeEventFilter(self, kind, message):
        if kind != b'windows_generic_MSG' or not self.headers:
            return False, 0
        event = wintypes.MSG.from_address(int(message))
        if event.message not in ASKED:
            return False, 0
        if event.message == SETTINGCHANGE:
            QTimer.singleShot(0, self.look_again)
            return False, 0
        header = self.headers.get(event.hWnd)
        if header is None:
            return False, 0
        if event.message == NCDESTROY or not isValid(header):
            self.headers.pop(event.hWnd, None)
            return False, 0
        answer = self.answer(header.window(), header, event)
        return (False, 0) if answer is None else (True, answer)

    def answer(self, window, header, event):
        kind, on = event.message, event.wParam
        if kind == NCCALCSIZE:
            # The whole window belongs to Studio.
            if on and self.user.IsZoomed(event.hWnd) and self.hides:
                # A taskbar that hides itself needs a free line to come back.
                area = wintypes.RECT.from_address(event.lParam)
                area.bottom = min(area.bottom, self.screen(event.hWnd).whole.bottom - 1)
            return 0 if on else None
        if kind == NCHITTEST:
            return self.part(window, header, event)
        if isinstance(window, QDialog):
            return None
        middle = header.controls.buttons['Maximise']
        if kind == NCMOUSEMOVE:
            middle.hover(on == ON_MAXIMIZE)
            if on == ON_MAXIMIZE:
                self.user.TrackMouseEvent(_Leave(ctypes.sizeof(_Leave), 0x12, event.hWnd, 0))
        elif kind == NCMOUSELEAVE:
            middle.hover(False)
        elif on == ON_MAXIMIZE:
            # Windows would draw its old button here.
            if kind == NCLBUTTONUP:
                middle.click()
            return 0
        return None

    def part(self, window, header, event):
        area = wintypes.RECT()
        self.user.GetWindowRect(event.hWnd, area)
        scale = window.devicePixelRatioF()
        x = (ctypes.c_short(event.lParam & 0xFFFF).value - area.left) / scale
        y = (ctypes.c_short(event.lParam >> 16 & 0xFFFF).value - area.top) / scale
        if self.sizable(window) and not window.isMaximized():
            across = -1 if x < EDGE else 1 if x >= window.width() - EDGE else 0
            down = -1 if y < EDGE else 1 if y >= window.height() - EDGE else 0
            if (across, down) in EDGES:
                return EDGES[across, down]
        place = header.mapFrom(window, QPoint(int(x), int(y)))
        if not header.isVisible() or not header.rect().contains(place):
            return None
        child = header.childAt(place)
        if child is None or isinstance(child, QLabel):
            return IN_HEADER
        return ON_MAXIMIZE if isinstance(child, WindowButton) and child.kind == 'Maximise' else None

    def hidden_edges(self, window):
        handle = int(window.winId())
        if not self.user.IsZoomed(handle):
            return 0, 0, 0, 0
        area, seen = wintypes.RECT(), self.screen(handle).work
        self.user.GetWindowRect(handle, area)
        scale = window.devicePixelRatioF()
        return tuple(max(0, round(over / scale)) for over in (seen.left - area.left, seen.top - area.top, area.right - seen.right, area.bottom - seen.bottom))

    def screen(self, handle):
        """The whole screen of a window, and the part beside the taskbar."""
        found = _Monitor(ctypes.sizeof(_Monitor))
        self.user.GetMonitorInfoW(self.user.MonitorFromWindow(handle, 2), found)
        return found

    def hides_taskbar(self):
        """Never ask this while a message is answered: Windows refuses it then, and that looks like a crash."""
        return bool(self.shell.SHAppBarMessage(4, _Bar(ctypes.sizeof(_Bar))) & 1)

    def look_again(self):
        """The user changed a setting of Windows. A maximised window makes room when the taskbar hides itself now."""
        hides = self.hides_taskbar()
        if hides == self.hides:
            return
        self.hides = hides
        for handle in list(self.headers):
            if self.user.IsZoomed(handle):
                self.user.SetWindowPos(handle, None, 0, 0, 0, 0, 0x37)


_frames = None


def _filter():
    global _frames  # noqa: PLW0603  Windows sends its messages to one filter for all windows.
    if _frames is None:
        _frames = Frames()
        application().installNativeEventFilter(_frames)
    return _frames
