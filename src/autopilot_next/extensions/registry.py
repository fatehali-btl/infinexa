"""Installed extensions: where they are, which are on, and which capabilities they add.

A package is a zip file with extension.json, an optional README.md and integrity.json, which holds the SHA-256 of both.
The registry keeps the hash of what the user agreed to, so a file that is changed afterwards is not used.
"""

import io
import json
import logging
import re
import shutil
import time
import zipfile
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from autopilot_next.domain.capabilities import BUILT_IN, CATALOGUE, UNAVAILABLE, Capability
from autopilot_next.extensions import manifest, mcp
from autopilot_next.extensions.manifest import BadPackage, Manifest
from autopilot_next.kernel.vault import Vault
from autopilot_next.persistence.database import Database
from autopilot_next.persistence.settings import Settings

log = logging.getLogger(__name__)
SAMPLES = Path(__file__).with_name('samples')
_LARGEST = 1_000_000
_PARTS = {'extension.json', 'README.md', 'integrity.json'}


class NeedsReview(ValueError):
    """Installing would allow something the user has not agreed to yet."""

    def __init__(self, made: Manifest, new: list[str]):
        super().__init__(f'{made.name} asks for permissions that you have not agreed to.')
        self.manifest, self.new = made, new


@dataclass(frozen=True)
class Installed:
    manifest: Manifest
    enabled: bool
    previous: list[str]
    problem: str
    settings: dict[str, str]
    # Secrets that are in the vault, by name. Never their values.
    secrets: dict[str, bool]

    @property
    def ready(self) -> bool:
        m = self.manifest
        return not self.problem and all(
            (self.secrets.get(s.name) if s.kind == 'secret' else self.settings.get(s.name) or s.default) for s in m.settings if s.required
        )


def pack(folder: Path, target: Path) -> Path:
    """Make a package from a folder with extension.json."""
    readme = folder / 'README.md'
    name, data = pack_text((folder / 'extension.json').read_bytes().decode('utf-8'), readme.read_bytes().decode('utf-8') if readme.is_file() else '')
    path = target / name
    path.write_bytes(data)
    return path


# A small extension that works, for people who want to make their own.
STARTER = {
    'format': 'autopilot-extension/1', 'id': 'example.weather', 'name': 'Example', 'description': 'Reads one public address.',
    'publisher': 'Your name', 'version': '1.0.0', 'api': 1, 'hosts': ['api.example.com'],
    'capabilities': [{
        'id': 'read', 'title': 'Read the example', 'summary': 'Reads a value from the example service.', 'risk': 'Read only',
        'params': [{'name': 'place', 'label': 'Place', 'required': True}], 'outputs': [{'name': 'value', 'label': 'Value'}],
        'verbs': 'read get check', 'objects': 'example', 'action': {'kind': 'http', 'url': 'https://api.example.com/{{place}}', 'outputs': {'value': 'value'}},
    }],
}  # fmt: skip


def pack_text(text: str, readme: str = '') -> tuple[str, bytes]:
    """The name and the bytes of a package made from a description."""
    made = manifest.read(text)
    files = {'extension.json': text.encode()} | ({'README.md': readme.encode()} if readme.strip() else {})
    files['integrity.json'] = json.dumps({n: sha256(b).hexdigest() for n, b in files.items()}, indent=1).encode()
    held = io.BytesIO()
    with zipfile.ZipFile(held, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, data in files.items():
            package.writestr(name, data)
    return f'{made.id}-{made.version}.apx', held.getvalue()


def unpack(data: bytes) -> tuple[Manifest, dict[str, bytes]]:
    """Read a package without writing anything."""
    if len(data) > _LARGEST:
        raise BadPackage('This package is larger than 1 MB.')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            entries = package.infolist()
            if sum(e.file_size for e in entries) > _LARGEST or len(entries) > len(_PARTS):
                raise BadPackage('This package contains more than an extension needs.')
            if strange := [e.filename for e in entries if e.filename not in _PARTS]:
                raise BadPackage(f'This package contains {strange[0]}. An extension is a description only, without programs.')
            files = {e.filename: package.read(e) for e in entries}
    except zipfile.BadZipFile:
        raise BadPackage('This file is not an extension package.') from None
    if 'extension.json' not in files or 'integrity.json' not in files:
        raise BadPackage('This package is incomplete.')
    try:
        listed = json.loads(files['integrity.json'])
    except ValueError:
        listed = None
    actual = {n: sha256(b).hexdigest() for n, b in files.items() if n != 'integrity.json'}
    if listed != actual:
        raise BadPackage('This package was changed or damaged after it was made. It was not installed.')
    try:
        return manifest.read(files['extension.json'].decode('utf-8')), files
    except UnicodeDecodeError:
        raise BadPackage('extension.json is not text.') from None


def _order(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split('.')))


