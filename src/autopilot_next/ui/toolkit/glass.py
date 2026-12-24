"""Painted parts of the look: the background with its wave of light, pills, wrapping rows and short messages.

The background is drawn once for a size and a theme and then only copied, so nothing is blurred while Studio is used.
"""

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsBlurEffect,
    QGraphicsScene,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from autopilot_next.ui.toolkit.certain import around
from autopilot_next.ui.toolkit.design import icon, tokens
from autopilot_next.ui.toolkit.icons import SMALL, WITH_TEXT

TOP = 60
# Light and blur have no sharp edges, so they are drawn small and enlarged.
COARSE = 4


def shade(value, alpha):
    colour = QColor(value)
    colour.setAlpha(alpha)
    return colour


def glow(painter, centre, across, down, colour, alpha):
    """An ellipse of light that fades to nothing at its edge."""
    painter.save()
    painter.translate(centre)
    painter.scale(1, down / across)
    light = QRadialGradient(0, 0, across)
    light.setColorAt(0, shade(colour, alpha))
    light.setColorAt(1, shade(colour, 0))
    painter.fillRect(QRectF(-across, -across, 2 * across, 2 * across), light)
    painter.restore()


def _wave():
    path = QPainterPath(QPointF(900, 350))
    for x1, y1, x, y in ((1330, 345, 1510, 204), (1690, 63, 2020, 60), (1710, 80, 1550, 219), (1390, 358, 900, 350)):
        path.quadTo(x1, y1, x, y)
    return path


def _violet(strength):
    light = QLinearGradient(900, 0, 2020, 0)
    colours = tokens()
    light.setColorAt(0, shade(colours['wave_start'], 0))
    light.setColorAt(0.7, shade(colours['wave'], round(128 * strength)))
    light.setColorAt(1, shade(colours['wave_end'], 0))
    return light


