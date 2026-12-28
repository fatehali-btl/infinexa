"""The web server: who gets in, who may do what, and the whole way from a sentence to a report through its API."""

import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from helpers import repository, wait_for
from infinexa.ai.providers import Ready
from infinexa.app.conversation import Conversation
from infinexa.app.services import Services
from infinexa.domain import preferences
from infinexa.domain.roles import Role
from infinexa.kernel.itself import command
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.people import People
from infinexa.server.api import Host, create
from infinexa.server.sessions import Sessions

BASE = 'http://127.0.0.1:8765'
OWN = {'Origin': BASE, 'X-Infinexa': '1'}
FIVE = 'I have five repositories. Every morning at 9 AM, reverse merge them, skip dirty repositories and show me a consolidated report.'


class Server:
    def __init__(self, root: Path):
        self.services = Services(root, MemoryVault())
        self.sessions = Sessions()
        files = root / 'interface'
        files.mkdir()
        (files / 'index.html').write_text('<!doctype html><title>x</title>', encoding='utf-8')
        self.app = create(Host(self.services, self.sessions, 8765, files, lambda: None))
        self.people = People(self.services.database)

    def client(self, user: str = 'owner', workspace: str = 'personal') -> TestClient:
        made = TestClient(self.app, base_url=BASE, headers=OWN, raise_server_exceptions=False)
        if user:
            made.cookies.set('studio_session', self.sessions.open(user, workspace))
        return made


@pytest.fixture
def server(root) -> Server:
    return Server(root)


@pytest.fixture
def owner(server) -> TestClient:
    return server.client()


def ask(client: TestClient | httpx.Client, text: str, ident: str = '') -> dict:
    ident = ident or client.post('/api/chats').json()['id']
    answer = client.post(f'/api/chats/{ident}/messages', json={'text': text})
    assert answer.status_code == 200, answer.text
    return wait_for(lambda: not (c := client.get(f'/api/chats/{ident}').json())['busy'] and c, 20, 'the answer')


# Who gets in.


def test_nothing_answers_without_a_session(server):
    client = server.client('')
    for route in server.app.routes:
        path = getattr(route, 'path', '')
        if not path.startswith('/api') or path in ('/api/login', '/api/logout', '/api/{rest:path}'):
            continue
        for method in route.methods - {'HEAD'}:
            address = path.replace('{number}', '0')
            assert client.request(method, address, json={}).status_code == 401, f'{method} {path}'


def test_a_ticket_works_once(server):
    client = server.client('')
    ticket = server.sessions.ticket()
    first = client.get(f'/open?ticket={ticket}', follow_redirects=False)
    cookie = first.headers['set-cookie'].lower()
    assert 'httponly' in cookie
    assert 'samesite=strict' in cookie
    assert client.get('/api/me').status_code == 200
    other = server.client('')
    assert 'expired' in other.get(f'/open?ticket={ticket}', follow_redirects=False).headers['location']
    assert other.get('/api/me').status_code == 401


@pytest.mark.parametrize(
    'headers, status',
    [({'Origin': 'https://evil.example', 'X-Infinexa': '1'}, 403), ({'Origin': BASE, 'X-Infinexa': ''}, 403), ({'Host': 'evil.example', **OWN}, 421)],
)
def test_other_pages_cannot_use_the_session(owner, headers, status):
    assert owner.post('/api/chats', headers=headers).status_code == status


def test_pages_cannot_bring_in_foreign_code(owner):
    answer = owner.get('/')
    rules = answer.headers['content-security-policy']
    assert "default-src 'self'" in rules
    assert 'script-src' not in rules or 'unsafe' not in rules.split('script-src')[1].split(';')[0]
    assert answer.headers['x-frame-options'] == 'DENY'


def test_files_outside_the_interface_are_not_served(server, owner):
    for path in ('/../infinexa.sqlite', '/%2e%2e/infinexa.sqlite', '/..%5cinfinexa.sqlite'):
        assert 'SQLite' not in owner.get(path).text


