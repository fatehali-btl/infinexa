"""Selectable UI text and clipboard actions for native Qt controls."""

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QTabBar,
    QTableWidget,
    QTextEdit,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from autopilot_next.ui.toolkit.certain import application
from autopilot_next.ui.toolkit.frame import watch
from autopilot_next.ui.toolkit.preferences import ScrollGuard

VIEWS = (QTableWidget, QListWidget)
# Every event of the application passes the filter below, so it compares with these.
POLISH, SHOW, KEY, MENU = QEvent.Type.Polish, QEvent.Type.Show, QEvent.Type.KeyPress, QEvent.Type.ContextMenu
HINT = QEvent.Type.ToolTip


def copy_text(text):
    if text:
        QApplication.clipboard().setText(text)


def cell(view, row, col=0):
    item = view.item(row, col) if isinstance(view, QTableWidget) else view.item(row)
    if item is None:
        return ''
    if item.flags() & Qt.ItemFlag.ItemIsUserCheckable and item.data(Qt.ItemDataRole.CheckStateRole) is not None:
        state = 'Yes' if item.checkState() == Qt.CheckState.Checked else 'No'
        return (state + ' ' + item.text()).strip()
    return item.text()


def rows_text(view, selected=True):
    if isinstance(view, QListWidget):
        indexes = sorted(view.row(item) for item in view.selectedItems()) if selected else range(view.count())
        return '\n'.join(cell(view, i) for i in indexes if not view.isRowHidden(i))
    header = view.horizontalHeader()
    columns = [header.logicalIndex(i) for i in range(header.count())]
    columns = [j for j in columns if not view.isColumnHidden(j)]
    indexes = sorted({i.row() for i in view.selectedIndexes()}) if selected else range(view.rowCount())
    lines = []
    if not selected and header.isVisible():
        lines.append('\t'.join(view.model().headerData(j, Qt.Orientation.Horizontal) or '' for j in columns))
    for i in indexes:
        if not view.isRowHidden(i):
            lines.append('\t'.join(cell(view, i, j).replace('\t', ' ').replace('\n', ' ') for j in columns))
    return '\n'.join(lines)


def caption(w):
    if isinstance(w, QLabel):
        if w.textFormat() == Qt.TextFormat.RichText or (w.textFormat() == Qt.TextFormat.AutoText and '<' in w.text()):
            from PySide6.QtGui import QTextDocument

            document = QTextDocument()
            document.setHtml(w.text())
            return document.toPlainText()
        return w.text()
    if isinstance(w, QAbstractButton):
        return w.text().replace('&&', '&')
    if isinstance(w, QComboBox) and not w.isEditable():
        return w.currentText()
    if isinstance(w, QTabBar):
        return w.tabText(w.currentIndex())
    return ''


def page_text(window):
    """Take a user-requested snapshot of the active page, never stored roles or passwords."""
    parts = []
    for w in window.findChildren(QWidget):
        if w.window() != window or not w.isVisible():
            continue
        if isinstance(w, QLineEdit):
            if w.echoMode() != QLineEdit.EchoMode.Normal:
                continue
            text = w.text()
        elif isinstance(w, (QPlainTextEdit, QTextEdit)):
            text = w.toPlainText()
        elif isinstance(w, VIEWS):
            text = rows_text(w, selected=False)
        else:
            text = caption(w)
        if text:
            pos = w.mapTo(window, QPoint(0, 0))
            parts.append((pos.y(), pos.x(), text))
    return '\n'.join(t for _, _, t in sorted(parts))


def select_text(window, text=None):
    dialog = QDialog(window)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.setWindowTitle('Select text')
    dialog.setObjectName('textSelection')
    dialog.resize(min(window.width(), 760), min(window.height(), 520))
    layout = QVBoxLayout(dialog)
    editor = QPlainTextEdit(dialog)
    editor.setAccessibleName('Selectable text')
    editor.setReadOnly(True)
    editor.setPlainText(page_text(window) if text is None else text)
    layout.addWidget(editor)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
    buttons.rejected.connect(dialog.reject)
    copy = buttons.addButton('Copy selection', QDialogButtonBox.ButtonRole.ActionRole)
    copy.clicked.connect(editor.copy)
    editor.copyAvailable.connect(copy.setEnabled)
    buttons.addButton('Select all', QDialogButtonBox.ButtonRole.ActionRole).clicked.connect(editor.selectAll)
    layout.addWidget(buttons)
    editor.selectAll()
    editor.setFocus()
    dialog.open()