class Registry:
    def __init__(self, database: Database, root: Path, vault: Vault | None = None):
        self._database, self._folder, self._vault = database, root / 'extensions', vault
        self._settings = Settings(database)
        self._seen = -1

    # What is there.

    def installed(self) -> list[Installed]:
        found = []
        for row in self._database.read('select id,version,sha256,enabled,previous from extensions order by id'):
            text, problem = self._text(row['id'], row['version'], row['sha256'])
            if text is None:
                log.error('Extension %s is not used: %s', row['id'], problem)
                continue
            made = manifest.read(text)
            given = self._settings.get('extension_settings').get(made.id, {})
            secrets = {s.name: bool(self._vault and self._vault.get(f'extension:{made.id}:{s.name}')) for s in made.settings if s.kind == 'secret'}
            missing = [i for i, v in made.requires.items() if not self._has(i, v)]
            found.append(Installed(made, bool(row['enabled']), json.loads(row['previous']), f'Needs {missing[0]} first.' if missing else '', given, secrets))
        return found

    def damaged(self) -> list[tuple[str, str]]:
        """Extensions whose files are missing or changed, with the reason."""
        rows = self._database.read('select id,version,sha256 from extensions')
        return [(r['id'], why) for r in rows for text, why in [self._text(r['id'], r['version'], r['sha256'])] if text is None]

    def _text(self, ident: str, version: str, expected: str) -> tuple[str | None, str]:
        try:
            data = (self._folder / ident / version / 'extension.json').read_bytes()
        except OSError:
            return None, f'The files of the extension {ident} are missing. Install it again.'
        if sha256(data).hexdigest() != expected:
            return None, f'The files of the extension {ident} were changed after you installed it, so it is not used. Install it again.'
        return data.decode('utf-8'), ''

    def _has(self, ident: str, version: str) -> bool:
        rows = self._database.read('select version from extensions where id=? and enabled=1', ident)
        return bool(rows) and _order(rows[0][0]) >= _order(version)

    @staticmethod
    def available() -> list[Manifest]:
        """Extensions that come with the application. They are not installed until the user wants them."""
        return [manifest.read(p.read_text(encoding='utf-8')) for p in sorted(SAMPLES.glob('*/extension.json'))]

    def offered(self) -> list[Capability]:
        """Capabilities that the user could add."""
        there = {r[0] for r in self._database.read('select id from extensions')}
        return [c for m in self.available() if m.id not in there for c in manifest.capabilities(m, {})]

    # Changes.

    def install_included(self, ident: str, agreed: list[str] | None = None) -> Manifest:
        for path in SAMPLES.glob('*/extension.json'):
            made = manifest.read(path.read_text(encoding='utf-8'))
            if made.id == ident:
                return self._install(made, {n: (path.parent / n).read_bytes() for n in ('extension.json', 'README.md') if (path.parent / n).is_file()}, agreed)
        raise BadPackage('This extension does not come with the application.')

    def install(self, data: bytes, agreed: list[str] | None = None) -> Manifest:
        """Install or update. agreed is the list of permissions that the user was shown and accepted."""
        made, files = unpack(data)
        return self._install(made, files, agreed)

    def _install(self, made: Manifest, files: dict[str, bytes], agreed: list[str] | None) -> Manifest:
        wanted = manifest.permissions(made)
        rows = self._database.read('select version,permissions,previous,sha256 from extensions where id=?', made.id)
        old = rows[0] if rows else None
        known = set(json.loads(old['permissions'])) if old else set()
        new = [p for p in wanted if p not in known]
        if set(new) - set(agreed or []) or (not old and agreed is None):
            raise NeedsReview(made, new)
        mark = sha256(files['extension.json']).hexdigest()
        if old and old['version'] == made.version and old['sha256'] != mark:
            raise BadPackage(f'Version {made.version} of {made.name} is installed with other contents. A changed extension needs a new version.')
        if old and _order(made.version) < _order(old['version']):
            raise BadPackage(f'Version {old["version"]} is newer than this one. Use Roll back to return to an earlier version.')
        folder = self._folder / made.id / made.version
        folder.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            if name in ('extension.json', 'README.md'):
                (folder / name).write_bytes(data)
        previous = [v for v in json.loads(old['previous']) if v != made.version] if old else []
        if old and old['version'] != made.version:
            previous = [old['version'], *previous][:3]
        with self._database.write() as c:
            c.execute(
                """insert into extensions values(?,?,?,1,?,?,?) on conflict(id) do update set version=excluded.version,
                sha256=excluded.sha256,permissions=excluded.permissions,previous=excluded.previous,installed=excluded.installed""",
                (made.id, made.version, mark, json.dumps(wanted), json.dumps(previous), time.time()),
            )
        self._database.audit('Extension updated' if old else 'Extension installed', f'{made.name} {made.version}')
        self._changed()
        return made

    def connect_mcp(self, name: str, address: str, key: str = '', agreed: list[str] | None = None) -> list[str]:
        """Add the tools of an MCP server, or bring them up to date. Returns the tools that could not be used."""
        text, left = mcp.describe(name, address, key.strip())
        made = manifest.read(text)
        rows = self._database.read('select version,sha256 from extensions where id=?', made.id)
        if rows:
            # The same tools keep the version. Changed ones count one up, so that the earlier one can be brought back.
            version = rows[0]['version']
            same = sha256(text.replace('"version": "1.0.0"', f'"version": "{version}"').encode()).hexdigest() == rows[0]['sha256']
            if not same:
                major, minor, patch = _order(version)
                version = f'{major}.{minor}.{patch + 1}'
            text = text.replace('"version": "1.0.0"', f'"version": "{version}"')
            made = manifest.read(text)
        self._install(made, {'extension.json': text.encode()}, agreed)
        address = address.strip()
        self.configure(made.id, {'server': address} | ({'key': key.strip()} if key.strip() else {}))
        return left

    def roll_back(self, ident: str) -> Manifest:
        row = self._row(ident)
        previous = json.loads(row['previous'])
        if not previous:
            raise ValueError('There is no earlier version.')
        data = (self._folder / ident / previous[0] / 'extension.json').read_bytes()
        made = manifest.read(data.decode('utf-8'))
        if set(manifest.permissions(made)) - set(json.loads(row['permissions'])):
            raise ValueError('The earlier version asks for more than the current one. Install it again from its package.')
        with self._database.write() as c:
            c.execute(
                'update extensions set version=?,sha256=?,permissions=?,previous=? where id=?',
                (made.version, sha256(data).hexdigest(), json.dumps(manifest.permissions(made)), json.dumps(previous[1:]), ident),
            )
        self._database.audit('Extension rolled back', f'{made.name} {made.version}')
        self._changed()
        return made

    def switch(self, ident: str, enabled: bool) -> None:
        self._row(ident)
        with self._database.write() as c:
            c.execute('update extensions set enabled=? where id=?', (enabled, ident))
        self._database.audit('Extension switched on' if enabled else 'Extension switched off', ident)
        self._changed()

    def remove(self, ident: str) -> None:
        """Applications that used it stay. They say what is missing."""
        self._row(ident)
        with self._database.write() as c:
            c.execute('delete from extensions where id=?', (ident,))
        if self._vault:
            for name in self._secret_names(ident):
                self._vault.remove(f'extension:{ident}:{name}')
        shutil.rmtree(self._folder / ident, ignore_errors=True)
        self._database.audit('Extension removed', ident)
        self._changed()

    def configure(self, ident: str, values: dict[str, str]) -> None:
        made = next((i.manifest for i in self.installed() if i.manifest.id == ident), None)
        if made is None:
            raise ValueError('This extension is not installed.')
        known = {s.name: s for s in made.settings}
        if values.keys() - known.keys():
            raise ValueError('This extension has no such setting.')
        everything = self._settings.get('extension_settings')
        mine = dict(everything.get(ident, {}))
        for name, value in ((n, v.strip()) for n, v in values.items()):
            if known[name].kind == 'secret':
                if value and self._vault:
                    self._vault.set(f'extension:{ident}:{name}', value)
                continue
            if known[name].kind == 'address' and value:
                place = urlsplit(value)
                local = place.hostname in ('127.0.0.1', 'localhost')
                if not place.hostname or place.username or place.query or place.fragment or not (place.scheme == 'https' or (local and place.scheme == 'http')):
                    raise ValueError(f'{known[name].label}: use an address that starts with https://.')
            mine[name] = value
        self._settings.set('extension_settings', everything | {ident: mine})
        self._changed()

    def _secret_names(self, ident: str) -> list[str]:
        found = set()
        for path in (self._folder / ident).glob('*/extension.json'):
            found |= {s.get('name', '') for s in json.loads(path.read_text(encoding='utf-8')).get('settings', []) if s.get('kind') == 'secret'}
        return sorted(found)

    def _row(self, ident: str):
        rows = self._database.read('select * from extensions where id=?', ident)
        if not rows:
            raise ValueError('This extension is not installed.')
        return rows[0]

    def _changed(self) -> None:
        self._settings.set('extensions_revision', self._settings.get('extensions_revision') + 1)
        self.refresh()

    def refresh(self) -> None:
        """Bring the catalogue up to date. Costs one small question when nothing changed."""
        now = self._settings.get('extensions_revision')
        if now == self._seen:
            return
        usable: dict[str, Capability] = {}
        missing: dict[str, str] = dict(self._reasons())
        for item in self.installed():
            for c in manifest.capabilities(item.manifest, item.settings):
                if item.enabled and not item.problem:
                    usable[c.id] = c
                else:
                    why = item.problem or f'The extension {item.manifest.name} is switched off. Switch it on under Extensions.'
                    missing[c.id] = f'“{c.title}” cannot be used now. {why}'
        CATALOGUE.update(usable)
        for ident in list(CATALOGUE):
            if ident not in usable and ident not in BUILT_IN:
                CATALOGUE.pop(ident, None)
        UNAVAILABLE.clear()
        UNAVAILABLE.update(missing)
        self._seen = now

    def _reasons(self) -> dict[str, str]:
        found = dict[str, str]()
        for ident, why in self.damaged():
            for row in self._database.read("select distinct definition from app_versions where definition like '%' || ? || '%'", ident + '/'):
                found |= dict.fromkeys(re.findall(re.escape(ident) + r'/[a-z0-9_]+', row[0]), why)
        there = {r[0] for r in self._database.read('select id from extensions')}
        for m in self.available():
            if m.id not in there:
                found |= {f'{m.id}/{c.id}': f'“{c.title}” needs the extension {m.name}. Install it under Extensions.' for c in m.capabilities}
        return found
