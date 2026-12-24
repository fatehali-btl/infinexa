"""Limits and checks for A2UI messages. Nothing is mounted before it passes."""

import re
from datetime import datetime

from PySide6.QtWidgets import QWidget

CATALOG = 'https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json'


LOCAL = 'urn:autopilot-studio:catalog:1'


def _require(condition):
    if not condition:
        raise ValueError('Invalid or unsupported Studio surface message.')


def _string(value):
    return isinstance(value, str) and len(value) <= 65536 and not re.search(r'[\x00\ud800-\udfff\u202a-\u202e\u2066-\u2069]', value)


def _options(options):
    _require(isinstance(options, list) and 1 <= len(options) <= 4096)
    values = set()
    for option in options:
        _require(
            isinstance(option, dict) and option.keys() == {'label', 'value'} and all(_string(v) for v in option.values()) and option['value'] not in values
        )
        values.add(option['value'])
    return values


def moment(value, date, time):
    """Read ISO text such as 2026-05-01T09:30, 2026-05-01 or 09:30. None when it does not fit."""
    form = {(True, True): '%Y-%m-%dT%H:%M', (True, False): '%Y-%m-%d', (False, True): '%H:%M'}.get((date, time))
    if form is None:
        return None
    try:
        return datetime.strptime(value, form)
    except (TypeError, ValueError):
        return None


def _path(binding, data):
    _require(isinstance(binding, dict) and binding.keys() == {'@path'})
    path = binding['@path']
    _require(_string(path) and path.startswith('/') and path[1:] in data and '/' not in path[1:])
    return path[1:]


def _validate(spec, slots, handlers):
    """Check the complete local subset before moving native widgets into a layout."""
    _require(
        isinstance(spec, dict)
        and spec.keys() == {'surfaceId', 'catalogId', 'components', 'dataModel'}
        and spec['catalogId'] == CATALOG
        and _string(spec['surfaceId'])
        and spec['surfaceId']
    )
    components, data = spec['components'], spec['dataModel']
    _require(isinstance(components, list) and 1 <= len(components) <= 4096 and isinstance(data, dict))
    _require(len(data) <= 4096 and all(_string(k) and k and '/' not in k and '~' not in k for k in data))
    nodes = {}
    for c in components:
        _require(isinstance(c, dict) and _string(c.get('id')) and c['id'].isidentifier() and c['id'] not in nodes)
        nodes[c['id']] = c
    remaining = nodes.copy()
    fields = set()

    def visit(ident, depth=0):
        _require(depth < 48 and _string(ident) and ident in remaining)
        node = remaining.pop(ident)
        kind = node.get('component')
        props = node.keys() - {'id', 'component'}
        if kind in ('Native', 'Space'):
            _require(props == {'@catalogId'} and node['@catalogId'] == LOCAL)
            _require(kind == 'Space' or isinstance(slots.get(ident), QWidget))
        elif kind in ('Row', 'Column'):
            _require(props == {'children'} and isinstance(node['children'], list))
            for child in node['children']:
                visit(child, depth + 1)
        elif kind == 'Card':
            _require(props == {'child'})
            visit(node['child'], depth + 1)
        elif kind == 'Button':
            _require(props == {'action', 'variant', 'child'} and node['variant'] in ('primary', 'default'))
            action = node['action']
            _require(isinstance(action, dict) and action.keys() == {'event'})
            event = action['event']
            _require(
                isinstance(event, dict)
                and event.keys() == {'name', 'context'}
                and _string(event['name'])
                and callable(handlers.get(event['name']))
                and isinstance(event['context'], dict)
            )
            for binding in event['context'].values():
                _path(binding, data)
            visit(node['child'], depth + 1)
            _require(nodes[node['child']]['component'] == 'Text')
        elif kind == 'Divider':
            _require(props <= {'axis'} and node.get('axis', 'horizontal') in ('horizontal', 'vertical'))
        elif kind == 'Text':
            _require('text' in props and props <= {'text', 'variant', '@accessibility'} and node.get('variant', 'body') in ('body', 'caption'))
            access = node.get('@accessibility', {})
            _require(isinstance(access, dict) and access.keys() <= {'label', 'description'} and all(_string(v) and v.strip() for v in access.values()))
            value = node['text']
            _require(_string(value) or _string(data[_path(value, data)]))
        elif kind in ('TextField', 'ChoicePicker', 'CheckBox', 'DateTimeInput'):
            _require({'value', 'label'} <= props and _string(node['label']))
            key = _path(node['value'], data)
            _require(key not in fields)
            fields.add(key)
            value = data[key]
            extra = props - {'value', 'label'}
            if kind == 'ChoicePicker':
                _require(
                    extra == {'options', 'variant'}
                    and node['variant'] == 'mutuallyExclusive'
                    and isinstance(value, list)
                    and len(value) == 1
                    and _string(value[0])
                    and value[0] in _options(node['options'])
                )
            elif kind == 'CheckBox':
                _require(not extra and type(value) is bool)
            elif kind == 'DateTimeInput':
                _require(
                    extra == {'enableDate', 'enableTime'}
                    and all(type(node[k]) is bool for k in extra)
                    and moment(value, node['enableDate'], node['enableTime'])
                )
            else:
                _require(extra <= {'placeholder'} and _string(node.get('placeholder', '')) and _string(value) and len(value.encode('utf-16-le')) <= 65534)
        else:
            raise ValueError('Unsupported A2UI component.')

    visit('root')
    _require(not remaining)
    return nodes
