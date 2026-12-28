"""Apps that keep records, through the web API as the interface uses them.

Four unrelated businesses run on the same engine: leave, expenses, stock and monitoring. The definitions are in
data_apps.py, written as a model would write them. Whether a real model writes them is a different question, which these
tests cannot answer.
"""

import http.server
import json
import threading
from datetime import date

import pytest

from data_apps import YEAR, app, day, entity, expenses, field, inventory, leave, monday, monitoring, with_half_days
from helpers import finished
from infinexa.agent.executor import Executor
from infinexa.ai import records_prompt
from infinexa.ai.providers import Billing
from infinexa.domain import data as records
from infinexa.domain import formula
from infinexa.domain.roles import Role
from infinexa.engine.local import LocalEngine
from test_server import Server, ask


@pytest.fixture
def server(root) -> Server:
    return Server(root)


def ok(answer):
    assert answer.status_code == 200, answer.text
    return answer.json()


def refused(answer, words: str) -> None:
    assert answer.status_code in (400, 403), answer.text
    assert words in answer.json()['message'], answer.json()


class Business:
    """One app and the people who use it."""

    def __init__(self, server: Server, definition: dict, **values):
        self.server, self.owner = server, server.client()
        made = ok(self.owner.post('/api/apps', json={'definition': definition, 'values': values}))
        self.id, self.definition, self.saved = made['id'], made['definition'], made

    def person(self, name: str, role: str):
        user = self.server.people.add(name, 'a long password', 'personal', Role.VIEWER)
        ok(self.owner.put(f'/api/apps/{self.id}/members/{user}', json={'roles': [role]}))
        return user, self.server.client(user)

    def add(self, entity: str, values: dict, by=None) -> str:
        return ok((by or self.owner).post(f'/api/apps/{self.id}/data/{entity}', json={'values': values}))['id']

    def try_add(self, entity: str, values: dict, by=None):
        return (by or self.owner).post(f'/api/apps/{self.id}/data/{entity}', json={'values': values})

    def rows(self, entity: str, by=None, **query) -> list:
        return ok((by or self.owner).get(f'/api/apps/{self.id}/data/{entity}', params=query))['rows']

    def row(self, entity: str, ident: str, by=None) -> dict:
        return next(r for r in self.rows(entity, by) if r['id'] == ident)

    def move(self, entity: str, ident: str, move: str, by=None):
        return (by or self.owner).post(f'/api/apps/{self.id}/data/{entity}/{ident}/move', json={'move': move, 'revision': self.row(entity, ident)['revision']})

    def change(self, definition: dict):
        return self.owner.put(f'/api/apps/{self.id}', json={'definition': definition, 'values': {}, 'note': 'Changed'})


def leave_office(server):
    business = Business(server, leave())
    sales = business.add('department', {'name': 'Sales'})
    support = business.add('department', {'name': 'Support'})
    annual = business.add('leave_type', {'name': 'Annual', 'per_year': 6})
    asha_user, asha = business.person('Asha', 'employee')
    ben_user, ben = business.person('Ben', 'employee')
    _, meera = business.person('Meera', 'manager')
    first = business.add('employee', {'name': 'Asha', 'department': sales, 'user': asha_user})
    second = business.add('employee', {'name': 'Ben', 'department': support, 'user': ben_user})
    return business, {'annual': annual, 'asha': (first, asha), 'ben': (second, ben), 'manager': meera}


def ask_leave(business, client, kind: str, first: str, last: str, **more):
    return business.try_add('request', {'type': kind, 'start': first, 'end': last, **more}, client)


