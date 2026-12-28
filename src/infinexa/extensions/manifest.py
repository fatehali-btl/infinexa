"""What an extension may say about itself. It is data only. Everything that matters for safety is worked out here from
its actions, never taken from its own words."""

import re
import sys
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError, model_validator
from pydantic import Field as Entry

from infinexa import brand
from infinexa.domain.apps import App
from infinexa.domain.capabilities import SEVERITY, Capability, Output, Param, Risk
from infinexa.kernel.encoding import digest, encode

API = 1
FORMAT = 'infinexa-extension/1'
# Written up to version 0.4. The content is the same. The ids of our own samples also keep their first names, because saved apps contain them.
_EARLIER = 'autopilot-extension/1'
PLACE = re.compile(r'\{\{(?:(setting|secret):)?([a-z][A-Za-z0-9_]{0,39})\}\}')
_GIT = {'log', 'shortlog', 'rev-list', 'rev-parse', 'describe', 'status'}
_GIT_OPTIONS = re.compile(
    r'--(oneline|count|all|merges|no-merges|branches|abbrev-ref|short|porcelain|tags|always|summary|numbered|(since|until|format|max-count|author)=.*)|-n|-s|-\d{1,4}'
)
_WORDS = r'[a-z\u0900-\u097f\- ]*'


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class ParamSpec(_Strict):
    name: str = Entry(pattern=r'[a-z][A-Za-z0-9_]{0,39}')
    label: str = Entry(min_length=1, max_length=80)
    # Programs, applications and code are not possible, because an extension must not start anything.
    kind: Literal['text', 'long_text', 'folder', 'pattern', 'branch', 'number', 'flag', 'choice', 'url'] = 'text'
    default: str | int | bool = ''
    required: bool = False
    options: tuple[str, ...] = Entry(default=(), max_length=100)
    low: int = 0
    high: int = 1_000_000
    advanced: bool = False
    unit: str = Entry(default='', max_length=10)
    follows: tuple[str, ...] = Entry(default=(), max_length=5)


class OutputSpec(_Strict):
    name: str = Entry(pattern=r'[a-z][A-Za-z0-9_]{0,39}')
    label: str = Entry(min_length=1, max_length=80)
    kind: Literal['text', 'number', 'flag'] = 'text'
    unit: str = Entry(default='', max_length=10)


class HttpAction(_Strict):
    kind: Literal['http']
    method: Literal['GET', 'POST', 'PUT', 'PATCH', 'DELETE'] = 'GET'
    url: str = Entry(max_length=500)
    headers: dict[str, str] = Entry(default_factory=dict)
    body: Any = None
    # The name of a value and where it is in the answer, such as "key" or "fields.status.name".
    outputs: dict[str, str] = Entry(default_factory=dict)
    # How to sign in: "bearer" sends the key, "basic" sends a key of the form name:password.
    auth: Literal['', 'bearer', 'basic'] = ''


class GitAction(_Strict):
    kind: Literal['git']
    args: tuple[str, ...] = Entry(min_length=1, max_length=12)
    outputs: dict[str, Literal['text', 'number', 'lines']] = Entry(default_factory=dict)


class TableAction(_Strict):
    kind: Literal['table']
    ops: tuple[dict[str, str], ...] = Entry(min_length=1, max_length=6)


class McpAction(_Strict):
    kind: Literal['mcp']
    url: str = Entry(max_length=500)
    tool: str = Entry(min_length=1, max_length=128, pattern=r'[!-~]+')
    # The name of a parameter and what it fills: the type and the name of the argument, such as "integer:max-results".
    fills: dict[str, str] = Entry(default_factory=dict)
    # The mark of the tool as it was agreed to. A tool that changed is not called.
    pin: str = Entry(pattern=r'[0-9a-f]{64}')
    auth: Literal['', 'bearer'] = ''


