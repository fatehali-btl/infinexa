"""The tools of an MCP server, described as an extension, so that they are agreed to, approved, switched off and removed
like every other one.

What a server says about its own tools is not believed: every tool counts as sending to another service. Each description
keeps a mark of the tool as it was agreed to, and a tool that has changed since is not called.
"""

import json
import re
from typing import Any
from urllib.parse import urlsplit

from autopilot_next.extensions.manifest import BadPackage
from autopilot_next.kernel import mcp
from autopilot_next.kernel.encoding import digest, encode

_NAME = re.compile(r'[a-z][A-Za-z0-9_]{0,39}')
_MOST = 40


def mark(tool: dict[str, Any]) -> str:
    """Changes when the tool does: its name, what it says it does and what it takes."""
    return digest(encode({k: tool.get(k) for k in ('name', 'description', 'inputSchema')}))


def _slug(text: str, taken: set[str], fallback: str) -> str:
    made = re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')[:36]
    if not made or not made[0].isalpha():
        made = f'{fallback}_{made}'.rstrip('_')[:36]
    found, n = made, 2
    while found in taken:
        found, n = f'{made}_{n}', n + 1
    taken.add(found)
    return found


def _plain(value: object, most: int) -> str:
    return ' '.join(str(value or '').replace('{', '(').replace('}', ')').split())[:most]


def _parameters(tool: dict[str, Any]) -> tuple[list[dict], dict[str, str]] | None:
    """The settings of a step and which argument each one fills. None when the tool needs something that a form cannot give."""
    schema = tool.get('inputSchema') or {}
    properties, required = schema.get('properties') or {}, set(schema.get('required') or [])
    found: list[dict] = []
    fills: dict[str, str] = {}
    taken: set[str] = set()
    for argument, spec in properties.items():
        kind = spec.get('type') if isinstance(spec, dict) else None
        # A tool that wants arguments repeated in headers is left out rather than called wrongly.
        if isinstance(spec, dict) and 'x-mcp-header' in spec:
            return None
        if kind not in ('string', 'number', 'integer', 'boolean') or len(found) >= 20:
            if argument in required:
                return None
            continue
        name = argument if _NAME.fullmatch(argument) and argument not in taken else _slug(argument, taken, 'p')
        taken.add(name)
        entry: dict[str, Any] = {'name': name, 'label': _plain(spec.get('title') or argument, 80), 'required': argument in required}
        options = [str(o) for o in spec.get('enum') or []]
        if kind == 'boolean':
            entry['label'] = f'{entry["label"]} (yes or no)'[:80]
        elif options and len(options) <= 100 and argument in required:
            entry |= {'kind': 'choice', 'options': options, 'default': options[0]}
        found.append(entry)
        fills[name] = f'{kind}:{argument}'
    return found, fills


def describe(name: str, address: str, key: str = '') -> tuple[str, list[str]]:
    """The description of the server's tools as the text of an extension, and the tools that had to be left out."""
    name, address = _plain(name, 60), address.strip()
    place = urlsplit(address)
    local = place.hostname in ('127.0.0.1', 'localhost')
    if not name:
        raise BadPackage('Give the connection a name.')
    if not place.hostname or place.username or place.fragment or not (place.scheme == 'https' or (local and place.scheme == 'http')):
        raise BadPackage('Use an address that starts with https://. http:// is possible only for a server on this computer.')
    try:
        tools = mcp.Client(address, key).tools()
    except (OSError, mcp.McpError) as error:
        raise BadPackage(f'The server could not be asked for its tools. {error}') from None
    capabilities: list[dict] = []
    left: list[str] = []
    taken: set[str] = set()
    for tool in tools:
        made = _parameters(tool)
        if made is None or len(capabilities) >= _MOST:
            left.append(_plain(tool['name'], 80))
            continue
        params, fills = made
        title = _plain(tool.get('title') or tool['name'], 60)
        summary = _plain(tool.get('description'), 300) or f'The tool {title} of {name}.'
        capabilities.append({
            'id': _slug(tool['name'], taken, 't'), 'title': title, 'category': name[:40], 'summary': summary, 'risk': 'Sends to other services',
            'params': params, 'outputs': [{'name': 'result', 'label': 'Answer'}], 'words': ' '.join(re.findall(r'[a-z]+', f'{name} {title}'.lower()))[:300],
            'action': {'kind': 'mcp', 'url': '{{setting:server}}', 'tool': tool['name'], 'fills': fills, 'pin': mark(tool),
                       'auth': 'bearer' if key else ''},
        })  # fmt: skip
    if not capabilities:
        raise BadPackage('This server has no tool that can be used here.')
    settings = [{'name': 'server', 'label': 'Address of the server', 'kind': 'address', 'default': address}]
    if key:
        settings.append({'name': 'key', 'label': 'Access key', 'kind': 'secret'})
    ident = 'mcp.' + (re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')[:60] or 'server')
    if not ident[4].isalpha():
        ident = 'mcp.s-' + ident[4:]
    body = {
        'format': 'autopilot-extension/1', 'id': ident, 'name': name, 'publisher': place.netloc, 'version': '1.0.0', 'api': 1,
        'description': f'The tools of the MCP server at {place.netloc}. The server decides what each tool really does.',
        'settings': settings, 'capabilities': capabilities,
    }  # fmt: skip
    return json.dumps(body, ensure_ascii=False, indent=1), left
