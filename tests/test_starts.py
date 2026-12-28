"""What can start an app, what decides whether it goes on, and what changes around it: memory, suggestions, sharing, keeping."""

import json
import threading
import time

import httpx
import pytest

from helpers import approved, commit, finished, repository
from infinexa.agent.bindings import head
from infinexa.agent.executor import Executor
from infinexa.agent.operations.control import fits
from infinexa.agent.server import AgentServer
from infinexa.ai import composer
from infinexa.app import suggestions
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain import apps, validation
from infinexa.domain.apps import App, AppStep, BadApp
from infinexa.domain.workflow import FileTrigger, GitTrigger, HookTrigger, Owner, RunTrigger, ScheduleTrigger, Step, SystemTrigger, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.encoding import digest, encode
from infinexa.kernel.link import HEADER
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.people import People
from infinexa.persistence.runs import RunState
from infinexa.scheduling.scheduler import Scheduler


class World:
    def __init__(self, executor: Executor):
        self.executor, self.now, self.signed_in = executor, time.time(), 0.0
        self.engine = LocalEngine(executor)
        engines = {Owner.LOCAL: self.engine, Owner.N8N: self.engine}
        self.scheduler = Scheduler(executor.workflows, executor.settings, engines, lambda: self.now, head=head, signed_in=lambda: self.signed_in)

    def tick(self, seconds: float = 0) -> list:
        """The runs after so many seconds, all finished."""
        self.now += seconds
        self.scheduler.tick()
        return [finished(self.executor, r.id) for r in self.executor.runs.recent()]


@pytest.fixture
def world(executor) -> World:
    return World(executor)


@pytest.fixture
def studio(root) -> Studio:
    return Studio(Services(root, MemoryVault()))


def look(trigger, folder, name='Look', **params) -> Workflow:
    step = Step(id='space', capability='system.disk_space', params={'folder': str(folder), 'minimumGB': 0} | params)
    return Workflow(name=name, trigger=trigger, steps=(step,))


# Starts.


@pytest.mark.parametrize(('event', 'happens'), [('Changed file', 'write'), ('Deleted file', 'unlink'), ('Renamed file', 'rename')])
def test_files_that_change_go_or_get_another_name(world, tmp_path, event, happens):
    inbox = tmp_path / 'in'
    inbox.mkdir()
    file = inbox / 'a.csv'
    file.write_text('1', encoding='utf-8')
    approved(world.executor, look(FileTrigger(folder=str(inbox), pattern='*.csv', event=event), tmp_path))
    assert world.tick() == []
    (inbox / 'other.csv').write_text('new', encoding='utf-8')
    assert world.tick(3) + world.tick(3) == [], 'a new file is another event'
    if happens == 'write':
        file.write_text('longer than before', encoding='utf-8')
    elif happens == 'unlink':
        file.unlink()
    else:
        file.rename(inbox / 'b.csv')
    world.tick(3)
    world.tick(3)
    assert [r.state for r in world.tick(3)] == [RunState.COMPLETED]


@pytest.mark.parametrize(('result', 'free', 'follows'), [('success', 0, 1), ('success', 10**6, 0), ('failure', 10**6, 1), ('failure', 0, 0), ('any', 0, 1)])
def test_an_app_follows_another_one(world, tmp_path, result, free, follows):
    first = approved(world.executor, look(RunTrigger(workflow='x'), tmp_path, 'First', minimumGB=free))
    second = approved(world.executor, look(RunTrigger(workflow=first.id, result=result), tmp_path, 'Second'))
    world.executor.workflows.set_cursor(first.id, world.now)
    world.executor.workflows.set_cursor(second.id, world.now - 1)
    run = world.engine.start(first, 'Test', 'test:1', [])
    finished(world.executor, run)
    for _ in range(3):
        runs = world.tick(1)
    after = [r for r in runs if r.workflow == second.id]
    assert len(after) == follows
    assert all(r.reason == 'After First' for r in after)


def test_a_new_commit_starts_it_once(world, tmp_path):
    folder = repository(tmp_path, 'work')
    approved(world.executor, look(GitTrigger(folder=str(folder), branch='feature'), tmp_path))
    assert world.tick() == [], 'the state at the first look is no event'
    made = commit(folder, 'feature.txt', 'more\n')
    assert world.tick(1) == [], 'it looks every ten seconds'
    (run,) = world.tick(20)
    assert made[:8] in run.reason
    assert len(world.tick(20)) == 1


def test_signing_in_starts_it_once(world, tmp_path):
    saved = approved(world.executor, look(SystemTrigger(), tmp_path))
    world.executor.workflows.set_cursor(saved.id, world.now)
    world.signed_in = world.now - 60
    assert world.tick(5) == [], 'the sign-in before the approval does not count'
    world.signed_in = world.now + 5
    assert len(world.tick(10)) == 1
    assert len(world.tick(10)) == 1


