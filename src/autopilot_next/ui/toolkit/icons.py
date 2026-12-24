"""Original vector artwork: one family of lines for controls, and coloured tiles for kinds of tasks.

Everything is drawn from the paths below, so it is sharp at every scale and needs no download.
"""

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QIconEngine,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPixmapCache,
)
from PySide6.QtSvg import QSvgRenderer

from autopilot_next.ui.toolkit import tokens as theme

ASSETS = Path(__file__).with_name('assets')
# 24-unit line drawings with round ends, shared by the bar, buttons, menus and lists.
_PATHS = {
    'chat': 'M4 18L3 22L9 19H17Q21 19 21 15V8Q21 4 17 4H7Q3 4 3 8V15Z',
    'bolt': 'M14 2L4 14H11L10 22L20 10H13Z',
    'pulse': 'M2 12H7L10 3L14 21L17 12H22',
    'settings': 'M9 3H15L16 6L20 7L22 12L20 16L16 18L15 21H9L8 18L4 16L2 12L4 7L8 6ZM16 12A4 4 0 1 1 8 12A4 4 0 1 1 16 12',
    'plus': 'M12 4V20M4 12H20',
    'search': 'M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21',
    'folder': 'M2 6Q2 4 4 4H9L12 7H20Q22 7 22 9V18Q22 20 20 20H4Q2 20 2 18ZM2 10H22',
    'branch': 'M6 3V16M6 16Q6 11 12 11T18 7M9 19A3 3 0 1 1 3 19A3 3 0 1 1 9 19M21 4A3 3 0 1 1 15 4A3 3 0 1 1 21 4',
    'merge': 'M6 8V16M6 8Q7 15 15 15M9 5A3 3 0 1 1 3 5A3 3 0 1 1 9 5M9 19A3 3 0 1 1 3 19A3 3 0 1 1 9 19M21 15A3 3 0 1 1 15 15A3 3 0 1 1 21 15',
    'calendar': 'M5 5H19Q21 5 21 7V19Q21 21 19 21H5Q3 21 3 19V7Q3 5 5 5ZM3 10H21M8 3V7M16 3V7M8 15H10',
    'clock': 'M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 6V12L16 14',
    'send': 'M12 20V4M5 11L12 4L19 11',
    'right': 'M9 6L15 12L9 18',
    'clip': 'M20 11L11 20A6 6 0 0 1 3 12L13 2A4 4 0 0 1 19 8L9 18A2 2 0 0 1 6 15L15 6',
    'down': 'M6 9L12 15L18 9',
    'up': 'M6 15L12 9L18 15',
    'sun': 'M16 12A4 4 0 1 1 8 12A4 4 0 1 1 16 12M12 2V4M12 20V22M2 12H4M20 12H22M5 5L6.5 6.5M17.5 17.5L19 19M5 19L6.5 17.5M17.5 6.5L19 5',
    'moon': 'M20.8 14A9 9 0 1 1 10 3.2A8 8 0 0 0 20.8 14Z',
    'computer': 'M4 4H20V16H4ZM2 20H22',
    'play': 'M6 3L21 12L6 21Z',
    'more': 'M5 12H5.01M12 12H12.01M19 12H19.01',
    'chart': 'M5 20V13M12 20V5M19 20V9',
    'cloud': 'M6 19A5 5 0 0 1 6 9A7 7 0 0 1 19 10A4.6 4.6 0 0 1 18 19Z',
    'tray': 'M12 2V14M7 9L12 14L17 9M3 14V20H21V14',
    'grid': 'M3 3H10V10H3ZM14 3H21V10H14ZM3 14H10V21H3ZM14 14H21V21H14Z',
    'filter': 'M3 7H7M11 7H21M3 17H13M17 17H21M7 5H11V9H7ZM13 15H17V19H13Z',
    'template': 'M2 7L12 2L22 7L12 12ZM2 12L12 17L22 12M2 17L12 22L22 17',
    'home': 'M3 11L12 3L21 11V21H15V14H9V21H3Z',
    'file': 'M5 2H14L20 8V22H5ZM14 2V8H20',
    'files': 'M8 2H15L20 7V17H8ZM15 2V7H20M4 7V22H16',
    'list': 'M9 6H21M9 12H21M9 18H21M4 6H4.01M4 12H4.01M4 18H4.01',
    'undo': 'M8 5L3 10L8 15M3 10H15Q21 10 21 15.5T15 21H11',
    'redo': 'M16 5L21 10L16 15M21 10H9Q3 10 3 15.5T9 21H13',
    'history': 'M3 4V10H9M3 10A9 9 0 1 1 5 18M12 7V12L16 14',
    'ai': 'M10 4C11 10 12 11 18 13C12 14 11 16 10 22C9 16 8 14 2 13C8 11 9 10 10 4ZM19 2V8M16 5H22',
    'menu': 'M5 4H19Q21 4 21 6V18Q21 20 19 20H5Q3 20 3 18V6Q3 4 5 4ZM9 4V20',
    'pause': 'M8 5V19M16 5V19',
    'stop': 'M7 5H17Q19 5 19 7V17Q19 19 17 19H7Q5 19 5 17V7Q5 5 7 5Z',
    'edit': 'M4 16L17 3L21 7L8 20L3 21ZM14 6L18 10',
    'trash': 'M3 6H21M9 6V3H15V6M5 6L6 21H18L19 6M10 10V17M14 10V17',
    'copy': 'M10 8H19Q21 8 21 10V19Q21 21 19 21H10Q8 21 8 19V10Q8 8 10 8ZM4 16Q3 16 3 14V5Q3 3 5 3H14Q16 3 16 4',
    'check': 'M4 12L10 18L21 6',
    'refresh': 'M3 10A9 9 0 0 1 20 8M21 3V9H15M21 14A9 9 0 0 1 4 16M3 21V15H9',
    'save': 'M4 3H16L21 8V21H3V3ZM8 3V9H15V3M8 21V14H16V21',
    'drive': 'M5 5H19L22 14V20H2V14ZM2 14H22M17 17H18',
    'globe': 'M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M3 12H21M12 3Q7 7 7 12T12 21Q17 17 17 12T12 3',
    'terminal': 'M4 4H20Q22 4 22 6V18Q22 20 20 20H4Q2 20 2 18V6Q2 4 4 4ZM6 9L9 12L6 15M12 15H17',
    'back': 'M10 5L3 12L10 19M3 12H21',
    'code': 'M7 6L2 12L7 18M17 6L22 12L17 18M14 3L10 21',
    'close': 'M5 5L19 19M5 19L19 5',
    'info': 'M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 11V17M12 7V7.01',
    'warning': 'M12 3L22 21H2ZM12 9V14M12 17.5V17.51',
    'shield': 'M12 2L20 5V11Q20 18 12 22Q4 18 4 11V5ZM8 12L11 15L16 9',
    'palette': 'M12 3A9 9 0 1 0 12 21Q14 21 14 19T15 16H18Q21 16 21 12Q21 3 12 3ZM8 12H8.01M9 8H9.01M14 7H14.01M17 11H17.01',
    'key': 'M13 15A5 5 0 1 1 3 15A5 5 0 1 1 13 15M12 12L21 3M17 7L20 10',
    'power': 'M12 3V12M7 6A8 8 0 1 0 17 6',
    'import': 'M12 2V15M7 10L12 15L17 10M3 15V21H21V15',
    'export': 'M12 15V2M7 7L12 2L17 7M3 15V21H21V15',
}


