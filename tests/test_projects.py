"""Projects and memory: what they hold, who sees them, and that nothing of one project reaches another. Through the real server and database."""

import json
import sqlite3
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from helpers import git, repository, wait_for
from infinexa.agent.executor import Executor
from infinexa.ai.composer import compose
from infinexa.ai.guide import schedule
from infinexa.ai.providers import Billing, Ready
from infinexa.app.context import BUDGET, Contexts
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain.capabilities import relevant
from infinexa.domain.roles import Role
from infinexa.domain.workflow import Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.extensions import manifest
from infinexa.persistence import database
from infinexa.persistence.database import FILE, Database
from infinexa.persistence.memories import Memories
from infinexa.persistence.projects import Projects
from test_server import Server, ask

GIT_EXTENSION = 'autopilot.git-insights'


@pytest.fixture
def server(root) -> Server:
    return Server(root)


@pytest.fixture
def owner(server):
    return server.client()


def project(client, name='Shop', **more) -> str:
    made = client.post('/api/projects', json={'name': name, **more})
    assert made.status_code == 200, made.text
    return made.json()['id']


def person(server, role: Role, name: str = 'Ria'):
    ident = server.people.add(name, 'a long password', 'personal', role)
    return ident, server.client(ident)


def app_in(client, where: str, name='Tidy') -> dict:
    draft = client.get('/api/templates').json()
    body = next(t for t in draft if t['id'] == 'tidy')
    made = client.post('/api/apps', json={'definition': body['definition'] | {'name': name}, 'values': body['values'], 'project': where})
    assert made.status_code == 200, made.text
    return made.json()


def test_a_database_of_before_keeps_its_apps_chats_and_memory(tmp_path, monkeypatch):
    now = database.MIGRATIONS
    monkeypatch.setattr(database, 'MIGRATIONS', now[:5])
    path = tmp_path / FILE
    Database(path)
    with closing(sqlite3.connect(path)) as c:
        c.execute("insert into conversations(id,title,created,updated) values('c','Old chat',1,1)")
        c.execute("insert into memories(user,name,value,created) values('owner','work folder','C:\\Work',1)")
        c.commit()
    monkeypatch.setattr(database, 'MIGRATIONS', now)
    made = Database(path)
    assert [(m['name'], m['value'], m['enabled']) for m in Memories(made).all('owner')] == [('work folder', 'C:\\Work', True)]
    rows = made.read('select project from conversations')
    assert [r[0] for r in rows] == [None]
    Memories(made).keep('owner', 'Work Folder', 'D:\\Work')
    assert [m['value'] for m in Memories(made).all('owner')] == ['D:\\Work'], 'the same name is still one entry'


def test_a_project_from_beginning_to_end(owner, tmp_path):
    repo = repository(tmp_path / 'r', 'web')
    one = project(owner, description='The web shop')
    changed = owner.patch(f'/api/projects/{one}', json={'instructions': 'Answer briefly.', 'icon': 'globe'}).json()
    assert (changed['instructions'], changed['icon'], changed['leads']) == ('Answer briefly.', 'globe', True)
    body = {'kind': 'repository', 'name': 'web', 'value': str(repo), 'more': {'source': 'main', 'target': 'feature'}}
    number = owner.post(f'/api/projects/{one}/items', json=body).json()['id']
    assert owner.post(f'/api/projects/{one}/items', json=body).status_code == 400, 'the name is taken'
    made = app_in(owner, one)
    assert made['project'] == one
    copy = owner.post(f'/api/projects/{one}/duplicate', json={'apps': True}).json()['id']
    copied = owner.get(f'/api/projects/{copy}').json()
    assert (copied['name'], copied['instructions'], len(copied['items']), copied['apps']) == ('Shop (copy)', 'Answer briefly.', 1, 1)
    assert owner.request('DELETE', f'/api/projects/{one}/items/{number}', json={}).status_code == 200
    assert owner.get(f'/api/projects/{one}').json()['items'] == []
    assert owner.post(f'/api/projects/{one}/delete', json={'name': 'Shop', 'apps': 'keep'}).status_code == 400, 'it has to be archived first'
    owner.post(f'/api/projects/{one}/archive', json={'on': True})
    assert owner.patch(f'/api/apps/{made["id"]}', json={'name': 'Other'}).status_code == 403
    assert owner.post(f'/api/projects/{one}/delete', json={'name': 'shop', 'apps': 'keep'}).status_code == 400
    owner.post(f'/api/projects/{one}/archive', json={'on': False})
    assert owner.patch(f'/api/apps/{made["id"]}', json={'name': 'Other'}).status_code == 200
    owner.post(f'/api/projects/{one}/archive', json={'on': True})
    assert owner.post(f'/api/projects/{one}/delete', json={'name': 'Shop', 'apps': 'keep'}).status_code == 200
    assert owner.get(f'/api/projects/{one}').status_code == 400
    assert owner.get(f'/api/apps/{made["id"]}').json()['project'] == '', 'the app stays, without a project'
    assert repo.is_dir(), 'a project only points at folders'


@pytest.mark.parametrize(
    'body',
    [
        {'kind': 'variable', 'name': 'key', 'value': 'api_key=sk-1234567890abcdef1234567890'},
        {'kind': 'note', 'name': 'my password', 'value': 'hunter2'},
        {'kind': 'folder', 'name': 'x', 'value': 'relative'},
        {'kind': 'folder', 'name': 'x', 'value': 'C:\\does-not-exist-anywhere'},
        {'kind': 'extension', 'name': 'x', 'value': 'nobody.has.this'},
        {'kind': 'program', 'name': 'x', 'value': 'y'},
    ],
)
def test_a_project_holds_no_secrets_and_nothing_that_is_not_there(owner, body):
    one = project(owner)
    assert owner.post(f'/api/projects/{one}/items', json=body).status_code == 400
    assert owner.get(f'/api/projects/{one}').json()['items'] == []