def test_another_program_can_only_start_its_own_app():
    calls = []
    server = AgentServer(
        0, {'/state': 'k'}, {}, (lambda ident: {'a' * 32: 'right'}.get(ident, ''), lambda ident, body: calls.append((ident, body)) or {'run': 'r'})
    )

    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_address[1]}'
    try:
        with httpx.Client(trust_env=False) as http:
            assert http.post(f'{base}/hook/{"a" * 32}', json={}, headers={HEADER: 'right'}).json() == {'run': 'r'}
            for path, key in ((f'/hook/{"a" * 32}', 'wrong'), (f'/hook/{"b" * 32}', 'right'), (f'/hook/{"b" * 32}', ''), ('/hook/x', 'right')):
                assert http.post(base + path, json={}, headers={HEADER: key}).status_code in (401, 403, 404), path
    finally:
        server.shutdown()
        server.server_close()
    assert calls == [('a' * 32, {})]


def test_apps_cannot_start_each_other_for_ever(studio, tmp_path):
    services = studio.services
    first = services.save(look(RunTrigger(workflow='0' * 32), tmp_path, 'First'))
    second = services.save(look(RunTrigger(workflow=first.id), tmp_path, 'Second'))
    services.save(look(RunTrigger(workflow=second.id), tmp_path, 'First'), first.id)
    with pytest.raises(ValueError, match='for ever'):
        services.approve(services.review(first.id))


def test_a_key_belongs_to_an_app_that_waits_for_one(studio, tmp_path):
    services = studio.services
    waiting, other = services.save(look(HookTrigger(), tmp_path)), services.save(look(SystemTrigger(), tmp_path))
    one, two = services.new_hook_key(waiting.id), services.new_hook_key(waiting.id)
    assert one['key'] != two['key']
    assert waiting.id in one['address']
    with pytest.raises(ValueError, match='does not start this way'):
        services.new_hook_key(other.id)


def test_an_old_approval_of_a_file_start_stays_valid(tmp_path):
    """The new setting must not ask again for what has not changed."""
    flow = look(FileTrigger(folder='D:\\In'), 'D:\\Out')
    before = flow.model_dump(mode='json', exclude={'name', 'description'})
    del before['trigger']['event'], before['steps'][0]['title']
    assert flow.behaviour() == digest(encode(before)), 'the fingerprint from before there was this setting'
    assert flow.behaviour() != look(FileTrigger(folder='D:\\In', event='Deleted file'), 'D:\\Out').behaviour()


# Conditions.


@pytest.mark.parametrize(('value', 'how', 'expected', 'good'), [
    ('Invoice 12', 'contains', 'invoice', True), ('Invoice 12', 'does not contain', 'invoice', False), ('a', 'is', 'A', True), ('a', 'is not', 'b', True),
    ('49.5', 'is less than', '50', True), ('9', 'is more than', '10', False), ('', 'is empty', '', True), (' x ', 'is not empty', '', True),
])  # fmt: skip
def test_conditions(value, how, expected, good):
    assert fits(value, how, expected) is good


def test_a_condition_that_compares_words_as_numbers_says_so():
    with pytest.raises(ValueError, match='number'):
        fits('many', 'is more than', '3')


@pytest.mark.parametrize(('limit', 'state'), [('0', False), ('100000000', True)])
def test_what_follows_a_condition_runs_only_if_it_fits(executor, tmp_path, limit, state):
    space = Step(id='space', capability='system.disk_space', params={'folder': str(tmp_path), 'minimumGB': 0})
    only = Step(id='only', capability='control.check', after=('space',), params={'value': '[[space.free]]', 'how': 'is less than', 'expected': limit})
    then = Step(id='then', capability='system.disk_space', after=('only',), params={'folder': str(tmp_path), 'minimumGB': 0})
    saved = approved(executor, Workflow(name='If', steps=(space, only, then)))
    run = LocalEngine(executor).start(saved, 'Test', 'test:1', [])
    assert finished(executor, run).state is RunState.COMPLETED, 'a condition that does not fit is no failure'
    assert ('Completed' in {str(s.state) for s in executor.runs.steps(run) if s.step == 'then'}) is state


# From words.


@pytest.mark.parametrize(('text', 'kind'), [
    ('Roz subah 9 baje mere websites check karo', 'schedule'),
    ('हर दिन सुबह 9 बजे मेरी वेबसाइट चेक करो', 'schedule'),
    ('When a file changes in "D:\\Data", show me a message', 'file'),
    ('When there is a new commit in "D:\\Code", show me a message', 'git'),
    ('After I sign in, open my work apps', 'system'),
])  # fmt: skip
def test_starts_from_words(text, kind):
    made = composer.compose(text)
    assert made
    assert made.app.trigger.kind == kind