def test_guessing_a_password_is_slowed_down(server):
    server.people.add('Mia', 'a long password', 'personal', Role.VIEWER)
    client = server.client('')
    for _ in range(5):
        assert client.post('/api/login', json={'name': 'mia', 'password': 'wrong'}).status_code == 403
    assert 'five minutes' in client.post('/api/login', json={'name': 'mia', 'password': 'a long password'}).json()['message']


def test_a_person_signs_in_with_a_password(server):
    server.people.add('Mia', 'a long password', 'personal', Role.OPERATOR)
    client = server.client('')
    assert client.post('/api/login', json={'name': 'Mia', 'password': 'a long password'}).status_code == 200
    assert client.get('/api/me').json()['role'] == 'operator'
    client.post('/api/logout')
    assert client.get('/api/me').status_code == 401


# Who may do what.


def saved_app(client, text='Check my websites every hour', **values) -> dict:
    draft = ask(client, text)['draft']
    answer = client.post('/api/apps', json={'definition': draft['definition'], 'values': draft['values'] | values})
    assert answer.status_code == 200, answer.text
    return answer.json()


SITE = [{'name': 'Site', 'url': 'https://site.example', 'maxMs': 2000}]


def test_roles_limit_what_a_person_can_do(server, owner):
    ident = saved_app(owner, addresses=SITE)['id']
    may = {}
    for role in (Role.DEVELOPER, Role.REVIEWER, Role.OPERATOR, Role.VIEWER):
        client = server.client(server.people.add(role, 'a long password', 'personal', role))
        may[role] = [
            client.get(f'/api/apps/{ident}').status_code,
            client.patch(f'/api/apps/{ident}', json={'pinned': True}).status_code,
            client.post(f'/api/apps/{ident}/reject').status_code,
            client.post(f'/api/apps/{ident}/preview').status_code,
            client.get('/api/places').status_code,
            client.post('/api/extensions/autopilot.table-tools/install', json={'agreed': []}).status_code,
        ]
    assert may[Role.DEVELOPER] == [200, 200, 403, 200, 200, 403]
    assert may[Role.REVIEWER] == [200, 403, 200, 403, 403, 403]
    assert may[Role.OPERATOR] == [200, 403, 403, 200, 403, 403]
    assert may[Role.VIEWER] == [200, 403, 403, 403, 403, 403]


def test_workspaces_do_not_see_each_other(server, owner):
    ident = saved_app(owner, addresses=SITE)['id']
    other = server.people.add_workspace('Other', server.people.add('Mia', 'a long password', 'personal', Role.VIEWER))
    mia = next(p['id'] for p in server.people.members('personal') if p['name'] == 'Mia')
    client = server.client(mia, other)
    assert client.get('/api/apps').json() == []
    for method, path in (('GET', ''), ('PATCH', ''), ('DELETE', ''), ('POST', '/duplicate'), ('GET', '/file'), ('GET', '/versions'), ('POST', '/run')):
        assert client.request(method, f'/api/apps/{ident}{path}', json={'pinned': True}).status_code == 400, path
    chat = owner.post('/api/chats').json()['id']
    assert client.get(f'/api/chats/{chat}').status_code == 400
    assert client.post(f'/api/workspace/{"0" * 32}').status_code == 403
    assert client.get('/api/search', params={'q': 'website'}).json() == [
        r for r in client.get('/api/search', params={'q': 'website'}).json() if r['kind'] != 'App'
    ]


def test_the_last_owner_stays(owner):
    assert owner.put('/api/people/owner', json={'role': 'viewer'}).status_code == 400


# Settings.


