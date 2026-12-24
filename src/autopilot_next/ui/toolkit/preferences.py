"""Compact controls for local preferences. Keep the A2UI input as the source of truth."""

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QPushButton, QSizePolicy

from autopilot_next.ui.toolkit.design import icon, tokens


class PreferenceSwitch(QObject):
    """Paint a native checkbox as a switch, retaining its keyboard and checked state."""

    def __init__(self, box):
        super().__init__(box)
        box.setText('')
        box.setFixedSize(48, 32)
        box.setCursor(Qt.CursorShape.PointingHandCursor)
        box.setObjectName('preferenceSwitch')
        box.installEventFilter(self)

    def eventFilter(self, box, event):
        if event.type() != QEvent.Type.Paint:
            return False
        colours = tokens()
        with QPainter(box) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not box.isEnabled():
                painter.setOpacity(0.55)
            if box.hasFocus():
                painter.setPen(QPen(QColor(colours['focus']), 1.5))
                painter.drawRoundedRect(1, 1, 46, 30, 15, 15)
            painter.setPen(Qt.PenStyle.NoPen)
            role = 'accent' if box.isChecked() else 'edge'
            painter.setBrush(QColor(colours[role]).lighter(112 if box.underMouse() else 100))
            painter.drawRoundedRect(5, 5, 38, 22, 11, 11)
            painter.setBrush(Qt.GlobalColor.white)
            painter.drawEllipse(24 if box.isChecked() else 8, 8, 16, 16)
        return True


class Segments(QFrame):
    """Mirror a small, fixed set of choices in an exclusive keyboard group."""

    def __init__(self, choice, labels, pictures=()):
        super().__init__()
        self.setObjectName('segments')
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.group = QButtonGroup(self)
        strip = QHBoxLayout(self)
        strip.setContentsMargins(4, 4, 4, 4)
        strip.setSpacing(2)
        for i, text in enumerate(labels):
            button = QPushButton(text)
            button.setObjectName('segment')
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAccessibleName(choice.accessibleName() + ' ' + choice.itemText(i))
            if pictures:
                button.setIcon(icon(pictures[i]))
                button.setIconSize(QSize(17, 17))
            self.group.addButton(button, i)
            strip.addWidget(button)
        choice.hide()
        self.group.button(choice.currentIndex()).setChecked(True)
        choice.currentIndexChanged.connect(self.select)

        def activate(index):
            if index != choice.currentIndex():
                choice.setCurrentIndex(index)
                choice.activated.emit(index)

        self.group.idClicked.connect(activate)

    def select(self, index):
        if index >= 0:
            self.group.button(index).setChecked(True)


class ScrollGuard(QObject):
    """Let the page scroll without changing the field under the pointer. Every list and number of Studio has it."""

    def eventFilter(self, widget, event):
        if event.type() == QEvent.Type.Wheel:
            event.ignore()
            return True
        return False
