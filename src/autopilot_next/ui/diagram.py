"""The steps as a diagram. Positions follow from the order of the steps, so there is nothing to arrange by hand."""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView

from autopilot_next.app.services import when
from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.domain.workflow import FROM_TRIGGER, Workflow
from autopilot_next.ui.parts import STEP_STYLES
from autopilot_next.ui.toolkit.design import icon, sized, tokens
from autopilot_next.ui.toolkit.glass import ring

WIDE, HIGH, ACROSS, DOWN, PORT = 210, 66, 80, 26, 7
SIGNS = {'success': '✓', 'danger': '!', 'warning': '?', 'info': '●'}


def places(workflow: Workflow) -> dict[str, tuple[int, int]]:
    """Column and row of each step. The column is the longest way from the trigger."""
    depth: dict[str, int] = {}
    try:
        ordered = workflow.ordered()
    except ValueError:
        return {s.id: (n + 1, 0) for n, s in enumerate(workflow.steps)}
    rows: dict[int, int] = {}
    found = {FROM_TRIGGER: (0, 0)}
    for step in ordered:
        column = depth[step.id] = 1 + max((depth[a] for a in step.after), default=0)
        # A branch stays in the row of its parent when that is still free.
        wanted = min((found[a][1] for a in step.after), default=0)
        row = max(wanted, rows.get(column, 0))
        rows[column] = row + 1
        found[step.id] = (column, row)
    return found


LABELS = {'failure': 'if it fails', 'found': 'if it found files', 'empty': 'if it found nothing'}


class Node(QGraphicsItem):
    def __init__(self, ident: str, title: str, detail: str, symbol: str):
        super().__init__()
        self.ident, self.title, self.detail, self.symbol = ident, title, detail, symbol
        self.state, self.wrong = '', False
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f'{title}\n{detail}')

    def boundingRect(self) -> QRectF:
        return QRectF(-PORT - 2, -4, WIDE + 2 * PORT + 4, HIGH + 8)

    def output(self) -> QPointF:
        return self.mapToScene(QPointF(WIDE, HIGH / 2))

    def input(self) -> QPointF:
        return self.mapToScene(QPointF(0, HIGH / 2))

    def paint(self, painter: QPainter, option, widget=None) -> None:
        colours = tokens()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        style = STEP_STYLES.get(self.state, '')
        edge = 'danger' if self.wrong else 'accent' if self.isSelected() else style or 'edge'
        painter.setPen(QPen(QColor(colours.get(edge, colours['edge'])), 2 if self.isSelected() or self.wrong or style else 1))
        painter.setBrush(QColor(colours['panel']))
        area = QRectF(0, 0, WIDE, HIGH)
        painter.drawRoundedRect(area, 12, 12)
        icon(self.symbol, 'accent').paint(painter, QRectF(14, 14, 18, 18).toRect())
        # Asked for each time: an item that keeps its view makes a loop, and Qt objects in a loop are freed in any order.
        view = self.scene().views()[0]
        font = view.font()
        painter.setFont(sized(font, 13, font.Weight.DemiBold))
        painter.setPen(QColor(colours['ink']))
        room = WIDE - 66
        painter.drawText(QPointF(42, 27), QFontMetricsF(painter.font()).elidedText(self.title, Qt.TextElideMode.ElideRight, room))
        painter.setFont(sized(font, 11.5))
        painter.setPen(QColor(colours['muted']))
        painter.drawText(QPointF(14, 52), QFontMetricsF(painter.font()).elidedText(self.state or self.detail, Qt.TextElideMode.ElideMiddle, WIDE - 28))
        if self.wrong or style:
            painter.setPen(QColor(colours['danger' if self.wrong else style]))
            painter.setFont(sized(font, 13, font.Weight.Bold))
            painter.drawText(QRectF(WIDE - 28, 10, 18, 20), Qt.AlignmentFlag.AlignCenter, '!' if self.wrong else SIGNS[style])
        painter.setBrush(QColor(colours['panel']))
        painter.setPen(QPen(QColor(colours['accent']), 1.5))
        painter.drawEllipse(QPointF(WIDE, HIGH / 2), PORT, PORT)
        if self.isSelected() and view.hasFocus():
            ring(painter, area.toRect(), 12)


class Edge(QGraphicsPathItem):
    def __init__(self, first: Node, then: Node, kind: str):
        super().__init__()
        self.kind = kind
        self.setZValue(-1)
        self.setPath(_curve(first.output(), then.input()))

    def paint(self, painter, option, widget=None) -> None:
        colours = tokens()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(colours['danger' if self.kind == 'failure' else 'edge']), 2)
        if self.kind != 'success':
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self.path())
        if self.kind != 'success':
            middle = self.path().pointAtPercent(0.5)
            painter.setPen(QColor(colours['danger' if self.kind == 'failure' else 'muted']))
            painter.drawText(middle + QPointF(12, 4), LABELS.get(self.kind, 'always'))