def test_nobody_else_sees_a_private_project(server, owner):
    hidden, shown = project(owner, 'Secret plan', private=True), project(owner, 'Open')
    app, other = app_in(owner, hidden, 'Hidden app'), app_in(owner, shown, 'Open app')
    ident, ria = person(server, Role.DEVELOPER)
    assert [p['name'] for p in ria.get('/api/projects').json()] == ['Open']
    assert [a['name'] for a in ria.get('/api/apps').json()] == ['Open app']
    where = f'/api/apps/{app["id"]}'
    for method, path in (
        ('GET', where), ('GET', f'{where}/versions'), ('GET', f'{where}/runs'), ('GET', f'{where}/file'), ('PATCH', where), ('DELETE', where),
        ('POST', f'{where}/duplicate'), ('POST', f'{where}/preview'), ('POST', f'{where}/run'), ('GET', f'/api/projects/{hidden}'),
        ('GET', f'/api/projects/{hidden}/history'), ('PATCH', f'/api/projects/{hidden}'), ('POST', f'/api/projects/{hidden}/duplicate'),
        ('POST', f'/api/chats?project={hidden}'), ('GET', f'/api/discover?q=tidy&project={hidden}'), ('GET', f'/api/memory?scope=project&place_id={hidden}'),
        ('GET', f'/api/memory?scope=app&place_id={app["id"]}'),
    ):  # fmt: skip
        answer = ria.request(method, path, **({} if method == 'GET' else {'json': {}}))
        assert answer.status_code == 400, f'{method} {path}: {answer.status_code}'
        assert 'Secret plan' not in answer.text and 'Hidden app' not in answer.text
    assert not [x for x in ria.get('/api/search?q=hidden').json() if x['kind'] == 'App']
    assert not [x for x in ria.get('/api/discover?q=sort files by type hidden').json() if x['title'] == 'Hidden app']
    assert ria.patch(f'/api/apps/{other["id"]}', json={'project': hidden}).status_code == 400, 'nothing can be put where one cannot look'
    owner.put(f'/api/projects/{hidden}/people/{ident}', json={'role': 'viewer'})
    assert ria.get(where).status_code == 200
    assert ria.patch(where, json={'name': 'Mine'}).status_code == 403, 'a role in the project narrows what the workspace allows'
    owner.put(f'/api/projects/{hidden}/people/{ident}', json={'role': None})
    assert ria.get(where).status_code == 400


def test_a_role_in_a_project_never_gives_more_than_the_workspace(server, owner):
    one = project(owner)
    ident, vic = person(server, Role.VIEWER)
    owner.put(f'/api/projects/{one}/people/{ident}', json={'role': 'developer'})
    assert vic.patch(f'/api/projects/{one}', json={'name': 'x'}).status_code == 403
    assert vic.post(f'/api/projects/{one}/items', json={'kind': 'note', 'name': 'a', 'value': 'b'}).status_code == 403
    assert vic.post('/api/projects', json={'name': 'x'}).status_code == 403


def test_other_workspaces_do_not_see_a_project_or_its_chats(server, owner):
    one = project(owner)
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    elsewhere = server.client(workspace=server.people.add_workspace('Second', 'owner'))
    assert elsewhere.get('/api/projects').json() == []
    assert elsewhere.get(f'/api/projects/{one}').status_code == 400
    assert elsewhere.get(f'/api/chats/{chat}').status_code == 400
    assert chat not in [c['id'] for c in elsewhere.get('/api/chats').json()]
    assert chat in [c['id'] for c in owner.get('/api/chats').json()]


# Memory.


class Model:
    """Simulated. It keeps what it was told, so that a test can see what left the program."""

    name, title, key_name, billing, streams = 'model', 'Simulated model', '', Billing.NONE, True

    def __init__(self):
        self.systems: list[str] = []

    def ready(self):
        return Ready(True, '')

    def models(self):
        return []

    def stream(self, system, turns, model, stop):
        self.systems.append(system)
        yield 'Noted.'


@pytest.fixture
def model(server) -> Model:
    made = Model()
    server.services.assistant.providers['model'] = made
    server.services.settings.set('provider', 'model')
    return made


def test_nothing_of_one_project_reaches_another(owner, model):
    red, blue = project(owner, 'Red', description='About red'), project(owner, 'Blue')
    owner.patch(f'/api/projects/{red}', json={'instructions': 'RED-RULE'})
    owner.post(f'/api/projects/{red}/items', json={'kind': 'note', 'name': 'facts', 'value': 'RED-FACT about invoices'})
    owner.post(f'/api/projects/{red}/items', json={'kind': 'variable', 'name': 'region', 'value': 'RED-REGION'})
    first = owner.post(f'/api/chats?project={red}').json()['id']
    said = ask(owner, 'Remember that the release day is RED-DAY', first)['messages'][-1]['text']
    assert 'project **Red**' in said
    owner.post('/api/memory', json={'name': 'chat thing', 'value': 'RED-CHAT', 'scope': 'chat', 'place': first})
    ask(owner, 'Tell me about invoices and the release day', first)
    assert all(x in model.systems[-1] for x in ('RED-RULE', 'RED-FACT', 'RED-REGION', 'RED-DAY', 'RED-CHAT'))
    second = owner.post(f'/api/chats?project={blue}').json()['id']
    ask(owner, 'Tell me about invoices and the release day', second)
    ask(owner, 'Tell me about invoices and the release day')
    assert not [s for s in model.systems[-2:] if 'RED' in s or 'About red' in s]
    assert owner.get('/api/memory').json() == [], 'what was said in a project is not remembered for the person'


def test_personal_memory_can_be_kept_out_of_a_project(owner, model):
    owner.post('/api/memory', json={'name': 'nickname', 'value': 'PERSONAL-1'})
    one = project(owner)
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    ask(owner, 'Hello there', chat)
    assert 'PERSONAL-1' in model.systems[-1]
    owner.patch(f'/api/projects/{one}', json={'personal': False})
    ask(owner, 'Hello again', chat)
    assert 'PERSONAL-1' not in model.systems[-1]