def test_the_order_of_preferences_is_fixed(server, owner):
    def theme(client):
        return client.get('/api/me').json()['preferences']['appearance.theme']

    assert theme(owner)['value'] == 'system'
    owner.put('/api/preferences/appearance.theme', json={'value': 'dark', 'scope': 'workspace'})
    assert (theme(owner)['value'], theme(owner)['from']) == ('dark', 'workspace')
    owner.put('/api/preferences/appearance.theme', json={'value': 'light'})
    assert (theme(owner)['value'], theme(owner)['from']) == ('light', 'user')
    viewer = server.client(server.people.add('Mia', 'a long password', 'personal', Role.VIEWER))
    assert theme(viewer)['value'] == 'dark'
    assert viewer.put('/api/preferences/appearance.theme', json={'value': 'light', 'scope': 'workspace'}).status_code == 403
    owner.put('/api/preferences/appearance.theme', json={'reset': True})
    assert theme(owner)['value'] == 'dark'


def test_the_later_change_of_a_page_stays_when_the_earlier_one_arrives_last(owner):
    def change(value, page, turn):
        answer = owner.put('/api/preferences/chat.list_width', json={'value': value, 'page': page, 'turn': turn})
        return answer.json()['chat.list_width']['value']

    assert change(300, 'one', 2) == 300
    assert change(280, 'one', 1) == 300
    assert change(320, 'one', 3) == 320
    assert change(200, 'two', 1) == 200, 'another page counts for itself'


def test_changes_at_the_same_time_do_not_undo_each_other(owner, monkeypatch):
    from infinexa.persistence.settings import Settings

    write = Settings.set
    # Between reading and writing there is always some time. Here it is long enough for the others.
    monkeypatch.setattr(Settings, 'set', lambda *a: (time.sleep(0.05), write(*a)))
    wanted = {'chat.list_width': 300, 'appearance.theme': 'dark', 'chat.memory': False, 'navigation.labels': False}
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda k: owner.put(f'/api/preferences/{k}', json={'value': wanted[k]}).raise_for_status(), wanted))
    found = owner.get('/api/me').json()['preferences']
    assert {k: found[k]['value'] for k in wanted} == wanted


def test_values_that_do_not_fit_are_refused(owner):
    for key, value in (('appearance.zoom', 500), ('appearance.theme', 'pink'), ('nothing', 1), ('navigation.labels', 'yes')):
        assert owner.put(f'/api/preferences/{key}', json={'value': value}).status_code == 400


def test_every_preference_has_an_effect():
    """A setting that nothing reads must not be shown."""
    project = Path(__file__).parents[1]
    page = '\n'.join(p.read_text(encoding='utf-8') for p in (project / 'web/src').rglob('*.ts*'))
    server = '\n'.join((project / f'src/infinexa/{n}.py').read_text(encoding='utf-8') for n in ('server/main', 'server/api', 'app/conversation', 'app/context'))
    for p in preferences.PREFERENCES:
        assert f"'{p.key}'" in (server if 'device' in p.scopes or p.key in ('automation.minutes', 'chat.memory') else page), p.key


def test_a_setting_of_the_computer_needs_an_administrator(server, owner):
    viewer = server.client(server.people.add('Mia', 'a long password', 'personal', Role.VIEWER))
    assert viewer.put('/api/preferences/privacy.keep_runs', json={'value': '30', 'scope': 'device'}).status_code == 403
    assert owner.put('/api/preferences/privacy.keep_runs', json={'value': '30'}).status_code == 400, 'nobody has it for themself'
    assert owner.put('/api/preferences/privacy.keep_runs', json={'value': '30', 'scope': 'device'}).status_code == 200
    assert viewer.get('/api/me').json()['preferences']['privacy.keep_runs'] == {'value': '30', 'from': 'device', 'workspace': 'always'}


def test_a_person_sees_and_ends_only_their_own_sessions(server, owner):
    mia = server.people.add('Mia', 'a long password', 'personal', Role.VIEWER)
    first, second = server.client(mia), server.client(mia)
    assert len(first.get('/api/sessions').json()) == 2
    assert len(owner.get('/api/sessions').json()) == 1
    other = next(x for x in first.get('/api/sessions').json() if not x['this'])
    assert owner.request('DELETE', f'/api/sessions/{other["id"]}', json={}).status_code == 200
    assert second.get('/api/me').status_code == 200, 'an administrator does not end it this way'
    first.request('DELETE', '/api/sessions/others', json={})
    assert (first.get('/api/me').status_code, second.get('/api/me').status_code) == (200, 401)


