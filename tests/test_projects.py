"""Projects and memory: what they hold, who sees them, and that nothing of one project reaches another. Through the real server and database."""

import json
import sqlite3
import time
from contextlib import closing

import pytest

from helpers import repository, wait_for
from infinexa.agent.executor import Executor
from infinexa.ai.providers import Billing, Ready
from infinexa.app.context import BUDGET, Contexts
from infinexa.app.studio import Studio
from infinexa.domain.capabilities import relevant
from infinexa.domain.roles import Role
from infinexa.domain.workflow import Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.persistence import database
from infinexa.persistence.database import FILE, Database
from infinexa.persistence.memories import Memories
from test_server import Server, ask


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
