"""A record that is added or reaches a state starts an approved app once: with its values, after a loss, in turn, and never in a circle."""

import copy

import pytest

from data_apps import expenses, monday, monitoring
from helpers import finished, wait_for
from infinexa.agent.executor import Executor
from infinexa.ai import composer, planner
from infinexa.domain import apps
from infinexa.domain.roles import Role
from infinexa.domain.workflow import Owner, RecordTrigger, ScheduleTrigger
from infinexa.engine.local import LocalEngine
from infinexa.persistence.record_starts import RecordStarts
from infinexa.persistence.runs import RunState
from infinexa.scheduling.scheduler import Scheduler
from test_data import Business, leave_office, ok, refused, server  # noqa: F401 - the fixture

SAYS = '[[row.record]] is [[row.status]]: [[row.days]] days for [[row.employee]].'


def follower(source: str, state: str = 'approved', text: str = SAYS, entity: str = 'request', **more) -> dict:
    return {
        'definition': {
            'name': 'Tell the team', 'trigger': {'kind': 'record', 'record': 'records'},
            'inputs': [{'name': 'records', 'label': 'What starts it', 'kind': 'record', 'required': True}],
            'steps': [{'id': 'tell', 'capability': 'notify.show', 'params': {'text': text}, 'over': 'trigger', 'most': 1}], **more,
        },
        'values': {'records': f'{source}/{entity}/{state}'},
    }  # fmt: skip


class Office:
    """The leave app, an app that follows it, and the worker that starts it."""

    def __init__(self, server, **chosen):  # noqa: F811
        self.server = server
        self.business, self.who = leave_office(server)
        self.executor = Executor(server.services.database)
        self.engine = LocalEngine(self.executor)
        self.app = ok(self.business.owner.post('/api/apps', json=follower(self.business.id, **chosen)))
        self.restart()

    def restart(self) -> None:
        engines = {Owner.LOCAL: self.engine, Owner.N8N: self.engine}
        self.scheduler = Scheduler(self.executor.workflows, self.executor.settings, engines, records=RecordStarts(self.server.services.database))

    def approve(self) -> dict:
        return ok(self.business.owner.post(f'/api/apps/{self.app["id"]}/approve', json={'version': self.app['version']}))

    def ask(self, month: int = 3) -> str:
        ident, client = self.who['asha']
        first = monday(month).isoformat()
        return self.business.add('request', {'type': self.who['annual'], 'start': first, 'end': first, 'employee': ident}, client)

    def decide(self, ident: str, move: str = 'approve') -> None:
        ok(self.business.move('request', ident, move, self.who['manager']))

    def tick(self, times: int = 1) -> list:
        """The runs of the follower, oldest first, after so many looks."""
        for _ in range(times):
            self.scheduler.tick()
            for run in self.runs():
                finished(self.executor, run.id)
        return self.runs()

    def runs(self) -> list:
        return self.executor.runs.recent(workflow=self.app['workflow_id'])[::-1]

    def said(self, run) -> str:
        return self.executor.runs.rows(run.id, 'tell')['tell'][0].detail

    def problem(self) -> str:
        return self.executor.workflows.problem(self.app['workflow_id'])


@pytest.fixture
def office(server) -> Office:  # noqa: F811
    return Office(server)


def test_an_approved_request_starts_it_once_with_its_values(office):
    before = office.ask(2)
    office.decide(before)
    assert 'Leave request is “Approved” in Leave management' in office.app['review']['when']
    office.approve()
    assert office.tick(2) == [], 'what was approved before does not count'
    ident = office.ask()
    assert office.tick() == [], 'a new request is not an approved one'
    office.decide(ident)
    (run,) = office.tick(3)
    assert run.state is RunState.COMPLETED
    assert run.reason == 'Leave request is “Approved” in Leave management'
    assert f'Asha, {monday(3).isoformat()} is Approved: 1 days for Asha.' in office.server.services.database.read('select text from notices')[0][0]
    office.decide(office.ask(4), 'reject')
    assert len(office.tick(2)) == 1, 'another state is another event'
    office.restart()
    assert len(office.tick(2)) == 1, 'a restart starts nothing again'


def test_a_new_record_starts_it_and_a_changed_or_deleted_one_does_not(server):  # noqa: F811
    office = Office(server, state='')
    office.approve()
    ident = office.ask()
    assert len(office.tick()) == 1
    row = office.business.row('request', ident)
    ok(office.business.owner.put(f'/api/apps/{office.business.id}/data/request/{ident}', json={'values': {'reason': 'x'}, 'revision': row['revision']}))
    office.business.add('department', {'name': 'Another'})
    office.decide(ident)
    assert len(office.tick(2)) == 1
    gone = office.ask(5)
    ok(office.business.owner.post(f'/api/apps/{office.business.id}/data/request/{gone}/remove', json={'revision': 1}))
    assert len(office.tick(2)) == 1, 'a record that was deleted before its turn starts nothing'