def test_leave_is_applied_approved_and_balanced_and_half_days_are_added_without_losing_anything(server):
    business, who = leave_office(server)
    (_, asha), (ben_id, ben), manager, annual = who['asha'], who['ben'], who['manager'], who['annual']
    start = monday(3)
    week = (start.isoformat(), start.replace(day=start.day + 4).isoformat())

    # The employee is filled in by the app. Somebody else's name is refused.
    mine = ok(ask_leave(business, asha, annual, *week))['id']
    row = business.row('request', mine, asha)
    assert (row['texts']['employee'], row['values']['days'], row['state']) == ('Asha', 5, 'Waiting')
    refused(ask_leave(business, asha, annual, *week, employee=ben_id), 'choose one from the list')
    refused(ask_leave(business, asha, annual, week[1], week[0]), 'before the first')
    saturday = monday(4).replace(day=monday(4).day + 5).isoformat()
    refused(ask_leave(business, asha, annual, saturday, saturday), 'no working day')
    assert business.rows('request', ben) == []
    assert [r['texts']['name'] for r in business.rows('employee', asha)] == ['Asha']

    # Only a manager decides, and the decision moves the balance.
    refused(business.move('request', mine, 'approve', asha), 'may not')
    ok(business.move('request', mine, 'approve', manager))
    balance = ok(asha.get(f'/api/apps/{business.id}/balances/left'))['rows']
    assert balance == [{'keys': ['Asha', 'Annual'], 'start': 6, 'used': 5, 'left': 1}]
    refused(ask_leave(business, asha, annual, monday(5).isoformat(), monday(5).replace(day=monday(5).day + 1).isoformat()), '1 left')
    refused(asha.put(f'/api/apps/{business.id}/data/request/{mine}', json={'values': {'reason': 'x'}, 'revision': business.row('request', mine)['revision']}),
            'no longer be changed')  # fmt: skip
    assert business.rows('request', manager)[0]['state'] == 'Approved'
    assert ok(manager.get(f'/api/apps/{business.id}/reports/monthly'))['rows'] == [{'keys': [f'{YEAR}-03'], 'value': 5}]
    theirs = ok(ask_leave(business, ben, annual, *week))['id']

    # “Add half-day leave support and department-wise reports.”
    before = business.rows('request')
    second = with_half_days(business.definition)
    planned = ok(business.owner.post(f'/api/apps/{business.id}/plan', json={'definition': second}))
    assert 'Leave request: new field “Half day”.' in planned['lines'] and not planned['refused']
    assert ok(business.change(second))['version'] == 2
    after = business.rows('request')
    assert {r['id']: (r['values']['start'], r['values']['days'], r['state']) for r in after} == {
        r['id']: (r['values']['start'], r['values']['days'], r['state']) for r in before
    }
    assert all(r['values']['half_day'] is False for r in after)
    half = monday(6).isoformat()
    refused(ask_leave(business, asha, annual, week[0], week[1], half_day=True), 'same day')
    ident = ok(ask_leave(business, asha, annual, half, half, half_day=True))['id']
    ok(business.move('request', ident, 'approve', manager))
    ok(business.move('request', theirs, 'approve', manager))
    assert ok(manager.get(f'/api/apps/{business.id}/reports/departments'))['rows'] == [{'keys': ['Sales'], 'value': 5.5}, {'keys': ['Support'], 'value': 5}]
    assert {tuple(r['keys']): r['left'] for r in ok(manager.get(f'/api/apps/{business.id}/balances/left'))['rows']}[('Asha', 'Annual')] == 0.5

    # Going back to the first version hides the field. What was entered is still there afterwards.
    ok(business.owner.post(f'/api/apps/{business.id}/restore', json={'version': 1}))
    assert 'half_day' not in business.rows('request')[0]['values'] and len(business.rows('request')) == 3
    ok(business.owner.post(f'/api/apps/{business.id}/restore', json={'version': 2}))
    assert business.row('request', ident)['values']['half_day'] is True
    actions = [h['action'] for h in ok(manager.get(f'/api/apps/{business.id}/records/{ident}/history'))]
    assert actions[-1] == 'created' and 'Approve' in actions


def test_two_waiting_requests_cannot_both_be_approved_beyond_the_balance(server):
    business, who = leave_office(server)
    (_, asha), manager, annual = who['asha'], who['manager'], who['annual']
    four = [ok(ask_leave(business, asha, annual, monday(m).isoformat(), monday(m).replace(day=monday(m).day + 3).isoformat()))['id'] for m in (3, 4)]
    ok(business.move('request', four[0], 'approve', manager))
    refused(business.move('request', four[1], 'approve', manager), '2 left')
    ok(business.move('request', four[1], 'reject', manager))
    # Next year has its own balance.
    later = monday(2, YEAR + 1)
    ok(ask_leave(business, asha, annual, later.isoformat(), later.replace(day=later.day + 4).isoformat()))


