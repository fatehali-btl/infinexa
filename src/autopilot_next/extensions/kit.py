"""Tools for people who make extensions:

python -m autopilot_next --extensions new FOLDER          a first extension to change
python -m autopilot_next --extensions openapi FILE FOLDER an extension from an OpenAPI 3 description
python -m autopilot_next --extensions check FOLDER        whether it is valid, and what it will ask permission for
python -m autopilot_next --extensions pack FOLDER         a package to install
"""

import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from autopilot_next.extensions import manifest
from autopilot_next.extensions.manifest import BadPackage
from autopilot_next.extensions.registry import pack


def _starter(name: str) -> dict[str, Any]:
    ident = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'mine'
    return {
        'format': 'autopilot-extension/1', 'id': f'example.{ident}', 'name': name, 'description': 'What it is for, in one or two sentences.',
        'publisher': 'Your name', 'version': '1.0.0', 'api': manifest.API, 'hosts': ['api.example.com'],
        'settings': [{'name': 'key', 'label': 'Access key', 'kind': 'secret'}],
        'capabilities': [
            {
                'id': 'get_item', 'title': 'Get an item', 'summary': 'Read one item.', 'risk': 'Read only', 'verbs': 'get read show', 'objects': 'item items',
                'repeatable': True, 'params': [{'name': 'number', 'label': 'Number', 'required': True}], 'outputs': [{'name': 'state', 'label': 'State'}],
                'action': {'kind': 'http', 'url': 'https://api.example.com/items/{{number}}', 'auth': 'bearer', 'outputs': {'state': 'state'}},
            }
        ],
    }  # fmt: skip


def from_openapi(spec: dict[str, Any]) -> dict[str, Any]:
    """Capabilities for the operations of an OpenAPI 3 description. What cannot be expressed is left out and named."""
    if not str(spec.get('openapi', '')).startswith('3.'):
        raise BadPackage('Only OpenAPI 3 descriptions in JSON can be read.')
    server = urlsplit(str((spec.get('servers') or [{}])[0].get('url', '')))
    if server.scheme != 'https' or not server.netloc or '{' in server.netloc:
        raise BadPackage('The description needs a server with a fixed address that starts with https://.')
    title = str(spec.get('info', {}).get('title', 'My API'))[:60]
    made = _starter(title) | {'description': str(spec.get('info', {}).get('description') or title)[:1000], 'hosts': [server.netloc], 'capabilities': []}
    schemes = [s for s in spec.get('components', {}).get('securitySchemes', {}).values() if s.get('type') == 'http' and s.get('scheme') in ('bearer', 'basic')]
    if not schemes:
        made['settings'] = []
    skipped = []
    for path, item in spec.get('paths', {}).items():
        for method, op in item.items():
            if method not in ('get', 'post', 'put', 'patch', 'delete'):
                continue
            name = _identifier(str(op.get('operationId') or f'{method}_{path}'))
            params, url, query = [], f'https://{server.netloc}{server.path.rstrip("/")}{path}', []
            good = True
            for p in [*item.get('parameters', []), *op.get('parameters', [])]:
                made_param = _param(spec, p.get('name', ''), p.get('schema', {}), bool(p.get('required')), p.get('description'))
                if '$ref' in p or made_param is None or p.get('in') not in ('path', 'query'):
                    good = good and not p.get('required', '$ref' in p)
                    continue
                params.append(made_param)
                if p['in'] == 'path':
                    url = url.replace('{' + p['name'] + '}', '{{' + made_param['name'] + '}}')
                elif p.get('required'):
                    query.append(f'{p["name"]}={{{{{made_param["name"]}}}}}')
                else:
                    params.pop()  # An empty optional filter would change the question, so it is left out.
            body = _body(spec, op)
            action: dict[str, Any] = {'kind': 'http', 'method': method.upper(), 'url': url + ('?' + '&'.join(query) if query else '')}
            if schemes:
                action['auth'] = schemes[0]['scheme']
            if body is None:
                good = False
            elif body:
                known = {p['name'] for p in params}
                fields = [f for f in body if f[1]['name'] not in known]
                params += [f for _, f in fields]
                action['body'] = {n: f'{{{{{f["name"]}}}}}' for n, f in fields}
            if not good or re.search(r'(?<!\{)\{(?!\{)', url) or not re.fullmatch(r'[a-z][a-z0-9_]*', name):
                skipped.append(f'{method.upper()} {path}')
                continue
            words = ' '.join(re.findall(r'[a-z]{2,}', name.replace('_', ' ')))
            first, _, rest = words.partition(' ')
            made['capabilities'].append(
                {
                    'id': name, 'title': str(op.get('summary') or words.capitalize())[:60],
                    'summary': str(op.get('description') or op.get('summary') or words)[:300],
                    'risk': 'Read only' if method == 'get' else 'Sends to other services', 'verbs': first, 'objects': rest[:200], 'params': params[:20],
                    'repeatable': method == 'get', 'action': action,
                }
            )  # fmt: skip
    if not made['capabilities']:
        raise BadPackage('No operation of this description can be used.')
    made['capabilities'] = made['capabilities'][:40]
    for name in skipped:
        print(f'Left out: {name}', file=sys.stderr)
    return made