def test_the_first_state_counts_for_a_new_record(server):  # noqa: F811
    office = Office(server, state='pending')
    office.approve()
    office.ask()
    assert len(office.tick(2)) == 1


def test_a_loss_between_the_start_and_the_note_of_it_starts_nothing_twice(office, monkeypatch):
    office.approve()
    office.decide(office.ask())

    class Lost(BaseException):
        pass

    note = office.executor.workflows.set_handled

    def lost(*args):
        if office.runs():
            raise Lost
        note(*args)

    with monkeypatch.context() as m:
        m.setattr(office.executor.workflows, 'set_handled', lost)
        with pytest.raises(Lost):
            office.scheduler.tick()
    (run,) = office.runs()
    finished(office.executor, run.id)
    office.restart()
    assert [r.id for r in office.tick(3)] == [run.id]
    # The next one is not lost with it.
    office.decide(office.ask(4))
    assert len(office.tick(2)) == 2


def test_what_happened_while_nothing_ran_follows_in_order(office):
    office.approve()
    for month in (3, 4, 5):
        office.decide(office.ask(month))
    runs = office.tick(6)
    assert [monday(m).isoformat() in office.said(r) for m, r in zip((3, 4, 5), runs, strict=True)] == [True] * 3


def test_one_waits_while_the_other_is_going_on(office, monkeypatch):
    office.approve()
    office.decide(office.ask(3))
    office.decide(office.ask(4))
    wait = {'on': True}
    work = office.executor.run_step
    monkeypatch.setattr(office.executor, 'run_step', lambda run, step: wait_for(lambda: not wait['on']) and work(run, step))
    for _ in range(3):
        office.scheduler.tick()
    assert len(office.runs()) == 1
    assert office.problem() == '', 'waiting for its turn is no problem'
    wait['on'] = False
    assert len(office.tick(3)) == 2


def test_more_entries_than_are_read_at_once(office, monkeypatch):
    monkeypatch.setattr('infinexa.persistence.record_starts.MOST', 2)
    monkeypatch.setattr('infinexa.scheduling.scheduler.MOST', 2)
    office.approve()
    for n in range(5):
        office.business.add('department', {'name': f'Department {n}'})
    office.decide(office.ask())
    assert len(office.tick(8)) == 1


def test_switched_off_or_paused_or_not_approved_it_starts_nothing(office):
    owner, ident = office.business.owner, office.app['id']
    office.decide(office.ask(2))
    assert office.tick() == []
    office.approve()
    ok(owner.post(f'/api/apps/{ident}/switch', json={'on': False}))
    office.decide(office.ask(3))
    assert office.tick(2) == []
    ok(owner.post(f'/api/apps/{ident}/switch', json={'on': True}))
    assert office.tick(2) == [], 'what happened while it was off is left out'
    office.executor.settings.set('paused', True)
    office.decide(office.ask(4))
    assert office.tick(2) == []
    office.executor.settings.set('paused', False)
    assert len(office.tick(2)) == 1


def test_a_run_by_hand_has_no_record_and_a_repeated_one_has_the_same(office):
    office.approve()
    saved = office.executor.workflows.get(office.app['workflow_id'])
    run = office.engine.start(saved, 'By hand', 'manual:1', [])
    assert finished(office.executor, run).state is RunState.COMPLETED
    assert 'No record started this run' in office.executor.runs.step(run, 'tell').detail
    office.decide(office.ask())
    first = office.tick(2)[-1]
    again = office.engine.start(saved, 'Again', 'manual:2', [], first.id)
    assert office.executor.runs.given(again) == office.executor.runs.given(first.id)
    finished(office.executor, again)


def test_what_is_gone_is_said_and_starts_nothing(office):
    office.approve()
    changed = copy.deepcopy(office.business.definition)
    request = next(e for e in changed['data']['entities'] if e['name'] == 'request')
    request['fields'] = [f for f in request['fields'] if f['name'] != 'days'] + [{'name': 'length', 'label': 'Length', 'kind': 'number', 'formula': '1'}]
    request['rules'], changed['data']['tallies'], changed['data']['reports'] = [], [], []
    ok(office.business.change(changed))
    office.decide(office.ask())
    assert office.tick() == []
    assert 'has no “days”' in office.problem()
    ok(office.business.change(office.business.definition))
    assert len(office.tick(2)) == 1, 'it goes on as soon as the value is there again'
    ok(office.business.owner.delete(f'/api/apps/{office.business.id}', headers={'Content-Length': '0'}))
    refused(office.business.owner.post('/api/apps', json=follower(office.business.id)), 'does not exist')