def test_nobody_decides_about_their_own_request_and_outsiders_see_nothing(server):
    business, who = leave_office(server)
    manager, annual = who['manager'], who['annual']
    boss_user, boss = business.person('Carla', 'manager')
    own = business.add('employee', {'name': 'Carla', 'user': boss_user})
    mine = business.add('request', {'employee': own, 'type': annual, 'start': monday(3).isoformat(), 'end': monday(3).isoformat()})
    refused(business.move('request', mine, 'approve', boss), 'may not')
    ok(business.move('request', mine, 'approve', manager))
    outsider = server.client(server.people.add('Omar', 'a long password', 'personal', Role.OPERATOR))
    refused(outsider.get(f'/api/apps/{business.id}/data/request'), 'no role in this app')
    assert ok(outsider.get(f'/api/apps/{business.id}/data'))['entities'] == []
    refused(outsider.get(f'/api/apps/{business.id}/members'), 'may not')
    other = server.people.add_workspace('Another', 'owner')
    assert server.client('owner', other).get(f'/api/apps/{business.id}/data/request').status_code == 400


def test_a_change_that_the_records_do_not_fit_changes_nothing(server):
    business = Business(server, inventory())
    pen = business.add('item', {'name': 'Pen', 'opening': 5})
    business.add('movement', {'item': pen, 'direction': 'In', 'quantity': 3, 'on': day(1, 5), 'note': 'delivery'})
    broken = business.definition
    broken['data']['entities'][1]['fields'][4] = {'name': 'note', 'label': 'Note', 'kind': 'number'}
    refused(business.change(broken), 'does not fit')
    broken['data']['entities'][1]['fields'][4] = {'name': 'note', 'label': 'Note', 'kind': 'text'}
    broken['data']['entities'][0]['fields'].append({'name': 'code', 'label': 'Code', 'required': True})
    refused(business.change(broken), 'Give it a default')
    assert ok(business.owner.get(f'/api/apps/{business.id}'))['version'] == 1 and business.rows('movement')[0]['values']['note'] == 'delivery'
    # A renamed field and entity keep what was entered.
    broken['data']['entities'][0]['fields'][-1] = {'name': 'code', 'label': 'Code', 'required': True, 'default': 'none'}
    broken['data']['entities'][0]['fields'][1] = {'name': 'start_stock', 'label': 'Stock at the start', 'kind': 'number', 'was': 'opening', 'default': 0}
    broken['data']['tallies'][0]['start'] = 'item.start_stock'
    ok(business.change(broken))
    row = business.rows('item')[0]
    assert (row['values']['start_stock'], row['values']['code']) == (5, 'none')