def _svg(name, colour):
    width = 3 if name == 'more' else 1.7
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{_PATHS[name]}" fill="none" stroke="{colour}" '
        f'stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/></svg>'
    ).encode()


def _cached(key, width, height, scale, draw):
    """A picture in device pixels, drawn once."""
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    key = f'studio/{key}/{w}/{h}/{scale}'
    pix = QPixmap()
    if not QPixmapCache.find(key, pix):
        pix = QPixmap(w, h)
        pix.fill(Qt.GlobalColor.transparent)
        with QPainter(pix) as painter:
            painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            draw(painter, QRectF(0, 0, w, h))
        pix.setDevicePixelRatio(scale)
        QPixmapCache.insert(key, pix)
    return pix


def mark(width, scale=1.0):
    """The infinity artwork, half as high as it is wide."""

    def draw(painter, area):
        painter.drawPixmap(area, _artwork(), QRectF(_artwork().rect()))

    return _cached('mark', width, width / 2, scale, draw)


def _artwork():
    pix = QPixmap()
    if not QPixmapCache.find('studio/artwork', pix):
        pix = QPixmap(str(ASSETS / 'mark.png'))
        QPixmapCache.insert('studio/artwork', pix)
    return pix


def bright(colour):
    """The colour of a tile as a line on the background of the theme."""
    c = QColor(colour)
    if theme.tokens()['picture'] == 'light':
        return c.darker(115).name()
    return QColor(*(min(255, round(v * 1.5)) for v in (c.red(), c.green(), c.blue()))).name()


def glyph(name, colour, size, scale=1.0):
    ink = theme.tokens().get(colour, colour)
    return _cached(f'{name}/{ink}', size, size, scale, lambda p, area: QSvgRenderer(_svg(name, ink)).render(p, area))