def test_a_session_ends_after_the_time_that_was_chosen():
    hours = [12.0]
    sessions = Sessions(lambda: hours[0] * 3600)
    key = sessions.open('owner', 'personal')
    assert sessions.find(key)
    hours[0] = -1
    assert sessions.find(key) is None


# Memory, suggestions, developer tools.


def test_a_name_that_was_learned_is_filled_in(owner, tmp_path):
    (tmp_path / 'work').mkdir()
    said = ask(owner, f'Remember that my work folder is {tmp_path / "work"}')
    assert 'remember' in said['messages'][-1]['text']
    assert [m['name'] for m in owner.get('/api/memory').json()] == ['work folder']
    draft = ask(owner, 'Every evening find large files in my work folder')['draft']
    assert str(tmp_path / 'work') in json.dumps(list(draft['values'].values()), ensure_ascii=False).replace('\\\\', '\\')
    owner.put('/api/preferences/chat.memory', json={'value': False})
    draft = ask(owner, 'Every evening find large files in my work folder')['draft']
    assert str(tmp_path / 'work') not in json.dumps(draft['values']).replace('\\\\', '\\')
    gone = owner.request('DELETE', '/api/memory/0', json={})
    assert gone.status_code == 200, gone.text
    assert owner.get('/api/memory').json() == []


def test_a_secret_is_not_learned(owner):
    said = ask(owner, 'Remember that my password is hunter22')
    assert 'not kept' in said['problem']
    assert owner.get('/api/memory').json() == []


def test_nothing_is_suggested_without_the_wish(owner):
    assert owner.get('/api/suggestions').json() == []
    assert owner.post('/api/suggestions/x', json={'state': 'run'}).status_code == 400


def test_an_extension_can_be_made_here(owner):
    start = owner.get('/api/extensions/schema').json()
    text = json.dumps(start['example'])
    good = owner.post('/api/extensions/check', json={'text': text}).json()
    assert good['good'], good['problems']
    assert any('api.example.com' in p for p in good['permissions'])
    bad = owner.post('/api/extensions/check', json={'text': text.replace('https://api.example.com', 'https://elsewhere.example')}).json()
    assert not bad['good']
    package = owner.post('/api/extensions/pack', json={'text': text}).content
    asked = owner.post('/api/extensions/package', content=package)
    assert asked.status_code == 409, 'its permissions are shown first'
    assert owner.get('/api/extensions').json()['installed'] == []


def test_a_template_of_an_extension_is_offered_only_while_it_is_on(owner):
    example = owner.get('/api/extensions/schema').json()['example']
    app = owner.get('/api/templates').json()[0]['definition']
    package = owner.post('/api/extensions/pack', json={'text': json.dumps(example | {'templates': [app | {'name': 'From outside'}]})})
    assert package.status_code == 200, package.text
    agreed = json.dumps(owner.post('/api/extensions/package', content=package.content).json()['review']['permissions'])
    assert owner.post('/api/extensions/package', params={'agreed': agreed}, content=package.content).status_code == 200
    names = [t['name'] for t in owner.get('/api/templates').json()]
    assert 'From outside' in names
    owner.post(f'/api/extensions/{example["id"]}/switch', json={'on': False})
    assert 'From outside' not in [t['name'] for t in owner.get('/api/templates').json()]


def test_sharing_needs_the_right_in_the_other_workspace(server, owner):
    ident = saved_app(owner, addresses=SITE)['id']
    team = server.people.add_workspace('Team', server.people.add('Mia', 'a long password', 'personal', Role.VIEWER))
    assert owner.post(f'/api/apps/{ident}/share', json={'workspace': team}).status_code == 403
    with server.services.database.write() as c:
        c.execute('insert into members values(?,?,?)', (team, 'owner', Role.VIEWER))
    assert owner.post(f'/api/apps/{ident}/share', json={'workspace': team}).status_code == 403
    server.people.set_role(team, 'owner', Role.DEVELOPER)
    assert owner.post(f'/api/apps/{ident}/share', json={'workspace': team}).status_code == 200