def test_a_change_of_words_changes_the_start(tmp_path):
    made = composer.compose('Check my websites every hour')
    changed = composer.change(made.app, made.values, 'Start it after I sign in')
    assert changed.app.trigger.kind == 'system'
    assert 'schedule' not in {i.name for i in changed.app.inputs}


# Changing steps without words.


def test_steps_and_starts_can_be_changed_by_hand(studio):
    made = composer.compose('Check my websites every hour')
    first = made.app.steps[0].id
    found = studio.edit('personal', made.app, made.values, {'do': 'add', 'capability': 'control.check', 'after': [first]}, 120)
    app = apps.App.model_validate(found['definition'])
    new = app.steps[-1]
    assert (new.capability, new.after, new.timeout) == ('control.check', (first,), 120)
    assert {i.name for i in app.inputs} - {i.name for i in made.app.inputs}, 'its settings can be filled in'
    back = studio.edit('personal', app, found['values'], {'do': 'remove', 'step': new.id})
    assert back['definition'] == made.app.model_dump(mode='json')
    for kind in apps.STARTS:
        other = studio.edit('personal', made.app, made.values, {'do': 'trigger', 'kind': kind})
        assert other['definition']['trigger']['kind'] == kind
        apps.check(apps.App.model_validate(other['definition']))
    with pytest.raises(ValueError, match='not known'):
        studio.edit('personal', made.app, made.values, {'do': 'run', 'code': 'x'})
    with pytest.raises(BadApp):
        studio.edit('personal', made.app, made.values, {'do': 'add', 'capability': 'os.system', 'after': []})


def test_a_fixed_value_becomes_a_field_and_keeps_its_value(studio):
    made = composer.compose('Check my websites every hour')
    app, values, step = apps.with_step(made.app, made.values, 'notify.show', (made.app.steps[0].id,), 'It is done')
    assert app.steps[-1].params['text'] == 'It is done'
    found = studio.edit('personal', app, values, {'do': 'ask', 'step': step, 'param': 'text'})
    name = found['definition']['steps'][-1]['params']['text']['input']
    assert found['values'][name] == 'It is done'
    assert any(name in b.get('inputs', []) for t in found['definition']['view'] for b in t['blocks'])


def test_one_step_is_tried_without_its_effect(studio, tmp_path):
    source, copy = tmp_path / 'source', tmp_path / 'copy'
    source.mkdir()
    (source / 'a.txt').write_text('x', encoding='utf-8')
    made = composer.compose(f'Every evening back up "{source}" to "{copy}"')
    missing = studio.try_step(made.app, made.values, made.app.steps[0].id)
    assert not missing['good']
    assert 'does not exist' in missing['steps'][0]['lines'][0]
    copy.mkdir()
    found = studio.try_step(made.app, made.values, made.app.steps[0].id)
    assert found['good']
    assert found['steps'][0]['lines']
    assert list(copy.iterdir()) == []


def test_a_hidden_setting_is_not_missing():
    made = composer.compose('Check my websites every hour')
    needed = apps.Input(name='why', label='Why', kind='text', required=True, show_if=apps.ShowIf(input='mode', equals='own'))
    mode = apps.Input(name='mode', label='Mode', kind='choice', options=('none', 'own'), default='none')
    app = made.app.model_copy(update={'inputs': (*made.app.inputs, mode, needed)})
    assert 'why' not in {g.input for g in apps.gaps(app, made.values | {'mode': 'none'})}
    assert 'why' in {g.input for g in apps.gaps(app, made.values | {'mode': 'own'})}


# Memory.


def test_the_memory_keeps_names_but_no_secrets(studio):
    memory = studio.services.memories
    memory.keep('mia', 'Work folder', 'D:\\Work')
    memory.keep('mia', 'work folder', 'E:\\Work')
    assert [(m['name'], m['value']) for m in memory.all('mia')] == [('Work folder', 'E:\\Work')]
    for name, value in (('my password', 'abc'), ('server', 'token: abcdef'), ('key', 'sk-ant-REDACTED')):
        with pytest.raises(ValueError, match='not kept'):
            memory.keep('mia', name, value)
    assert memory.all('tom') == []
    with pytest.raises(ValueError, match='no longer'):
        memory.keep('tom', 'x y', 'z', memory.all('mia')[0]['id'])
    memory.forget('tom')
    assert memory.all('mia')
    memory.forget('mia')
    assert memory.all('mia') == []


# Suggestions.


