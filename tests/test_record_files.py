"""Files in records, through the web API as the interface uses them: names in any writing, limits, rights, deleting and backups."""

import sqlite3
import zipfile
from contextlib import closing
from hashlib import sha256
from urllib.parse import quote, unquote

import pytest

from data_apps import monday
from infinexa.app.context import Contexts
from infinexa.app.studio import Studio
from infinexa.domain import files
from infinexa.persistence import backups
from infinexa.persistence.database import FILE
from test_data import Business, ask_leave, leave_office, ok, refused
from test_server import OWN, Server

PDF = b'%PDF-1.7\nthe note of the doctor'
# Hindi, Gujarati, Japanese, Arabic and Hebrew, which are written from right to left, and a joined emoji.
NAMES = ['डॉक्टर की पर्ची.pdf', 'ડૉક્ટરની ચિઠ્ઠી.pdf', '医師の診断書.pdf', 'تقرير الطبيب.pdf', 'אישור רפואי.pdf', 'family 👨‍👩‍👧 photo.pdf']


@pytest.fixture
def server(root) -> Server:
    return Server(root)


@pytest.fixture
def office(server):
    business, who = leave_office(server)
    first, asha = who['asha']
    ident = ok(ask_leave(business, asha, who['annual'], monday(1).isoformat(), monday(1).isoformat(), employee=first))['id']
    return business, who, ident


def url(business: Business, record: str, entity: str = 'request') -> str:
    return f'/api/apps/{business.id}/data/{entity}/{record}/files'


def listed(business, record, client=None, entity='request') -> dict:
    return ok((client or business.owner).get(url(business, record, entity)))


def add(business, record, name, content=PDF, client=None, entity='request', revision=None):
    client = client or business.owner
    if revision is None:
        revision = listed(business, record, entity=entity)['revision']
    return client.post(f'{url(business, record, entity)}?revision={revision}', content=content, headers={'X-File-Name': quote(name)})


def download(business, ident, client=None):
    return (client or business.owner).get(f'/api/apps/{business.id}/files/{ident}')


def stored(server) -> list:
    return server.services.database.read('select name,size from record_files')


@pytest.mark.parametrize('name', NAMES)
def test_a_name_in_any_writing_comes_back_as_it_was(office, name):
    business, _, record = office
    ident = ok(add(business, record, name))['id']
    assert [f['name'] for f in listed(business, record)['files']] == [name]
    answer = download(business, ident)
    assert answer.status_code == 200 and answer.content == PDF
    assert answer.headers['content-type'] == 'application/octet-stream' and answer.headers['x-content-type-options'] == 'nosniff'
    disposition = answer.headers['content-disposition']
    assert disposition.startswith("attachment; filename*=UTF-8''") and unquote(disposition.split("''", 1)[1]) == name


@pytest.mark.parametrize(
    ('given', 'kept'),
    [
        ('C:\\Users\\somebody\\Документы\\बिल.pdf', 'बिल.pdf'),
        ('../../../etc/passwd.txt', 'passwd.txt'),
        ('/home/a/ファイル/領収書.pdf', '領収書.pdf'),
        ('  report.PDF. ', 'report.PDF'),
    ],
)
def test_a_path_leaves_only_the_name(given, kept):
    assert files.name_of(given) == kept


@pytest.mark.parametrize('name', ['', '..', 'folder/', 'a\x00.pdf', 'a\r\nb.pdf', 'invoice\u202efdp.exe', 'x' * 201 + '.pdf'])
def test_a_name_that_could_mislead_is_refused(name):
    with pytest.raises(ValueError, match='name'):
        files.name_of(name)


@pytest.mark.parametrize(
    ('name', 'content', 'words'),
    [
        ('setup.exe', b'MZ\x90', 'kind of file'),
        ('page.html', b'<script></script>', 'kind of file'),
        ('picture.svg', b'<svg/>', 'kind of file'),
        ('run.ps1', b'ls', 'kind of file'),
        ('nothing', b'text', 'kind of file'),
        ('renamed.pdf', b'MZ\x90', 'not what its name says'),
        ('renamed.webp', b'RIFF1234WAVE', 'not what its name says'),
        ('binary.txt', b'MZ\x00\x01', 'not what its name says'),
        ('empty.pdf', b'', 'empty'),
    ],
)
def test_the_kind_is_checked_by_name_and_content(office, name, content, words):
    business, _, record = office
    refused(add(business, record, name, content), words)
    assert stored(business.server) == []


@pytest.mark.parametrize(
    ('name', 'content'),
    [
        ('a.png', b'\x89PNG\r\n\x1a\n1'),
        ('a.JPG', b'\xff\xd8\xff1'),
        ('a.docx', b'PK\x03\x041'),
        ('a.webp', b'RIFF1234WEBP1'),
        ('a.txt', 'नमस्ते'.encode()),
        ('a.csv', 'こんにちは'.encode('utf-16')),
        ('a.csv', 'こんにちは'.encode('shift_jis')),
    ],
)
def test_documents_pictures_and_text_of_any_writing_are_taken(name, content):
    files.check(name, content)