class CapabilitySpec(_Strict):
    id: str = Entry(pattern=r'[a-z][a-z0-9_]{0,39}')
    version: int = Entry(default=1, ge=1)
    title: str = Entry(min_length=1, max_length=60)
    icon: str = Entry(default='grid', pattern=r'[a-z_]{1,30}')
    category: str = Entry(default='Extensions', max_length=40)
    summary: str = Entry(max_length=300)
    risk: Risk
    params: tuple[ParamSpec, ...] = Entry(default=(), max_length=20)
    outputs: tuple[OutputSpec, ...] = Entry(default=(), max_length=20)
    # The words by which a request asks for it.
    verbs: str = Entry(default='', max_length=200, pattern=_WORDS)
    objects: str = Entry(default='', max_length=200, pattern=_WORDS)
    words: str = Entry(default='', max_length=300, pattern=_WORDS)
    many: str = Entry(default='', max_length=40)
    repeatable: bool = False
    action: Annotated[HttpAction | GitAction | TableAction | McpAction, Entry(discriminator='kind')]


class Setting(_Strict):
    name: str = Entry(pattern=r'[a-z][A-Za-z0-9_]{0,39}')
    label: str = Entry(min_length=1, max_length=80)
    # A secret goes to the vault. An address decides which server is called.
    kind: Literal['text', 'address', 'secret']
    default: str = Entry(default='', max_length=300)
    required: bool = True
    help: str = Entry(default='', max_length=300)


class Manifest(_Strict):
    format: Annotated[Literal['infinexa-extension/1'], BeforeValidator(lambda f: FORMAT if f == _EARLIER else f)]
    id: str = Entry(pattern=r'[a-z][a-z0-9]*(\.[a-z][a-z0-9-]*){1,4}', max_length=80)
    name: str = Entry(min_length=1, max_length=60)
    description: str = Entry(max_length=1000)
    publisher: str = Entry(min_length=1, max_length=80)
    version: str = Entry(pattern=r'\d{1,4}\.\d{1,4}\.\d{1,4}')
    api: int = Entry(ge=1)
    platforms: tuple[Literal['win32', 'darwin', 'linux'], ...] = ('win32', 'darwin', 'linux')
    # Other extensions that must be there, with the lowest version.
    requires: dict[str, str] = Entry(default_factory=dict)
    # Hosts that its actions may call besides the addresses in its settings.
    hosts: tuple[str, ...] = Entry(default=(), max_length=10)
    settings: tuple[Setting, ...] = Entry(default=(), max_length=20)
    capabilities: tuple[CapabilitySpec, ...] = Entry(min_length=1, max_length=40)
    environment: Literal['host-interpreted'] = 'host-interpreted'
    # Ready applications that use its actions. Like every template they start without settings and without approval.
    templates: tuple[App, ...] = Entry(default=(), max_length=10)

    @model_validator(mode='after')
    def _fits(self) -> 'Manifest':
        wrong = [f'{c.id}: {text}' for c in self.capabilities for text in _wrong(self, c)]
        ids = [c.id for c in self.capabilities]
        if len(set(ids)) < len(ids):
            wrong.append('two capabilities have the same id')
        if bad := [h for h in self.hosts if not re.fullmatch(r'[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:\d{1,5})?', h)]:
            wrong.append(f'{bad[0]} is not the name of a host')
        own = {f'{self.id}/{c.id}' for c in self.capabilities}
        for t in self.templates:
            strange = [s.capability for s in t.steps if '/' in s.capability and s.capability not in own]
            wrong += [f'the template {t.name} uses {s}, which this extension does not have' for s in strange]
        if wrong:
            raise ValueError('; '.join(wrong[:6]))
        return self


def places(value: Any) -> list[tuple[str, str]]:
    if isinstance(value, dict):
        return [p for v in value.values() for p in places(v)]
    if isinstance(value, list | tuple):
        return [p for v in value for p in places(v)]
    return PLACE.findall(value) if isinstance(value, str) else []


def least_risk(action: HttpAction | GitAction | TableAction | McpAction) -> Risk:
    if isinstance(action, McpAction):
        return Risk.EXTERNAL  # Whatever the server says about its tool.
    if isinstance(action, HttpAction):
        return Risk.READ if action.method == 'GET' else Risk.EXTERNAL
    return Risk.FILES if isinstance(action, TableAction) else Risk.READ