def tile(name, size=30, scale=1.0):
    """Glossy artwork for a kind of task."""

    def draw(painter, area):
        unit = area.width() / 30
        body = area.adjusted(0.5 * unit, 0.5 * unit, -0.5 * unit, -0.5 * unit)
        path = QPainterPath()
        path.addRoundedRect(body, 9 * unit, 9 * unit)
        painter.fillPath(path, QColor(theme.TASKS.get(name, theme.NEUTRAL)))
        shine = QLinearGradient(body.topLeft() + QPointF(body.width() * 0.28, 0), body.bottomRight() - QPointF(body.width() * 0.28, 0))
        for at, colour in ((0, QColor(255, 255, 255, 92)), (0.48, QColor(255, 255, 255, 0)), (1, QColor(0, 0, 0, 62))):
            shine.setColorAt(at, colour)
        painter.fillPath(path, shine)
        rim = QLinearGradient(body.topLeft(), body.bottomLeft())
        rim.setColorAt(0, QColor(255, 255, 255, 150))
        rim.setColorAt(0.4, QColor(255, 255, 255, 30))
        rim.setColorAt(1, QColor(255, 255, 255, 40))
        painter.setPen(QPen(rim, 1.1 * unit))
        painter.drawPath(path)
        inner = 18 * unit
        QSvgRenderer(_svg(name, '#ffffff')).render(painter, QRectF(area.center().x() - inner / 2, area.center().y() - inner / 2, inner, inner))

    return _cached(f'tile/{name}', size, size, scale, draw)


class _Vector(QIconEngine):
    """Paint against the live palette, including icons already in menus and models."""

    def __init__(self, name, colour):
        super().__init__()
        self.name, self.colour = name, colour

    def clone(self):
        return _Vector(self.name, self.colour)

    def pixmap(self, size, mode, state):
        return self.scaledPixmap(size, mode, state, 1.0)

    def scaledPixmap(self, size, mode, state, scale):
        colour = self.colour
        if self.name == 'logo':
            return mark(size.width(), scale)
        side = min(size.width(), size.height())
        if colour == 'tile':
            return tile(self.name, side, scale)
        if size.width() > side:
            # A button places its text after this picture, so the room between them is part of it.
            wide = QPixmap(round(size.width() * scale), round(side * scale))
            wide.fill(Qt.GlobalColor.transparent)
            wide.setDevicePixelRatio(scale)
            with QPainter(wide) as painter:
                painter.drawPixmap(0, 0, self.scaledPixmap(QSize(side, side), mode, state, scale))
            return wide
        if mode == QIcon.Mode.Disabled:
            colour = 'disabled'
        elif colour == 'secondary' and mode in (QIcon.Mode.Active, QIcon.Mode.Selected):
            colour = 'ink'
        elif colour == 'secondary' and state == QIcon.State.On:
            colour = 'white'
        return glyph(self.name, colour, side, scale)

    def paint(self, painter, rect, mode, state):
        scale = painter.device().devicePixelRatioF()
        if self.name == 'logo':
            width = rect.width()
            painter.drawPixmap(
                QRectF(rect.x(), rect.y() + (rect.height() - width / 2) / 2, width, width / 2),
                mark(width, scale),
                QRectF(mark(width, scale).rect()),
            )
            return
        pix = self.scaledPixmap(rect.size(), mode, state, scale)
        side = min(rect.width(), rect.height())
        # Room to the right of a picture, for the text beside it.
        left = rect.x() if rect.width() > rect.height() else rect.x() + (rect.width() - side) / 2
        painter.drawPixmap(QPointF(left, rect.y() + (rect.height() - side) / 2), pix)


def icon(name, colour='secondary'):
    """A line icon in a colour of the theme. 'tile' gives the artwork for a kind of task."""
    if name != 'logo' and name not in _PATHS:
        raise ValueError(f'Unknown Studio icon: {name}')
    return QIcon(_Vector(name, colour))


def app_icon():
    """The mark in a square, for the title bar, the taskbar and the tray."""
    result = QIcon()
    for side in (16, 20, 24, 32, 48, 64, 128, 256):
        pix = QPixmap(side, side)
        pix.fill(Qt.GlobalColor.transparent)
        with QPainter(pix) as painter:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            # The artwork has a small margin of its own. Here every pixel counts.
            source = _artwork().scaledToWidth(min(352, side * 2), Qt.TransformationMode.SmoothTransformation)
            wide = side * 1.035
            painter.drawPixmap(QRectF((side - wide) / 2, (side - wide / 2) / 2, wide, wide / 2), source, QRectF(source.rect()))
        result.addPixmap(pix)
    return result


SMALL = QSize(16, 16)
# A picture followed by text: three more units of room than Qt leaves by itself.
WITH_TEXT = QSize(19, 16)