def test_stock_cannot_go_below_zero_and_files_come_in_completely_or_not_at_all(server):
    business = Business(server, inventory())
    pen = business.add('item', {'name': 'Pen', 'opening': 5})
    business.add('item', {'name': '=HYPERLINK("x")', 'opening': 0})
    refused(business.try_add('item', {'name': 'pen'}), 'is taken')
    refused(business.try_add('movement', {'item': pen, 'direction': 'Out', 'quantity': 6, 'on': day(1, 5)}), '5 left')
    took = business.add('movement', {'item': pen, 'direction': 'In', 'quantity': 10, 'on': day(1, 5)})
    gave = business.add('movement', {'item': pen, 'direction': 'Out', 'quantity': 12, 'on': day(1, 6)})
    refused(business.owner.post(f'/api/apps/{business.id}/data/movement/{took}/remove', json={'revision': 1}), 'more than there is')
    refused(business.owner.post(f'/api/apps/{business.id}/data/item/{pen}/remove', json={'revision': 1}), 'is used by 2 movements')
    ok(business.owner.post(f'/api/apps/{business.id}/data/movement/{gave}/remove', json={'revision': 1}))

    url = f'/api/apps/{business.id}/import/movement'
    wrong = 'Item,In or out,Quantity,Date\nPen,Out,10,2026-01-07\nPen,Out,10,2026-01-08\nPencil,In,1,2026-01-09\n'
    answer = ok(business.owner.post(url, content=wrong.encode()))
    assert answer['added'] == 0 and [p.split(':')[0] for p in answer['problems']] == ['Row 3', 'Row 4']
    assert len(business.rows('movement')) == 1
    good = 'Item;In or out;Quantity;Date\nPen;Out;10;2026-01-07\nPen;In;2,5;2026-01-08\n'
    assert ok(business.owner.post(url + '?check=true', content=good.encode()))['ready'] == 2 and len(business.rows('movement')) == 1
    assert ok(business.owner.post(url, content=good.encode()))['added'] == 2
    exported = business.owner.get(f'/api/apps/{business.id}/export/item').content.decode('utf-8-sig')
    assert "'=HYPERLINK" in exported
    book = business.owner.get(f'/api/apps/{business.id}/export/movement', params={'kind': 'xlsx'}).content
    assert book[:2] == b'PK'
    assert ok(business.owner.post(f'/api/apps/{business.id}/import/movement?check=true', content=book))['ready'] == 3  # What was exported can be read again.
    assert [r['values']['quantity'] for r in business.rows('movement', sort='quantity')] == [2.5, 10, 10]
    assert len(business.rows('movement', **{'f.direction': 'Out'})) == 1 and len(business.rows('movement', q='pen')) == 3


def test_expenses_keep_a_budget_for_each_month_and_report_by_category(server):
    business = Business(server, expenses())
    travel = business.add('category', {'name': 'Travel', 'budget': 100})
    _, rita = business.person('Rita', 'claimant')
    _, sam = business.person('Sam', 'approver')
    today = day(*__import__('datetime').date.today().timetuple()[1:3])
    claim = business.add('claim', {'title': 'Taxi', 'category': travel, 'amount': '40', 'spent': today}, rita)
    assert business.row('claim', claim)['texts']['who'] == 'Rita'
    ok(business.move('claim', claim, 'approve', sam))
    ok(business.move('claim', claim, 'pay', sam))
    assert ok(sam.get(f'/api/apps/{business.id}/balances/budget'))['rows'] == [{'keys': ['Travel'], 'start': 100, 'used': 40, 'left': 60}]
    assert ok(sam.get(f'/api/apps/{business.id}/reports/categories'))['rows'] == [{'keys': ['Travel'], 'value': 40}]


class _Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == '/up' else 500)
        self.end_headers()

    def log_message(self, *args):
        pass


def test_results_of_checks_become_records_once(server):
    web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _Answer)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    try:
        base = f'http://127.0.0.1:{web.server_port}'
        business = Business(server, monitoring(), addresses=[{'url': base + '/up'}, {'url': base + '/down'}])
        assert business.saved['state'] == 'review'
        ok(business.owner.post(f'/api/apps/{business.id}/approve', json={'version': business.saved['version']}))
        executor = Executor(server.services.database)
        flow = server.services.workflows.get(ok(business.owner.get(f'/api/apps/{business.id}'))['workflow_id'])
        engine = LocalEngine(executor)
        first = finished(executor, engine.start(flow, 'test', 'once', []))
        for _ in range(2):
            found = business.rows('check', sort='code')
            assert [(r['values']['address'], r['values']['code']) for r in found] == [(base + '/up', 200), (base + '/down', 500)]
        assert found[0]['values']['slow'] is False
        assert [r['keys'] for r in ok(business.owner.get(f'/api/apps/{business.id}/reports/speed'))['rows']] == [[base + '/down'], [base + '/up']]
        # Trying again does only the failed check, so only that one is added.
        finished(executor, engine.start(flow, 'test', 'again', [], first.id))
        assert [r['values']['code'] for r in business.rows('check', sort='code')] == [200, 500, 500]
    finally:
        web.shutdown()