def hint_below(button, event):
    """Shows the hint of a button under it, not on its words. Returns False where Qt has to find a place."""
    text = button.toolTip()
    bottom = button.mapToGlobal(QPoint(0, button.height())).y()
    # Near the end of the screen Qt puts the hint above the pointer.
    if not text or bottom + 80 > button.screen().availableGeometry().bottom():
        return False
    # Qt adds 16 to the height that it gets, for the pointer.
    QToolTip.showText(QPoint(event.globalPos().x(), bottom + 6 - 16), text, button)
    return True


def add_copy_actions(menu, view, pos):
    index = view.indexAt(pos) if pos is not None else view.currentIndex()
    if not index.isValid():
        return
    text = cell(view, index.row(), index.column())
    if not menu.isEmpty():
        menu.addSeparator()
    if text:
        menu.addAction('Copy cell' if isinstance(view, QTableWidget) else 'Copy item', lambda: copy_text(text))
        menu.addAction('Select text…', lambda: select_text(view.window(), text))
    if view.selectionModel().hasSelection():
        menu.addAction('Copy selected rows\tCtrl+C', lambda: copy_text(rows_text(view)))


class TextSelection(QObject):
    """Lets the user mark and copy any text of the application, and scroll a page without changing its fields."""

    def __init__(self, parent):
        super().__init__(parent)
        self.guard = ScrollGuard(self)

    def eventFilter(self, w, event):
        kind = event.type()
        if kind is not SHOW and kind is not POLISH and kind is not KEY and kind is not MENU and kind is not HINT:
            return False
        if kind in (POLISH, SHOW) and isinstance(w, QWidget) and w.isWindow():
            watch(w, kind)
        elif kind == POLISH and isinstance(w, (QComboBox, QAbstractSpinBox)):
            w.installEventFilter(self.guard)
        if kind == SHOW and isinstance(w, QLabel):
            self._make_selectable(w)
        elif kind == KEY and isinstance(w, QWidget):
            return self._key(w, event)
        elif kind == HINT and isinstance(w, QAbstractButton):
            return hint_below(w, event)
        elif kind == MENU and isinstance(w, QWidget):
            menu = self._menu(w, event)
            if menu:
                menu.exec(event.globalPos())
                menu.deleteLater()
                return True
        return False

    @staticmethod
    def _make_selectable(w):
        # ClickFocus preserves existing tab order and keyboard form navigation.
        flags = w.textInteractionFlags() | Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard
        if flags != w.textInteractionFlags():
            policy = w.focusPolicy()
            w.setTextInteractionFlags(flags)
            w.setFocusPolicy(Qt.FocusPolicy.ClickFocus if policy == Qt.FocusPolicy.NoFocus else policy)
            w.setCursor(Qt.CursorShape.IBeamCursor)

    @staticmethod
    def _key(w, event):
        """Returns True when the key was used here."""
        everything = event.key() == Qt.Key.Key_A and event.modifiers() == (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        if everything and w.window().objectName() != 'textSelection' and not isinstance(w.window(), QMenu):
            select_text(w.window())
        elif isinstance(w, QLabel) and event.matches(QKeySequence.StandardKey.SelectAll):
            w.setSelection(0, len(caption(w).encode('utf-16le')) // 2)
        elif isinstance(w, VIEWS) and event.matches(QKeySequence.StandardKey.Copy):
            copy_text(rows_text(w))
        else:
            return False
        return True

    @staticmethod
    def _menu(w, event):
        """A menu to copy what is under the pointer, or None when the widget has a menu of its own."""
        view = w.parentWidget()
        if isinstance(view, VIEWS) and w == view.viewport():
            if view.contextMenuPolicy() != Qt.ContextMenuPolicy.DefaultContextMenu or not view.indexAt(event.pos()).isValid():
                return None
            menu = QMenu(view)
            add_copy_actions(menu, view, event.pos())
            return menu
        if not isinstance(w, (QComboBox, QAbstractButton, QTabBar, QHeaderView)) or w.contextMenuPolicy() != Qt.ContextMenuPolicy.DefaultContextMenu:
            return None
        if isinstance(w, QHeaderView):
            i = w.logicalIndexAt(event.pos())
            text = w.model().headerData(i, w.orientation()) if i >= 0 else ''
        elif isinstance(w, QTabBar):
            text = w.tabText(w.tabAt(event.pos()))
        else:
            text = caption(w)
        if not text:
            return None
        menu = QMenu(w)
        menu.addAction('Copy text', lambda: copy_text(str(text)))
        menu.addAction('Select text…', lambda: select_text(w.window(), str(text)))
        return menu


def install():
    """Once for each application."""
    app = application()
    if not app.findChild(TextSelection):
        app.installEventFilter(TextSelection(app))
