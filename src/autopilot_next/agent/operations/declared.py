"""Carries out the actions that extensions declare. An extension is data: nothing in it is executed as code.

There are four kinds of action, and each can do only what is written here: call the hosts it was allowed to call, read a
repository, read tables and write new ones, or call one tool of an MCP server.
"""

import base64
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from autopilot_next.agent.operations.files import incoming
from autopilot_next.agent.operations.workbooks import process
from autopilot_next.agent.task import Task
from autopilot_next.domain.capabilities import Capability, Risk
from autopilot_next.extensions.mcp import mark
from autopilot_next.kernel import mcp
from autopilot_next.kernel.network import NoRedirect
from autopilot_next.kernel.redaction import clean

PLACE = re.compile(r'\{\{(?:(setting|secret):)?([a-z][A-Za-z0-9_]{0,39})\}\}')
_LARGEST_ANSWER = 1_000_000


def run(capability: Capability, task: Task, a: dict, dry: bool) -> None:
    action = capability.action or {}
    match action['kind']:
        case 'http':
            _http(capability, action, task, a, dry)
        case 'mcp':
            _mcp(capability, action, task, a, dry)
        case 'git':
            _git(action, task, a)
        case 'table':
            _table(action, task, a, dry)
        case kind:
            raise ValueError(f'Actions of the kind {kind} are not supported.')


def _fill(value: Any, a: dict, settings: dict, secret, *, address: bool = False) -> Any:
    """Put settings into a declared value. In an address they are escaped, so they cannot reach another path or host."""
    if isinstance(value, dict):
        return {k: _fill(v, a, settings, secret) for k, v in value.items()}
    if isinstance(value, list):
        return [_fill(v, a, settings, secret) for v in value]
    if not isinstance(value, str):
        return value

    def one(match: re.Match[str]) -> Any:
        kind, name = match[1], match[2]
        if kind == 'secret':
            return secret(name)
        if kind == 'setting':
            return str(settings.get(name, '')).rstrip('/')
        return quote(str(a.get(name, '')), safe='') if address else a.get(name, '')

    whole = PLACE.fullmatch(value)
    if whole and not address:
        return one(whole)  # Keeps numbers and yes or no as they are.
    return PLACE.sub(lambda m: str(one(m)), value)


def pick(body: Any, path: str) -> Any:
    for part in path.split('.'):
        if isinstance(body, dict):
            body = body.get(part)
        elif isinstance(body, list) and part.isdigit() and int(part) < len(body):
            body = body[int(part)]
        else:
            return None
    return body


def _http(capability: Capability, action: dict, task: Task, a: dict, dry: bool) -> None:
    settings = action.get('settings', {})
    extension = capability.extension

    def secret(name: str) -> str:
        value = task.secrets(extension, name) if task.secrets else ''
        if not value:
            raise ValueError(f'{capability.title}: enter the key “{name}” under Extensions first.')
        return value

    url = _fill(action['url'], a, settings, secret, address=True)
    place = _allowed(capability, action, url)
    method = action.get('method', 'GET')
    if dry:
        task.log(f'Would send {method} to {place.scheme}://{place.netloc}{place.path}')
        return
    headers = {'Accept': 'application/json', 'User-Agent': 'AutoPilotStudioNext'} | _fill(action.get('headers', {}), a, settings, secret)
    if action.get('auth'):
        key = secret(action['secret'])
        headers['Authorization'] = f'Bearer {key}' if action['auth'] == 'bearer' else f'Basic {base64.b64encode(key.encode()).decode()}'
    data = None
    if 'body' in action:
        data = json.dumps(_fill(action['body'], a, settings, secret), ensure_ascii=False).encode()
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(url, data, headers, method=method)  # noqa: S310  The scheme was checked above.
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=max(1, min(60, task.deadline - time.monotonic()))) as answer:
            sent = answer.read(_LARGEST_ANSWER + 1)
    except urllib.error.HTTPError as error:
        text = clean(error.read(500).decode(errors='replace'))
        raise RuntimeError(f'{place.hostname} answered with status {error.code}. {text}') from None
    except TimeoutError as error:
        if capability.risk is Risk.READ:
            raise RuntimeError(f'{place.hostname} did not answer in time.') from error
        raise ValueError(f'{place.hostname} did not answer in time. Look there first, because it may have taken effect.') from error
    if len(sent) > _LARGEST_ANSWER:
        raise ValueError(f'{place.hostname} sent more than 1 MB.')
    try:
        body = json.loads(sent) if sent.strip() else None
    except ValueError:
        body = None
    task.data.update({name: pick(body, path) for name, path in action.get('outputs', {}).items()})
    shown = ', '.join(f'{k}: {v}' for k, v in task.data.items() if v is not None)
    task.log(clean(f'{capability.title}: done. {shown}'.strip()))