def _wrong(m: Manifest, c: CapabilitySpec) -> list[str]:
    found = []
    params, settings = {p.name for p in c.params}, {s.name: s.kind for s in m.settings}
    action = c.action
    raw = action.model_dump()
    for kind, name in places(raw):
        if kind == '' and name not in params:
            found.append(f'uses {name}, which is not a parameter')
        if kind == 'setting' and settings.get(name) not in ('text', 'address'):
            found.append(f'uses the setting {name}, which is not declared')
        if kind == 'secret' and settings.get(name) != 'secret':
            found.append(f'uses the secret {name}, which is not declared')
    if SEVERITY.index(c.risk) > SEVERITY.index(least_risk(action)):
        found.append(f'says its risk is “{c.risk}”, but its action is “{least_risk(action)}”')
    outputs = {o.name for o in c.outputs}
    if isinstance(action, McpAction):
        start = PLACE.fullmatch(action.url)
        host = urlsplit(action.url)
        if start:
            if start[1] != 'setting' or settings.get(start[2]) != 'address':
                found.append('must use https:// or a setting of the kind address')
        elif host.scheme != 'https' or host.netloc not in m.hosts or PLACE.search(action.url):
            found.append(f'calls {host.netloc or "no host"}, which is not in hosts')
        if action.auth and 'secret' not in settings.values():
            found.append('signs in, but the extension has no secret')
        for name, fills in action.fills.items():
            if name not in params or fills.partition(':')[0] not in ('string', 'number', 'integer', 'boolean'):
                found.append(f'fills an argument from {name}, which is not possible')
        if outputs - {'result'}:
            found.append('has only the output “result”')
    elif isinstance(action, HttpAction):
        if any(kind == 'secret' for kind, _ in places(action.url)) or any(kind == 'secret' for kind, _ in places(action.body)):
            found.append('puts a secret into an address or a body. Use a header')
        start = PLACE.match(action.url)
        host = urlsplit(action.url)
        if start:
            if start[1] != 'setting' or settings.get(start[2]) != 'address' or action.url[start.end() : start.end() + 1] not in ('', '/', '?'):
                found.append('must start its address with https:// or with a setting of the kind address')
        elif host.scheme != 'https' or host.netloc not in m.hosts or PLACE.search(host.netloc):
            found.append(f'calls {host.netloc or "no host"}, which is not in hosts')
        if any(re.search(r'[\r\n]', k + v) for k, v in action.headers.items()):
            found.append('has a line break in a header')
        if action.auth and 'secret' not in settings.values():
            found.append('signs in, but the extension has no secret')
        if action.outputs.keys() - outputs:
            found.append('fills an output that it does not declare')
    elif isinstance(action, GitAction):
        if action.args[0] not in _GIT:
            found.append(f'uses git {action.args[0]}. Possible are {", ".join(sorted(_GIT))}')
        for arg in action.args[1:]:
            if arg.startswith('-') and not _GIT_OPTIONS.fullmatch(arg):
                found.append(f'uses {arg}, which is not allowed')
        if 'folder' not in params:
            found.append('needs a parameter called folder')
        if action.outputs.keys() - outputs:
            found.append('fills an output that it does not declare')
    else:
        for op in action.ops:
            if op.get('op') not in ('dedupe', 'split', 'filter', 'sort') or op.keys() - {'op', 'by', 'equals'}:
                found.append(f'has an unknown table operation {op.get("op")}')
            elif op['op'] != 'dedupe' and 'by' not in op:
                found.append(f'{op["op"]} needs “by”')
        if 'folder' not in params:
            found.append('needs a parameter called folder for the results')
    return found


class BadPackage(ValueError):
    pass