def test_two_commands_cannot_share_a_shortcut(owner):
    assert owner.put('/api/shortcuts', json={'keys': {'a': 'Ctrl+K', 'b': 'Ctrl+K'}}).status_code == 400
    assert owner.put('/api/shortcuts', json={'keys': {'a': 'Ctrl+K', 'b': ''}}).status_code == 200


# Conversation.


def test_a_change_shows_what_is_different_and_keeps_the_app(owner):
    app = saved_app(owner, addresses=SITE)
    chat = owner.post('/api/chats', params={'app_id': app['id']}).json()['id']
    answer = ask(owner, 'Add a chart of execution duration.', chat)
    assert answer['messages'][-1]['extra']['changes'] == ['Interface: How long it took added or changed']
    assert answer['draft']['pending']
    assert owner.get(f'/api/apps/{app["id"]}').json()['version'] == 1, 'nothing changes before the user applies it'
    owner.put(f'/api/apps/{app["id"]}', json={'definition': answer['draft']['definition'], 'values': answer['draft']['values'], 'conversation': chat})
    after = owner.get(f'/api/apps/{app["id"]}').json()
    assert after['version'] == 2
    assert after['workflow']['version'] == 1, 'what runs is the same'
    assert not owner.get(f'/api/chats/{chat}').json()['draft']['pending']


def test_an_extension_is_offered_for_what_is_missing(owner):
    answer = ask(owner, 'When an Excel file arrives, remove duplicates and split the records by department.')
    last = answer['messages'][-1]['extra']
    assert last['extensions'] == ['autopilot.table-tools']
    assert answer['draft'] is None


def test_missing_texts_are_asked_as_a2ui(owner):
    owner.post('/api/extensions/example.service-desk/install', json={'agreed': _permissions(owner, 'example.service-desk')})
    answer = ask(owner, 'Every Friday create a service desk ticket')
    surface = answer['messages'][-1]['extra']['questions']['createSurface']
    assert [c['component'] for c in surface['components']] == ['Column', 'TextField', 'Text', 'Button']
    owner.post(f'/api/chats/{answer["id"]}/answers', json={'values': {'title': 'Weekly'}})
    assert owner.get(f'/api/chats/{answer["id"]}').json()['draft']['values']['title'] == 'Weekly'


def _permissions(client, ident: str) -> list[str]:
    return next(e['permissions'] for e in client.get('/api/extensions').json()['available'] if e['id'] == ident)


def test_an_app_file_brings_no_settings_and_no_approval(owner):
    app = saved_app(owner, addresses=SITE)
    text = owner.get(f'/api/apps/{app["id"]}/file').text
    assert 'site.example' not in text
    copy = owner.post('/api/import', content=text).json()
    assert copy['state'] == 'incomplete'
    assert owner.post('/api/import', content='{"format": "x"}').status_code == 400


def test_versions_can_be_compared_and_restored(owner):
    app = saved_app(owner, addresses=SITE)
    owner.put(f'/api/apps/{app["id"]}', json={'definition': app['definition'], 'values': app['values'] | {'addresses': [SITE[0] | {'maxMs': 500}]}})
    assert owner.get(f'/api/apps/{app["id"]}/compare', params={'old': 1, 'new': 2}).json() == ['Addresses: 1 rows → 1 rows']
    back = owner.post(f'/api/apps/{app["id"]}/restore', json={'version': 1}).json()
    assert (back['version'], back['values']['addresses'][0]['maxMs']) == (3, 2000)


