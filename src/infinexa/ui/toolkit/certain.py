"""What Qt declares as "maybe nothing", for the places where it is always there.

A mistake here says what is missing, instead of failing later at a value that is None.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QBoxLayout, QTableWidget, QTableWidgetItem, QWidget


def box(widget: QWidget) -> QBoxLayout:
    """The row or column that arranges the parts of widget."""
    layout = widget.layout()
    if not isinstance(layout, QBoxLayout):
        raise TypeError(f'{type(widget).__name__} {widget.objectName()} has no row or column.')
    return layout


def around(widget: QWidget) -> QWidget:
    """The widget that contains this one."""
    parent = widget.parentWidget()
    if parent is None:
        raise LookupError(f'{type(widget).__name__} {widget.objectName()} is not inside another widget.')
    return parent


def cell(table: QTableWidget, row: int, column: int) -> QTableWidgetItem:
    """An entry of a table whose rows are always filled."""
    item = table.item(row, column)
    if item is None:
        raise LookupError(f'{table.accessibleName()} has nothing in row {row}, column {column}.')
    return item


def application() -> QApplication:
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        raise LookupError('The application has not started.')
    return app


def shortcut(keys: str | QKeySequence.StandardKey, widget: QWidget, act, context=Qt.ShortcutContext.WindowShortcut) -> QShortcut:
    """Press keys to call act. context says where the cursor has to be."""
    made = QShortcut(QKeySequence(keys), widget)
    made.setContext(context)
    made.activated.connect(act)
    return made
