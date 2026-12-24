"""A2UI 1.0 renderer for trusted local Studio layouts.

Studio compiles the component tree. Model answers never supply event names, native
widgets or catalogs. Structural updates are confined to isolated presentation surfaces.
"""

from copy import deepcopy

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QCheckBox, QComboBox
from shiboken6 import isValid

from autopilot_next.ui.toolkit.surface_controls import SurfaceControlsMixin
from autopilot_next.ui.toolkit.surface_rules import _options, _path, _require, _string, _validate
from autopilot_next.ui.toolkit.surface_stream import SurfaceStreamMixin


class Surface(SurfaceControlsMixin, SurfaceStreamMixin):
    def __init__(self, message, folders=(), *, slots=None, handlers=None, compact=False):
        _require(isinstance(message, dict) and message.keys() == {'version', 'createSurface'} and message['version'] == '1.0')
        spec = message['createSurface']
        self.slots = dict(slots or {})
        self.handlers = dict(handlers or {})
        # Only explicitly created read-only streams accept structural changes.
        self.presentation = False
        self.definitions = deepcopy(_validate(spec, self.slots, self.handlers))
        self.id = spec['surfaceId']
        self.nodes = self.definitions.copy()
        self.data = deepcopy(spec['dataModel'])
        self.revision = 0
        self.closed = False
        self.dispatching = set()
        self.folders = folders
        self.compact = compact
        self.inputs = {}
        self.controls = {}
        self.outputs = {}
        self.last_action = None
        self.root = self.render('root')
        if self.nodes:
            raise ValueError('Unreachable components.')
        self.root.setProperty('a2uiSurface', self.id)
        self.root.destroyed.connect(self._closed)

    def _closed(self):
        self.closed = True
        self.handlers.clear()
        self.slots.clear()
        self.controls.clear()
        self.inputs.clear()
        self.outputs.clear()
        self.data.clear()
        self.definitions.clear()
        self.last_action = None

    def dispose(self):
        if not self.closed and isValid(self.root):
            self._closed()
            self.root.hide()
            self.root.deleteLater()

    def __getitem__(self, key):
        return self.controls[key]

    def update(self, **values):
        _require(not self.closed and isValid(self.root))
        for key, value in values.items():
            widget = self.inputs.get(key)
            if isinstance(widget, QComboBox):
                _require(isinstance(value, list) and len(value) == 1 and _string(value[0]) and widget.findData(value[0]) >= 0)
            elif isinstance(widget, QCheckBox):
                _require(type(value) is bool)
            else:
                _require(
                    (widget is not None or key in self.outputs or (self.presentation and key in self.data))
                    and _string(value)
                    and (widget is None or len(value.encode('utf-16-le')) <= 65534)
                )
        if self.presentation:
            self._stream_data('/', {**self.data, **values})
            return
        for key, value in values.items():
            if self.data[key] == value:
                continue
            widget = self.inputs.get(key)
            if isinstance(widget, QComboBox):
                widget.setCurrentIndex(widget.findData(value[0]))
            elif isinstance(widget, QCheckBox):
                widget.setChecked(value)
            elif widget is not None:
                widget.setText(value)
            else:
                self._changed(key, value)

    def _changed(self, key, value):
        if self.closed or self.data[key] == value:
            return
        self.revision += 1
        self.data[key] = value
        for widget in self.outputs.get(key, ()):
            widget.setText(value)
            widget.setAccessibleName(widget.property('studioLabel') or value)

    def receive(self, message, *, expected_revision=None):
        """Async callers pass the revision captured before starting background work."""
        _require(
            not self.closed
            and isValid(self.root)
            and isinstance(message, dict)
            and len(message) == 2
            and message.get('version') == '1.0'
            and expected_revision in (None, self.revision)
        )
        change = next(value for name, value in message.items() if name != 'version')
        _require(isinstance(change, dict) and change.get('surfaceId') == self.id)
        if 'deleteSurface' in message:
            _require(change.keys() == {'surfaceId'})
            self.dispose()
        elif 'updateDataModel' in message:
            _require(change.keys() in ({'surfaceId', 'path', 'value'}, {'surfaceId', 'value'}))
            if self.presentation:
                self._stream_data(change.get('path', '/'), change['value'])
                return None
            if change.get('path', '/') == '/':
                values = change['value']
                _require(isinstance(values, dict) and values.keys() == self.data.keys())
                self.update(**values)
            else:
                key = _path({'@path': change['path']}, self.data)
                self.update(**{key: change['value']})
        elif 'updateComponents' in message:
            # Only option lists may change. Never replace callbacks, paths or native slots.
            _require(change.keys() == {'surfaceId', 'components'} and isinstance(change['components'], list))
            _require(1 <= len(change['components']) <= 4096)
            if self.presentation:
                return self._structure(change['components'])
            pending = {}
            for node in change['components']:
                _require(isinstance(node, dict) and _string(node.get('id')) and node['id'] not in pending)
                old = self.definitions.get(node['id'])
                _require(old and old['component'] == 'ChoicePicker' and node == dict(old, options=node.get('options')))
                _options(node['options'])
                pending[node['id']] = deepcopy(node)
            for ident, node in pending.items():
                if self.definitions[ident] == node:
                    continue
                key = _path(node['value'], self.data)
                edit = self.inputs[key]
                selected = self.data[key][0]
                self.definitions[ident] = node
                self.revision += 1
                with QSignalBlocker(edit):
                    edit.clear()
                    for option in node['options']:
                        edit.addItem(option['label'], option['value'])
                    edit.setCurrentIndex(max(0, edit.findData(selected)))
                if selected != edit.currentData():
                    edit.currentIndexChanged.emit(edit.currentIndex())
        else:
            raise ValueError('Unsupported Studio surface message.')
        return None