def test_an_entry_can_be_switched_off_and_runs_out(server, owner, model):
    (one,) = owner.post('/api/memory', json={'name': 'nickname', 'value': 'PERSONAL-1', 'days': 1}).json()
    chat = ask(owner, 'Hello there')['id']
    assert 'PERSONAL-1' in model.systems[-1]
    owner.post(f'/api/memory/{one["id"]}/use', json={'on': False})
    ask(owner, 'Hello again', chat)
    assert 'PERSONAL-1' not in model.systems[-1]
    owner.post(f'/api/memory/{one["id"]}/use', json={'on': True})
    with server.services.database.write() as c:
        c.execute('update memories set until=?', (time.time() - 1,))
    assert owner.get('/api/memory').json() == []
    ask(owner, 'Hello once more', chat)
    assert 'PERSONAL-1' not in model.systems[-1]


def test_a_person_sees_what_would_be_sent(owner, model):
    one = project(owner)
    owner.post(f'/api/projects/{one}/items', json={'kind': 'note', 'name': 'facts', 'value': 'Invoices are due in 14 days'})
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    shown = owner.get(f'/api/chats/{chat}/context?q=invoices').json()
    assert (shown['provider'], shown['leaves'], shown['project']) == ('Simulated model', True, 'Shop')
    ask(owner, 'When are invoices due', chat)
    assert all(p['text'] in model.systems[-1] for p in shown['parts'])
    used = ask(owner, 'And now', chat)['messages'][-1]['extra']['known']
    assert {'source': 'What the project holds', 'name': 'Knowledge “facts”'} in used


def test_what_does_not_fit_is_said_and_the_fitting_one_is_kept(server, owner):
    one = project(owner)
    for n in range(8):
        owner.post(f'/api/projects/{one}/items', json={'kind': 'note', 'name': f'note {n}', 'value': f'word{n} ' + 'x' * 3000})
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    known = Contexts(Studio(server.services)).known('personal', 'owner', chat, 'what about word7')
    assert len(known.text()) < BUDGET * 1.1
    assert 'word7' in known.text()
    assert len(known.left_out) == 5


@pytest.mark.parametrize('scope', ['workspace', 'project', 'app', 'chat'])
def test_who_may_change_a_shared_memory(server, owner, scope):
    one = project(owner)
    place = {'project': one, 'app': app_in(owner, one)['id'], 'chat': owner.post('/api/chats').json()['id']}.get(scope, '')
    body = {'name': 'stage', 'value': 'test', 'scope': scope, 'place': place}
    assert len(owner.post('/api/memory', json=body).json()) == 1
    _, vic = person(server, Role.VIEWER)
    assert vic.post('/api/memory', json=body).status_code in (400, 403)
    read = vic.get(f'/api/memory?scope={scope}&place_id={place}')
    assert read.status_code == (400 if scope == 'chat' else 200)
    assert owner.post('/api/memory', json=body | {'name': 'pass', 'value': 'password: hunter2'}).status_code == 400


# What a project gives to the work itself, without any AI.


def test_the_repositories_of_a_project_are_filled_in_with_their_branches(server, owner, tmp_path):
    one = project(owner)
    for name, target in (('web', 'feature'), ('payments', 'qa')):
        value = str(repository(tmp_path / 'r', name))
        body = {'kind': 'repository', 'name': name, 'value': value, 'more': {'source': 'develop', 'target': target}}
        assert owner.post(f'/api/projects/{one}/items', json=body).status_code == 200
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    draft = ask(owner, 'Every morning at 9 AM reverse merge the project repositories and skip dirty ones', chat)['draft']
    rows = draft['values']['repositories']
    assert sorted((r['folder'].split('\\')[-1], r['source'], r['target']) for r in rows) == [('payments', 'develop', 'qa'), ('web', 'develop', 'feature')]
    saved = owner.post('/api/apps', json={'definition': draft['definition'], 'values': draft['values'], 'conversation': chat}).json()
    assert saved['project'] == one
    again = ask(owner, 'Reverse merge the project repositories every evening', owner.post(f'/api/chats?project={one}').json()['id'])
    assert again['messages'][-1]['extra']['existing'][0]['id'] == saved['id'], 'it says that there is one already'


def hold(client, one, folder, name, **more):
    body = {'kind': 'repository', 'name': name, 'value': str(folder), 'more': more}
    assert client.post(f'/api/projects/{one}/items', json=body).status_code == 200


SENTENCE = 'Reverse merge all my repositories every morning at 9.'


def test_the_sentence_uses_what_the_project_and_git_know(server, owner, tmp_path):
    one, other, empty = project(owner), project(owner, 'Other'), project(owner, 'Empty')
    hold(owner, one, repository(tmp_path / 'r', 'web'), 'web')
    hold(owner, one, repository(tmp_path / 'r', 'payments'), 'payments', source='develop', target='qa')
    hold(owner, other, repository(tmp_path / 'r', 'foreign'), 'foreign')

    def said(place):
        return ask(owner, SENTENCE, owner.post(f'/api/chats?project={place}').json()['id'])

    answer = said(one)
    draft, last = answer['draft'], answer['messages'][-1]
    rows = {Path(r['folder']).name: (r['source'], r['target']) for r in draft['values']['repositories']}
    assert rows == {'web': ('main', 'feature'), 'payments': ('develop', 'qa')}, 'only this project, and what it says itself counts first'
    assert draft['values']['schedule']['cron'] == '0 9 * * *'
    assert 'In “web”, changes from “main” go into “feature”, the branch that is open there now.' in last['text']
    assert 'In “payments”, changes from “develop” go into “qa”, as the project says.' in last['text']
    assert last['text'].endswith('Nothing runs before you approve it.'), 'what to do now stands last'
    assert draft['definition']['description'] == SENTENCE, 'the folders are not part of the words'
    assert 'could not do' not in last['text'], last['text']
    assert not last['extra'].get('questions'), 'nothing is asked that was known'
    assert 'I still need' not in last['text'], last['text']

    nothing = said(empty)['messages'][-1]
    assert '“Empty” holds no repositories yet' in nothing['text']
    assert nothing['extra']['questions'], 'what is missing is asked for'