def test_each_found_row_becomes_a_record(server, tmp_path):
    (tmp_path / 'open.csv').write_text('Customer,Amount\nAda,12\nBo,7.5\n', encoding='utf-8')
    fields = [field('customer', 'Customer'), field('amount', 'Amount', 'number'), field('said', 'Said'), field('result', 'Result')]
    values = {'customer': 'output.Customer', 'amount': 'output.Amount', 'said': 'param.text', 'result': 'status'}
    steps = [
        {'id': 'find', 'capability': 'files.find', 'params': {'folder': str(tmp_path), 'pattern': '*.csv'}},
        {'id': 'read', 'capability': 'files.read_rows', 'params': {'columns': 'Customer, Amount'}, 'after': ['find'], 'files_from': 'find'},
        {'id': 'tell', 'capability': 'notify.show', 'params': {'text': 'Remind [[row.Customer]]'}, 'after': ['read'], 'over': 'read', 'most': 5},
    ]
    kept = {'entities': [entity('reminder', 'Reminder', 'Reminders', 'customer', fields)], 'feeds': [{'step': 'tell', 'entity': 'reminder', 'values': values}]}
    business = Business(server, app('Reminders', kept, steps=steps))
    ok(business.owner.post(f'/api/apps/{business.id}/approve', json={'version': business.saved['version']}))
    executor = Executor(server.services.database)
    flow = server.services.workflows.get(ok(business.owner.get(f'/api/apps/{business.id}'))['workflow_id'])
    finished(executor, LocalEngine(executor).start(flow, 'test', 'once', []))
    for _ in range(2):
        found = [r['values'] for r in business.rows('reminder', sort='customer')]
        assert [(r['customer'], r['amount'], r['said'], r['result']) for r in found] == [
            ('Ada', 12, 'Remind Ada', 'Completed'), ('Bo', 7.5, 'Remind Bo', 'Completed'),
        ]  # fmt: skip


@pytest.mark.parametrize('text', [
    "__import__('os').system('x')", 'name.__class__', 'open("x")', '(lambda: 1)()', '[x for x in name]', '2 ** 100000', 'a.b.c', 'name[0]', 'f"{name}"',
])  # fmt: skip
def test_a_formula_can_only_calculate(text):
    with pytest.raises(formula.FormulaError):
        formula.parse(text)


def test_formulas_count_days():
    assert formula.value('days(a, b)', {'a': '2026-03-02', 'b': '2026-03-08'}) == 7
    assert formula.value('workdays(a, b)', {'a': '2026-03-02', 'b': '2026-03-08'}) == 5
    assert formula.value('price * count', {'price': 2.5, 'count': None}) is None
    assert formula.value("'a' * 1000000", {}) is None


def test_a_definition_that_does_not_fit_together_says_why():
    definition = leave()['data']
    definition['entities'][3]['fields'][5]['formula'] = 'days + 1'
    assert any('needs itself' in p for p in records.problems(records.DataModel.model_validate(definition)))
    definition['entities'][3]['fields'][5]['formula'] = 'salary * 2'
    assert any('salary, which does not exist' in p for p in records.problems(records.DataModel.model_validate(definition)))


# The assistant. The provider is simulated: the test wrote its answers, so this shows what happens with a model's answer
# and not whether a model gives such answers.


class Simulated:
    name, title, key_name, billing, streams = 'simulated', 'Simulated model', '', Billing.NONE, True

    def __init__(self, *answers: str):
        self.answers, self.asked = list(answers), []

    def stream(self, system, turns, model, stop):
        self.asked.append((system, turns))
        yield self.answers.pop(0)


def answer_with(definition: dict) -> str:
    body = {k: definition[k] for k in ('name', 'description', 'icon', 'data')}
    return f'Here it is.\n```application\n{json.dumps(body)}\n```'