@pytest.mark.parametrize(('chosen', 'words'), [
    ({'text': '[[row.salary]]'}, 'has no “salary”'), ({'text': 'Hello'}, 'uses no value of the record'),
])  # fmt: skip
def test_a_step_can_use_only_what_the_record_has(server, chosen, words):  # noqa: F811
    office = Office(server, **chosen)
    assert words in office.app['review']['problems'][0]['text']
    refused(office.business.owner.post(f'/api/apps/{office.app["id"]}/approve', json={'version': 1}), words)


def test_a_kind_or_state_that_is_not_there_is_refused(server):  # noqa: F811
    office = Office(server)
    owner, source = office.business.owner, office.business.id
    refused(owner.post('/api/apps', json=follower(source, entity='nothing')), 'no longer keeps')
    refused(owner.post('/api/apps', json=follower(source, state='gone')), 'state')
    assert ok(owner.post('/api/apps', json={**follower(source), 'values': {}}))['state'] == 'incomplete'


def test_the_offers_are_those_that_the_person_may_see(server):  # noqa: F811
    office = Office(server)
    owner = office.business.owner
    offers = ok(owner.get('/api/record-starts'))
    request = next(o for o in offers if o['entity'] == 'request')
    assert [s['name'] for s in request['states']] == ['pending', 'approved', 'rejected']
    assert {'record', 'status', 'employee', 'days'} <= {v['name'] for v in request['values']}
    project = ok(owner.post('/api/projects', json={'name': 'Private', 'private': True}))['id']
    ok(owner.patch(f'/api/apps/{office.business.id}', json={'project': project}))
    other = server.client(server.people.add('Other', 'a long password', 'personal', Role.DEVELOPER))
    assert ok(other.get('/api/record-starts')) == []
    refused(other.post('/api/apps', json=follower(office.business.id)), 'does not exist')
    space = server.people.add_workspace('Second', 'owner')
    refused(server.client('owner', space).post('/api/apps', json=follower(office.business.id)), 'does not exist')


def test_results_that_become_records_cannot_start_their_own_app(server):  # noqa: F811
    watching = monitoring()
    source = Business(server, watching, addresses=[{'url': 'https://example.invalid'}])
    changed = watching | {
        'trigger': {'kind': 'record', 'record': 'records'}, 'inputs': [*watching['inputs'], {'name': 'records', 'label': 'Records', 'kind': 'record'}],
    }  # fmt: skip
    values = {'addresses': [{'url': 'https://example.invalid'}], 'records': f'{source.id}/check/'}
    refused(source.owner.put(f'/api/apps/{source.id}', json={'definition': changed, 'values': values}), 'for ever')
    # Also when the results start to become records only later.
    calm = {**changed, 'data': {k: v for k, v in watching['data'].items() if k != 'feeds'}}
    ok(source.owner.put(f'/api/apps/{source.id}', json={'definition': calm, 'values': values}))
    refused(source.owner.put(f'/api/apps/{source.id}', json={'definition': changed, 'values': values}), 'for ever')


def test_a_copy_for_others_names_no_app(office):
    made = office.business.owner.get(f'/api/apps/{office.app["id"]}/file').text
    assert office.business.id not in made


def test_the_start_can_be_chosen_and_changed(server):  # noqa: F811
    made = composer.compose('When a request is approved, show me a message')
    assert made
    assert made.app.trigger.kind == 'record'
    assert [g.input for g in apps.gaps(made.app, made.values)][:1] == ['records']
    app = apps.App.model_validate(follower('a' * 32)['definition'])
    with pytest.raises(apps.BadApp, match='values of the record'):
        apps.with_trigger(app, {}, ScheduleTrigger(cron='0 9 * * *'))


def test_a_model_cannot_choose_the_records():
    block = (
        '{"name":"x","trigger":{"kind":"record","app":"'
        + 'a' * 32
        + '","entity":"request"},"steps":[{"id":"tell","capability":"notify.show","params":{"text":"[[row.record]]"},"over":"trigger","most":1}]}'
    )
    found, wrong = planner.read(f'{planner.FENCE}\n{block}\n```', 'when a request is approved')
    assert not wrong
    assert found
    assert found.trigger == RecordTrigger()


def test_another_business_works_the_same_way(server):  # noqa: F811
    """Nothing in the code knows leave requests."""
    business = Business(server, expenses())
    entity = next(e for e in business.definition['data']['entities'] if e['flow'])
    state = entity['flow']['states'][-1]
    made = ok(business.owner.post('/api/apps', json=follower(business.id, state['name'], '[[row.record]]', entity['name'])))
    assert f'{entity["label"]} is “{state["label"]}”' in made['review']['when']
    assert made['review']['problems'] == []
