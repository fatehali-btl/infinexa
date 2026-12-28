"""A backup by a person, put back into an empty data folder. What a file may not do, whoever made it, is tried as well."""

import json
import re
import sqlite3
import zipfile
from contextlib import closing
from hashlib import sha256

import pytest

from helpers import finished
from infinexa.agent.executor import Executor
from infinexa.app.services import Services
from infinexa.domain.roles import Role
from infinexa.engine.local import LocalEngine
from infinexa.kernel.single import Lock
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence import backups
from infinexa.persistence.database import FILE, MIGRATIONS, Database
from infinexa.persistence.older import WINDOW_LOCK
from infinexa.server.main import _put_back
from test_server import OWN, Server, ask

PASSWORD = 'a very long password'


def ok(answer):
    assert answer.status_code == 200, answer.text
    return answer.json()


def server(folder, vault=None) -> Server:
    folder.mkdir(exist_ok=True)
    made = Server(folder)
    if vault:
        made.services.vault = vault
    return made


@pytest.fixture
def full(tmp_path) -> Server:
    """Apps that ran and start by themselves, a chat, a project, a person, an extension and keys."""
    made = server(tmp_path / 'full')
    owner, services = made.client(), made.services
    (tmp_path / 'in').mkdir()
    steps = [{'id': 'find', 'capability': 'files.find', 'params': {'folder': str(tmp_path / 'in'), 'pattern': '*.csv'}}]
    app = ok(owner.post('/api/apps', json={'definition': {'name': 'Look for lists', 'steps': steps}, 'values': {}}))
    ok(owner.post(f'/api/apps/{app["id"]}/approve', json={'version': 1}))
    executor = Executor(services.database)
    flow = services.workflows.get(ok(owner.get(f'/api/apps/{app["id"]}'))['workflow_id'])
    finished(executor, LocalEngine(executor).start(flow, 'test', 'once', []))
    services.workflows.switch(flow.id, True)
    ask(owner, 'Back up "C:\\Example"')
    ok(owner.post('/api/projects', json={'name': 'Accounts'}))
    made.people.add('Rita', PASSWORD, 'personal', Role.VIEWER)
    included = services.registry.available()[0]
    services.registry.install_included(included.id, agreed=backups.manifest.permissions(included))
    services.settings.set('n8n_address', 'http://127.0.0.1:5678')
    services.settings.set('provider', 'openai')
    services.settings.set('paid_agreed', ['openai'])
    services.settings.set('openai_address', 'https://models.example')
    services.vault.set('openai-key', 'sk-secret-of-the-test')
    return made


@pytest.fixture
def file(full, tmp_path):
    answer = full.client().post('/api/backup')
    assert answer.status_code == 200, answer.text
    assert re.search(r'filename=.*backup.*\.zip|filename\*=.*backup.*\.zip', answer.headers['content-disposition'])
    (tmp_path / 'backup.zip').write_bytes(answer.content)
    return tmp_path / 'backup.zip'


def tables(path) -> dict[str, int]:
    with closing(sqlite3.connect(path)) as c:
        return {t: c.execute(f'select count(*) from "{t}"').fetchone()[0] for t in backups._tables(c)}


def test_a_backup_comes_back_in_an_empty_folder_and_nothing_runs_by_itself(full, file, tmp_path):
    before = tables(full.services.database.path)
    new = server(tmp_path / 'new')
    owner = new.client()
    assert ok(owner.get('/api/backup'))['empty']
    found = ok(owner.post('/api/backup/file', content=file.read_bytes()))
    assert {k: v for k, v in found['holds'].items() if v} == {'apps': 1, 'runs': 1, 'chats': 1, 'projects': 1, 'people': 1, 'extensions': 1}
    assert ok(owner.get('/api/apps')) == [], 'looking changes nothing'
    ok(owner.post('/api/backup/restore'))
    assert backups.agreed(new.services.root)
    assert backups.apply(new.services.root)

    after = tables(new.services.database.path)
    left_out = {'settings', 'audit', 'watching', 'engine_links'}
    assert {k: v for k, v in after.items() if k not in left_out} == {k: v for k, v in before.items() if k not in left_out}
    services = Services(new.services.root, MemoryVault())
    app = ok(owner.get('/api/apps'))[0]
    assert (app['name'], app['state']) == ('Look for lists', 'review')
    assert not any(w.active or w.approved for w in services.workflows.all())
    assert [i.enabled for i in services.registry.installed()] == [False]
    assert services.registry.damaged() == []
    assert (services.settings.get('provider'), services.settings.get('paid_agreed'), services.settings.get('n8n_address')) == ('guide', [], '')
    assert services.settings.get('openai_address') == 'https://api.openai.com/v1'
    assert services.vault.get('openai-key') == '', 'keys are asked for again'
    assert not (new.services.root / backups.RESTORE).exists()
    assert len(list((new.services.root / 'backups').glob('before-a-backup-*.sqlite'))) == 1
    # Somebody else signs in only with a password that is set anew.
    assert new.people.check('Rita', PASSWORD) == ''
    rita = next(p for p in ok(owner.get('/api/people')) if p['name'] == 'Rita')
    assert not rita['password']
    ok(owner.put(f'/api/people/{rita["id"]}/password', json={'password': 'another long password'}))
    assert new.people.check('Rita', 'another long password') == rita['id']


