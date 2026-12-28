"""Installs, updates, rolls back and removes the built program in folders of its own: python scripts/check_install.py [--earlier FOLDER]

It uses the last build, runs the real program and touches neither the start menu, the list of installed apps nor the data of the user. The
update from the earlier name of this product is always checked. With --earlier it starts from a real build of version 0.4, works with it like
a person, and looks for all of that again afterwards.
"""

import argparse
import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import winreg
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx

import quiet

ROOT = Path(__file__).resolve().parents[1]
# The last build. It lies in a folder beside the usual one when somebody was using that.
MADE = json.loads((ROOT / 'dist/build.json').read_text(encoding='utf-8'))
BUILT, SETUP = Path(MADE['program']).parent, Path(MADE['installer'])
sys.path.insert(0, str(ROOT / 'src'))
from infinexa import __version__, brand
from infinexa.kernel import legacy
from infinexa.kernel.link import HOST, LOCK, NOTE, PAGE_HEADER
from infinexa.kernel.sealed import unseal
from infinexa.kernel.single import Lock
from infinexa.persistence.database import FILE
from infinexa.server.main import LOCK as WEB
from infinexa.server.main import NOTE as WEB_NOTE

PROGRAM, LINK = f'{brand.EXECUTABLE}.exe', f'{brand.NAME}.lnk'
EARLIER_PROGRAM, EARLIER_LINK = f'{legacy.STORAGE}.exe', f'{legacy.PRODUCT}.lnk'
WORK = ROOT / '.work'


def script(path: Path, *args: str) -> list[str]:
    return ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(path), *args]


def done(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, env=env, capture_output=True, encoding='oem', errors='replace', timeout=180, check=False)


def succeed(command: list[str], env: dict[str, str]) -> None:
    ended = done(command, env)
    assert ended.returncode == 0, ended.stdout + ended.stderr


@contextlib.contextmanager
def list_of_programs() -> Iterator[tuple[str, str]]:
    """Stands for the list of installed apps in Windows, so that the real one never shows a test. Its name is new each time."""
    place = f'Software\\{brand.NAME}-Check-{uuid.uuid4().hex}'
    winreg.CloseKey(winreg.CreateKey(winreg.HKEY_CURRENT_USER, place))
    try:
        yield place, f'HKCU:\\{place}'
    finally:
        with contextlib.suppress(FileNotFoundError):
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, f'{place}\\{brand.EXECUTABLE}')
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, place)


def listed(place: str) -> dict[str, str]:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, f'{place}\\{brand.EXECUTABLE}') as key:
            return {name: str(value) for name, value, _ in (winreg.EnumValue(key, n) for n in range(winreg.QueryInfoKey(key)[1]))}
    except FileNotFoundError:
        return {}


def ticket(data: Path) -> dict[str, str]:
    """What a second start asks the server that runs. The earlier version looks for its own header."""
    note = json.loads((data / WEB_NOTE).read_text(encoding='utf-8'))
    base = f'http://{HOST}:{note["port"]}'
    headers = {'X-Key': unseal(note['key']), PAGE_HEADER: '1', legacy.PAGE_HEADER: '1', 'Origin': base}
    return httpx.post(f'{base}/ticket', headers=headers, timeout=5, trust_env=False).raise_for_status().json() | {'base': base}


def ready(data: Path) -> bool:
    try:
        return bool(ticket(data)) and (data / NOTE).exists()
    except (OSError, ValueError, KeyError, httpx.HTTPError):
        return False


