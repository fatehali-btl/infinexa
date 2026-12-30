"""A backup by a person, put back into an empty data folder. What a file may not do, whoever made it, is tried as well."""

import errno
import json
import logging
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
import zipfile
from contextlib import closing
from hashlib import sha256
from pathlib import Path

import pytest

from data_apps import app as described
from data_apps import entity, field
from helpers import finished, wait_for
from infinexa.agent.executor import Executor
from infinexa.app.services import Services
from infinexa.domain import preferences
from infinexa.domain.roles import Role
from infinexa.domain.workflow import Owner
from infinexa.engine.local import LocalEngine
from infinexa.kernel import places
from infinexa.kernel.single import Lock
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence import backups, sealed
from infinexa.persistence.database import FILE, MIGRATIONS, Database
from infinexa.persistence.older import WINDOW_LOCK
from infinexa.scheduling.scheduler import Scheduler
from infinexa.server.main import _put_back
from test_server import OWN, Server, ask

PASSWORD = 'a very long password'
SEAL = 'the password of the file'


@pytest.fixture(autouse=True)
def cheap(monkeypatch):
    """The real cost of a key is tried in test_sealed.py."""
    monkeypatch.setattr(sealed, 'COST', (14, 8, 1))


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
        # The version before had no files of records to count.
        m.setattr(backups, '_COUNTED', {n: sql for n, sql in backups._COUNTED.items() if n != 'files'})
        Database(old / FILE).audit('Made by the version before')
        with closing(sqlite3.connect(old / FILE)) as c:
            c.execute("insert into workflows(id,name,owner,version,created) values('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa','x','local',1,1)")
            c.execute("insert into versions values('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',1,'{}','b',1,'x')")
            c.execute(
                'insert into runs(id,workflow,version,owner,reason,start_key,state,started) values(?,?,1,?,?,?,?,1)',
                ('b' * 32, 'a' * 32, 'local', 'x', 'k', 'Running'),
            )
            c.execute("insert into run_steps(run,step,n,state) values('bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb','a',0,'Running')")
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


# With a password.


@pytest.fixture
def locked(full, tmp_path):
    answer = full.client().post('/api/backup', json={'password': SEAL})
    assert answer.status_code == 200, answer.text
    assert '.sealed' in answer.headers['content-disposition']
    (tmp_path / 'backup.sealed').write_bytes(answer.content)
    return tmp_path / 'backup.sealed'


def left(root) -> list[str]:
    """Everything of a backup that lies in a data folder."""
    found = [*root.glob('work/*'), *root.glob('restore*'), *root.glob('backups/**/*.part')]
    return sorted(p.relative_to(root).as_posix() for p in found)


def test_a_look_into_a_sealed_file_before_it_is_put_back(full, locked, tmp_path):
    new = server(tmp_path / 'new')
    owner = new.client()
    size = locked.stat().st_size
    assert ok(owner.post('/api/backup/file', content=locked.read_bytes())) == {'locked': True, 'size': size}
    state = ok(owner.get('/api/backup'))
    assert (state['locked'], state['waiting'], state['no_password']) == ({'size': size}, None, '')
    wrong = owner.post('/api/backup/open', json={'password': 'the password of another'})
    assert wrong.status_code == 400
    assert 'password is not right' in wrong.json()['message']
    assert ok(owner.get('/api/backup'))['locked'], 'it can be tried again without sending the file again'
    assert left(new.services.root) == ['restore.sealed']

    found = ok(owner.post('/api/backup/open', json={'password': SEAL}))
    assert {k: v for k, v in found['holds'].items() if v} == {'apps': 1, 'runs': 1, 'chats': 1, 'projects': 1, 'people': 1, 'extensions': 1}
    assert (found['locked'], found['sealed'], found['size'], found['version']) == (False, True, size, backups.__version__)
    assert time.time() - 600 < found['made'] < time.time()
    assert found['off'] == {'automations': 1, 'approvals': 1, 'extensions': 1}
    assert 'sign-in passwords' in found['left_out'][0]
    assert 'until you approve them' in found['left_out'][1]
    assert ok(owner.get('/api/apps')) == [], 'looking changes nothing'
    assert ok(owner.get('/api/backup'))['locked'] is None

    ok(owner.post('/api/backup/restore'))
    assert backups.apply(new.services.root)
    assert ok(owner.get('/api/apps'))[0]['name'] == 'Look for lists'
    assert not any(w.active or w.approved for w in Services(new.services.root, MemoryVault()).workflows.all())
    assert left(new.services.root) == []