def test_a_branch_is_not_guessed_when_git_says_that_it_cannot_be_right(server, owner, tmp_path):
    one, folder = project(owner), repository(tmp_path / 'r', 'web')
    git(folder, 'checkout', '-q', 'main')
    hold(owner, one, folder, 'web')
    answer = ask(owner, SENTENCE, owner.post(f'/api/chats?project={one}').json()['id'])
    assert answer['draft']['values']['repositories'][0]['target'] == ''
    assert '“web” has “main” open now' in answer['messages'][-1]['text']


def test_a_branch_that_a_person_named_stays_with_the_next_message(server, owner, tmp_path):
    one = project(owner)
    folder = repository(tmp_path / 'r', 'web')
    git(folder, 'branch', 'develop')
    hold(owner, one, folder, 'web', source='develop', target='feature')
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    first = ask(owner, 'Reverse merge main into feature in all my repositories every morning at 9.', chat)
    second = ask(owner, 'Every day at 10.', chat)
    for answer in (first, second):
        assert [(r['source'], r['target']) for r in answer['draft']['values']['repositories']] == [('main', 'feature')]
    assert second['draft']['values']['schedule']['cron'] == '0 10 * * *'
    assert 'develop' not in second['messages'][-1]['text']


@pytest.mark.parametrize('name', ['at 5 pm', 'every 5 minutes', 'every monday', 'when commit', "bob's site", 'draft', 'ask me first', 'from x into y'])
def test_the_name_of_a_folder_is_never_read_as_the_request(name):
    made = compose(f'Reverse merge all my repositories every morning at 9 "C:\\{name}\\web".')
    plain = compose('Reverse merge all my repositories every morning at 9 "C:\\web".')
    assert made
    assert plain
    assert made.values == json.loads(json.dumps(plain.values).replace('C:\\\\web', f'C:\\\\{name}\\\\web'))
    assert [s.capability for s in made.app.steps] == [s.capability for s in plain.app.steps]


def test_a_new_time_keeps_the_days_and_says_nothing_twice(server, owner, tmp_path):
    one = project(owner)
    folder = repository(tmp_path / 'r', 'web')
    git(folder, 'branch', '-m', 'main', 'develop')
    git(folder, 'update-ref', '-d', 'refs/remotes/origin/main')
    git(folder, 'checkout', '-q', '--detach')
    hold(owner, one, folder, 'web')
    chat = owner.post(f'/api/chats?project={one}').json()['id']
    first = ask(owner, 'Reverse merge all my repositories every monday at 9.', chat)
    assert 'neither' in first['messages'][-1]['text']
    second = ask(owner, 'make it 8 am', chat)
    assert second['draft']['values']['schedule']['cron'] == '0 8 * * 1'
    assert '“web”' not in second['messages'][-1]['text'], 'nothing about it changed'
    daily = ask(owner, 'at 8:00 each morning', chat)
    assert daily['draft']['values']['schedule']['cron'] == '0 8 * * *'
    third = ask(owner, 'also notify me when it fails', chat)
    assert '“”' not in third['messages'][-1]['text']


def test_the_folder_that_is_watched_is_not_the_one_to_copy_to():
    made = compose(r'When a file arrives in "C:\in" copy it to "D:\out"')
    assert made
    assert (made.values['watched'], made.values['folder'], made.unclear) == (r'C:\in', r'D:\out', [])
    kept = compose(r'When a file appears in "C:\in", back up the folder to "D:\b".')
    assert kept
    assert (kept.values['watched'], kept.values['folder'], kept.values['destination']) == (r'C:\in', r'C:\in', r'D:\b')


def test_a_folder_that_was_named_and_not_used_is_said(server, owner):
    text = ask(owner, r'Reverse merge main into feature in "C:\r\web" and "C:\r and s\api".')['messages'][-1]['text']
    assert r'C:\r and s\api' in text, text


@pytest.mark.parametrize(
    ('words', 'cron'),
    [
        ('every morning at 8', '0 8 * * *'), ('Every day at 10.', '0 10 * * *'), ('every evening at 7', '0 19 * * *'), ('roz shaam 7 baje', '0 19 * * *'),
        ('every night at 2', '0 2 * * *'), ('every night at 11', '0 23 * * *'), ('raat 12 baje roz', '0 0 * * *'), ('every day at 7 pm', '0 19 * * *'),
        ('every evening at 18:30', '30 18 * * *'), ('every morning', '0 9 * * *'), ('every day keep it at 10 copies', '0 9 * * *'),
        ('Copy the nightly report every day at 8:00.', '0 8 * * *'), ('Send the night shift report every day at 07:00.', '0 7 * * *'),
        (r'Back up D:\Nightly every day at 6:00', '0 6 * * *'), ('every day at 7:00 and tell me if the overnight copy fails', '0 7 * * *'),
        ('every evening at 7:00', '0 19 * * *'), ('raat ki report roz subah 8 baje', '0 8 * * *'), ('every monday at 6', '0 6 * * 1'),
    ],
)  # fmt: skip
def test_the_hour_that_was_named_counts(words, cron):
    assert schedule(words) == cron


@pytest.mark.parametrize(
    'words',
    [
        'reverse merge all my repos every morning at 9',
        'merge my repos daily at 9 am',
        'Mere saare repos roz subah 9 baje reverse merge karo',
        'reverse-merge my repos daily at 9 am',
    ],
)
def test_other_words_for_all_repositories(server, owner, tmp_path, words):
    one = project(owner)
    for name in ('web', 'payments'):
        hold(owner, one, repository(tmp_path / 'r', name), name)
    values = ask(owner, words, owner.post(f'/api/chats?project={one}').json()['id'])['draft']['values']
    assert sorted(Path(r['folder']).name for r in values['repositories']) == ['payments', 'web']
    assert values['schedule']['cron'] == '0 9 * * *'