def start(program: Path, data: Path, env: dict[str, str]) -> float:
    began = time.monotonic()
    # Without its window, because this would be a real one on the screen of whoever works here.
    subprocess.Popen([str(program), '--no-window'], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while not ready(data):
        if time.monotonic() - began > 60:
            logs = '\n'.join(f'{f.name}:\n{f.read_text(encoding="utf-8")[-3000:]}' for f in (data / 'logs').glob('*.log'))
            raise SystemExit(f'The program did not start.\n{logs}')
        time.sleep(0.02)
    return round((time.monotonic() - began) * 1000)


def leave(program: Path, data: Path, env: dict[str, str]) -> float:
    began = time.monotonic()
    assert subprocess.run([str(program), '--quit'], env=env, timeout=60, check=False).returncode == 0
    assert not running(data)
    return round((time.monotonic() - began) * 1000)


def running(data: Path) -> bool:
    return any((data / name).exists() and Lock(data / name).held_elsewhere() for name in (WEB, LOCK))


def contents(folder: Path) -> set[str]:
    return {f.relative_to(folder).as_posix() for f in folder.rglob('*') if f.is_file()}


def check_program() -> dict[str, object]:
    with list_of_programs() as (place, registry), tempfile.TemporaryDirectory(prefix='install-', dir=WORK, ignore_cleanup_errors=True) as folder:
        base = Path(folder).resolve()
        target, menu, data = base / 'Program files ü/Studio', base / 'menu', base / 'data'
        menu.mkdir()
        env = {**os.environ, 'INFINEXA_HOME': str(data), 'QT_QPA_PLATFORM': 'offscreen'}
        for name in ('PYTHONPATH', 'PYTHONHOME'):
            env.pop(name, None)
        program, link = target / PROGRAM, menu / LINK
        places = ['-Target', str(target), '-Shortcuts', str(menu), '-Earlier', str(base / 'none'), '-Registry', registry]

        def install(*args: str) -> None:
            succeed(script(BUILT / 'install.ps1', *places, *args), env)

        result: dict[str, object] = {}
        # Half a program is refused, and nothing is put into use.
        partial = base / 'partial'
        shutil.copytree(BUILT, partial)
        (partial / '_internal/base_library.zip').unlink()
        assert done(script(partial / 'install.ps1', *places), env).returncode != 0, 'An incomplete program must not be installed.'
        assert not target.exists()
        assert not listed(place)
        result['incomplete program refused'] = True
        # What an earlier try left behind is removed, also when a virus scanner still holds a file of it for some seconds.
        left = target.with_name('Studio-new')
        (left / '_internal').mkdir(parents=True)
        (left / PROGRAM).write_bytes(b'')
        held = (left / '_internal/held.dll').open('wb')
        threading.Timer(4, held.close).start()
        install()
        assert held.closed
        result['installed over a rest that was still held'] = True
        assert program.exists()
        assert link.exists()
        seen = listed(place)
        assert (seen['DisplayName'], seen['DisplayVersion'], seen['InstallLocation']) == (brand.NAME, __version__, str(target)), seen
        result['installed'] = True
        starts = [start(program, data, env)]
        (target / 'version-one.txt').write_text('one')
        # Windows refuses to move a folder of which something is held. Moving what is free would leave two halves.
        reader = (target / '_internal/base_library.zip').open('rb')
        threading.Timer(8, reader.close).start()
        install()
        assert reader.closed
        assert contents(target) == contents(BUILT)
        assert contents(target.with_name('Studio-previous')) == contents(BUILT) | {'version-one.txt'}
        assert not running(data), 'An update ends the program first.'
        assert not (target / 'version-one.txt').exists()
        result['updated while it was running'] = True
        ends = []
        for _ in range(4):
            starts.append(start(program, data, env))
            ends.append(leave(program, data, env))
        result['packaged start until both processes are ready, ms'] = starts
        result['quit until both processes ended, ms'] = ends
        install('-Rollback')
        assert (target / 'version-one.txt').exists()
        result['rolled back'] = True
        # Exactly the command that Windows runs from its list of installed apps, apart from where this test put things.
        command = listed(place)['UninstallString']
        ended = subprocess.run(
            f'{command} -Shortcuts "{menu}" -Registry "{registry}"', env=env, capture_output=True, encoding='oem', errors='replace', timeout=120, check=False
        )
        assert ended.returncode == 0, ended.stdout + ended.stderr
        assert not target.exists()
        assert not link.exists()
        assert not listed(place)
        assert (data / FILE).exists(), 'Data stay.'
        result['removed, data kept'] = True
        assert 'Traceback' not in (data / 'logs/web.log').read_text(encoding='utf-8')
    return result


class Person:
    """Uses the interface of a running program in the way the browser does."""

    def __init__(self, data: Path):
        found = ticket(data)
        headers = {'Origin': found['base'], PAGE_HEADER: '1', legacy.PAGE_HEADER: '1'}
        self.http = httpx.Client(base_url=found['base'], headers=headers, timeout=30, trust_env=False)
        self.http.get(f'/open?ticket={found["ticket"]}', follow_redirects=True).raise_for_status()

    def get(self, path: str) -> Any:
        return self.http.get(f'/api/{path}').raise_for_status().json()

    def send(self, how: str, path: str, body: object) -> Any:
        answer = self.http.request(how, f'/api/{path}', json=body)
        assert answer.is_success, answer.text
        return answer.json()


def fill(person: Person, base: Path) -> None:
    """What a person may have after some days: a preference, a chat, something remembered, apps, an automation with a time, and a run."""
    person.send('PUT', 'preferences/appearance.theme', {'value': 'dark'})
    person.send('POST', 'memory', {'name': 'Team folder', 'value': 'Reports'})
    chat = person.send('POST', 'chats', {})['id']
    person.send('PATCH', f'chats/{chat}', {'name': 'Chat of before', 'pinned': True})
    work = base / 'My files ü'
    work.mkdir()
    (work / 'a.txt').write_text('a')
    templates = {t['id']: t for t in person.get('templates')}
    for name in ('sizes', 'tidy', 'large_files'):
        found = templates[name]
        saved = person.send('POST', 'apps', {'definition': found['definition'], 'values': found['values'] | {'folder': str(work)}})
        if name != 'large_files':
            person.send('POST', f'apps/{saved["id"]}/approve', {'version': saved['version']})
        if name == 'sizes':
            person.send('POST', f'apps/{saved["id"]}/run', {})
            until = time.monotonic() + 30
            while not (runs := person.get(f'apps/{saved["id"]}/runs')) or not runs[0]['finished']:
                assert time.monotonic() < until, runs
                time.sleep(0.1)


def snapshot(person: Person) -> dict[str, Any]:
    cards = person.get('apps')
    details = {a['id']: person.get(f'apps/{a["id"]}') for a in cards}
    return {
        'apps and whether they are approved': sorted((a['name'], a['id'], a['state'], a['version']) for a in cards),
        'definitions and settings': {k: ({n: v for n, v in d['definition'].items() if n != 'format'}, d['values']) for k, d in details.items()},
        'chats': [(c['id'], c['title'], c['pinned']) for c in person.get('chats')],
        'memory': [(m['name'], m['value']) for m in person.get('memory')],
        'preferences': person.get('me')['preferences'],
        'runs': {k: [(r['id'], r['state']) for r in person.get(f'apps/{k}/runs')] for k in details},
    }


def check_earlier(earlier: Path | None) -> dict[str, object]:
    """The update with the setup file. Without a real earlier build, a copy of this one under the earlier name stands for it."""
    with list_of_programs() as (place, registry), tempfile.TemporaryDirectory(prefix='earlier-', dir=WORK, ignore_cleanup_errors=True) as folder:
        base = Path(folder).resolve()
        menu, local = base / 'menu', base / 'Local ü'
        old, new = local / 'Programs' / legacy.STORAGE, local / 'Programs' / brand.EXECUTABLE
        menu.mkdir()
        (local / 'Programs').mkdir(parents=True)
        # The usual places of a computer, but below this folder.
        env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME', 'INFINEXA_HOME', legacy.VARIABLE)}
        env |= {'LOCALAPPDATA': str(local), 'QT_QPA_PLATFORM': 'offscreen', 'AUTOPILOT_NEXT_QUIET': '1'}
        before, after = local / legacy.STORAGE, local / brand.STORAGE
        result: dict[str, object] = {'earlier build': 'version 0.4' if earlier else 'simulated'}
        known: dict[str, Any] = {}

        def setup(*args: str) -> None:
            succeed([str(SETUP), '--quiet', '-Shortcuts', str(menu), '-Registry', registry, *args], env)

        if earlier:
            succeed(script(earlier / 'install.ps1', '-Shortcuts', str(menu)), env)
            start(old / EARLIER_PROGRAM, before, env)
            person = Person(before)
            fill(person, base)
            known = snapshot(person)
        else:
            shutil.copytree(BUILT, old)
            (old / PROGRAM).rename(old / EARLIER_PROGRAM)
            (menu / EARLIER_LINK).write_bytes(b'')
        setup()
        assert (new / PROGRAM).exists()
        assert not old.exists()
        assert [f.name for f in menu.iterdir()] == [LINK], 'One entry in the start menu, not two.'
        assert listed(place)['DisplayName'] == brand.NAME
        result['updated by the setup file'] = True
        if earlier:
            assert not running(before), 'The earlier program was ended first.'
            start(new / PROGRAM, after, env)
            try:
                now = snapshot(Person(after))
                assert now == known, json.dumps({'before': known, 'after': now}, indent=1)[:6000]
                assert not running(before)
            finally:
                leave(new / PROGRAM, after, env)
            result['found again'] = sorted(known)
        setup('-Rollback')
        assert (old / EARLIER_PROGRAM).exists()
        assert not new.exists()
        assert [f.name for f in menu.iterdir()] == [EARLIER_LINK]
        assert not listed(place)
        result['went back to the earlier version'] = True
        if earlier:
            start(old / EARLIER_PROGRAM, before, env)
            try:
                person = Person(before)
                assert snapshot(person) | {'apps and whether they are approved': 0} == known | {'apps and whether they are approved': 0}
                assert person.get('state')['agent']['paused'] is True, 'Its automations wait, so that nothing starts twice.'
            finally:
                leave(old / EARLIER_PROGRAM, before, env)
            result['the earlier version opens its data, and its automations wait'] = True
        setup()
        setup('-Uninstall')
        assert not new.exists()
        assert not list(menu.iterdir())
        assert not earlier or ((after / FILE).exists() and (before / legacy.DATABASE).exists()), 'Data stay.'
        result['removed again, data kept'] = True
    return result


def main() -> None:
    given = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    given.add_argument('--earlier', type=Path)
    earlier = given.parse_args().earlier
    result = check_program() | {'from the earlier name': check_earlier(earlier)}
    (ROOT / 'dist/install-check.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    quiet.ensure()
    main()