def test_a_schedule_is_suggested_only_after_three_mornings(studio, tmp_path):
    made = composer.compose('Check my websites')
    values = made.values | {'addresses': [{'name': 'Site', 'url': 'https://site.example', 'maxMs': 2000}]}
    saved = studio.save('personal', made.app, values, 'Mia')
    now = time.mktime((2026, 5, 6, 12, 0, 0, 0, 0, -1))

    def ran(days: int, reason: str = 'Started by you') -> None:
        at = now - days * 86400 - 3 * 3600
        with studio.services.database.write() as c:
            c.execute(
                'insert into runs(id,workflow,version,state,reason,start_key,started,finished,owner) values(?,?,?,?,?,?,?,?,?)',
                (f'{days}{reason}', saved.workflow, 1, str(RunState.COMPLETED), reason, f'{days}{reason}', at, at + 1, 'local'),
            )

    ran(1)
    ran(2)
    ran(3, 'Schedule')
    assert suggestions.ideas(studio, 'personal', now) == []
    ran(5)
    (idea,) = suggestions.ideas(studio, 'personal', now)
    assert '9:00' in idea['title']
    changed = composer.change(made.app, values, idea['ask'])
    assert changed, 'the offered sentence must be understood'
    assert changed.app.trigger.kind == 'schedule'
    with pytest.raises(ValueError, match='not possible'):
        suggestions.answer(studio, 'mia', idea['key'], 'run it now')


# Sharing and keeping.


def test_a_shared_app_brings_no_settings_and_no_approval(studio, tmp_path):
    made = composer.compose(f'Every evening back up "{tmp_path}" to "{tmp_path / "copy"}"')
    saved = studio.save('personal', made.app, made.values, 'Mia')
    team = People(studio.services.database).add_workspace('Team', 'owner')
    studio.share('personal', saved.id, team, 'Mia')
    (copy,) = studio.store.all(team)
    assert str(tmp_path) not in json.dumps(copy.values)
    assert studio.status(copy)[0] == 'incomplete'
    with pytest.raises(ValueError, match='another workspace'):
        studio.share('personal', saved.id, 'personal', 'Mia')


def test_an_automation_without_an_interface_gets_one(studio, tmp_path):
    flow = studio.services.save(look(ScheduleTrigger(cron='0 9 * * *'), tmp_path, 'Old one'))
    (loose,) = studio.loose()
    assert loose['name'] == 'Old one'
    made = studio.adopt('personal', flow.id, 'Mia')
    assert made.app.name == 'Old one'
    assert studio.status(made)[0] == 'review', 'a copy needs its own approval'
    with pytest.raises(ValueError, match='does not exist'):
        studio.adopt('personal', '0' * 32, 'Mia')


def test_old_entries_go_but_unknown_results_and_pinned_chats_stay(studio, tmp_path):
    services = studio.services
    flow = services.save(look(HookTrigger(), tmp_path))
    old = time.time() - 40 * 86400
    with services.database.write() as c:
        for ident, state in (('a', 'Completed'), ('b', 'Unknown'), ('c', 'Completed')):
            at = time.time() if ident == 'c' else old
            c.execute(
                'insert into runs(id,workflow,version,state,reason,start_key,started,finished,owner) values(?,?,1,?,?,?,?,?,?)',
                (ident, flow.id, state, 'x', ident, at, at, 'local'),
            )
    chats = [services.conversations.create('one'), services.conversations.create('two')]
    services.conversations.mark(chats[1], pinned=True)
    with services.database.write() as c:
        c.execute('update conversations set updated=?', (old,))
    assert services.tidy(0, 0) == 0
    assert services.tidy(30, 30) == 2
    assert {r.id for r in services.runs.recent()} == {'b', 'c'}
    assert [c.id for c in services.conversations.all('')] == [chats[1]]


def test_a_followed_app_must_be_chosen(tmp_path):
    assert validation.problems(look(RunTrigger(), tmp_path))
    assert validation.problems(look(GitTrigger(), tmp_path))


@pytest.mark.parametrize(('text', 'capability'), [
    ('Copy this folder every day at 8 PM', 'files.backup'), ('Copy my folder daily', 'files.backup'), ('Check a web address every day', 'web.check'),
])  # fmt: skip
def test_everyday_words_for_a_folder_and_an_address(text, capability):
    assert composer.compose(text).app.steps[0].capability == capability


def test_a_shared_app_takes_no_folder_along_that_is_written_into_a_step(studio, tmp_path):
    team = People(studio.services.database).add_workspace('Team', 'owner')
    step = AppStep(id='s', capability='system.disk_space', params={'folder': str(tmp_path), 'minimumGB': 1})
    saved = studio.save('personal', App(name='Look', steps=(step,)), {}, 'Mia')
    studio.share('personal', saved.id, team, 'Mia')
    (copy,) = studio.store.all(team)
    assert tmp_path.name not in copy.app.model_dump_json() + json.dumps(copy.values)
    assert studio.status(copy)[0] == 'incomplete'