def test_each_repository_that_does_not_fit_gets_its_own_sentence(server, owner, tmp_path):
    one, made = (
        project(owner),
        {n: repository(tmp_path / 'r', n) for n in ('fine', 'loose', 'gone', 'dev', 'odd', 'typo', 'old (from x)', 'work and play, daily')},
    )
    for name, folder in made.items():
        hold(owner, one, folder, name, **({'source': 'nope', 'target': 'feature'} if name == 'typo' else {}))
    git(made['loose'], 'checkout', '-q', '--detach')
    (made['gone'] / '.git').rename(tmp_path / 'away')
    for name in ('dev', 'old (from x)'):
        to = 'develop' if name == 'dev' else 'master'
        git(made[name], 'branch', '-m', 'main', to)
        git(made[name], 'update-ref', '-d', 'refs/remotes/origin/main')
    (made['odd'] / '.git' / 'HEAD').write_text('ref: refs/heads/--upload-pack=x\n', encoding='utf-8')
    answer = ask(owner, SENTENCE, owner.post(f'/api/chats?project={one}').json()['id'])
    text, rows = answer['messages'][-1]['text'], {Path(r['folder']).name: (r['source'], r['target']) for r in answer['draft']['values']['repositories']}
    assert rows == {
        'fine': ('main', 'feature'), 'loose': ('main', ''), 'gone': ('main', ''), 'dev': ('', 'feature'), 'odd': ('main', ''),
        'work and play, daily': ('main', 'feature'), 'typo': ('nope', 'feature'), 'old (from x)': ('master', 'feature'),
    }  # fmt: skip
    for sentence in (
        '“loose” is on no branch now', '“gone” could not be read', '“dev” has neither “main” nor “master”', 'open in “odd” now',
        'I do not see a branch “nope” in “typo”', 'In “old (from x)”, changes from “master” go into “feature”',
    ):  # fmt: skip
        assert sentence in text, sentence
    assert 'upload-pack' not in text
    assert 'could not do' not in text


def test_a_look_at_branches_starts_no_program_of_the_repository(tmp_path):
    folder, mark = repository(tmp_path / 'r', 'web'), tmp_path / 'started'
    git(folder, 'config', 'remote.origin.uploadpack', f'echo x > "{mark.as_posix()}"; false')
    git(folder, 'config', 'remote.origin.promisor', 'true')
    git(folder, 'config', 'extensions.partialClone', 'origin')
    git(folder, 'config', 'core.repositoryformatversion', '1')
    (folder / '.git' / 'refs' / 'heads' / 'lost').write_text('1' * 40 + '\n', encoding='utf-8')
    subprocess.run(['git', 'for-each-ref', '--sort=-committerdate', 'refs/heads'], cwd=folder, capture_output=True, check=False)
    assert mark.exists(), 'this repository really is set up so'
    mark.unlink()
    Services.branches([str(folder)])
    assert not mark.exists()


@pytest.mark.parametrize('way', ['filter', 'word', 'beside', 'submodule', 'lfs', 'merge', 'extension', 'uploadpack', 'ssh', 'proxy', 'helper'])
def test_trying_a_step_starts_no_program_of_the_repository(server, owner, tmp_path, way):
    folder, mark = repository(tmp_path / 'r', 'web'), tmp_path / 'started'
    order = f'echo x > "{mark.as_posix()}"; cat'
    capability, params = 'git.reverse_merge', {'folder': str(folder), 'source': 'main', 'target': 'feature', 'remote': 'origin'}
    if way == 'filter':
        git(folder, 'config', 'filter.x.clean', order)
        (folder / '.git' / 'info' / 'attributes').write_text('* filter=x\n', encoding='utf-8')
        (folder / 'file.txt').write_text('two\n', encoding='utf-8')
        capability, params = 'git.status', {'folder': str(folder)}
    elif way == 'beside':
        other = repository(tmp_path / 'other', 'web')
        git(other, 'config', 'remote.origin.uploadpack', order)
        git(folder, 'config', 'remote.origin.url', other.as_posix())
    elif way == 'submodule':
        inner = repository(folder / 'inner', 'web')
        git(inner, 'config', 'filter.x.clean', order)
        git(folder, 'add', 'inner')
        capability, params = 'git.status', {'folder': str(folder)}
    elif way == 'lfs':
        git(folder, 'config', 'lfs.extension.x.clean', order)
    elif way == 'merge':
        git(folder, 'config', 'merge.x.driver', order)
    elif way == 'extension':
        # Its own Git action, with a commit that is missing and would be fetched.
        server.services.registry.install_included(
            GIT_EXTENSION, agreed=manifest.permissions(next(i for i in server.services.registry.available() if i.id == GIT_EXTENSION))
        )
        git(folder, 'config', 'remote.origin.uploadpack', order)
        capability, params = f'{GIT_EXTENSION}/recent_commits', {'folder': str(folder)}
    elif way == 'word':
        git(folder, 'config', 'filter.x.clean', 'logoff')
    elif way == 'proxy':
        git(folder, 'config', 'core.sshCommand', f'ssh -i a -o "ProxyCommand {mark.as_posix()}"')
    elif way == 'uploadpack':
        git(folder, 'config', 'remote.origin.uploadpack', order)
    elif way == 'ssh':
        git(folder, 'config', 'remote.origin.url', 'ssh://nowhere.invalid/x')
        git(folder, 'config', 'core.sshCommand', order)
    else:
        git(folder, 'config', 'credential.helper', f'!{order}')
    app = {'name': 'x', 'steps': [{'id': 'a', 'capability': capability, 'title': 'x', 'params': params}]}
    body = {'definition': app, 'values': {}, 'step': 'a'}
    answer = owner.post('/api/draft/try', json=body).json()
    assert not mark.exists()
    if way == 'beside':
        # The other repository is not asked at all, so its settings are read by nobody.
        assert 'which a preview does not ask' in str(answer), answer
    else:
        assert not answer['good']
        assert 'name a program of their own' in str(answer), answer
    _, operator = person(server, Role.OPERATOR)
    assert operator.post('/api/draft/try', json=body).status_code == 403, 'who may only run apps does not make up steps'


