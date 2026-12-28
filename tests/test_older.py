"""Data of AutoPilot Studio Next, as this product was called up to version 0.4, are taken over once, completely and safely.

All folders are below the temporary folder of the test. The vault and the registry of Windows are replaced, so nothing of a person is touched.
"""

import json
import os
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
import pytest

from helpers import approved
from infinexa.agent.executor import Executor
from infinexa.agent.server import AgentServer
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain.workflow import ScheduleTrigger, Step, Workflow
from infinexa.extensions import manifest
from infinexa.kernel import legacy, places
from infinexa.kernel.link import HEADER, LOCK
from infinexa.kernel.sealed import seal
from infinexa.kernel.single import Lock
from infinexa.kernel.vault import MemoryVault, Vault
from infinexa.persistence import older
from infinexa.persistence.database import FILE, Database
from infinexa.persistence.runs import AlreadyStarted
from infinexa.server.main import LOCK as WEB


@pytest.fixture
def usual(tmp_path, monkeypatch) -> tuple[Path, Path]:
    """The usual places of a computer: the folder of today, and the earlier one with what a person may have in it."""
    monkeypatch.delenv(places.VARIABLE, raising=False)
    monkeypatch.delenv(legacy.VARIABLE, raising=False)
    base = tmp_path / 'Lokale Dateñ ü'
    for name in ('LOCALAPPDATA', 'XDG_DATA_HOME', 'HOME'):
        monkeypatch.setenv(name, str(base))
    new, old = places.data_folder(), places.earlier_folder()
    assert old is not None
    assert all(folder.is_relative_to(tmp_path) for folder in (new, old)), 'Never the data of a person.'
    old.mkdir(parents=True)
    fill(old, tmp_path)
    return new, old


def fill(old: Path, work: Path) -> None:
    (work / 'made-by-04').mkdir()
    services = Services(first := work / 'made-by-04', MemoryVault())
    services.settings.set('model', 'chosen-model')
    services.settings.set('extension_settings', {'autopilot.jira-cloud': {'address': 'https://example.invalid'}})
    chat = services.conversations.create('Merges of today')
    services.conversations.add(chat, 'user', 'Hello from before')
    space = Step(id='space', capability='system.disk_space', params={'folder': str(work), 'minimumGB': 0})
    executor = Executor(services.database)
    planned = approved(executor, Workflow(name='Each evening', steps=(space,), trigger=ScheduleTrigger(cron='0 20 * * *', zone='Europe/London')))
    executor.workflows.set_cursor(planned.id, 1000)
    made = Studio(services).adopt('personal', planned.id, 'You')
    executor.runs.finish(executor.runs.begin(planned.id, planned.version, planned.workflow, 'Schedule', 'schedule:once'))
    (old / 'extensions/example').mkdir(parents=True)
    (old / 'extensions/example/extension.json').write_text('{"kept": "exactly"}', encoding='utf-8')
    with closing(sqlite3.connect(first / FILE)) as now, closing(sqlite3.connect(old / legacy.DATABASE)) as before:
        # What version 0.4 wrote.
        now.execute("update app_versions set definition=replace(definition,'infinexa-app/1','autopilot-app/1')")
        now.commit()
        assert now.execute("select count(*) from app_versions where definition like '%autopilot-app/1%' and app=?", (made.id,)).fetchone()[0]
        now.backup(before)


def ask(path: Path, what: str) -> list:
    with closing(sqlite3.connect(path)) as c:
        return c.execute(what).fetchall()


def change(path: Path, what: str) -> None:
    with closing(sqlite3.connect(path)) as c:
        c.execute(what)
        c.commit()