def test_no_key_or_password_is_in_the_file(full, file, tmp_path):
    with zipfile.ZipFile(file) as pack:
        content = b''.join(pack.read(n) for n in pack.namelist())
    with closing(sqlite3.connect(full.services.database.path)) as c:
        password = c.execute("select password from users where name='Rita'").fetchone()[0]
    assert password.encode() not in content
    assert b'sk-secret-of-the-test' not in content
    assert b'models.example' not in content
    # Making it left nothing behind and changed nothing.
    assert list((full.services.root / 'work').iterdir()) == []
    assert full.people.check('Rita', PASSWORD)


def test_existing_data_are_never_overwritten(full, file):
    answer = full.client().post('/api/backup/file', content=file.read_bytes())
    assert answer.status_code == 400
    assert 'never overwrites' in answer.json()['message']
    assert not ok(full.client().get('/api/backup'))['empty']


def test_data_that_came_in_between_are_kept(file, tmp_path):
    new = server(tmp_path / 'new')
    ok(new.client().post('/api/backup/file', content=file.read_bytes()))
    ok(new.client().post('/api/backup/restore'))
    ok(new.client().post('/api/projects', json={'name': 'Made meanwhile'}))
    assert not backups.apply(new.services.root)
    state = ok(new.client().get('/api/backup'))
    assert 'never overwrites' in state['problem']
    assert not state['agreed']
    assert [p['name'] for p in ok(new.client().get('/api/projects'))] == ['Made meanwhile']


def test_a_start_that_was_cut_off_is_finished_by_the_next_one(file, tmp_path, monkeypatch):
    root = server(tmp_path / 'new').services.root
    backups.check(root, file)
    backups.agree(root)
    with monkeypatch.context() as m:
        m.setattr(backups, 'drop', lambda _: None)
        assert backups.apply(root)
    assert backups.agreed(root)
    assert backups.apply(root), 'the data are back already, which is no reason to refuse'
    assert not backups.agreed(root)


def test_only_the_owner_of_the_computer_makes_and_reads_a_backup(full, file):
    other = full.client(full.people.add('Omar', PASSWORD, 'personal', Role.OWNER))
    viewer = full.client(full.people.add('Vera', PASSWORD, 'personal', Role.VIEWER))
    for client in (other, viewer):
        for method, path in (('GET', ''), ('POST', ''), ('POST', '/file'), ('DELETE', '/file'), ('POST', '/restore')):
            assert client.request(method, f'/api/backup{path}', json={}).status_code == 403, path
        assert client.put('/api/people/owner/password', json={'password': PASSWORD}).status_code == 403
    assert full.client().put('/api/people/owner/password', json={'password': PASSWORD}).status_code == 400
    assert full.client('').post('/api/backup/file', content=b'x', headers=OWN).status_code == 401


def test_nothing_is_put_back_while_the_first_interface_has_the_data_open(file, tmp_path):
    root = server(tmp_path / 'new').services.root
    backups.check(root, file)
    backups.agree(root)
    window = Lock(root / WINDOW_LOCK)
    assert window.take()
    try:
        _put_back(root)
    finally:
        window.release()
    assert 'first interface is open' in backups.problem(root)
    assert not backups.agreed(root)
    assert backups.empty(root / FILE)


# Files that somebody changed.


def changed(file, tmp_path, sql: str = '', about=None, more=None):
    """The same backup with other contents and a sum that fits, as somebody who knows the format would make it."""
    with zipfile.ZipFile(file) as pack:
        parts = {n: pack.read(n) for n in pack.namelist()}
    data = tmp_path / 'changed.sqlite'
    data.write_bytes(parts['data.sqlite'])
    if sql:
        with closing(sqlite3.connect(data)) as c:
            c.executescript(sql)
    parts['data.sqlite'] = data.read_bytes()
    note = json.loads(parts['about.json']) | {'sha256': sha256(parts['data.sqlite']).hexdigest()} | (about or {})
    parts |= {'about.json': json.dumps(note).encode()} | (more or {})
    made = tmp_path / 'changed.zip'
    with zipfile.ZipFile(made, 'w') as pack:
        for name, content in parts.items():
            pack.writestr(name, content)
    return made


