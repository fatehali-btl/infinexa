"""Build Qt controls for checked surface components."""

from copy import deepcopy
from datetime import UTC, datetime

from PySide6.QtCore import QDate, QDateTime, Qt, QTime, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from autopilot_next.ui.interfaces import SurfaceParts
from autopilot_next.ui.toolkit.surface_rules import CATALOG, LOCAL, _path, moment
from autopilot_next.ui.toolkit.widgets import button, row


class Moment(QDateTimeEdit):
    """A date, a time or both. Its value is ISO text, so it stays readable in the data model."""

    textChanged = Signal(str)

    def __init__(self, value, date, time):
        super().__init__()
        self.parts = (date, time)
        self.setDisplayFormat({(True, True): 'd MMM yyyy   HH:mm', (True, False): 'd MMM yyyy'}.get(self.parts, 'HH:mm'))
        self.setCalendarPopup(date)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setText(value)
        self.dateTimeChanged.connect(lambda _: self.textChanged.emit(self.value()))

    def value(self):
        return self.dateTime().toString({(True, True): 'yyyy-MM-ddTHH:mm', (True, False): 'yyyy-MM-dd'}.get(self.parts, 'HH:mm'))

    def setText(self, value):
        found = moment(value, *self.parts)
        if found is None:
            raise ValueError('Enter a valid date or time.')
        if not self.parts[0]:
            found = found.replace(year=2000)
        self.setDateTime(QDateTime(QDate(found.year, found.month, found.day), QTime(found.hour, found.minute)))


def caption(value, style='muted', parent=None):
    label = QLabel(parent)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    label.setObjectName(style)
    label.setWordWrap(True)
    label.setText(value)
    return label


class SurfaceControlsMixin(SurfaceParts):
    def take(self, ident):
        node = self.nodes.pop(ident, None)
        if not node:
            raise ValueError('Missing or repeated component.')
        if node.get('@catalogId', CATALOG) != (LOCAL if node['component'] in ('Native', 'Space') else CATALOG):
            raise ValueError('Unsupported component catalog.')
        return node

    def render(self, ident, parent=None):
        node = self.take(ident)
        result = self.make(node, parent)
        self.controls[ident] = result
        return result

    def bind(self, node, widget):
        if node['component'] != 'Text':
            raise ValueError('Expected a text component.')
        value = node['text']
        if isinstance(value, dict):
            key = value['@path'][1:]
            self.outputs.setdefault(key, []).append(widget)
            value = self.data[key]
        widget.setText(value)
        access = node.get('@accessibility', {})
        widget.setProperty('studioLabel', access.get('label'))
        widget.setAccessibleName(access.get('label', value))
        widget.setAccessibleDescription(access.get('description', ''))

    def emit(self, node):
        definition = node['action']['event']
        name = definition['name']
        if self.closed or name in self.dispatching:
            return
        context = {key: deepcopy(self.data[_path(binding, self.data)]) for key, binding in definition['context'].items()}
        event = dict(
            name=name,
            surfaceId=self.id,
            sourceComponentId=node['id'],
            timestamp=datetime.now(UTC).isoformat(),
            context=context,
        )
        self.last_action = dict(version='1.0', action=event)
        self.dispatching.add(name)
        try:
            self.handlers[name]()
        finally:
            self.dispatching.remove(name)

    def make(self, node, parent=None):
        """Turn one checked component into a widget."""
        kind = node['component']
        if kind == 'Divider':
            line = QFrame(parent)
            line.setFrameShape(QFrame.Shape.VLine if node.get('axis') == 'vertical' else QFrame.Shape.HLine)
            return line
        if kind == 'Native':
            return self.slots[node['id']]
        if kind == 'Text':
            label = caption('', 'section' if node.get('variant') == 'body' else 'muted', parent)
            self.bind(node, label)
            return label
        if kind == 'Button':
            if node['action']['event']['name'] not in self.handlers:
                raise ValueError('Unregistered Studio action.')
            b = button('', lambda: self.emit(node), node['variant'] == 'primary')
            self.bind(self.take(node['child']), b)
            return b
        if kind in ('TextField', 'ChoicePicker', 'CheckBox', 'DateTimeInput'):
            return self._make_input(node)
        if kind in ('Row', 'Column', 'Card'):
            return self._make_group(node, parent)
        raise ValueError('Unsupported A2UI component.')

    def _make_input(self, node):
        path = node['value']['@path']
        key = path[1:]
        if not path.startswith('/') or key not in self.data or key in self.inputs:
            raise ValueError('Invalid field binding.')
        edit = self._make_edit(node, key)
        self.inputs[key] = edit
        edit.setAccessibleName(node['label'])
        if self.compact or node['component'] == 'CheckBox':
            return edit
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        title = caption(node['label'])
        title.setBuddy(edit)
        layout.addWidget(title)
        single = (key, 'file') in self.folders
        layout.addWidget(self._with_browse(edit, node['label'], single) if single or key in self.folders else edit)
        return box

    def _make_edit(self, node, key):
        kind = node['component']
        if kind == 'CheckBox':
            edit = QCheckBox(node['label'])
            edit.setChecked(self.data[key])
            edit.toggled.connect(lambda checked: self._changed(key, checked))
        elif kind == 'ChoicePicker':
            edit = QComboBox()
            for option in node['options']:
                edit.addItem(option['label'], option['value'])
            edit.setCurrentIndex(edit.findData(self.data[key][0]))
            edit.currentIndexChanged.connect(lambda _: self._changed(key, [edit.currentData()]))
        elif kind == 'DateTimeInput':
            edit = Moment(self.data[key], node['enableDate'], node['enableTime'])
            edit.textChanged.connect(lambda value: self._changed(key, value))
        else:
            edit = QLineEdit(self.data[key])
            edit.setPlaceholderText(node.get('placeholder', ''))
            edit.setClearButtonEnabled(self.compact)
            edit.textChanged.connect(lambda value: self._changed(key, value))
        return edit

    @staticmethod
    def _with_browse(edit, title, single):
        def browse():
            path = QFileDialog.getOpenFileName(edit, title)[0] if single else QFileDialog.getExistingDirectory(edit, title)
            if path:
                edit.setText(path)
                edit.editingFinished.emit()

        edit.setPlaceholderText(f'Choose a {"file" if single else "folder"} here or later in the editor')
        return row(edit, button('Browse', browse))

    def _make_group(self, node, parent):
        kind = node['component']
        box = QFrame(parent)
        layout = (QHBoxLayout if kind == 'Row' else QVBoxLayout)(box)
        layout.setSpacing(8 if self.compact else 10)
        if kind == 'Card':
            box.setObjectName('panel')
            layout.setContentsMargins(16, 14, 16, 14)
            layout.addWidget(self.render(node['child'], box))
            return box
        layout.setContentsMargins(0, 0, 0, 0)
        for child in node['children']:
            if self.nodes.get(child, {}).get('component') == 'Space':
                self.take(child)
                layout.addStretch()
            else:
                layout.addWidget(self.render(child, box))
        return box