def test_the_size_and_the_number_are_limited(office, monkeypatch):
    business, _, record = office
    large = PDF + b'x' * (files.LARGEST - len(PDF))
    ok(add(business, record, 'just.pdf', large))
    answer = add(business, record, 'over.pdf', large + b'x')
    assert answer.status_code == 413
    # An address that takes no file keeps the usual limit.
    assert business.owner.post(f'/api/apps/{business.id}/data/request', content=large).status_code == 413
    for n in range(files.MOST_PER_RECORD - 1):
        ok(add(business, record, f'{n}.pdf'))
    refused(add(business, record, 'eleventh.pdf'), 'at most 10 files')
    monkeypatch.setattr(files, 'MOST_IN_ALL', len(large) + 100)
    other = ok(ask_leave(business, business.owner, ok_type(business), monday(2).isoformat(), monday(2).isoformat(), employee=first_employee(business)))['id']
    refused(add(business, other, 'more.pdf', PDF + b'x' * 500), 'of files can be kept')


def ok_type(business):
    return business.rows('leave_type')[0]['id']


def first_employee(business):
    return business.rows('employee')[0]['id']


def test_rights_of_the_record_are_the_rights_of_its_files(office):
    business, who, record = office
    _, asha = who['asha']
    _, ben = who['ben']
    meera = who['manager']
    ident = ok(add(business, record, 'note.pdf', client=asha))['id']
    assert [f['by'] for f in listed(business, record, meera)['files']] == ['Asha']
    assert download(business, ident, meera).content == PDF
    # The manager may see the request but not change it.
    assert listed(business, record, meera)['change'] is False
    refused(add(business, record, 'more.pdf', client=meera), 'may not change')
    refused(meera.post(f'{url(business, record)}/{ident}/remove', json={'revision': listed(business, record)['revision']}), 'may not change')
    # Another employee sees neither the record nor the file, in the same words as for one that does not exist.
    for answer in (ben.get(url(business, record)), download(business, ident, ben), add(business, record, 'x.pdf', client=ben)):
        refused(answer, 'no longer exists')
    # The record of one kind does not answer under another, and a file does not answer under another record.
    refused(business.owner.get(url(business, record, 'department')), 'no longer exists')
    other = ok(ask_leave(business, asha, ok_type(business), monday(2).isoformat(), monday(2).isoformat()))['id']
    refused(asha.post(f'{url(business, other)}/{ident}/remove', json={'revision': listed(business, other)['revision']}), 'no longer exists')
    assert business.server.client('').get(f'/api/apps/{business.id}/files/{ident}').status_code == 401
    assert len(stored(business.server)) == 1


def test_another_workspace_reaches_nothing(office):
    business, _, record = office
    ident = ok(add(business, record, 'note.pdf'))['id']
    server = business.server
    elsewhere = server.people.add_workspace('Elsewhere', 'owner')
    other = server.client('owner', elsewhere)
    for answer in (other.get(f'/api/apps/{business.id}/files/{ident}'), other.get(url(business, record))):
        assert answer.status_code in (400, 404), answer.text


def test_a_page_from_elsewhere_cannot_add_a_file(office):
    business, _, record = office
    answer = business.owner.post(f'{url(business, record)}?revision=1', content=PDF, headers={'Origin': 'http://example.com', 'X-File-Name': 'a.pdf'})
    assert answer.status_code == 403 and OWN['Origin'] != 'http://example.com'


def test_a_change_of_files_is_a_change_of_the_record(office):
    business, who, record = office
    _, asha = who['asha']
    seen = business.row('request', record)['revision']
    ident = ok(add(business, record, 'note.pdf', client=asha))['id']
    assert business.row('request', record)['files'] == 1
    # Who saw the record without the file cannot decide about it now.
    refused(who['manager'].post(f'/api/apps/{business.id}/data/request/{record}/move', json={'move': 'approve', 'revision': seen}), 'in the meantime')
    refused(add(business, record, 'late.pdf', client=asha, revision=seen), 'in the meantime')
    ok(asha.post(f'{url(business, record)}/{ident}/remove', json={'revision': listed(business, record)['revision']}))
    actions = [h['action'] for h in ok(business.owner.get(f'/api/apps/{business.id}/records/{record}/history'))]
    assert actions[:2] == ['deleted the file “note.pdf”', 'added the file “note.pdf”']
    ok(add(business, record, 'kept.pdf'))
    ok(business.move('request', record, 'approve', who['manager']))
    refused(add(business, record, 'after.pdf', client=asha), 'can no longer be changed')
    assert listed(business, record, asha)['change'] is False and len(listed(business, record, asha)['files']) == 1