def _mcp(capability: Capability, action: dict, task: Task, a: dict, dry: bool) -> None:
    settings = action.get('settings', {})

    def secret(name: str) -> str:
        value = task.secrets(capability.extension, name) if task.secrets else ''
        if not value:
            raise ValueError(f'{capability.title}: enter the key “{name}” under Extensions first.')
        return value

    url = str(_fill(action['url'], {}, settings, secret, address=True))
    place = _allowed(capability, action, url)
    arguments = {}
    for name, fills in action.get('fills', {}).items():
        kind, _, argument = fills.partition(':')
        value = str(a.get(name, '')).strip()
        if value:
            arguments[argument] = _typed(kind, value, argument)
    if dry:
        task.log(f'Would run the tool {action["tool"]} at {place.scheme}://{place.netloc}')
        return
    client = mcp.Client(url, secret(action['secret']) if action.get('auth') else '', max(1, min(60, task.deadline - time.monotonic())))
    tool = next((t for t in client.tools() if t['name'] == action['tool']), None)
    if tool is None or mark(tool) != action['pin']:
        raise ValueError(f'{capability.title}: the server has changed this tool since you agreed to it. Connect the server again under Extensions.')
    task.check()
    answer = client.call(action['tool'], arguments)
    task.data['result'] = answer[:4000]
    task.log(clean(f'{capability.title}: done. {answer[:1000]}'.strip()))


def _typed(kind: str, value: str, argument: str) -> Any:
    try:
        if kind == 'integer':
            return int(value)
        if kind == 'number':
            return float(value)
    except ValueError:
        raise ValueError(f'{argument}: “{value}” is not a number.') from None
    if kind == 'boolean':
        if value.lower() not in ('yes', 'no', 'true', 'false'):
            raise ValueError(f'{argument}: write yes or no.')
        return value.lower() in ('yes', 'true')
    return value


def _allowed(capability: Capability, action: dict, url: str):
    """Only the hosts of the extension and the addresses in its settings are reached."""
    place = urlsplit(url)
    own = {urlsplit(str(action.get('settings', {}).get(n, ''))).netloc for n in action.get('addresses', [])}
    local = place.hostname in ('127.0.0.1', 'localhost')
    if not place.netloc or place.netloc not in set(action['hosts']) | own or not (place.scheme == 'https' or (place.scheme == 'http' and local)):
        raise ValueError(f'{capability.title} may not call {place.netloc or "an empty address"}. Check the settings of the extension.')
    return place


def _git(action: dict, task: Task, a: dict) -> None:
    args = []
    for arg in action['args']:
        value = str(_fill(arg, a, {}, None))
        if value.startswith('-') and not arg.startswith('-'):
            raise ValueError('A setting for Git may not start with “-”.')
        args.append(value)
    text = task.git(*args)
    for name, how in action.get('outputs', {}).items():
        if how == 'number':
            task.data[name] = int(text) if text.strip().isdigit() else 0
        elif how == 'lines':
            task.data[name] = len(text.splitlines())
        else:
            task.data[name] = text[:4000]
    task.log(text or 'Nothing found')


def _table(action: dict, task: Task, a: dict, dry: bool) -> None:
    if task.files is None:
        task.log('The files are known only when the automation runs.')
        return
    task.output = []
    totals: dict[str, int] = {'rows': 0, 'removed': 0, 'files': 0}
    target = Path(a['folder'])
    for path in incoming(task):
        task.check()
        steps = [_fill(op, a, {}, None) for op in action['ops']]
        made, counts = process(path, steps, target, dry)
        task.output += made
        for name, n in counts.items():
            totals[name] = totals.get(name, 0) + n
        task.log(f'{path.name}: {counts["rows"]} rows kept, {counts["removed"]} removed, {len(made)} files written')
    task.data.update(totals)