def _identifier(text: str) -> str:
    parted = re.sub(r'([a-z])([A-Z])', r'\1_\2', text).lower()
    return re.sub(r'[^a-z0-9]+', '_', parted).strip('_')[:40]


def _resolved(spec: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    ref = str(schema.get('$ref', ''))
    if not ref.startswith('#/'):
        return schema
    found: Any = spec
    for part in ref[2:].split('/'):
        found = found.get(part, {}) if isinstance(found, dict) else {}
    return found


def _param(spec: dict[str, Any], name: str, schema: dict[str, Any], required: bool, text: str | None) -> dict[str, Any] | None:
    schema = _resolved(spec, schema)
    safe = re.sub(r'\W', '_', name)
    safe = safe[:1].lower() + safe[1:40]
    if not re.fullmatch(r'[a-z][A-Za-z0-9_]*', safe):
        return None
    kinds = {'string': 'text', 'integer': 'number', 'boolean': 'flag'}
    kind = 'choice' if schema.get('enum') else kinds.get(str(schema.get('type')))
    if kind is None:
        return None
    label = str(text or name).strip().splitlines()[0][:80]
    made: dict[str, Any] = {'name': safe, 'label': label, 'kind': kind, 'required': required and kind != 'flag'}
    if kind == 'choice':
        made |= {'options': [str(o) for o in schema['enum']], 'default': str(schema['enum'][0])}
    elif kind == 'number':
        made['default'] = 0
    elif kind == 'flag':
        made['default'] = False
    return made


def _body(spec: dict[str, Any], op: dict[str, Any]) -> list[tuple[str, dict[str, Any]]] | None:
    """The simple fields of a JSON body. None when a required one is not simple."""
    content = _resolved(spec, op.get('requestBody', {})).get('content', {})
    if not content:
        return []
    schema = _resolved(spec, content.get('application/json', {}).get('schema', {}))
    if schema.get('type') != 'object':
        return None
    found = []
    for name, field in schema.get('properties', {}).items():
        needed = name in schema.get('required', [])
        made = _param(spec, name, field, needed, _resolved(spec, field).get('description'))
        if made is None and needed:
            return None
        if made and needed:
            found.append((name, made))
    return found


def _write(folder: Path, body: dict[str, Any]) -> None:
    if (folder / 'extension.json').exists():
        raise BadPackage(f'{folder} already contains an extension.')
    text = json.dumps(body, indent=2, ensure_ascii=False) + '\n'
    manifest.read(text)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'extension.json').write_text(text, encoding='utf-8')
    (folder / 'README.md').write_text(f'# {body["name"]}\n\n{body["description"]}\n', encoding='utf-8')


def main(args: list[str]) -> int:
    try:
        match args:
            case ['new', folder]:
                _write(Path(folder), _starter(Path(folder).name))
                print(f'Made {folder}/extension.json')
            case ['openapi', source, folder]:
                _write(Path(folder), from_openapi(json.loads(Path(source).read_text(encoding='utf-8'))))
                print(f'Made {folder}/extension.json')
            case ['check', folder]:
                made = manifest.read((Path(folder) / 'extension.json').read_text(encoding='utf-8'))
                print(f'{made.name} {made.version} is valid. It will ask for permission to:')
                print('\n'.join(f'- {p}' for p in manifest.permissions(made)))
            case ['pack', folder]:
                print(pack(Path(folder), Path.cwd()))
            case _:
                print(__doc__)
                return 2
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0
