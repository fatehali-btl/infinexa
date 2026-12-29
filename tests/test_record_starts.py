"""A record that is added or reaches a state starts an approved app once: with its values, after a loss, in turn, and never in a circle."""

import copy

import pytest

from data_apps import expenses, inventory, monday, monitoring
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


def follower(
    source: str, state: str = 'approved', text: str = SAYS, entity: str = 'request', event: str = '', field: str = '', condition: str = '', **more
) -> dict:
    event = event or ('state' if state else 'added')
    start = {'app': source, 'entity': entity, 'event': event, 'state': state if event == 'state' else '', 'field': field, 'condition': condition}
    return {
        'definition': {
            'name': 'Tell the team', 'trigger': {'kind': 'record', 'record': 'records'},
            'inputs': [{'name': 'records', 'label': 'What starts it', 'kind': 'record', 'required': True}],
            'steps': [{'id': 'tell', 'capability': 'notify.show', 'params': {'text': text}, 'over': 'trigger', 'most': 1}], **more,
        },
        'values': {'records': start},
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
    office = Office(server, state='pending', text='[[row.changes]], before “[[row.before_status]]”')
    office.approve()
    office.ask()
    (run,) = office.tick(2)
    assert 'Status: nothing → Waiting' in office.said(run)
    assert 'before “”' in office.said(run)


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
    assert {'record', 'status', 'employee', 'days'} <= {v['name'] for v in request['values']['now']}
    assert {'before_days', 'changes'} <= {v['name'] for v in request['values']['compared']}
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
    values = {'addresses': [{'url': 'https://example.invalid'}], 'records': {'app': source.id, 'entity': 'check'}}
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


# More than added and reached.


class Follower:
    """An app that follows any other one."""

    def __init__(self, server, business: Business, **chosen):  # noqa: F811
        self.business, self.executor = business, Executor(server.services.database)
        self.engine = LocalEngine(self.executor)
        self.app = ok(business.owner.post('/api/apps', json=follower(business.id, **chosen)))
        self.records = RecordStarts(server.services.database)
        self.scheduler = Scheduler(self.executor.workflows, self.executor.settings, {Owner.LOCAL: self.engine}, records=self.records)
        ok(business.owner.post(f'/api/apps/{self.app["id"]}/approve', json={'version': self.app['version']}))

    def said(self, times: int = 2) -> list[str]:
        """What each run told, oldest first, after so many looks."""
        for _ in range(times):
            self.scheduler.tick()
            for run in self.executor.runs.recent(workflow=self.app['workflow_id']):
                finished(self.executor, run.id)
        runs = self.executor.runs.recent(workflow=self.app['workflow_id'])[::-1]
        return [self.executor.runs.rows(r.id, 'tell')['tell'][0].detail for r in runs]

    @property
    def when(self) -> str:
        return self.app['review']['when']

    def problem(self) -> str:
        return self.executor.workflows.problem(self.app['workflow_id'])


def stock(server) -> tuple[Business, str]:  # noqa: F811
    business = Business(server, inventory())
    return business, business.add('item', {'name': 'Paper', 'opening': 10, 'minimum_level': 5})


def change(business: Business, entity: str, ident: str, **values) -> None:
    row = business.row(entity, ident)
    ok(business.owner.put(f'/api/apps/{business.id}/data/{entity}/{ident}', json={'values': values, 'revision': row['revision']}))


def take(business: Business, item: str, quantity: int, direction: str = 'Out') -> None:
    business.add('movement', {'item': item, 'direction': direction, 'quantity': quantity, 'on': '2026-01-05'})


def test_a_change_tells_what_was_before_and_one_field_can_be_watched(server):  # noqa: F811
    business, paper = stock(server)
    any_change = Follower(server, business, entity='item', event='changed', text='[[row.changes]]')
    one_field = Follower(server, business, entity='item', event='field', field='minimum_level', text='[[row.before_minimum_level]] to [[row.minimum_level]]')
    assert one_field.when == 'When this happens: Item: “Warn below” changed in Stock'
    change(business, 'item', paper, name='White paper')
    change(business, 'item', paper, minimum_level=7)
    # Both are told with the values of their own moment, although the second one had happened already.
    first, second = any_change.said(3)
    assert 'Name: Paper → White paper' in first
    assert 'Warn below' not in first
    assert 'Warn below: 5 → 7' in second
    assert ['5 to 7' in s for s in one_field.said(3)] == [True]


def test_a_calculated_field_can_be_watched(server):  # noqa: F811
    office = leave_office(server)
    business, who = office
    follow = Follower(server, business, event='field', field='days', text='[[row.before_days]] to [[row.days]]')
    ident = business.add('request', {'type': who['annual'], 'employee': who['asha'][0], 'start': monday(3).isoformat(), 'end': monday(3).isoformat()})
    change(business, 'request', ident, reason='Family')
    assert follow.said() == []
    change(business, 'request', ident, end=monday(3).replace(day=monday(3).day + 1).isoformat())
    assert ['1 to 2' in s for s in follow.said()] == [True]


def test_a_deleted_record_starts_it_with_what_it_was(server):  # noqa: F811
    business, paper = stock(server)
    follow = Follower(server, business, entity='item', event='deleted', text='[[row.name]] is gone, [[row.opening]] at first')
    change(business, 'item', paper, name='Card')
    assert follow.said() == []
    ok(business.owner.post(f'/api/apps/{business.id}/data/item/{paper}/remove', json={'revision': 2}))
    assert ['Card is gone, 10 at first' in s for s in follow.said(3)] == [True]


def test_only_the_records_that_meet_the_filter_start_it(server):  # noqa: F811
    business, paper = stock(server)
    follow = Follower(server, business, entity='movement', state='', condition="direction == 'Out' and quantity >= 3", text='[[row.quantity]]')
    assert follow.when.endswith("New movement in Stock, only if “In or out” is 'Out' and “Quantity” is at least 3")
    for quantity, direction in ((1, 'Out'), (4, 'In'), (3, 'Out')):
        take(business, paper, quantity, direction)
    assert ['3' in s for s in follow.said(3)] == [True]


def test_a_condition_starts_it_when_it_begins_to_be_met_and_not_while_it_is(server):  # noqa: F811
    business, _ = stock(server)
    business.add('item', {'name': 'Met before', 'opening': 1})
    follow = Follower(server, business, entity='item', event='condition', condition='opening < minimum_level or opening == 1', text='[[row.name]]')
    assert follow.said() == [], 'what is met already is no event'
    pens = business.add('item', {'name': 'Pens', 'opening': 2, 'minimum_level': 5})
    assert ['Pens' in s for s in follow.said()] == [True]
    change(business, 'item', pens, name='Blue pens')
    assert len(follow.said()) == 1, 'still met'
    change(business, 'item', pens, opening=9)
    assert len(follow.said()) == 1, 'no longer met'
    change(business, 'item', pens, opening=3)
    assert ['pens' in s.lower() for s in follow.said()] == [True, True]


def test_low_stock_starts_it_once_until_there_is_enough_again(server):  # noqa: F811
    business, paper = stock(server)
    follow = Follower(server, business, entity='item', event='low', field='stock', text='[[row.name]]: [[row.balance]] left')
    assert follow.when == 'When this happens: Item: “Stock on hand” is low in Stock'
    take(business, paper, 4)
    assert follow.said() == []
    take(business, paper, 2)
    take(business, paper, 1)
    assert ['Paper: 3 left' in s for s in follow.said(3)] == [True]
    take(business, paper, 9, 'In')
    assert len(follow.said()) == 1
    take(business, paper, 8)
    assert len(follow.said()) == 2


def test_who_begins_to_meet_a_condition_is_not_lost_or_told_twice_by_a_crash(server, monkeypatch):  # noqa: F811
    business, _ = stock(server)
    follow = Follower(server, business, entity='item', event='condition', condition='opening > 100', text='[[row.name]]')

    class Lost(BaseException):
        pass

    note, calls = follow.executor.workflows.set_handled, []

    def lost(ident, handled):
        calls.append(handled)
        # Once before anything is written, once after the run was begun.
        if len(calls) == 1 or follow.executor.runs.recent(workflow=follow.app['workflow_id']):
            raise Lost
        note(ident, handled)

    business.add('item', {'name': 'Bricks', 'opening': 500})
    with monkeypatch.context() as m:
        m.setattr(follow.executor.workflows, 'set_handled', lost)
        for _ in range(2):
            with pytest.raises(Lost):
                follow.scheduler.tick()
    business.add('item', {'name': 'Something else', 'opening': 1})
    assert ['Bricks' in s for s in follow.said(3)] == [True]


def test_several_that_begin_at_once_follow_one_after_the_other(server):  # noqa: F811
    business, _ = stock(server)
    follow = Follower(server, business, entity='item', event='condition', condition='opening > 100', text='[[row.name]]')
    for name in ('A', 'B', 'C'):
        business.add('item', {'name': f'Item {name}', 'opening': 101})
    assert sorted(s.split('Item ')[1][0] for s in follow.said(5)) == ['A', 'B', 'C']


def test_another_way_to_calculate_is_no_event(server):  # noqa: F811
    business, _ = stock(server)
    changed = copy.deepcopy(business.definition)
    changed['data']['entities'][0]['fields'].append({'name': 'much', 'label': 'Much', 'kind': 'flag', 'formula': 'opening > 100'})
    ok(business.change(changed))
    follow = Follower(server, business, entity='item', event='condition', condition='much', text='[[row.name]]')
    changed['data']['entities'][0]['fields'][-1]['formula'] = 'opening > 1'
    ok(business.change(changed))
    assert follow.said(3) == []
    business.add('item', {'name': 'New one', 'opening': 2})
    assert ['New one' in s for s in follow.said(3)] == [True]


def test_results_become_records_and_start_an_app_while_nobody_looks(server):  # noqa: F811
    source = Business(server, monitoring(), addresses=[{'url': 'http://127.0.0.1:9'}])
    follow = Follower(server, source, entity='check', state='', text='[[row.address]] [[row.result]]')
    ok(source.owner.post(f'/api/apps/{source.id}/approve', json={'version': source.saved['version']}))
    flow = follow.executor.workflows.get(source.saved['workflow_id'])
    finished(follow.executor, follow.engine.start(flow, 'By hand', 'manual:watch', []))
    assert ['http://127.0.0.1:9' in s for s in follow.said(3)] == [True]
    assert len(source.rows('check')) == 1, 'who opens the app afterwards adds nothing'


@pytest.mark.parametrize(('chosen', 'words'), [
    ({'event': 'field', 'field': 'colour'}, 'field that starts'), ({'event': 'low', 'field': 'nothing'}, 'balance that starts'),
    ({'event': 'condition'}, 'which condition'), ({'event': 'condition', 'condition': 'colour == 1'}, 'reads “colour”'),
    ({'event': 'condition', 'condition': '__import__("os")'}, 'formula'), ({'event': 'boom'}, 'not a choice'),
])  # fmt: skip
def test_a_start_that_cannot_work_is_refused(server, chosen, words):  # noqa: F811
    business, _ = stock(server)
    refused(business.owner.post('/api/apps', json=follower(business.id, entity='item', **chosen)), words)


def test_changes_by_people_are_no_circle_but_conditions_on_results_are(server):  # noqa: F811
    watching = monitoring()
    source = Business(server, watching, addresses=[{'url': 'https://example.invalid'}])
    definition = watching | {
        'trigger': {'kind': 'record', 'record': 'records'}, 'inputs': [*watching['inputs'], {'name': 'records', 'label': 'Records', 'kind': 'record'}],
    }  # fmt: skip

    def save(**start):
        values = {'addresses': [{'url': 'https://example.invalid'}], 'records': {'app': source.id, 'entity': 'check', **start}}
        return source.owner.put(f'/api/apps/{source.id}', json={'definition': definition, 'values': values})

    refused(save(event='condition', condition='ms > 5'), 'for ever')
    ok(save(event='changed'))
