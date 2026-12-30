"""Ids of every table that a backup brings go into addresses and paths, so each has the form that the program makes, or the backup is refused."""

import sqlite3
import zipfile
from contextlib import closing
from hashlib import sha256

import pytest

from data_apps import monday
from infinexa.domain import ids
from infinexa.persistence import backups
from infinexa.persistence.database import FILE
from test_data import ask_leave, leave_office, ok
from test_server import Server

GOOD = '0123456789abcdef0123456789abcdef'
# What a stranger can write: a step up, a query, a fragment, an encoded dot, a long one, letters that look like hexadecimal ones.
HOSTILE = [
    '../quit#',
    '..',
    '.',
    '',
    '?x=1',
    'a/b',
    'a\\b',
    '%2e%2e',
    'a b',
    'ａ' * 32,
    '\u0430' * 32,
    'A' * 32,
    GOOD + '0',
    GOOD[:-1],
    'x' * 100_000,
    'é' * 32,
]


def test_the_form_of_an_id():
    assert ids.is_ident(GOOD) and ids.is_id_of('apps', GOOD)
    assert ids.is_id_of('users', 'owner') and ids.is_id_of('workspaces', 'personal')
    assert not ids.is_id_of('apps', 'owner') and not ids.is_id_of('users', 'personal')
    for bad in [*HOSTILE, None, 5, b'a' * 32]:
        assert not ids.is_ident(bad)
        assert not ids.is_id_of('apps', bad)


@pytest.fixture
def made(root, tmp_path):
    server = Server(root)
    business, who = leave_office(server)
    first, asha = who['asha']
    ok(ask_leave(business, asha, who['annual'], monday(1).isoformat(), monday(1).isoformat(), employee=first))
    target = tmp_path / 'backup.zip'
    backups.make(business.server.services.root, target)
    return target


def _row(c: sqlite3.Connection, table: str, **given: str) -> None:
    """A row of the table that is complete and refers only to rows that exist, with the values that are given."""
    values = {}
    for _, name, kind, required, _, key in c.execute(f'pragma table_info("{table}")'):
        parent = next((f for f in c.execute(f'pragma foreign_key_list("{table}")') if f[3] == name), None)
        if name in given:
            values[name] = given[name]
        elif (table, name) in ids.HELD_IDS and required:
            values[name] = 'owner' if name == 'owner' else GOOD
        elif name == 'id' and kind.upper() == 'TEXT':
            values[name] = GOOD
        elif parent and required:
            values[name] = c.execute(f'select "{parent[4] or "id"}" from "{parent[2]}" order by rowid limit 1').fetchone()[0]
        elif kind.upper() in ('INTEGER', 'REAL'):
            values[name] = None if (key and name == 'id') else 0
        elif required:
            values[name] = GOOD if name == 'id' else ''
        else:
            values[name] = None
    c.execute(f'insert into "{table}"({",".join(values)}) values({",".join("?" * len(values))})', list(values.values()))


def _changed(target, tmp_path, make):
    """A backup like the one given, after make(connection) changed its database."""
    with zipfile.ZipFile(target) as pack:
        held = {n: pack.read(n) for n in pack.namelist()}
    data = tmp_path / 'data.sqlite'
    data.write_bytes(held['data.sqlite'])
    with closing(sqlite3.connect(data)) as c:
        make(c)
        c.commit()
    held['data.sqlite'] = data.read_bytes()
    about = backups.json.loads(held['about.json'])
    about['sha256'] = sha256(held['data.sqlite']).hexdigest()
    held['about.json'] = backups.json.dumps(about).encode()
    made = tmp_path / 'changed.zip'
    with zipfile.ZipFile(made, 'w') as pack:
        for name, content in held.items():
            pack.writestr(name, content)
    place = tmp_path / 'empty'
    place.mkdir()
    Server(place)
    return place, made


def test_a_backup_with_rows_of_every_table_in_the_right_form_is_taken(made, tmp_path):
    def make(c):
        for table in ('workflows', 'runs', 'projects', 'conversations', 'templates'):
            _row(c, table)

    place, target = _changed(made, tmp_path, make)
    assert backups.check(place, target)['id']


@pytest.mark.parametrize('table', ['apps', 'workflows', 'runs', 'conversations', 'projects', 'templates', 'users', 'workspaces', 'records'])
@pytest.mark.parametrize('bad', HOSTILE)
def test_a_backup_cannot_bring_an_id_of_a_table_that_is_not_as_the_program_makes_it(made, tmp_path, table, bad):
    def make(c):
        if table not in ('apps', 'records'):
            _row(c, table)
        c.execute('pragma foreign_keys=off')
        c.execute(f'update "{table}" set id=? where rowid=(select max(rowid) from "{table}")', (bad,))
        assert c.total_changes

    place, target = _changed(made, tmp_path, make)
    with pytest.raises(backups.BadBackup, match='not as this program makes it'):
        backups.check(place, target)
    assert backups.waiting(place) is None