def test_approval_is_for_what_was_on_the_screen(owner):
    app = saved_app(owner, addresses=SITE)
    owner.put(f'/api/apps/{app["id"]}', json={'definition': app['definition'], 'values': app['values'] | {'status': 204}})
    assert owner.post(f'/api/apps/{app["id"]}/approve', json={'version': 1}).status_code == 400
    assert owner.post(f'/api/apps/{app["id"]}/run').status_code == 400
    assert owner.post(f'/api/apps/{app["id"]}/approve', json={'version': 2}).json()['state'] == 'on'


def test_the_interface_never_gets_the_key_of_n8n(server, owner):
    server.services.settings.set('n8n_address', 'https://n8n.example')
    server.services.vault.set('n8n-api-key', 'very-secret-value')
    viewer = server.client(server.people.add('Mia', 'a long password', 'personal', Role.VIEWER))
    for client in (owner, viewer):
        assert 'very-secret-value' not in client.get('/api/connections').text
    assert 'n8n.example' not in viewer.get('/api/connections').text


# The whole way with real processes.


class Running:
    def __init__(self, root: Path):
        self.root = root
        env = {**os.environ, 'PYTHONPATH': os.pathsep.join(sys.path), 'PYTHONUNBUFFERED': '1'}
        self.process = subprocess.Popen(command('--no-window'), stdout=subprocess.PIPE, text=True, env=env)
        address = self.process.stdout.readline().strip()
        base = address.split('/open')[0]
        self.http = httpx.Client(base_url=base, headers={'Origin': base, 'X-Infinexa': '1'}, timeout=30, trust_env=False)
        self.http.get(address, follow_redirects=False)
        wait_for(lambda: self.http.get('/api/state').json()['agent']['ready'], 40, 'the background process')

    def end(self) -> None:
        assert subprocess.run(command('--quit'), timeout=60, check=False).returncode == 0
        assert self.process.wait(20) == 0


def done(http: httpx.Client, run: str) -> dict:
    return wait_for(lambda: (r := http.get(f'/api/runs/{run}').json())['finished'] and r, 40, 'the run')


def test_an_answer_that_ends_while_it_is_read_is_never_shown_with_the_old_draft(owner, monkeypatch):
    """The page asks again only while an answer is busy. An old draft that is called finished would stay on the screen."""
    chat = ask(owner, 'Back up D:\\Work every day at 8 PM')['id']
    answer, draft, go_on, reading = Conversation.answer, Conversation.draft, threading.Event(), threading.current_thread

    def slow(self, *args):
        assert go_on.wait(20)
        answer(self, *args)

    def ends_meanwhile(self, ident):
        found = draft(self, ident)
        if not reading().name.startswith('chat-') and not go_on.is_set():
            go_on.set()
            wait_for(lambda: not any(t.name.startswith('chat-') for t in threading.enumerate()), 20, 'the end of the answer')
        return found

    monkeypatch.setattr(Conversation, 'answer', slow)
    monkeypatch.setattr(Conversation, 'draft', ends_meanwhile)
    changed = ask(owner, 'Change the schedule to weekdays only.', chat)['draft']
    assert changed['values']['schedule']['cron'] == '0 20 * * 1-5'


