"""The settings a script asks its user for, such as a folder or a size.

A script tool can carry its own small form. Every value reaches the script as text in an environment
variable, never as code or an argument, so no value can change what runs.
"""

import re
from pathlib import Path

KINDS = ('text', 'number', 'folder', 'file', 'choice', 'yes or no')
PATHS = ('folder', 'file')
LIMIT = 12
NUMBER = re.compile(r'-?[0-9]{1,15}(?:[.][0-9]{1,9})?')
_SECRET = re.compile(r'(?i)pass(?:word|phrase|code)|secret|token|credential|api[ _-]?key')


def variable(item):
    return 'INPUT_' + item['name'].upper()


def options(item):
    """The answers to choose from, or an empty list for a free answer."""
    return list(item['options']) if item['kind'] == 'choice' else ['yes', 'no'] if item['kind'] == 'yes or no' else []


def missing(item):
    """Text may stay empty. Everything else needs an answer before the script can run."""
    return item['kind'] != 'text' and not item['value'].strip()


def check_shape(inputs):
    """Check the form itself. Raises ValueError with a sentence for the user or the assistant."""
    if not isinstance(inputs, list) or len(inputs) > LIMIT:
        raise ValueError(f'Use a list of up to {LIMIT} inputs.')
    seen = set()
    for item in inputs:
        if (
            not isinstance(item, dict)
            or not {'name', 'label', 'kind', 'value'} <= item.keys() <= {'name', 'label', 'kind', 'value', 'options'}
            or not all(isinstance(item[k], str) for k in ('name', 'label', 'kind', 'value'))
        ):
            raise ValueError('Each input needs a name, label, kind and value.')
        if not re.fullmatch('[a-z][a-z0-9_]{0,29}', item['name']) or item['name'] in seen:
            raise ValueError('Use a different short lower-case name for each input, for example minimum_mb.')
        seen.add(item['name'])
        if not item['label'].strip() or len(item['label']) > 60 or not item['label'].isprintable():
            raise ValueError('Give each input a plain label up to 60 characters.')
        if _SECRET.search(item['name'] + ' ' + item['label']):
            raise ValueError('A form cannot ask for a password or key, because its values are saved as plain text.')
        if item['kind'] not in KINDS:
            raise ValueError('Use one of these input kinds: ' + ', '.join(KINDS) + '.')
        if ('options' in item) != (item['kind'] == 'choice'):
            raise ValueError('Give options to a choice, and only to a choice.')
        if item['kind'] == 'choice':
            values = item['options']
            if (
                not isinstance(values, list)
                or not 2 <= len(values) <= 20
                or len(set(map(str, values))) != len(values)
                or any(not isinstance(v, str) or not v.strip() or len(v) > 90 or not v.isprintable() for v in values)
            ):
                raise ValueError('Offer 2 to 20 different plain-text options.')


def check_value(item):
    """Check an answer that is filled in."""
    label, value = item['label'], item['value']
    if len(value) > 2000 or '\x00' in value:
        raise ValueError(f'{label}: use up to 2,000 characters.')
    if missing(item) or not value:
        return
    if item['kind'] == 'number' and not NUMBER.fullmatch(value):
        raise ValueError(f'{label}: enter a number, for example 10 or 2.5.')
    if options(item) and value not in options(item):
        raise ValueError(f'{label}: choose one of the listed options.')
    if item['kind'] in PATHS and not Path(value).is_absolute():
        raise ValueError(f'{label}: choose a {item["kind"]}.')


def check(inputs, check_resources):
    """Check a form that is ready to run."""
    check_shape(inputs)
    for item in inputs:
        check_value(item)
        if missing(item):
            raise ValueError(f'{item["label"]}: enter a value.')
        if check_resources and item['kind'] in PATHS:
            path = Path(item['value'])
            if not (path.is_dir() if item['kind'] == 'folder' else path.is_file()):
                raise ValueError(f'{item["label"]}: choose an existing {item["kind"]}.')


def paths(action):
    """The folders and files that the user chose in the form."""
    return [Path(item['value']) for item in action.get('inputs', []) if item['kind'] in PATHS]


def environment(inputs):
    return {variable(item): item['value'] for item in inputs}


def summary(inputs):
    return ', '.join(f'{item["label"]}: {item["value"] or "-"}' for item in inputs)


def proposed(value):
    """Read the form written by the assistant. It cannot choose a local folder or file."""
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError('Write inputs as a list of objects.')
    result = []
    for written in value:
        item = {k: v for k, v in written.items() if v is not None}
        given = item.get('value', '')
        if type(given) is bool:
            given = 'yes' if given else 'no'
        item['value'] = str(given) if type(given) in (int, float) else given
        result.append(item)
    check_shape(result)
    for item in result:
        check_value(item)
        if item['kind'] in PATHS and item['value']:
            raise ValueError(f'Leave the value of {item["name"]} empty. The user chooses it.')
    return result


def merged(current, proposal):
    """Keep what the user entered when the assistant revises the form and leaves a value empty."""
    kept = {(item['name'], item['kind']): item['value'] for item in current}
    result = []
    for item in proposal:
        value = item['value'] or kept.get((item['name'], item['kind']), '')
        if options(item) and value not in options(item):
            value = ''
        result.append(dict(item, value=value))
    return result


def described(inputs):
    """The form as the assistant sees it, without the values."""
    return [{k: v for k, v in item.items() if k != 'value'} for item in inputs]