def test_an_app_is_made_and_changed_in_words_and_a_wrong_answer_is_corrected(server, monkeypatch):
    first, second = leave(), with_half_days(leave())
    broken = leave()
    broken['data']['entities'][3]['fields'][5]['formula'] = 'salary * 2'
    model = Simulated(answer_with(broken), answer_with(first), answer_with(second))
    monkeypatch.setattr(type(server.services.assistant), 'provider', property(lambda _: model))
    client = server.client()
    chat = ask(client, 'Create an employee leave management application where employees can apply for leave and managers approve.')
    assert 'salary, which does not exist' in model.asked[1][1][-1].text
    assert 'never saw this error' in model.asked[1][1][-1].text
    draft = chat['draft']
    assert draft['definition']['name'] == 'Leave management' and chat['messages'][-1]['text'] == 'Here it is.'
    saved = ok(client.post('/api/apps', json={'definition': draft['definition'], 'values': {}, 'conversation': chat['id']}))
    assert saved['state'] == 'ready' and saved['review'] is None
    ok(client.post(f'/api/apps/{saved["id"]}/data/leave_type', json={'values': {'name': 'Annual', 'per_year': 20}}))
    chat = ask(client, 'Add half-day leave support and department-wise reports.', chat['id'])
    assert 'Leave request: new field “Half day”.' in chat['messages'][-1]['extra']['changes']
    assert 'The app as it is now' in model.asked[-1][0]
    ok(client.put(f'/api/apps/{saved["id"]}', json={'definition': chat['draft']['definition'], 'values': {}, 'conversation': chat['id']}))
    assert ok(client.get(f'/api/apps/{saved["id"]}/data/leave_type'))['rows'][0]['values']['per_year'] == 20


def test_the_chosen_assistant_answers_what_the_rules_do_not_cover_and_each_answer_names_its_author(server, monkeypatch):
    client = server.client()
    chat = ask(client, r'Sort the files in "C:\\x" by type every day at 8 PM')
    model = Simulated('I need to know the address first.')
    monkeypatch.setattr(type(server.services.assistant), 'provider', property(lambda _: model))
    before = chat['draft']['values']
    chat = ask(client, 'Also email me the report every Friday.', chat['id'])
    assert len(model.asked) == 1 and chat['messages'][-1]['extra']['by'] == 'Simulated model'
    assert chat['draft']['values'] == before, 'The schedule of the app is not what the wish was about.'
    chat = ask(client, 'Run it every day at 6 PM', chat['id'])
    assert len(model.asked) == 1 and chat['messages'][-1]['extra']['by'] == 'Infinexa AI'
    assert chat['draft']['values'] != before


def test_without_ai_nothing_is_invented(server):
    chat = ask(server.client(), 'Create an employee leave management application with approvals and balances.')
    assert chat['draft'] is None and 'needs a connected AI' in chat['messages'][-1]['text']


def test_a_model_cannot_put_steps_of_the_computer_into_an_app_of_records():
    body = {**inventory(), 'steps': [{'id': 'x', 'capability': 'script.run'}]}
    app, wrong = records_prompt.read('```application\n' + json.dumps(body) + '\n```', None)
    assert app is None and 'may not contain steps' in wrong


def test_a_figure_counts_the_balances_at_or_below_their_minimum(server):
    business = Business(server, inventory())
    pens = business.add('item', {'name': 'Pens', 'opening': 5, 'minimum_level': 3})
    business.add('item', {'name': 'Paper', 'opening': 1, 'minimum_level': 3})

    def running_low() -> float:
        return ok(business.owner.get(f'/api/apps/{business.id}/data'))['figures'][0]['value']

    assert running_low() == 1
    business.add('movement', {'item': pens, 'direction': 'Out', 'quantity': 3, 'on': date.today().isoformat()})
    assert running_low() == 2
    row = next(r for r in ok(business.owner.get(f'/api/apps/{business.id}/balances/stock'))['rows'] if r['keys'] == ['Pens'])
    assert row['left'] == 2 and row['low'] is True


def test_a_low_level_must_refer_to_a_field_of_the_item(server):
    definition = inventory()
    definition['data']['tallies'][0]['low'] = 'minimum_levl'
    refused = server.client().post('/api/apps', json={'definition': definition, 'values': {}})
    assert refused.status_code in (400, 422) and 'minimum_levl' in refused.text