def content(path: Path) -> dict[str, list[str]]:
    """All rows except the two switches and the note that the move itself writes."""
    tables = [n for (n,) in ask(path, "select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
    leave = {'settings': " where name not in ('paused','held_by_successor')", 'audit': " where event not like 'Data of %'"}
    return {name: sorted(map(repr, ask(path, f'select * from "{name}"{leave.get(name, "")}'))) for name in tables}


def paused(path: Path) -> bool:
    return ask(path, "select value from settings where name='paused'") == [('true',)]


def another(code: str) -> subprocess.Popen:
    """Another process that sees the same folders."""
    env = {**os.environ, 'PYTHONPATH': os.pathsep.join(sys.path)}
    start = 'import os\nfrom infinexa.persistence import older\nfrom infinexa.kernel import places\n'
    return subprocess.Popen([sys.executable, '-c', start + code], env=env, stdout=subprocess.PIPE, text=True)


def test_a_new_computer_starts_empty(tmp_path, monkeypatch):
    monkeypatch.setenv(places.VARIABLE, str(tmp_path / 'none'))
    assert older.take_over(tmp_path / 'none') is False
    assert not (tmp_path / 'none').exists()


def test_everything_is_there_afterwards_and_the_earlier_data_stay(usual):
    new, old = usual
    before = content(old / legacy.DATABASE)
    assert all(before[t] for t in ('settings', 'conversations', 'messages', 'apps', 'app_versions', 'workflows', 'approvals', 'watching', 'runs', 'users'))
    assert older.take_over(new)
    assert content(new / FILE) == before == content(old / legacy.DATABASE)
    assert content(new / 'backups' / older._BACKUP) == before
    assert (new / 'extensions/example/extension.json').read_text(encoding='utf-8') == '{"kept": "exactly"}'
    said = json.loads((new / places.TAKEN_OVER).read_text(encoding='utf-8'))
    assert said['from'] == str(old)
    assert said['rows']['messages'] == 1

    services = Services(new, MemoryVault())
    assert services.settings.get('model') == 'chosen-model'
    assert services.settings.get('extension_settings') == {'autopilot.jira-cloud': {'address': 'https://example.invalid'}}
    (chat,) = services.conversations.all()
    assert services.conversations.messages(chat.id)[0].text == 'Hello from before'
    (app,) = Studio(services).store.all('personal')
    assert app.app.format == 'infinexa-app/1'


def test_only_one_of_the_two_programs_plans(usual):
    new, old = usual
    assert older.take_over(new)
    assert paused(old / legacy.DATABASE)
    assert not paused(new / FILE)
    executor = Executor(Database(new / FILE))
    (ident, version) = ask(new / FILE, "select id,version from workflows where name='Each evening'")[0]
    # The approval of the person still counts, so nothing has to be confirmed again.
    workflow = executor.check_approval(ident, version)
    # A start that happened under the earlier name cannot happen again.
    with pytest.raises(AlreadyStarted):
        executor.runs.begin(ident, version, workflow, 'Schedule', 'schedule:once')


def test_somebody_who_had_paused_everything_stays_paused(usual):
    new, old = usual
    change(old / legacy.DATABASE, "insert or replace into settings values('paused','true')")
    assert older.take_over(new)
    assert paused(new / FILE)


def test_it_happens_once(usual):
    new, old = usual
    assert older.take_over(new)
    Services(new, MemoryVault()).settings.set('model', 'changed-later')
    change(old / legacy.DATABASE, "update settings set value='\"from before\"' where name='model'")
    assert not older.take_over(new)
    assert Services(new, MemoryVault()).settings.get('model') == 'changed-later'


def test_data_that_are_there_already_are_never_replaced(usual):
    new, old = usual
    new.mkdir()
    Services(new, MemoryVault()).settings.set('model', 'mine')
    before = content(old / legacy.DATABASE)
    assert not older.take_over(new)
    assert Services(new, MemoryVault()).settings.get('model') == 'mine'
    assert content(old / legacy.DATABASE) == before
    assert not paused(old / legacy.DATABASE)


@pytest.mark.parametrize('point', ['copyfile', 'copytree', 'write_text', 'replace'])
def test_an_attempt_that_breaks_off_leaves_all_as_it_was(usual, monkeypatch, point):
    new, old = usual
    before = content(old / legacy.DATABASE)

    def full(*a, **k):
        raise OSError('The disk is full')

    with monkeypatch.context() as m:
        m.setattr(older.shutil if point.startswith('copy') else older.Path, point, full)
        with pytest.raises(older.NotNow, match='disk is full'):
            older.take_over(new)
    assert not (new / FILE).exists()
    assert content(old / legacy.DATABASE) == before
    assert not paused(old / legacy.DATABASE), 'The earlier version goes on working.'
    assert older.take_over(new)
    assert content(new / FILE) == before


def test_a_process_that_ends_in_the_middle_is_made_good_by_the_next_start(usual):
    new, old = usual
    before = content(old / legacy.DATABASE)
    process = another('older.shutil.copyfile = lambda *a: os._exit(9)\nolder.take_over(places.data_folder())')
    process.communicate(timeout=60)
    assert process.returncode == 9
    assert not (new / FILE).exists()
    assert (new / 'moving').exists()
    assert older.take_over(new)
    assert content(new / FILE) == before
    assert not paused(new / FILE)
    assert not (new / 'moving').exists()


def test_several_starts_at_the_same_time_take_over_once(usual):
    new, _ = usual
    started = [another('print(older.take_over(places.data_folder()))') for _ in range(4)]
    assert sorted(p.communicate(timeout=90)[0].strip() for p in started) == ['False', 'False', 'False', 'True']
    assert len(ask(new / FILE, "select 1 from audit where event like 'Data of %'")) == 1


@pytest.mark.parametrize('damage', ['not a database', 'newer'])
def test_data_that_cannot_be_read_are_left_alone(usual, damage):
    new, old = usual
    path = old / legacy.DATABASE
    if damage == 'newer':
        change(path, 'pragma user_version=999')
    else:
        path.write_bytes(b'This is no database. ' * 500)
    before = path.read_bytes()
    with pytest.raises(older.NotNow):
        older.take_over(new)
    assert path.read_bytes() == before
    assert not (new / FILE).exists()


# The earlier program is still running.


def test_a_run_that_goes_on_is_not_cut_off(usual):
    new, old = usual
    change(old / legacy.DATABASE, 'update runs set finished=null')
    works = Lock(old / LOCK)
    assert works.take()
    try:
        with pytest.raises(older.NotNow, match='running an automation'):
            older.take_over(new)
    finally:
        works.release()
    assert not paused(old / legacy.DATABASE)


def test_an_earlier_program_that_does_not_end_keeps_its_data(usual, monkeypatch):
    new, old = usual
    monkeypatch.setattr(older, 'ENDS', 0.5)
    web = Lock(old / WEB)
    assert web.take()
    try:
        with pytest.raises(older.NotNow, match='still open'):
            older.take_over(new)
    finally:
        web.release()
    assert not paused(old / legacy.DATABASE)
    assert not (new / FILE).exists()


@pytest.mark.skipif(sys.platform != 'win32', reason='The earlier version ran on Windows')
def test_the_earlier_program_is_asked_to_end_the_way_it_offers(usual):
    new, old = usual
    asked = []

    class Earlier(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.path, self.headers.get('X-Key') or self.headers.get('X-AutoPilot-Token')))
            self.send_response(200)
            self.end_headers()
            (web if self.path == '/finish' else works).release()

        def log_message(self, format, *args):
            pass

    web, works = Lock(old / WEB), Lock(old / LOCK)
    assert web.take()
    assert works.take()
    server = HTTPServer(('127.0.0.1', 0), Earlier)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for name, key in ((older.WEB_NOTE, 'web key'), (older.AGENT_NOTE, 'agent key')):
            (old / name).write_text(json.dumps({'port': server.server_port, 'key': seal(key)}), encoding='utf-8')
        assert older.take_over(new)
    finally:
        server.shutdown()
        server.server_close()
    assert asked == [('/finish', 'web key'), ('/control/quit', 'agent key')]


# Keys, and what others still send.


def test_keys_of_the_earlier_name_are_found_without_being_moved(monkeypatch):
    held = {'AutoPilotStudioNext/p/key': 'from before'}
    monkeypatch.setattr(Vault, '_read', lambda self, name: held.get(self._prefix + name, ''))
    monkeypatch.setattr(Vault, 'set', lambda self, name, value: held.update({self._prefix + name: value}))
    now = Vault('p', earlier=True)
    assert now.get('key') == 'from before'
    assert not Vault('p').get('key'), 'Only a folder whose data were taken over looks there.'
    assert not Vault('q', earlier=True).get('key')
    now.set('key', 'new')
    assert now.get('key') == 'new'
    assert held == {'AutoPilotStudioNext/p/key': 'from before', 'Infinexa/p/key': 'new'}


def test_a_folder_knows_whether_its_keys_may_have_the_earlier_name(root):
    assert places.vault(root)._earlier is None
    (root / places.TAKEN_OVER).write_text('{}')
    assert places.vault(root)._earlier is not None


def test_a_folder_that_was_chosen_under_the_earlier_variable_is_still_used(tmp_path, monkeypatch):
    monkeypatch.delenv(places.VARIABLE, raising=False)
    monkeypatch.setenv('AUTOPILOT_NEXT_HOME', str(tmp_path))
    fill(tmp_path, tmp_path)
    assert places.data_folder() == tmp_path.resolve()
    assert places.profile(tmp_path) != 'default'
    before = content(tmp_path / legacy.DATABASE)
    assert older.take_over(places.data_folder())
    assert content(tmp_path / FILE) == before
    assert (tmp_path / 'extensions/example/extension.json').exists()


def test_n8n_and_other_programs_may_send_the_earlier_header():
    server = AgentServer(0, {'gateway': lambda: 'right'}, {'/gateway/x': lambda body: {'ok': True}})
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with httpx.Client(trust_env=False) as http:
            for header in (HEADER, 'X-AutoPilot-Token'):
                assert http.post(server.address + '/gateway/x', json={}, headers={header: 'right'}).status_code == 200
                assert http.post(server.address + '/gateway/x', json={}, headers={header: 'wrong'}).status_code == 401
    finally:
        server.shutdown()
        server.server_close()


def test_files_of_the_earlier_formats_are_read(root):
    services = Services(root, MemoryVault())
    studio = Studio(services)
    space = Step(id='space', capability='system.disk_space', params={'folder': str(root), 'minimumGB': 0})
    planned = approved(Executor(services.database), Workflow(name='Look', steps=(space,)))
    text = studio.export('personal', studio.adopt('personal', planned.id, 'You').id)
    assert '"infinexa-app-file/1"' in text
    before = text.replace('infinexa-app-file/1', 'autopilot-app-file/1').replace('infinexa-app/1', 'autopilot-app/1')
    assert studio.read_file('personal', before, 'You').app.name == 'Look'
    with pytest.raises(ValueError, match='not an app of Infinexa'):
        studio.read_file('personal', text.replace('infinexa-app-file/1', 'other/1'), 'You')


def test_extensions_of_the_earlier_format_keep_their_approvals():
    for sample in (Path(manifest.__file__).parent / 'samples').glob('*/extension.json'):
        text = sample.read_text(encoding='utf-8')
        now, earlier = manifest.read(text), manifest.read(text.replace('infinexa-extension/1', 'autopilot-extension/1'))
        assert [c.fingerprint for c in manifest.capabilities(now, {})] == [c.fingerprint for c in manifest.capabilities(earlier, {})]
