"""A proposed correction for a failed run: worked out where the run recorded the cause, otherwise asked for, and never applied by itself.

The provider is simulated: the test wrote its answers. It shows what happens with a proposal, not whether a model makes good ones.
"""

import json

import pytest

from helpers import finished, wait_for
from infinexa.agent.executor import Executor
from infinexa.app import corrections
from infinexa.domain import apps
from infinexa.domain.apps import AppStep
from infinexa.domain.roles import Role
from infinexa.domain.workflow import Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.status import NUMBER, TIME
from test_data import Simulated, ok, refused
from test_server import Server


@pytest.fixture
def server(root) -> Server:
    return Server(root)


class Failing:
    """An approved app in the real engine."""

    def __init__(self, server: Server, steps: list[dict], **more):
        self.server, self.owner = server, server.client()
        made = ok(self.owner.post('/api/apps', json={'definition': {'name': 'Morning check', 'steps': steps, **more}, 'values': {}}))
        self.id = made['id']
        self.approve()

    def app(self) -> dict:
        return ok(self.owner.get(f'/api/apps/{self.id}'))

    def approve(self) -> None:
        ok(self.owner.post(f'/api/apps/{self.id}/approve', json={'version': self.app()['version']}))

    def run(self, key: str = 'once') -> dict:
        executor = Executor(self.server.services.database)
        flow = self.server.services.workflows.get(self.app()['workflow_id'])
        return self.report(finished(executor, LocalEngine(executor).start(flow, 'test', self.id + key, [])).id)

    def report(self, ident: str) -> dict:
        return ok(self.owner.get(f'/api/runs/{ident}'))

    def correct(self, run: dict, client=None) -> dict:
        client = client or self.owner
        chat = ok(client.post(f'/api/runs/{run["id"]}/correct'))['id']
        return wait_for(lambda: not (c := client.get(f'/api/chats/{chat}').json())['busy'] and c, 20, 'the proposal')


def many(folder, most: int) -> list[dict]:
    for name in 'abc':
        (folder / f'{name}.csv').write_text('Name\nx\n', encoding='utf-8')
    return [
        {'id': 'find', 'capability': 'files.find', 'params': {'folder': str(folder), 'pattern': '*.csv'}},
        {'id': 'tell', 'capability': 'notify.show', 'params': {'text': '[[row.name]]'}, 'after': ['find'], 'over': 'find', 'most': most},
    ]


def test_a_limit_that_was_too_low_is_raised_as_a_draft_and_needs_approval(server, tmp_path):
    app = Failing(server, many(tmp_path, 2))
    run = app.run()
    assert run['state'] == 'Needs attention'
    assert run['correct']
    chat = app.correct(run)
    answer = chat['messages'][-1]
    assert 'may run for 2 rows, and 3 were found' in answer['text']
    assert 'needs your approval again' in answer['text']
    assert answer['extra']['changes'] == ['Changed step: Notify me (at most: 2 → 3 rows)']
    # Nothing has happened to the app itself.
    assert chat['draft']['pending']
    assert app.app()['version'] == 1
    assert app.app()['definition']['steps'][1]['most'] == 2
    body = {'definition': chat['draft']['definition'], 'values': chat['draft']['values'], 'conversation': chat['id']}
    ok(app.owner.put(f'/api/apps/{app.id}', json=body))
    assert app.app()['state'] == 'review'
    refused(app.owner.post(f'/api/apps/{app.id}/run'), 'pprov')
    app.approve()
    assert app.run('again')['state'] == 'Completed'


def test_a_step_that_ran_out_of_time_gets_more(server):
    app = Failing(server, [{'id': 'wait', 'capability': 'person.approve', 'params': {'text': 'Go on?'}, 'timeout': 5}])
    run = app.run()
    assert run['steps'][0]['data'][TIME] == 5
    answer = app.correct(run)['messages'][-1]
    assert answer['extra']['changes'] == ['Changed step: Ask me first (longest time: 5 → 10 seconds)']


def test_without_ai_nothing_is_guessed(server, tmp_path):
    (tmp_path / 'a.csv').write_text('Name\nx\n', encoding='utf-8')
    steps = [
        {'id': 'find', 'capability': 'files.find', 'params': {'folder': str(tmp_path), 'pattern': '*.csv'}},
        {'id': 'check', 'capability': 'files.check_table', 'params': {'columns': 'Total'}, 'after': ['find'], 'files_from': 'find'},
    ]
    app = Failing(server, steps)
    chat = app.correct(app.run())
    answer = chat['messages'][-1]
    assert 'missing Total' in answer['text']
    assert 'I changed nothing' in answer['text']
    assert not answer['extra'].get('changes')
    assert not chat['draft']['pending']