def test_deleting_the_record_or_the_app_deletes_its_files(office):
    business, _, record = office
    root = business.server.services.root
    ident = ok(add(business, record, 'secret-name.pdf', b'%PDF-only-in-this-file'))['id']
    ok(business.owner.post(f'/api/apps/{business.id}/data/request/{record}/remove', json={'revision': listed(business, record)['revision']}))
    assert stored(business.server) == []
    refused(download(business, ident), 'no longer exists')
    with closing(sqlite3.connect(root / FILE)) as c:
        c.execute('pragma wal_checkpoint(truncate)')
    assert b'%PDF-only-in-this-file' not in (root / FILE).read_bytes()
    second = ok(ask_leave(business, business.owner, ok_type(business), monday(3).isoformat(), monday(3).isoformat(), employee=first_employee(business)))['id']
    ok(add(business, second, 'note.pdf'))
    ok(business.owner.request('DELETE', f'/api/apps/{business.id}', json={}))
    assert stored(business.server) == []


def test_a_file_is_never_part_of_what_a_provider_gets(office):
    business, _, record = office
    ok(add(business, record, 'very-private-name.txt', b'very private words'))
    services = business.server.services
    saved = Studio(services).store.get('personal', business.id)
    part = Contexts(Studio(services))._record('personal', 'owner', saved, record)
    assert part.text and 'very-private' not in part.text and 'very private' not in part.text


def test_a_backup_brings_the_files_back_in_a_folder_with_a_name_in_any_writing(office, tmp_path):
    business, _, record = office
    for name in NAMES:
        ok(add(business, record, name))
    root = business.server.services.root
    target = tmp_path / 'backup.zip'
    backups.make(root, target)
    place = tmp_path / 'डेटा ફાઇલ データ بيانات'
    place.mkdir()
    other = Server(place)
    about = backups.receive(place, _copy(target, tmp_path))
    assert about['holds']['files'] == len(NAMES)
    backups.agree(place)
    assert backups.apply(place)
    with closing(sqlite3.connect(place / FILE)) as c:
        found = c.execute('select name,content from record_files order by rowid').fetchall()
    assert found == [(n, PDF) for n in NAMES] and other


def _copy(file, tmp_path):
    made = tmp_path / 'chosen.zip'
    made.write_bytes(file.read_bytes())
    return made


def test_a_very_long_name_is_refused_by_its_length_before_it_is_normalised(monkeypatch):
    seen = []
    real = files.unicodedata.normalize
    monkeypatch.setattr(files.unicodedata, 'normalize', lambda form, text: (seen.append(len(text)), real(form, text))[1])
    for name in ('x' * 5_000_000 + '.pdf', 'e\u0301' * 1_000_000 + '.pdf'):
        with pytest.raises(ValueError, match='longer'):
            files.name_of(name)
    assert max(seen, default=0) <= 5 * files.LONGEST_NAME
    assert files.name_of('e\u0301' * 100 + '.pdf') == 'é' * 100 + '.pdf'


@pytest.mark.parametrize(
    'sql',
    [
        "update record_files set name='run.exe'",
        "update record_files set name='../../x.pdf'",
        "update record_files set content=x'4d5a', size=2",
        "update record_files set content='text', size=4",
        'update record_files set size=3',
        f'update record_files set content=zeroblob({files.LARGEST + 1}), size={files.LARGEST + 1}',
        "update record_files set record='nothing'",
        "update record_files set id='../../x'",
        "update record_files set id='a/b'",
        "update records set id='../../x' where id in (select record from record_files); update record_files set record='../../x'",
        "update record_files set name='" + 'x' * 5_000_000 + ".pdf'",
        'update records set removed=1 where id in (select record from record_files)',
        'insert into record_files select id||hex(randomblob(4)),app,record,name,size,author,added,content from record_files '
        'join (with recursive n(x) as (select 1 union all select x+1 from n where x<10) select x from n)',
    ],
)
def test_a_backup_cannot_bring_a_file_that_is_not_allowed(office, tmp_path, sql):
    business, _, record = office
    ok(add(business, record, 'note.pdf'))
    target = tmp_path / 'backup.zip'
    backups.make(business.server.services.root, target)
    with zipfile.ZipFile(target) as pack:
        held = {n: pack.read(n) for n in pack.namelist()}
    data = tmp_path / 'data.sqlite'
    data.write_bytes(held['data.sqlite'])
    with closing(sqlite3.connect(data)) as c:
        c.executescript(sql)
        c.commit()
    held['data.sqlite'] = data.read_bytes()
    about = backups.json.loads(held['about.json'])
    about['sha256'] = sha256(held['data.sqlite']).hexdigest()
    held['about.json'] = backups.json.dumps(about).encode()
    with zipfile.ZipFile(target, 'w') as pack:
        for name, content in held.items():
            pack.writestr(name, content)
    place = tmp_path / 'empty'
    place.mkdir()
    Server(place)
    with pytest.raises(backups.BadBackup, match=r'file of a record|not complete|record that is not|entry that is not'):
        backups.check(place, target)
    assert backups.waiting(place) is None