def scenery(width, height, scale):
    """The canvas with its light, in device pixels."""
    dark = tokens()['picture'] == 'dark'
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    small = QImage(max(1, w // COARSE), max(1, h // COARSE), QImage.Format.Format_RGB32)
    small.fill(QColor(tokens()['bg']))
    painter = QPainter(small)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(small.width() / width, small.height() / height)
    # Reaches to the farthest corner, like the design.
    across = 2**0.5
    glow(
        painter,
        QPointF(0.53 * width, 0.70 * height),
        0.53 * width * across * 0.48,
        0.70 * height * across * 0.48,
        tokens()['glow'],
        102 if dark else 150,
    )
    glow(
        painter,
        QPointF(0.76 * width, 0.23 * height),
        0.76 * width * across * 0.37,
        0.77 * height * across * 0.37,
        tokens()['glow_far'],
        102 if dark else 170,
    )
    zoom = width / 1920
    place = QPointF(0, TOP + 350 * (1 - min(1, zoom)))
    scene = QGraphicsScene()
    shape = scene.addPath(_wave(), QPen(Qt.PenStyle.NoPen), _violet(1 if dark else 0.55))
    soft = QGraphicsBlurEffect()
    # In pixels of the small picture.
    # Never so little that the pixels of the small picture show.
    soft.setBlurRadius(max(5, 28 * zoom * small.width() / width))
    shape.setGraphicsEffect(soft)
    scene.setSceneRect(0, 0, 1920, 700)
    painter.setOpacity(0.55)
    scene.render(painter, QRectF(place.x(), place.y(), 1920 * zoom, 700 * zoom), scene.sceneRect())
    painter.end()
    large = QPixmap(w, h)
    painter = QPainter(large)
    painter.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
    painter.drawImage(QRectF(0, 0, w, h), small)
    painter.scale(scale, scale)
    painter.translate(place)
    painter.scale(zoom, zoom)
    painter.setOpacity(0.55)
    line = QPainterPath(QPointF(990, 350))
    line.quadTo(1330, 345, 1510, 204)
    line.quadTo(1690, 63, 2020, 60)
    painter.strokePath(line, QPen(_violet(1 if dark else 0.8), 1))
    painter.end()
    large.setDevicePixelRatio(scale)
    return large


class Backdrop(QWidget):
    """Fills the window. Everything above lets a part of it through."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.ready = None
        self.picture = None

    def paintEvent(self, event):
        scale = self.devicePixelRatioF()
        wanted = (self.width(), self.height(), scale, tokens()['picture'])
        if self.picture is None or wanted != self.ready:
            self.picture = scenery(self.width(), self.height(), scale)
            self.ready = wanted
        area = event.rect()
        QPainter(self).drawPixmap(
            QRectF(area),
            self.picture,
            QRectF(area.x() * scale, area.y() * scale, area.width() * scale, area.height() * scale),
        )


def pill(painter, area, radius, on=False):
    """The glass of a button that a list draws by itself."""
    colours = tokens()
    body = QRectF(area).adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(body, radius, radius)
    fill = QLinearGradient(body.topLeft(), body.bottomLeft())
    top, bottom, rim = ('on_top', 'on_bottom', 'on_rim') if on else ('pill_top', 'pill_bottom', 'pill_edge')
    fill.setColorAt(0, QColor(colours[top]))
    fill.setColorAt(1, QColor(colours[bottom]))
    edge = QColor(colours[rim])
    painter.fillPath(path, fill)
    painter.setPen(QPen(edge, 1))
    painter.drawPath(path)


def ring(painter, area, radius):
    """Marks where the keyboard is."""
    painter.setPen(QPen(QColor(tokens()['focus']), 1.4))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(area).adjusted(0.7, 0.7, -0.7, -0.7), radius, radius)


class Button(QPushButton):
    """Room between a picture and the text beside it, and a name for the picture alone."""

    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        self.setIconSize(WITH_TEXT if text else SMALL)

    def setText(self, text):
        super().setText(text)
        self.setIconSize(WITH_TEXT if text else SMALL)


class Symbol(QPushButton):
    """Only a picture. Its text is what a screen reader says and what the tooltip starts with."""

    def __init__(self, name, text, role='tool', size=33):
        super().__init__(text)
        self.setObjectName(role)
        self.setAutoDefault(False)
        self.setIconSize(SMALL)
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if name:
            self.setIcon(icon(name, 'white' if role == 'round' else 'secondary'))
        if role in ('round', 'circle'):
            size = 34
        self.setFixedSize(size, size)

    def setText(self, text):
        super().setText(text)
        self.setAccessibleName(text)

    def initStyleOption(self, option):
        super().initStyleOption(option)
        option.text = ''


class Flow(QLayout):
    """Items one after another, on as many lines as they need."""

    def __init__(self, parent=None, gap=10, centred=False):
        super().__init__(parent)
        self.items, self.gap, self.centred = [], gap, centred
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, index):
        return self.items[index] if 0 <= index < len(self.items) else None

    def takeAt(self, index):
        return self.items.pop(index) if 0 <= index < len(self.items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.arrange(QRect(0, 0, width, 0), False)

    def sizeHint(self):
        shown = [i.sizeHint() for i in self.items if not i.isEmpty()]
        return QSize(
            sum(s.width() for s in shown) + self.gap * max(0, len(shown) - 1),
            max((s.height() for s in shown), default=0),
        )

    def minimumSize(self):
        shown = [i.minimumSize() for i in self.items if not i.isEmpty()]
        return QSize(max((s.width() for s in shown), default=0), max((s.height() for s in shown), default=0))

    def setGeometry(self, area):
        super().setGeometry(area)
        self.arrange(area, True)

    def arrange(self, area, place):
        lines, line, used = [], [], 0
        for item in self.items:
            if item.isEmpty():
                continue
            size = item.sizeHint()
            if line and used + self.gap + size.width() > area.width():
                lines.append((line, used))
                line, used = [], 0
            used += size.width() + (self.gap if line else 0)
            line.append((item, size))
        if line:
            lines.append((line, used))
        y = area.y()
        for line, used in lines:
            x = area.x() + (max(0, area.width() - used) // 2 if self.centred else 0)
            tall = max(size.height() for _, size in line)
            for item, size in line:
                if place:
                    item.setGeometry(
                        QRect(
                            QPoint(x, y + (tall - size.height()) // 2),
                            QSize(min(size.width(), area.width()), size.height()),
                        )
                    )
                x += size.width() + self.gap
            y += tall + self.gap
        return max(0, y - self.gap - area.y()) if lines else 0


def flow(*widgets, gap=10, centred=False):
    box = QWidget()
    layout = Flow(box, gap, centred)
    for widget in widgets:
        layout.addWidget(widget)
    policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
    policy.setHeightForWidth(True)
    box.setSizePolicy(policy)
    return box


class Popup(QFrame):
    """A small panel below a button. It closes with Escape or a click beside it."""

    def __init__(self, owner, anchor):
        super().__init__(owner, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName('popup')
        self.anchor = anchor

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colours = tokens()
        painter.setBrush(QColor(colours['elevated']))
        painter.setPen(QPen(QColor(colours['edge']), 1))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)

    def open(self):
        self.adjustSize()
        corner = self.anchor.mapToGlobal(QPoint(self.anchor.width() - self.width(), self.anchor.height() + 6))
        room = self.anchor.screen().availableGeometry()
        corner.setX(max(room.left() + 4, min(corner.x(), room.right() - self.width() - 4)))
        self.move(corner)
        self.show()


class Toast(QLabel):
    """Shows what the status bar says, above the page, so that nothing moves."""

    def __init__(self, owner, bar):
        super().__init__(owner)
        self.setObjectName('toast')
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()
        bar.messageChanged.connect(self.tell)

    def tell(self, text):
        self.setText(text)
        self.setAccessibleName(text)
        self.setVisible(bool(text))
        if text:
            self.place()
            self.raise_()

    def place(self):
        self.setMaximumWidth(max(200, around(self).width() - 40))
        self.adjustSize()
        self.move((around(self).width() - self.width()) // 2, TOP + 12)