def test_a_model_proposes_and_the_program_compares(server, tmp_path, monkeypatch):
    (tmp_path / 'a.csv').write_text('Name\nx\n', encoding='utf-8')
    find = {'id': 'find', 'capability': 'files.find', 'params': {'folder': str(tmp_path), 'pattern': '*.csv'}}
    check = {'id': 'check', 'capability': 'files.check_table', 'params': {'columns': 'Total'}, 'after': ['find'], 'files_from': 'find'}
    app = Failing(server, [find, check])
    run = app.run()
    better = {'name': 'Morning check', 'steps': [find, check | {'params': {'columns': 'Name'}}]}
    model = Simulated(f'The column has another name.\n```automation\n{json.dumps(better)}\n```')
    monkeypatch.setattr(type(server.services.assistant), 'provider', property(lambda self: model))
    chat = app.correct(run)
    system, turns = model.asked[0]
    assert 'missing Total' in system + ''.join(t.text for t in turns), 'the model is told what went wrong'
    answer = chat['messages'][-1]
    assert any('Total → Name' in line for line in answer['extra']['changes']), answer
    assert 'needs your approval again' in answer['text']
    assert chat['draft']['saved'] == app.id
    assert app.app()['version'] == 1


def test_only_a_failure_can_be_corrected_and_only_by_who_may_edit(server, tmp_path):
    app = Failing(server, many(tmp_path, 2))
    bad = app.run()
    viewer = server.client(server.people.add('Vera', 'a long password', 'personal', Role.VIEWER))
    assert viewer.post(f'/api/runs/{bad["id"]}/correct').status_code == 403
    good = Failing(server, many(tmp_path, 5))
    run = good.run()
    assert not run['correct']
    refused(good.owner.post(f'/api/runs/{run["id"]}/correct'), 'nothing in this run')


def step(**more) -> AppStep:
    return AppStep(id='tell', capability='notify.show', params={'text': 'x'}, **more)


def app_of(*steps: AppStep) -> apps.App:
    return apps.App(name='Test', steps=steps)


def test_limits_are_raised_only_as_far_as_they_go():
    found, why, stuck = corrections.limits(app_of(step(timeout=10000)), [('tell', {TIME: 10000})])
    assert (found.steps[0].timeout, len(why), stuck) == (14400, 1, [])
    found, why, stuck = corrections.limits(app_of(step(timeout=14400)), [('tell', {TIME: 14400})])
    assert (found.steps[0].timeout, why) == (14400, [])
    assert 'longest time a step may have' in stuck[0]
    # Somebody has raised it since then.
    assert corrections.limits(app_of(step(timeout=900)), [('tell', {TIME: 600})])[1:] == ([], [])
    found, why, stuck = corrections.limits(app_of(step(over='trigger', most=5)), [('tell', {NUMBER: 501})])
    assert (found.steps[0].most, why) == (5, [])
    assert '500 at most' in stuck[0]


def test_a_row_of_a_table_counts_for_its_step():
    several = step(each='places', timeout=60)
    found, why, _ = corrections.limits(app_of(several), [('tell_1', {TIME: 60}), ('tell_2', {TIME: 60})])
    assert (found.steps[0].timeout, len(why)) == (120, 1)


def test_a_comparison_names_what_differs_in_a_step():
    old, new = app_of(step()), app_of(step(retries=1).model_copy(update={'params': {'text': 'y'}, 'title': 'Say it'}))
    assert apps.differences((old, {}), (new, {})) == ['Changed step: Say it (name: nothing → Say it; Message: x → y; tries again: 0 → 1 times)']


def test_a_change_in_words_touches_only_what_differs():
    """Fields, their labels, the interface and limits set by hand stay when an assistant sends the whole workflow again."""
    text = apps.Input(name='words', label='What to say', kind='text')
    app = app_of(step(timeout=900, retries=0).model_copy(update={'params': {'text': apps.FromInput(input='words')}}), AppStep(
        id='more', capability='notify.show', params={'text': 'Bye'}, after=('tell',)
    )).model_copy(update={'inputs': (text,)})  # fmt: skip
    old = apps.build(app, {'words': 'Hello'})
    body = {'name': 'Test', 'steps': [
        {'id': 'tell', 'capability': 'notify.show', 'params': {'text': 'Good morning'}},
        {'id': 'more', 'capability': 'notify.show', 'params': {'text': 'Bye'}, 'after': ['tell'], 'when': 'always'},
    ]}  # fmt: skip
    made = apps.patched(app, {'words': 'Hello'}, old, Workflow.model_validate(body))
    assert made
    assert made[1] == {'words': 'Good morning'}
    assert (made[0].inputs, made[0].steps[0]) == (app.inputs, app.steps[0])
    assert apps.differences((app, {'words': 'Hello'}), made) == [
        'Changed step: Notify me (when and for what it runs)', 'What to say: Hello → Good morning',
    ]  # fmt: skip
    body['steps'].pop()
    assert apps.patched(app, {'words': 'Hello'}, old, Workflow.model_validate(body)) is None


def test_one_field_of_two_steps_is_not_changed_for_only_one():
    text = apps.Input(name='words', label='What to say', kind='text')
    both = {'params': {'text': apps.FromInput(input='words')}}
    app = app_of(step().model_copy(update=both), step().model_copy(update=both | {'id': 'more'})).model_copy(update={'inputs': (text,)})
    old = apps.build(app, {'words': 'Hello'})
    new = old.model_copy(update={'steps': (old.steps[0], old.steps[1].model_copy(update={'params': {'text': 'Bye'}}))})
    assert apps.patched(app, {'words': 'Hello'}, old, new) is None