def test_the_password_is_nowhere(full, locked, tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    new = server(tmp_path / 'new')
    owner = new.client()
    ok(owner.post('/api/backup/file', content=locked.read_bytes()))
    refused = owner.post('/api/backup/open', json={'password': 'another secret word'})
    ok(owner.post('/api/backup/open', json={'password': SEAL}))
    ok(full.client().post('/api/backup/kept', json={'password': SEAL}))
    places_ = [f.read_bytes() for folder in (full.services.root, new.services.root) for f in folder.rglob('*') if f.is_file()]
    for word in (SEAL, 'another secret word'):
        assert word not in caplog.text
        assert word not in refused.text
        assert not any(word.encode() in content for content in [*places_, locked.read_bytes()])


@pytest.mark.parametrize('password', ['', 'short', 'x' * 201])
def test_a_password_that_is_refused_never_gives_a_readable_file(full, password):
    for path in ('', '/kept'):
        answer = full.client().post(f'/api/backup{path}', json={'password': password})
        assert answer.status_code == 400
        assert 'Enter a password' in answer.json()['message']
    assert left(full.services.root) == []
    assert backups.kept(full.services.root) == []


def test_without_the_library_nothing_is_made_unencrypted_instead(full, monkeypatch):
    def none():
        raise sealed.Unavailable('This computer has no OpenSSL 3.')

    monkeypatch.setattr(sealed, '_library', none)
    owner = full.client()
    assert 'OpenSSL 3' in ok(owner.get('/api/backup'))['no_password']
    answer = owner.post('/api/backup', json={'password': SEAL})
    assert (answer.status_code, answer.json()['message']) == (400, 'This computer has no OpenSSL 3.')
    assert owner.post('/api/backup').status_code == 200, 'one without a password is still possible'


def test_only_the_owner_of_the_computer_opens_or_keeps_one(full):
    kept = ok(full.client().post('/api/backup/kept', json={}))['name']
    for role in (Role.OWNER, Role.VIEWER):
        client = full.client(full.people.add(f'Other {role}', PASSWORD, 'personal', role))
        for method, path in (('POST', 'open'), ('POST', 'kept'), ('GET', f'kept/{kept}'), ('DELETE', f'kept/{kept}')):
            assert client.request(method, f'/api/backup/{path}', json={}).status_code == 403, path
            assert full.client('').request(method, f'/api/backup/{path}', json={}).status_code == 401, path
    assert backups.kept(full.services.root)


def test_no_key_password_or_address_is_in_a_sealed_file(full, locked):
    with closing(sqlite3.connect(full.services.database.path)) as c:
        password = c.execute("select password from users where name='Rita'").fetchone()[0]
    with sealed.opened(locked, SEAL) as inside, zipfile.ZipFile(inside) as pack:
        content = b''.join(pack.read(n) for n in pack.namelist())
    assert b'Look for lists' in content
    assert b'Look for lists' not in locked.read_bytes()
    for secret in (password.encode(), b'sk-secret-of-the-test', b'models.example'):
        assert secret not in content


# Formats, damage and room.


@pytest.mark.parametrize('content', [{}, {'data.sqlite': b'x'}])
def test_a_newer_format_is_refused_in_plain_words(tmp_path, content):
    with zipfile.ZipFile(tmp_path / 'newer.zip', 'w') as pack:
        for name, data in {'about.json': json.dumps({'format': backups.FORMAT.replace('/1', '/2')}), **content}.items():
            pack.writestr(name, data)
    root = server(tmp_path / 'new').services.root
    with pytest.raises(ValueError, match='A newer version made this backup'):
        backups.receive(root, tmp_path / 'newer.zip')
    assert left(root) == []


@pytest.mark.parametrize('made', [float('nan'), float('inf'), -1, 1e300])
def test_a_date_that_no_calendar_has_is_refused(file, tmp_path, made):
    root = server(tmp_path / 'new').services.root
    with pytest.raises(ValueError, match='damaged'):
        backups.check(root, changed(file, tmp_path, about={'made': made}))


@pytest.mark.parametrize('kind', ['open', 'sealed'])
def test_damage_at_any_place_leaves_nothing_behind(file, locked, tmp_path, kind):
    source, password = (file, '') if kind == 'open' else (locked, SEAL)
    root = server(tmp_path / 'new').services.root
    before = (root / FILE).read_bytes()
    whole = source.read_bytes()
    good = backups._unpack(source, None, password)
    broken = tmp_path / 'broken'
    refused = 0
    for n in range(40):
        at = n * (len(whole) - 1) // 39
        broken.write_bytes(whole[:at] + bytes([whole[at] ^ 0x55]) + whole[at + 1 :])
        try:
            # A date inside the zip file may change without any harm. Then all of the content is still the same.
            assert backups._unpack(broken, None, password) == good
        except backups._BROKEN:
            refused += 1
            with pytest.raises(ValueError, match=r'damaged|no backup|not right|does not belong|newer version'):
                backups.check(root, broken, password)
            assert left(root) == []
    assert refused == 40 if kind == 'sealed' else refused > 30
    for size in (0, 10, len(whole) // 2, len(whole) - 1):
        broken.write_bytes(whole[:size])
        with pytest.raises(ValueError, match=r'damaged|no backup|has a password'):
            backups.check(root, broken, password)
    assert left(root) == []
    assert (root / FILE).read_bytes() == before


def test_a_damaged_sealed_file_is_told_apart_from_a_wrong_password(locked, tmp_path):
    new = server(tmp_path / 'new')
    whole = bytearray(locked.read_bytes())
    whole[-1] ^= 1
    ok(new.client().post('/api/backup/file', content=bytes(whole)))
    answer = new.client().post('/api/backup/open', json={'password': SEAL})
    assert 'damaged' in answer.json()['message']
    assert ok(new.client().get('/api/backup'))['locked'] is None, 'no password would open it'


def test_too_little_room_is_said_before_and_during_and_changes_nothing(full, locked, tmp_path, monkeypatch):
    new = server(tmp_path / 'new').services.root
    old = full.services.root
    first = backups.keep(old, SEAL)
    with monkeypatch.context() as m:
        m.setattr(backups.shutil, 'disk_usage', lambda _: type('Usage', (), {'free': 5_000_000}))
        for act in (lambda: backups.keep(old, SEAL, 1), lambda: backups.check(new, locked, SEAL)):
            with pytest.raises(backups.NoRoom, match='5 MB are free'):
                act()

    def full_drive(*a, **k):
        raise OSError(errno.ENOSPC, 'No space left on device', str(old / 'private name'))

    with monkeypatch.context() as m:
        m.setattr(sealed.Writer, '_part', full_drive)
        with pytest.raises(backups.NoRoom, match='drive is full') as why:
            backups.keep(old, SEAL, 1)
        assert 'private name' not in str(why.value)
    assert [e['name'] for e in backups.kept(old)] == [first['name']], 'the earlier one is not given up for one that failed'
    assert left(old) == left(new) == []

    # SQLite itself says it while the data are put back.
    backups.check(new, locked, SEAL)
    backups.agree(new)
    before = tables(new / FILE)
    real = sqlite3.connect

    class Small(sqlite3.Connection):
        def backup(self, target, **k):
            if self.execute('pragma database_list').fetchone()[2].endswith(str(Path(backups.RESTORE) / FILE)):
                target.execute(f'pragma max_page_count={target.execute("pragma page_count").fetchone()[0]}')
                target.execute('create table filler as with recursive n(i) as (select 1 union all select i+1 from n) select randomblob(4000) from n')
            super().backup(target, **k)

    with monkeypatch.context() as m:
        m.setattr(backups.sqlite3, 'connect', lambda *a, **k: real(*a, **k | {'factory': Small}))
        assert not backups.apply(new)
    assert 'drive is full' in backups.problem(new)
    assert tables(new / FILE) == before
    assert not (new / backups.RESTORE / FILE).exists(), 'readable data of a sealed file do not stay'
    backups.check(new, locked, SEAL)
    backups.agree(new)
    assert backups.apply(new)


def test_data_that_are_damaged_give_no_backup(tmp_path, monkeypatch):
    root = server(tmp_path / 'new').services.root
    monkeypatch.setattr(backups, '_unpack', lambda *a: {'id': 'another'})
    with pytest.raises(ValueError, match='damaged'):
        backups.make(root, tmp_path / 'x.zip')
    assert not list(tmp_path.glob('x.zip*'))


def test_two_at_the_same_time_do_not_mix(file, tmp_path):
    import threading

    root = server(tmp_path / 'new').services.root
    inside, go = threading.Event(), threading.Event()

    def hold():
        with backups._alone():
            inside.set()
            go.wait(20)

    other = threading.Thread(target=hold)
    other.start()
    try:
        assert inside.wait(20)
        for act in (lambda: backups.check(root, file), lambda: backups.keep(root), lambda: backups.drop(root)):
            with pytest.raises(backups.Busy):
                act()
    finally:
        go.set()
        other.join()
    backups.check(root, file)


# An end of the process at the worst moment. A real one is ended, so that nothing in it can tidy up.

CHILD = """
import sqlite3, sys, threading
from pathlib import Path
from infinexa.persistence import backups, sealed
root, file, what, password = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sealed.COST = (14, 8, 1)
def here(*a, **k):
    print('here', flush=True)
    threading.Event().wait()
if what == 'make':
    sealed.Writer.finish = here
    backups.keep(root, password, 1)
if what == 'verify':
    real, sealed.opened = sealed.opened, here
    backups.keep(root, password, 1)
if what == 'check':
    backups._disarm = here
    backups.check(root, file, password)
if what == 'apply':
    class Slow(sqlite3.Connection):
        def backup(self, target, **k):
            path = self.execute('pragma database_list').fetchone()[2]
            if not path.endswith(str(Path('restore') / backups.FILE)):
                return super().backup(target)
            total = []
            def half(status, rest, all):
                if rest < all // 2:
                    here()
            super().backup(target, pages=1, progress=half)
    real = sqlite3.connect
    sqlite3.connect = lambda *a, **k: real(*a, **k | {'factory': Slow})
    backups.apply(root)
"""


def ended_in(what: str, root, file) -> None:
    # Python itself and not the launcher of the environment. That one would end first, while the other still has the files open.
    python = getattr(sys, '_base_executable', sys.executable)
    env = {**os.environ, 'PYTHONPATH': os.pathsep.join([str(Path(backups.__file__).parents[2]), *(p for p in sys.path if p.endswith('site-packages'))])}
    child = subprocess.Popen(
        [python, '-c', CHILD, str(root), str(file), what, SEAL], env=env, stdout=subprocess.PIPE, text=True,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
    )  # fmt: skip
    try:
        assert child.stdout
        assert child.stdout.readline() == 'here\n'
    finally:
        child.kill()
        child.wait()
        if child.stdout:
            child.stdout.close()


@pytest.mark.parametrize('what', ['make', 'verify'])
def test_an_end_while_one_is_made_leaves_no_half_file(full, what):
    root = full.services.root
    first = backups.keep(root, SEAL)
    before = tables(root / FILE)
    ended_in(what, root, root)
    assert left(root), 'otherwise this test shows nothing'
    assert [e['name'] for e in backups.kept(root)] == [first['name']]
    assert [p.name for p in (root / backups.KEPT).iterdir() if p.suffix == sealed.ENDING] == [first['name']]
    backups.tidy(root)
    assert left(root) == []
    assert tables(root / FILE) == before
    second = backups.keep(root, SEAL, 1)
    assert second['removed'] == [first['name']]
    assert backups._unpack(root / backups.KEPT / second['name'], None, SEAL)


def test_an_end_while_one_is_looked_at_or_put_back_changes_nothing_and_can_be_repeated(locked, tmp_path):
    root = server(tmp_path / 'new').services.root
    before = tables(root / FILE)
    ended_in('check', root, locked)
    assert backups.waiting(root) is None
    assert left(root)
    backups.tidy(root)
    assert left(root) == []

    backups.check(root, locked, SEAL)
    backups.agree(root)
    ended_in('apply', root, locked)
    assert tables(root / FILE) == before, 'half of it is nothing'
    # The next start goes on by itself.
    assert backups.agreed(root)
    _put_back(root)
    backups.tidy(root)
    assert left(root) == []
    assert tables(root / FILE)['apps'] == 1


def test_readable_data_of_a_sealed_file_do_not_wait_for_another_start(file, locked, tmp_path):
    root = server(tmp_path / 'new').services.root
    backups.check(root, locked, SEAL)
    backups.tidy(root)
    assert left(root) == []
    backups.receive(root, locked)
    backups.tidy(root)
    assert left(root) == []
    # One without a password was readable anyway, and waits as before.
    backups.check(root, file)
    backups.tidy(root)
    assert backups.waiting(root)
    backups.failed(root, 'why')
    backups.tidy(root)
    assert backups.problem(root) == 'why'


# Keeping only some.


def test_only_old_backups_that_this_program_made_go(full):
    owner, root = full.client(), full.services.root
    made = [ok(owner.post('/api/backup/kept', json={'password': SEAL} if n % 2 else {})) for n in range(4)]
    folder = root / backups.KEPT
    # A copy with a fitting name, one of ours with other content, notes of the person, and the copies that the program makes for updates.
    others = [folder / made[0]['name'].replace('backup-2', 'backup-1'), folder / 'holiday.zip', root / 'backups' / 'version-3.sqlite']
    others[0].write_bytes((folder / made[0]['name']).read_bytes())
    others[1].write_bytes(b'mine')
    others[2].write_bytes(b'mine')
    changed_one = folder / made[1]['name']
    changed_one.write_bytes(bytes(changed_one.stat().st_size))

    full.services.settings.set('preferences', {'device': {'privacy.keep_backups': '2'}})
    last = ok(owner.post('/api/backup/kept', json={'password': SEAL}))
    assert last['removed'] == [made[0]['name'], made[2]['name']]
    state = ok(owner.get('/api/backup'))['kept']
    assert [e['name'] for e in state] == [last['name'], made[3]['name']]
    assert (state[0]['sealed'], state[0]['size']) == (True, (folder / last['name']).stat().st_size)
    assert all(p.exists() for p in [*others, changed_one])

    assert ok_bytes(owner.get(f'/api/backup/kept/{last["name"]}')) == (folder / last['name']).read_bytes()
    ok(owner.request('DELETE', f'/api/backup/kept/{last["name"]}', json={}))
    assert not (folder / last['name']).exists()
    for name in (last['name'], 'holiday.zip', others[0].name, '..%5Cversion-3.sqlite', 'made.json'):
        assert owner.get(f'/api/backup/kept/{name}').status_code in (400, 404), name
        assert owner.request('DELETE', f'/api/backup/kept/{name}', json={}).status_code in (400, 404), name
    assert all(p.exists() for p in others)


def ok_bytes(answer) -> bytes:
    assert answer.status_code == 200, answer.text
    return answer.content


def test_nothing_goes_when_the_list_is_broken_or_the_new_one_is_not_whole(full, monkeypatch):
    root = full.services.root
    first = backups.keep(root)
    with monkeypatch.context() as m:
        m.setattr(backups, '_unpack', lambda *a: {'id': 'another'})
        with pytest.raises(ValueError, match='damaged'):
            backups.keep(root, None, 1)
    assert [e['name'] for e in backups.kept(root)] == [first['name']]
    (root / backups.KEPT / 'made.json').write_text('{broken', encoding='utf-8')
    assert backups.keep(root, None, 1)['removed'] == []
    assert (root / backups.KEPT / first['name']).exists()


# In another folder, as on another computer.


def everything(owner) -> dict:
    """What a person sees of their data, through the same addresses as the interface."""
    apps = ok(owner.get('/api/apps'))
    chats = ok(owner.get('/api/chats'))
    details = {a['id']: ok(owner.get(f'/api/apps/{a["id"]}')) for a in apps}
    return {
        'apps': {a['name']: (details[a['id']]['definition'], details[a['id']]['values']) for a in apps},
        'records': [ok(owner.get(f'/api/apps/{a["id"]}/data/book'))['rows'] for a in apps if a['name'] == 'Library'],
        'chats': {c['id']: [(m['role'], m['text']) for m in ok(owner.get(f'/api/chats/{c["id"]}'))['messages']] for c in chats},
        'memory': [(m['name'], m['value']) for m in ok(owner.get('/api/memory'))],
        'preferences': ok(owner.get('/api/me'))['preferences'],
        'projects': [p['name'] for p in ok(owner.get('/api/projects'))],
    }


@pytest.mark.parametrize('password', [None, SEAL])
def test_everything_is_the_same_in_another_folder_and_nothing_starts(full, tmp_path, monkeypatch, password):
    owner = full.client()
    books = entity('book', 'Book', 'Books', 'name', [field('name', 'Name', required=True), field('pages', 'Pages', 'number')])
    library = ok(owner.post('/api/apps', json={'definition': described('Library', {'entities': [books]}), 'values': {}}))
    for name, pages in (('Atlas of rivers', 320), ('Ümlaut and 日本語', 12)):
        ok(owner.post(f'/api/apps/{library["id"]}/data/book', json={'values': {'name': name, 'pages': pages}}))
    ok(owner.post('/api/memory', json={'name': 'work folder', 'value': 'the one on the second drive'}))
    ok(owner.put('/api/preferences/appearance.theme', json={'value': 'dark', 'scope': 'user'}))
    # An automation that is approved, switched on and overdue.
    inputs = [{'name': 'when', 'label': 'When', 'kind': 'schedule'}]
    when = {'on': True, 'cron': '0 * * * *', 'zone': 'Europe/London', 'missed': 'run_once'}
    steps = [{'id': 'space', 'capability': 'system.disk_space', 'params': {'folder': str(tmp_path), 'minimumGB': 0}}]
    definition = {'name': 'Each hour', 'trigger': {'kind': 'schedule', 'schedule': 'when'}, 'inputs': inputs, 'steps': steps}
    timed = ok(owner.post('/api/apps', json={'definition': definition, 'values': {'when': when}}))
    ok(owner.post(f'/api/apps/{timed["id"]}/approve', json={'version': 1}))
    before = everything(owner)
    assert before['records'][0], 'otherwise this test shows nothing'
    assert before['chats']
    backups.make(full.services.root, tmp_path / 'b', password)

    home = tmp_path / 'elsewhere'
    monkeypatch.setenv(places.VARIABLE, str(home))
    root = places.data_folder()
    assert root == home.resolve()
    new = server(root)
    found = backups.check(root, tmp_path / 'b', password or '')
    assert found['off']['automations'] >= 1
    backups.agree(root)
    _put_back(root)
    backups.tidy(root)
    assert backups.problem(root) == ''

    assert everything(new.client()) == before

    def starts(place, later: float) -> int:
        """What the clock of the background process would start in a day."""
        runs = Executor(Database(place / FILE))
        known = len(runs.runs.recent())
        Scheduler(runs.workflows, runs.settings, {Owner.LOCAL: LocalEngine(runs)}, lambda: later).tick()
        wait_for(lambda: all(r.finished for r in runs.runs.recent()), what='the end of the runs')
        return len(runs.runs.recent()) - known

    tomorrow = time.time() + 86_400
    assert starts(root, tomorrow) == 0
    assert starts(full.services.root, tomorrow) == 1, 'where it was approved, the same clock starts it'


def test_preferences_of_a_file_are_only_what_a_person_could_choose():
    stored = {'device': {'security.hours': 1_000_000, 'privacy.keep_runs': '90'}, 'user:x': {'no.such': 1, 'privacy.drafts': 'yes'}, 'broken': 5}
    good = preferences.fitting(stored)
    assert 'security.hours' not in good['device']
    assert good['device'].keys() <= {'privacy.keep_runs'}
    assert 'user:x' not in good
    assert preferences.fitting(['nothing']) == {}


def test_a_restored_file_cannot_set_a_preference_beyond_its_limits(full, tmp_path):
    file, root = tmp_path / 'b.zip', server(tmp_path / 'new').services.root
    # As somebody could write it who has the file.
    full.services.settings.set('preferences', {'device': {'security.hours': 1_000_000}})
    backups.make(full.services.root, file)
    backups.check(root, file)
    backups.agree(root)
    assert backups.apply(root)
    assert Services(root, MemoryVault()).settings.get('preferences') == {}


def test_a_damaged_entry_of_the_list_hurts_no_other_backup(full):
    root = full.services.root
    first = backups.keep(root)['name']
    second = backups.keep(root)['name']
    listed = root / backups.KEPT / 'made.json'
    entries = json.loads(listed.read_text(encoding='utf-8'))
    del entries[0]['sha256']
    listed.write_text(json.dumps([*entries, 'nothing', {'name': first}]), encoding='utf-8')
    assert [k['name'] for k in backups.kept(root)] == [second]
    third = backups.keep(root, newest=1)
    assert third['removed'] == [second]
    assert (root / backups.KEPT / first).is_file(), 'what is not surely ours is not deleted'


def test_a_password_in_the_wrong_place_does_not_come_back(full):
    owner = full.client()
    for body in ({'password': ['Winter77 secret']}, {'pasword': 'Winter77 secret'}):
        answer = owner.post('/api/backup/open', json=body)
        assert answer.status_code in (400, 422)
        assert 'Winter77' not in answer.text


def test_only_one_backup_is_made_at_a_time(full, tmp_path):
    done = []

    def other() -> None:
        try:
            backups.make(full.services.root, tmp_path / 'b.zip')
        except backups.Busy as error:
            done.append(str(error))

    with backups._alone():
        thread = threading.Thread(target=other)
        thread.start()
        thread.join(20)
    assert done
    assert not (tmp_path / 'b.zip').exists()


def test_a_file_where_the_folder_should_be_is_said_without_a_path(full):
    root = full.services.root
    (root / backups.KEPT).parent.mkdir(exist_ok=True)
    (root / backups.KEPT).write_text('x', encoding='utf-8')
    answer = full.client().post('/api/backup/kept', json={})
    assert answer.status_code == 400
    assert str(root) not in answer.text
    assert 'a file stands where their folder should be' in answer.text