def read(text: str) -> Manifest:
    """Check a manifest. Says what is wrong with it."""
    try:
        made = Manifest.model_validate_json(text)
    except ValidationError as error:
        raise BadPackage('; '.join(f'{".".join(map(str, e["loc"])) or "extension"}: {e["msg"]}' for e in error.errors()[:6])) from None
    if made.api > API:
        raise BadPackage(f'{made.name} needs a newer version of {brand.NAME}.')
    if sys.platform not in made.platforms:
        raise BadPackage(f'{made.name} does not work on this operating system.')
    return made


def permissions(m: Manifest) -> list[str]:
    """What the extension can do, worked out from its actions."""
    found = []
    for c in m.capabilities:
        a = c.action
        if isinstance(a, McpAction):
            start = PLACE.fullmatch(a.url)
            place = f'the address in its setting “{next(s.label for s in m.settings if s.name == start[2])}”' if start else urlsplit(a.url).netloc
            found.append(f'Run the tool “{a.tool}” of the server at {place}. The server decides what it does')
        elif isinstance(a, HttpAction):
            start = PLACE.match(a.url)
            place = f'the address in its setting “{next(s.label for s in m.settings if s.name == start[2])}”' if start else urlsplit(a.url).netloc
            found.append(f'{"Read from" if a.method == "GET" else "Send data to"} {place}')
        elif isinstance(a, GitAction):
            found.append('Read Git repositories that you choose')
        else:
            found += ['Read Excel and CSV files that an automation hands to it', 'Write new files into a folder that you choose']
    found += [f'Use the key “{s.label}” from the vault' for s in m.settings if s.kind == 'secret']
    return list(dict.fromkeys(found))


def capabilities(m: Manifest, settings: dict[str, str]) -> list[Capability]:
    """The entries for the catalogue."""
    made = []
    given = {s.name: str(settings.get(s.name) or s.default) for s in m.settings if s.kind != 'secret'}
    for c in m.capabilities:
        action = c.action.model_dump(exclude_none=True)
        table = isinstance(c.action, TableAction)
        if isinstance(c.action, HttpAction | McpAction):
            secret = next((s.name for s in m.settings if s.kind == 'secret'), '')
            action |= {'hosts': list(m.hosts), 'addresses': [s.name for s in m.settings if s.kind == 'address'], 'settings': given, 'secret': secret}
        behaviour = {'action': action, 'risk': c.risk, 'params': [p.model_dump() for p in c.params], 'version': c.version}
        made.append(
            Capability(
                f'{m.id}/{c.id}', c.title, c.icon, c.category, c.summary, _access(m, c, given), c.risk,
                tuple(Param(**p.model_dump()) for p in c.params), version=c.version, gives_files=table, needs_files=table,
                repeatable=c.repeatable and least_risk(c.action) is Risk.READ, dry_run=True, words=f'{c.words} {c.verbs} {c.objects}',
                verbs=c.verbs, objects=c.objects, many=c.many, outputs=tuple(Output(**o.model_dump()) for o in c.outputs),
                extension=m.id, action=action, fingerprint=f'{m.version} {digest(encode(behaviour))}',
            )
        )  # fmt: skip
    return made


def _access(m: Manifest, c: CapabilitySpec, settings: dict[str, str]) -> str:
    a = c.action
    if isinstance(a, McpAction):
        start = PLACE.fullmatch(a.url)
        host = (urlsplit(settings.get(start[2], '')).netloc or 'the address in its settings') if start else urlsplit(a.url).netloc
        return f'Sends the settings shown to the tool “{a.tool}” at {host}. Comes from the connection {m.name}.'
    if isinstance(a, HttpAction):
        start = PLACE.match(a.url)
        host = (urlsplit(settings.get(start[2], '')).netloc or 'the address in its settings') if start else urlsplit(a.url).netloc
        return f'{"Reads from" if a.method == "GET" else "Sends the settings shown to"} {host}. Comes from the extension {m.name} by {m.publisher}.'
    if isinstance(a, GitAction):
        return f'Reads the repository. Changes nothing. Comes from the extension {m.name} by {m.publisher}.'
    return f'Reads the files and writes new ones into the folder. The originals stay. Comes from the extension {m.name} by {m.publisher}.'