@pytest.mark.parametrize(('table', 'column'), list(ids.HELD_IDS))
def test_a_backup_cannot_bring_an_id_held_in_another_table_in_a_wrong_form(made, tmp_path, table, column):
    def make(c):
        _row(c, table)
        c.execute('pragma foreign_keys=off')
        c.execute(f'update "{table}" set "{column}"=? where rowid=(select max(rowid) from "{table}")', ('../quit#',))

    place, target = _changed(made, tmp_path, make)
    with pytest.raises(backups.BadBackup, match='not as this program makes it'):
        backups.check(place, target)


def test_a_backup_cannot_bring_an_address_of_n8n_or_a_path_of_a_file_in_a_run(made, tmp_path):
    def make(c):
        _row(c, 'workflows')
        _row(c, 'runs')
        c.execute("update runs set owner='n8n', state='Running', finished=1, external='../workflows/ABC/publish#', files='[\"C:/secret.txt\"]'")
        _row(c, 'run_steps')
        c.execute('update run_steps set files=\'["C:/secret.txt"]\'')
        _row(c, 'run_rows')
        c.execute('update run_rows set files=\'["C:/secret.txt"]\'')

    place, target = _changed(made, tmp_path, make)
    backups.check(place, target)
    with closing(sqlite3.connect(place / backups.RESTORE / FILE)) as c:
        assert c.execute('select external,files from runs').fetchall() == [(None, '[]')]
        assert c.execute('select files from run_steps').fetchall() == [('[]',)]
        assert c.execute('select files from run_rows').fetchall() == [('[]',)]
        # Nobody can go on from such a run, as the files that it made are not known.
        assert backups.json.loads(c.execute("select value from settings where name='runs_without_files'").fetchone()[0]) == [GOOD]


@pytest.mark.parametrize('ident', ['../workflows/ABC/publish#', 'a?b=c', 'a/b', 'a%2fb', '%2e%2e', 'é' * 40, 'x' * 5000])
def test_an_id_stays_one_part_of_an_address_of_n8n(ident):
    import httpx

    from infinexa.engine.n8n.client import N8nClient

    seen = []
    client = N8nClient('http://n8n.test', 'KEY', httpx.MockTransport(lambda r: (seen.append(r.url), httpx.Response(200, json={}))[1]))
    for call in (client.stop, client.publish, client.unpublish, client.delete_workflow, client.delete_credential, client.execution):
        call(ident)
    client.update_workflow(ident, {})
    assert len(seen) == 7
    for url in seen:
        parts = url.raw_path.decode().split('/')
        assert url.host == 'n8n.test' and url.fragment == '' and b'?' not in url.raw_path.replace(b'?includeData=false', b'')
        assert parts[:3] == ['', 'api', 'v1'] and len(parts) in (5, 6) and '..' not in parts and '' not in parts[1:]


@pytest.mark.parametrize('ident', ['', '.', '..'])
def test_an_id_that_is_a_step_up_is_refused_for_n8n(ident):
    import httpx

    from infinexa.engine.n8n.client import N8nClient

    client = N8nClient('http://n8n.test', 'KEY', httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    with pytest.raises(ValueError, match='not one that n8n gives'):
        client.stop(ident)


def test_a_run_that_came_without_its_files_cannot_be_gone_on_from(tmp_path):
    from infinexa.persistence.database import Database
    from infinexa.persistence.runs import Runs

    database = Database(tmp_path / FILE)
    runs = Runs(database)
    assert not runs.without_files(GOOD)
    with database.write() as c:
        c.execute("insert into settings values('runs_without_files',?)", (backups.json.dumps([GOOD]),))
    assert runs.without_files(GOOD) and not runs.without_files('f' * 32)


def test_a_plan_stops_for_a_run_that_came_without_its_files_and_for_one_that_repeats_it():
    from types import SimpleNamespace

    from infinexa.domain.workflow import Owner
    from infinexa.persistence.recovery import Recovery
    from infinexa.persistence.runs import RunState

    before, after = 'a' * 32, 'b' * 32
    chain = {after: [before], before: [], 'c' * 32: []}
    runs = SimpleNamespace(
        without_files=lambda run: run == before,
        earlier=lambda run: iter(chain[run]),
        steps=lambda run: [],
        continued=lambda run: None,
        given=lambda run: {},
        started_after=lambda run: False,
    )
    saved = SimpleNamespace(id='w', workflow=SimpleNamespace(owner=Owner.LOCAL))
    for ident, stopped in ((before, True), (after, True), ('c' * 32, False)):
        run = SimpleNamespace(id=ident, workflow='w', finished=1, state=RunState.COMPLETED, owner=Owner.LOCAL, files=[])
        stops, _ = Recovery(None, runs)._outside(run, saved)
        assert any('came with a backup' in s for s in stops) is stopped