def _curve(a: QPointF, b: QPointF) -> QPainterPath:
    path = QPainterPath(a)
    bend = max(40.0, abs(b.x() - a.x()) / 2)
    path.cubicTo(a + QPointF(bend, 0), b - QPointF(bend, 0), b)
    return path


class Diagram(QGraphicsView):
    """Click selects, dragging the ring of a step connects it, the wheel with Ctrl zooms and dragging the background moves."""

    chosen = Signal(str)
    connected = Signal(str, str)
    deleted = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName('panel')
        self.setAccessibleName('Diagram of the steps')
        self.setAccessibleDescription('Left and right arrows choose a step. Delete removes it.')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setMinimumSize(320, 300)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setScene(QGraphicsScene(self))
        self.nodes: dict[str, Node] = {}
        self.selected = FROM_TRIGGER
        self._from: Node | None = None
        self._line: QGraphicsPathItem | None = None
        self._order: list[str] = []

    def show_workflow(self, workflow: Workflow, wrong: set[str], states: dict[str, str]) -> None:
        scene = self.scene()
        self._from = self._line = None
        # Taken out one by one, which makes Python their only owner. scene.clear() would delete them behind its back.
        for item in scene.items():
            scene.removeItem(item)
        at = places(workflow)
        symbols = {'manual': 'play', 'schedule': 'calendar', 'file': 'files'}
        self.nodes = {FROM_TRIGGER: Node(FROM_TRIGGER, 'Start', when(workflow), symbols[workflow.trigger.kind])}
        for step in workflow.steps:
            made = CATALOGUE[step.capability]
            self.nodes[step.id] = Node(step.id, step.title or made.title, made.title if step.title else made.summary, made.icon)
        for ident, node in self.nodes.items():
            column, row = at.get(ident, (0, 0))
            node.setPos(column * (WIDE + ACROSS), row * (HIGH + DOWN))
            node.wrong, node.state = ident in wrong, states.get(ident, '')
            scene.addItem(node)
        for step in workflow.steps:
            for parent in step.after or (FROM_TRIGGER,):
                if parent in self.nodes:
                    scene.addItem(Edge(self.nodes[parent], self.nodes[step.id], step.when if step.after else 'success'))
        self._order = sorted(self.nodes, key=lambda i: at.get(i, (0, 0)))
        scene.setSceneRect(scene.itemsBoundingRect().adjusted(-60, -60, 60, 60))
        if self.selected not in self.nodes:
            self.selected = FROM_TRIGGER
        self.nodes[self.selected].setSelected(True)

    def select(self, ident: str) -> None:
        self.selected = ident
        self.scene().clearSelection()
        self.nodes[ident].setSelected(True)
        self.ensureVisible(self.nodes[ident], 20, 20)
        self.chosen.emit(ident)

    # Zoom.

    def zoom(self, factor: float) -> None:
        now = self.transform().m11()
        wanted = min(2.5, max(0.3, now * factor))
        self.scale(wanted / now, wanted / now)

    def fit(self) -> None:
        self.resetTransform()
        area = self.scene().itemsBoundingRect().adjusted(-24, -24, 24, 24)
        room = self.viewport().rect()
        self.zoom(min(1.0, room.width() / area.width(), room.height() / area.height()))
        self.centerOn(area.center())

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
            event.accept()
        else:
            super().wheelEvent(event)

    # Choosing and connecting.

    def _node(self, position) -> Node | None:
        return next((i for i in self.items(position) if isinstance(i, Node)), None)

    def mousePressEvent(self, event) -> None:
        node = self._node(event.position().toPoint())
        if node and event.button() == Qt.MouseButton.LeftButton:
            at = self.mapToScene(event.position().toPoint())
            if node.ident != FROM_TRIGGER and (at - node.output()).manhattanLength() < PORT * 2.5:
                self._from = node
                self._line = self.scene().addPath(_curve(node.output(), at), QPen(QColor(tokens()['accent']), 2))
            else:
                self.setFocus()
                self.select(node.ident)
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._from and self._line:
            self._line.setPath(_curve(self._from.output(), self.mapToScene(event.position().toPoint())))
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._from and self._line:
            first, line = self._from, self._line
            self._from = self._line = None
            self.scene().removeItem(line)
            node = self._node(event.position().toPoint())
            if node and node is not first and node.ident != FROM_TRIGGER:
                self.connected.emit(first.ident, node.ident)
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        move = {Qt.Key.Key_Right: 1, Qt.Key.Key_Down: 1, Qt.Key.Key_Left: -1, Qt.Key.Key_Up: -1}.get(event.key())
        if move:
            at = self._order.index(self.selected) + move
            self.select(self._order[min(len(self._order) - 1, max(0, at))])
        elif event.key() == Qt.Key.Key_Delete and self.selected != FROM_TRIGGER:
            self.deleted.emit(self.selected)
        elif event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom(1.15)
        elif event.key() == Qt.Key.Key_Minus:
            self.zoom(1 / 1.15)
        elif event.key() == Qt.Key.Key_0:
            self.fit()
        else:
            super().keyPressEvent(event)