def test_a_step_can_be_tried_in_an_ordinary_repository(owner, tmp_path):
    folder = repository(tmp_path / 'r', 'web')
    git(folder, 'config', 'filter.lfs.clean', 'git-lfs clean -- %f')
    git(folder, 'config', 'core.hooksPath', '.husky')
    git(folder, 'config', 'core.sshCommand', 'ssh -i ~/.ssh/id_work')
    git(folder, 'config', 'credential.helper', 'cache --timeout=3600')
    params = {'folder': str(folder), 'source': 'main', 'target': 'feature', 'remote': 'origin'}
    app = {'name': 'x', 'steps': [{'id': 'a', 'capability': 'git.reverse_merge', 'title': 'x', 'params': params}]}
    answer = owner.post('/api/draft/try', json={'definition': app, 'values': {}, 'step': 'a'}).json()
    assert answer['good'], answer


def test_a_folder_inside_a_repository_is_not_taken_for_it(tmp_path):
    inner = repository(tmp_path / 'r', 'web') / 'inner'
    (inner / '.git').mkdir(parents=True)
    assert not Services.branches([str(inner)])[str(inner)]['branches']


def test_repositories_that_do_not_answer_do_not_hold_up_the_chat(tmp_path, monkeypatch):
    folders = [str(repository(tmp_path / 'r', f'r{n}')) for n in range(12)]

    def slow(folder, stop, seconds):
        stop.wait(20)

    monkeypatch.setattr('infinexa.app.services.branches_of', slow)
    began = time.monotonic()
    assert Services.branches(folders, seconds=0.5) == {}
    assert Services.branches(folders, stopped=lambda: True) == {}
    assert time.monotonic() - began < 3


def test_choices_of_two_people_at_once_are_both_kept(server, owner):
    one, app = project(owner), 'apps.view'
    for n in range(15):
        value = ('normal', 'technical')[n % 2]
        with ThreadPoolExecutor(2) as pool:
            work = [
                pool.submit(owner.put, f'/api/projects/{one}/preferences/{app}', json={'value': value}),
                pool.submit(owner.put, '/api/preferences/automation.minutes', json={'value': n + 1}),
            ]
            assert all(w.result().status_code == 200 for w in work)
        assert owner.get(f'/api/projects/{one}').json()['preferences'] == {app: value}
        assert owner.get('/api/me').json()['preferences']['automation.minutes']['value'] == n + 1


def test_opening_a_project_does_not_ask_the_network(server, owner, tmp_path, monkeypatch):
    one = project(owner)
    folder = tmp_path / 'there'
    folder.mkdir()
    owner.post(f'/api/projects/{one}/items', json={'kind': 'folder', 'name': 'there', 'value': str(folder)})
    store = Projects(server.services.database)
    store.keep(one, 'owner', 'folder', 'share', r'\\files.invalid\share\x', {})
    real, asked = Path.is_dir, []

    def is_dir(self):
        asked.append(str(self))
        if 'there' in self.name:
            raise OSError(5, 'refused')
        return real(self)

    monkeypatch.setattr(Path, 'is_dir', is_dir)
    answer = owner.get(f'/api/projects/{one}')
    assert answer.status_code == 200, 'a folder that cannot be looked at does not close the page'
    assert list(answer.json()['missing'].values()) == ['This folder is not there any more.']
    assert not [a for a in asked if 'files.invalid' in a]


def test_a_project_shows_what_is_not_there_any_more(server, owner, tmp_path):
    one, folder = project(owner), tmp_path / 'gone'
    folder.mkdir()
    owner.post(f'/api/projects/{one}/items', json={'kind': 'folder', 'name': 'gone', 'value': str(folder)})
    assert owner.get(f'/api/projects/{one}').json()['missing'] == {}
    folder.rmdir()
    assert list(owner.get(f'/api/projects/{one}').json()['missing'].values()) == ['This folder is not there any more.']


def test_the_plan_of_a_project_holds_only_its_own_starts(server, owner, tmp_path):
    one, other = project(owner), project(owner, 'Other', private=True)
    for place, name in ((one, 'web'), (other, 'foreign')):
        hold(owner, place, repository(tmp_path / 'r', name), name)
        chat = owner.post(f'/api/chats?project={place}').json()['id']
        draft = ask(owner, SENTENCE, chat)['draft']
        made = owner.post('/api/apps', json={'definition': draft['definition'], 'values': draft['values'], 'conversation': chat}).json()
        if place == one:
            assert owner.get(f'/api/projects/{one}/plan').json()['starts'] == [], 'nothing starts before it is approved'
        assert owner.post(f'/api/apps/{made["id"]}/approve', json={'version': made['version']}).status_code == 200
        server.services.switch(owner.get(f'/api/apps/{made["id"]}').json()['workflow_id'], True)
    plan = owner.get(f'/api/projects/{one}/plan').json()
    assert len(plan['apps']) == 1
    assert [s['app'] for s in plan['starts']] == [plan['apps'][0]['id']], 'one row for each automation, however often it starts'
    assert all(time.localtime(s['at']).tm_hour == 9 for s in plan['starts'])
    _, ria = person(server, Role.DEVELOPER)
    assert ria.get(f'/api/projects/{other}/plan').status_code == 400
    server.services.settings.set('paused', True)
    paused = owner.get(f'/api/projects/{one}/plan').json()
    assert (paused['starts'], paused['paused']) == ([], True)