def test_the_repository_journey(root, tmp_path, monkeypatch):
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    names = {'one': {}, 'two': {}, 'three': {'dirty': True}, 'four': {'conflict': True}, 'five': {'ahead': False}}
    folders = {n: repository(tmp_path / 'repos', n, **how) for n, how in names.items()}
    first = Running(root)
    try:
        http = first.http
        answer = ask(http, FIVE)
        draft = answer['draft']
        assert len(draft['values']['repositories']) == 5
        found = {r['name']: r for r in http.get('/api/repositories', params={'path': str(tmp_path / 'repos')}).json()}
        assert folders.keys() <= found.keys()
        assert found['one']['current'] == 'feature'
        assert 'main' in found['one']['remote']
        draft['values']['repositories'] = [{'folder': found[n]['path'], 'source': 'main', 'target': found[n]['current']} for n in folders]
        shown = http.post('/api/draft', json={'definition': draft['definition'], 'values': draft['values']}).json()
        assert not shown['gaps'] + shown['problems']
        assert len(shown['workflow']['steps']) == 5
        app = http.post('/api/apps', json={'definition': draft['definition'], 'values': draft['values'], 'conversation': answer['id']}).json()
        assert app['state'] == 'review'
        at = f'/api/apps/{app["id"]}'
        assert http.post(f'{at}/run').status_code == 400, 'nothing runs without approval'
        assert not http.post(f'{at}/preview').json()['good'], 'the preview already names the repository that is not clean'
        assert http.post(f'{at}/approve', json={'version': 1}).json()['state'] == 'on'
        run = done(http, http.post(f'{at}/run').json()['run'])
        states = {s['title'].split(': ')[-1]: s['state'] for s in run['steps']}
        assert states == {'one': 'Completed', 'two': 'Completed', 'three': 'Skipped', 'four': 'Conflict', 'five': 'Up to date'}
        assert (folders['one'] / 'file.txt').read_text(encoding='utf-8') == 'theirs\n'
        assert (folders['three'] / 'feature.txt').read_text(encoding='utf-8') == 'not committed\n'
        assert 'four' in run['explanation']
        assert run['retry']
        (folders['three'] / 'feature.txt').write_text('mine\n', encoding='utf-8')
        again = done(http, http.post(f'{at}/run', params={'retry': run['id']}).json()['run'])
        assert {s['title'].split(': ')[-1]: s['state'] for s in again['steps']}['three'] == 'Completed'
    finally:
        first.end()
    second = Running(root)
    try:
        http = second.http
        app = http.get(at).json()
        assert app['state'] == 'on', 'approval and schedule survive a restart'
        assert app['definition'] == draft['definition']
        assert len(http.get(f'{at}/runs').json()) == 2
        chat = http.post('/api/chats', params={'app_id': app['id']}).json()['id']
        changed = ask(http, 'Change the schedule to weekdays only.', chat)['draft']
        after = http.put(at, json={'definition': changed['definition'], 'values': changed['values'], 'conversation': chat}).json()
        assert after['state'] == 'review', 'another time needs another approval'
        assert after['review']['when'] == 'Every weekday at 09:00'
        assert [v['version'] for v in http.get(f'{at}/versions').json()] == [2, 1]
        for log in (root / 'logs').glob('*.log'):
            assert 'Traceback' not in log.read_text(encoding='utf-8'), log.name
    finally:
        second.end()


def test_a_schedule_starts_by_itself(root, tmp_path, monkeypatch):
    """Every minute, so the scheduler itself is proven and not only the button."""
    monkeypatch.setenv('PYTHONPATH', os.pathsep.join(sys.path))
    folder = repository(tmp_path, 'one')
    running = Running(root)
    try:
        http = running.http
        draft = ask(http, f'Every 1 minute reverse merge my repository "{folder}"')['draft']
        draft['values'] |= {'target': 'feature'}
        assert draft['values']['schedule']['cron'] == '*/1 * * * *'
        app = http.post('/api/apps', json={'definition': draft['definition'], 'values': draft['values']}).json()
        http.post(f'/api/apps/{app["id"]}/approve', json={'version': 1})
        runs = wait_for(lambda: http.get(f'/api/apps/{app["id"]}/runs').json(), 75, 'the schedule')
        assert done(http, runs[0]['id'])['state'] == 'Completed'
        assert 'Started by you' not in runs[0]['reason']
        assert json.loads((root / 'web.json').read_text(encoding='utf-8'))['key'], 'the key is sealed'
    finally:
        running.end()


def test_ai_services_are_not_checked_again_for_every_question(server, owner, monkeypatch):
    asked, known = [], server.services.assistant.providers
    for p in known.values():
        monkeypatch.setattr(p, 'ready', lambda name=p.name: (asked.append(name), Ready(True, ''))[1])
    for _ in range(3):
        assert owner.get('/api/models').status_code == 200
    assert sorted(asked) == sorted(known)
    owner.put('/api/models', json={'provider': 'guide'})
    assert len(asked) >= 2 * len(known), 'a choice is checked at once'
