"""Read-only surfaces that accept structural updates."""

from copy import deepcopy

from PySide6.QtWidgets import QFrame

from autopilot_next.ui.interfaces import SurfaceParts
from autopilot_next.ui.toolkit.certain import box
from autopilot_next.ui.toolkit.surface_rules import CATALOG, _path, _require, _string, _validate


class SurfaceStreamMixin(SurfaceParts):
    @classmethod
    def stream(cls, ident, initial=None):
        """Local read-only surface. No button handlers, native slots, RPC or filesystem access."""
        data = dict(initial or {})
        _require(len(data) <= 256 and all(_string(value) for value in data.values()) and sum(map(len, data.values())) <= 131072)
        spec = dict(
            surfaceId=ident,
            catalogId=CATALOG,
            dataModel=data,
            components=[dict(id='root', component='Column', children=[])],
        )
        surface = cls(dict(version='1.0', createSurface=spec), compact=True)
        surface.presentation = True
        return surface

    @staticmethod
    def _check_render_size(nodes, data):
        # Repeated bindings multiply the visible text even in a tiny wire message.
        total = 0
        for node in nodes:
            text = node.get('text', '')
            total += len(data[_path(text, data)] if isinstance(text, dict) else text)
            _require(total <= 131072)

    def _stream_data(self, path, value):
        # Never remove a binding used by a live component. Detach it in a prior frame.
        _require(_string(path) and path.startswith('/'))
        if path == '/':
            next_data = {} if value is None else value
        else:
            key = path[1:]
            _require(key and '/' not in key and '~' not in key)
            next_data = self.data.copy()
            if value is None:
                next_data.pop(key, None)
            else:
                next_data[key] = value
        _require(
            isinstance(next_data, dict)
            and len(next_data) <= 256
            and self.outputs.keys() <= next_data.keys()
            and all(_string(k) and k and '/' not in k and '~' not in k and _string(v) for k, v in next_data.items())
            and sum(map(len, next_data.values())) <= 131072
        )
        self._check_render_size(self.definitions.values(), next_data)
        if next_data == self.data:
            return
        old, self.data = self.data, next_data.copy()
        self.revision += 1
        for key, widgets in self.outputs.items():
            if old.get(key) != self.data[key]:
                for widget in widgets:
                    widget.setText(self.data[key])
                    widget.setAccessibleName(widget.property('studioLabel') or self.data[key])

    def _structure(self, updates):
        # A complete frame commits atomically. Dropping a child from the root removes it.
        pending = {}
        for node in updates:
            _require(isinstance(node, dict) and _string(node.get('id')) and node['id'] not in pending)
            ident = node['id']
            kind = node.get('component')
            _require(kind == 'Column' if ident == 'root' else kind in ('Text', 'Divider'))
            if ident in self.definitions:
                _require(self.definitions[ident]['component'] == kind)
            pending[ident] = node
        candidate = {**self.definitions, **pending}
        children = candidate['root'].get('children')
        _require(isinstance(children, list) and len(children) <= 256 and all(_string(i) and i in candidate and i != 'root' for i in children))
        _require(set(pending) <= {'root', *children})
        frame = [candidate[k] for k in ['root', *children]]
        spec = dict(surfaceId=self.id, catalogId=CATALOG, components=frame, dataModel=self.data)
        nodes = _validate(spec, {}, {})
        self._check_render_size(frame, self.data)
        if nodes == self.definitions:
            return
        layout = box(self.root)
        old = self.definitions
        self.outputs.clear()
        for key in old.keys() - nodes.keys():
            widget = self.controls.pop(key)
            layout.removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        for index, key in enumerate(children):
            node = nodes[key]
            widget = self.controls.get(key)
            if widget is None:
                widget = self.controls[key] = self.make(node)
            elif node['component'] == 'Divider':
                widget.setFrameShape(QFrame.Shape.VLine if node.get('axis') == 'vertical' else QFrame.Shape.HLine)
            elif node != old[key]:
                widget.setObjectName('section' if node.get('variant') == 'body' else 'muted')
                widget.style().polish(widget)
                self.bind(node, widget)
            elif isinstance(node['text'], dict):
                self.outputs.setdefault(_path(node['text'], self.data), []).append(widget)
            if layout.indexOf(widget) != index:
                layout.insertWidget(index, widget)
        self.definitions = deepcopy(nodes)
        self.revision += 1