def test_a_project_decides_for_its_apps(server, owner):
    one, hidden = project(owner), project(owner, 'Hidden', private=True)
    app = app_in(owner, one)
    where = f'/api/projects/{one}/preferences'
    assert owner.put(f'{where}/apps.view', json={'value': 'technical'}).json()['preferences'] == {'apps.view': 'technical'}
    assert owner.get(f'/api/apps/{app["id"]}').json()['preferences'] == {'apps.view': 'technical'}
    assert owner.put(f'{where}/appearance.theme', json={'value': 'dark'}).status_code == 400, 'this is only for the person'
    assert owner.put(f'{where}/apps.view', json={'value': 'nonsense'}).status_code == 400
    owner.put(f'{where}/automation.minutes', json={'value': 30})
    body = {'definition': app['definition'], 'values': app['values'], 'change': {'do': 'add', 'capability': 'files.find', 'after': []}}
    for place, seconds in (('', 600), (one, 1800)):
        assert owner.post('/api/draft/edit', json=body | {'project': place}).json()['definition']['steps'][-1]['timeout'] == seconds
    _, ria = person(server, Role.VIEWER)
    assert ria.put(f'{where}/apps.view', json={'value': 'normal'}).status_code == 403
    assert ria.put(f'/api/projects/{hidden}/preferences/apps.view', json={'value': 'normal'}).status_code == 400
    copy = owner.post(f'/api/projects/{one}/duplicate', json={'apps': False}).json()['id']
    assert owner.get(f'/api/projects/{copy}').json()['preferences'] == {'apps.view': 'technical', 'automation.minutes': 30}
    assert owner.put(f'{where}/apps.view', json={'value': None}).json()['preferences'] == {'automation.minutes': 30}


def test_a_question_about_a_failed_run_is_answered_from_the_record(server, owner, tmp_path):
    body = next(t for t in owner.get('/api/templates').json() if any(x['capability'] == 'git.reverse_merge' for x in t['definition']['steps']))
    asked = {'folder': str(repository(tmp_path / 'r', 'web')), 'source': 'nowhere', 'target': 'feature'}
    assert set(asked) <= {i['name'] for i in body['definition']['inputs']}
    made = owner.post('/api/apps', json={'definition': body['definition'], 'values': body['values'] | asked}).json()
    assert owner.post(f'/api/apps/{made["id"]}/approve', json={'version': made['version']}).status_code == 200
    # Carried out in this process, by the same engine that the background process uses.
    executor = Executor(server.services.database, server.services.vault)
    run = LocalEngine(executor).start(server.services.workflows.get(made['workflow_id']), 'Started by you', 'manual:1', [])
    wait_for(lambda: owner.get(f'/api/runs/{run}').json()['finished'], 30, 'the end of the run')
    chat = owner.post('/api/chats').json()['id']
    owner.post(f'/api/chats/{chat}/messages', json={'text': 'Why did this fail?', 'screen': {'page': 'Activity', 'run': run}})
    done = wait_for(lambda: not (c := owner.get(f'/api/chats/{chat}').json())['busy'] and c)
    assert 'did not work' in done['messages'][-1]['text'] and done['draft'] is None
    # What changed since the run, from the version that ran.
    first = body['definition']['inputs'][0]
    words = body['definition'] | {'inputs': [first | {'label': 'Another label'}, *body['definition']['inputs'][1:]]}
    assert owner.put(f'/api/apps/{made["id"]}', json={'definition': words, 'values': body['values'] | asked}).json()['version'] == 2
    owner.post(f'/api/chats/{chat}/messages', json={'text': 'What changed since this run?', 'screen': {'page': 'Activity', 'run': run}})
    done = wait_for(lambda: not (c := owner.get(f'/api/chats/{chat}').json())['busy'] and c)
    assert 'made with version 1' in done['messages'][-1]['text'], 'also when the automation behind the app stayed the same'
    name = {'name': 'Merge again'}
    assert owner.put(
        f'/api/apps/{made["id"]}', json={'definition': body['definition'] | name, 'values': body['values'] | asked | {'source': 'main'}}
    ).is_success
    owner.post(f'/api/chats/{chat}/messages', json={'text': 'What changed since this run?', 'screen': {'page': 'Activity', 'run': run}})
    done = wait_for(lambda: not (c := owner.get(f'/api/chats/{chat}').json())['busy'] and c)
    assert 'made with version 1' in done['messages'][-1]['text'] and 'nowhere → main' in done['messages'][-1]['text']
    _, ria = person(server, Role.DEVELOPER)
    hidden = project(owner, 'Hidden', private=True)
    owner.patch(f'/api/apps/{made["id"]}', json={'project': hidden})
    theirs = ria.post('/api/chats').json()['id']
    refused = ria.post(f'/api/chats/{theirs}/messages', json={'text': 'Why did this fail?', 'screen': {'run': run}})
    assert refused.status_code == 400, 'a page cannot name a run that the person may not see'


def test_an_answer_that_was_cut_off_can_be_asked_for_again(server, owner):
    chat = owner.post('/api/chats').json()['id']
    server.services.assistant.say(chat, 'Back up "C:\\Windows\\Temp" every day')
    assert owner.get(f'/api/chats/{chat}').json()['unanswered']
    owner.post(f'/api/chats/{chat}/again')
    done = wait_for(lambda: not (c := owner.get(f'/api/chats/{chat}').json())['busy'] and c)
    assert not done['unanswered'] and done['draft']


