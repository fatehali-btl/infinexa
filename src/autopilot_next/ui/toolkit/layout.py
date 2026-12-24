"""Describe a surface in code and mount it."""

from autopilot_next.ui.toolkit.renderer import Surface
from autopilot_next.ui.toolkit.surface_rules import CATALOG, LOCAL, _require


class Layout:
    """Build a serializable single-surface message. Qt objects stay out of the payload."""

    def __init__(self, name):
        self.name = name
        self.nodes = []
        self.slots = {}
        self.handlers = {}
        self.data = {}

    def add(self, kind, key=None, **props):
        ident = key or 'node' + str(len(self.nodes))
        self.nodes.append(dict(component=kind, id=ident, **props))
        return ident

    def native(self, key, control):
        self.slots[key] = control
        return self.add('Native', key, **{'@catalogId': LOCAL})

    def space(self):
        return self.add('Space', **{'@catalogId': LOCAL})

    def row(self, *items):
        return self.add('Row', children=list(items))

    def column(self, *items):
        return self.add('Column', children=list(items))

    def card(self, item):
        return self.add('Card', child=item)

    def text(self, key, text='', heading=False):
        self.data[key] = text
        return self.add('Text', key, text={'@path': '/' + key}, variant='body' if heading else 'caption')

    def command(self, key, title, fn, primary=False, *, context=()):
        self.handlers[key] = fn
        bindings = {name: {'@path': '/' + name} for name in context}
        return self.add(
            'Button',
            key,
            child=self.text(key + 'Label', title),
            variant='primary' if primary else 'default',
            action=dict(event=dict(name=key, context=bindings)),
        )

    def checkbox(self, key, label, checked=False):
        self.data[key] = checked
        return self.add('CheckBox', key, label=label, value={'@path': '/' + key})

    def field(self, key, label, value='', placeholder=''):
        self.data[key] = value
        return self.add('TextField', key, label=label, placeholder=placeholder, value={'@path': '/' + key})

    def search(self, key, label, placeholder=None):
        return self.field(key, label, placeholder=placeholder or label)

    def choices(self, key, label, options):
        _require(bool(options))
        self.data[key] = [options[0]]
        return self.add(
            'ChoicePicker',
            key,
            label=label,
            variant='mutuallyExclusive',
            options=[dict(label=x, value=x) for x in options],
            value={'@path': '/' + key},
        )

    def mount(self, root):
        if root != self.nodes[-1]['id'] or self.nodes[-1]['component'] not in ('Row', 'Column', 'Card'):
            raise ValueError('The root must be the final container.')
        self.nodes[-1]['id'] = 'root'
        message = dict(
            version='1.0',
            createSurface=dict(surfaceId=self.name, catalogId=CATALOG, components=self.nodes, dataModel=self.data),
        )
        return Surface(message, slots=self.slots, handlers=self.handlers, compact=True)