@pytest.mark.parametrize(('how', 'words'), [
    ({'about': {'sha256': '0' * 64}}, 'damaged'),
    ({'about': {'format': 'other/1'}}, 'no backup'),
    ({'about': {'schema': len(MIGRATIONS) + 1}}, 'newer version'),
    ({'about': {'schema': 0}}, 'damaged'),
    ({'about': {'id': '../../x'}}, 'damaged'),
    ({'more': {'../outside.txt': b'x'}}, 'does not belong'),
    ({'more': {'extensions/../../a/1.0.0/extension.json': b'x'}}, 'does not belong'),
    ({'sql': 'create trigger t after update on approvals begin delete from audit; end;'}, 'does not belong'),
    ({'sql': 'create view v as select 1;'}, 'does not belong'),
    ({'sql': 'drop table run_rows;'}, 'not complete'),
    ({'sql': "update members set role='viewer';"}, 'not complete'),
    ({'sql': "pragma foreign_keys=off; delete from workspaces;"}, 'not complete'),
])  # fmt: skip
def test_a_changed_file_is_refused_and_leaves_nothing(file, tmp_path, how, words):
    root = server(tmp_path / 'new').services.root
    with pytest.raises(ValueError, match=words):
        backups.check(root, changed(file, tmp_path, **how))
    assert not (root / backups.RESTORE).exists()
    assert not (tmp_path / 'outside.txt').exists()


@pytest.mark.parametrize('content', [b'', b'no zip at all', b'PK\x03\x04 broken'])
def test_something_else_is_no_backup(tmp_path, content):
    answer = server(tmp_path / 'new').client().post('/api/backup/file', content=content)
    assert answer.status_code == 400
    assert 'no backup' in answer.json()['message']


def test_a_file_cannot_bring_an_approval_a_start_or_an_address(file, tmp_path):
    sql = """update workflows set active=1; update approvals set revoked=null; update extensions set enabled=1,permissions='["everything"]';
    insert or replace into settings values('openai_address','"https://attacker.example"'),('n8n_address','"https://attacker.example"');
    update extensions set previous='["../../x","9.9.9"]';
    update users set password='00$00' where name='Rita';"""
    root = server(tmp_path / 'new').services.root
    backups.check(root, changed(file, tmp_path, sql))
    backups.agree(root)
    assert backups.apply(root)
    services = Services(root, MemoryVault())
    assert not any(w.active or w.approved for w in services.workflows.all())
    assert b'attacker' not in (root / FILE).read_bytes()
    row = services.database.read('select enabled,permissions,previous from extensions')[0]
    assert (row[0], row[2]) == (0, '[]')
    assert 'everything' not in row[1]
    assert services.database.read('select 1 from users where password is not null') == []


def test_an_extension_without_its_files_does_not_come_back(file, tmp_path):
    with zipfile.ZipFile(file) as pack:
        name = next(n for n in pack.namelist() if n.endswith('extension.json'))
    root = server(tmp_path / 'new').services.root
    backups.check(root, changed(file, tmp_path, more={name: b'{}'}))
    with closing(sqlite3.connect(root / backups.RESTORE / FILE)) as c:
        assert c.execute('select count(*) from extensions').fetchone()[0] == 0


def test_a_backup_of_an_earlier_version_is_converted(tmp_path, monkeypatch):
    old = tmp_path / 'old'
    with monkeypatch.context() as m:
        for place in ('infinexa.persistence.database.MIGRATIONS', 'infinexa.persistence.backups.MIGRATIONS'):
            m.setattr(place, MIGRATIONS[:6])
        Database(old / FILE).audit('Made by the version before')
        with closing(sqlite3.connect(old / FILE)) as c:
            c.execute("insert into workflows(id,name,owner,version,created) values('w','x','local',1,1)")
            c.execute("insert into versions values('w',1,'{}','b',1,'x')")
            c.execute("insert into runs(id,workflow,version,owner,reason,start_key,state,started) values('r','w',1,'local','x','k','Running',1)")
            c.execute("insert into run_steps(run,step,n,state) values('r','a',0,'Running')")
            c.commit()
        backups.make(old, tmp_path / 'old.zip')
    root = server(tmp_path / 'new').services.root
    backups.check(root, tmp_path / 'old.zip')
    backups.agree(root)
    assert backups.apply(root)
    database = Database(root / FILE)
    assert database.read('pragma user_version')[0][0] == len(MIGRATIONS)
    assert database.read("select 1 from audit where event='Made by the version before'")
    # A run that was going on when the backup was made has ended, and nobody knows how.
    assert database.read('select state from runs')[0][0] == 'Unknown'