def test_an_unknown_result_is_settled_by_a_person_before_anything_is_repeated(server, owner, tmp_path):
    first, second = tmp_path / 'first', tmp_path / 'second'
    first.mkdir(), second.mkdir()
    steps = tuple(
        Step(id=n, capability='files.organise', title=n, params={'folder': str(f)}, after=a) for n, f, a in (('one', first, ()), ('two', second, ('one',)))
    )
    services = server.services
    ident = services.workflows.save(Workflow(name='Tidy both', steps=steps)).id
    app = owner.post(f'/api/automations/{ident}/app').json()
    detail = owner.get(f'/api/apps/{app["id"]}').json()
    assert owner.post(f'/api/apps/{app["id"]}/approve', json={'version': detail['version']}).status_code == 200
    saved = services.workflows.get(detail['workflow_id'])
    run = services.runs.begin(saved.id, saved.version, saved.workflow, 'Test', 'test:1')
    services.runs.claim(run, 'one')
    services.runs.recover('local')  # The program ended in the middle of the first step.
    found = owner.get(f'/api/runs/{run}').json()
    assert (found['state'], found['retry'], [s['state'] for s in found['steps']]) == ('Unknown', False, ['Unknown', 'Cancelled'])
    _, vic = person(server, Role.VIEWER)
    assert vic.post(f'/api/runs/{run}/steps/one/settle', json={'on': True}).status_code == 403
    assert owner.post(f'/api/runs/{run}/steps/one/settle', json={'on': True}).status_code == 200
    assert owner.post(f'/api/runs/{run}/steps/one/settle', json={'on': False}).status_code == 400, 'said once'
    found = owner.get(f'/api/runs/{run}').json()
    assert found['retry'] and 'took effect' in found['steps'][0]['detail']
    (first / 'a.txt').write_text('new')
    (second / 'b.txt').write_text('new')
    again = LocalEngine(Executor(services.database, services.vault)).start(saved, 'Only what did not work', 'test:2', [], run)
    done = wait_for(lambda: (r := owner.get(f'/api/runs/{again}').json())['finished'] and r, 30, 'the end of the run')
    assert done['state'] == 'Completed'
    assert (first / 'a.txt').exists(), 'what took effect is not done again'
    assert not (second / 'b.txt').exists(), 'what never started is done now'


# What is there already.


def test_every_action_describes_itself_in_one_shape(owner):
    found = {c['id']: c for c in owner.get('/api/registry').json()}
    assert len({frozenset(c) for c in found.values()}) == 1
    merge, slack = found['git.reverse_merge'], found['slack.send']
    assert set(merge['input']['required']) >= {'folder', 'source', 'target'}
    assert (merge['idempotent'], merge['retry'], merge['preview']) == (False, 'only when a person asks', True)
    assert slack['runs_in'] == 'n8n' and 'credential slackApi' in slack['needs']


@pytest.mark.parametrize(
    ('request_text', 'wanted'),
    [
        (
            'Back up my documents, then check free disk space, and tell me when a website is slow',
            {'files.backup', 'system.disk_space', 'web.check'},
        ),
        ('When a spreadsheet arrives check its columns, move it, and post a message to slack', {'files.check_table', 'files.move', 'slack.send'}),
        ('Find large files, ask me for approval and move them', {'files.find', 'person.approve', 'files.move'}),
        ('Reverse merge my repositories and create a jira issue for each conflict', {'git.reverse_merge', 'jira.create_issue'}),
        ('Read the email file, stop if it is a duplicate and open a github ticket', {'mail.read', 'history.first_time', 'github.create_issue'}),
    ],
)
def test_each_part_of_a_request_finds_its_action(request_text, wanted):
    assert wanted <= {c.id for c in relevant(request_text)}


def test_an_app_becomes_a_template_without_what_is_personal(server, owner, tmp_path):
    where = project(owner, 'Hidden', private=True)
    app = app_in(owner, where, 'Tidy the shop')
    mine = str(tmp_path / 'private place')
    definition = app['definition']
    step = next(s for s in definition['steps'] if s['capability'] == 'files.organise')
    step['params']['folder'] = mine
    definition['inputs'].append({'name': 'note', 'label': 'Note', 'default': 'Ask ria@example.com'})
    changed = owner.put(f'/api/apps/{app["id"]}', json={'definition': definition, 'values': app['values']})
    assert changed.status_code == 200, changed.text
    assert owner.post(f'/api/apps/{app["id"]}/template', json={'name': 'Tidy any shop'}).status_code == 200
    made = next(t for t in owner.get('/api/templates').json() if t.get('own'))
    assert made['name'] == 'Tidy any shop'
    for text in (json.dumps(made), owner.get(f'/api/apps/{app["id"]}/file').text):
        assert 'private place' not in text
        assert 'ria@example.com' not in text
    # It asks for the folder again and can be used once that is answered.
    copy = owner.post('/api/apps', json={'definition': made['definition'], 'values': made['values'], 'project': made['project']}).json()
    assert 'id' in copy, copy
    assert next(a for a in owner.get('/api/apps').json() if a['id'] == copy['id'])['state'] == 'incomplete'
    assert next(t['title'] for t in owner.get('/api/discover?q=tidy any shop').json() if t['kind'] == 'template') == 'Tidy any shop'
    # It stays in its project: nobody else sees it, and only those who may edit there delete it.
    _, other = person(server, Role.DEVELOPER)
    assert not [t for t in other.get('/api/templates').json() if t.get('own')]
    assert other.request('DELETE', f'/api/templates/{made["id"]}', json={}).status_code == 400
    assert owner.request('DELETE', f'/api/templates/{made["id"]}', json={}).status_code == 200
    assert not [t for t in owner.get('/api/templates').json() if t.get('own')]
    assert owner.get(f'/api/apps/{copy["id"]}').status_code == 200


def test_a_removed_project_hides_its_chats_from_the_manager_too(server, owner):
    """A removed project is gone for everybody: its chats are not listed to a manager either, so the list and opening a chat agree."""
    shop = project(owner, 'Shop')
    chat = owner.post(f'/api/chats?project={shop}').json()['id']
    assert chat in [c['id'] for c in owner.get('/api/chats').json()]
    with server.services.database.write() as c:
        c.execute('update projects set removed=? where id=?', (time.time(), shop))
    assert chat not in [c['id'] for c in owner.get('/api/chats').json()], 'a manager is not shown what cannot be opened'
    assert owner.get(f'/api/chats/{chat}').status_code == 400
