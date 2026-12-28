"""From a sentence to an application: composing, building, changing and what is refused. No AI takes part here."""

import pytest

from autopilot_next.agent.operations.workbooks import process, read
from autopilot_next.ai import composer
from autopilot_next.ai.composer import change, compose
from autopilot_next.domain import apps, validation
from autopilot_next.domain.apps import App, BadApp
from autopilot_next.domain.capabilities import CATALOGUE
from autopilot_next.domain.templates import TEMPLATES
from autopilot_next.engine.local import LocalEngine
from helpers import finished, repository

FIVE = 'I have five repositories. Every morning at 9 AM, reverse merge them, skip dirty repositories and show me a consolidated report.'


def made(text: str) -> composer.Composed:
    found = compose(text)
    assert found, text
    return found


def test_a_request_becomes_an_application_with_its_own_interface():
    x = made(FIVE)
    assert x.app.name == 'Reverse merge repositories'
    assert [s.capability for s in x.app.steps] == ['git.reverse_merge']
    assert len(x.values['repositories']) == 5
    assert x.values['schedule']['cron'] == '0 9 * * *'
    assert [c.name for c in x.app.input('repositories').columns] == ['folder', 'source', 'target']
    assert not x.unclear
    assert x.app.on_failure == 'continue'
    shown = {b.component for t in x.app.view for b in t.blocks}
    assert {'form', 'results', 'summary', 'history'} <= shown
    assert apps.gaps(x.app, x.values)


@pytest.mark.parametrize(
    'text, trigger, steps',
    [
        ('Monitor my APIs every five minutes and notify me if response time exceeds two seconds.', '*/5 * * * *', ['web.check', 'notify.show']),
        ('Open my work applications every weekday at 9 AM.', '0 9 * * 1-5', ['apps.open']),
        (r'Back up "C:\Work" to "D:\Copies" every day at 8 PM', '0 20 * * *', ['files.backup']),
        ('Every Friday find files larger than 100 MB in Downloads and notify me', '0 9 * * 5', ['files.find', 'notify.show']),
        ('Check my three repositories for uncommitted changes status every hour and tell me when it fails', '0 * * * *', ['git.status', 'notify.show']),
    ],
)
def test_requests_that_no_code_names(text, trigger, steps):
    x = made(text)
    assert x.values['schedule']['cron'] == trigger
    assert [s.capability for s in x.app.steps] == steps


def test_numbers_and_conditions_are_read_from_the_words():
    x = made('Monitor my APIs every five minutes and notify me if response time exceeds two seconds.')
    assert x.values['addresses'][0]['maxMs'] == 2000
    assert x.app.steps[1].when == 'failure'
    assert any(b.component == 'chart' and b.value == 'ms' for t in x.app.view for b in t.blocks)


@pytest.mark.parametrize(
    ('text', 'keep', 'unclear'),
    [
        ('Every day at 8 PM back up my Documents folder and keep the newest 3 copies', 3, []),
        ('Back up D:\\Work every day at 8 PM and keep the last seven copies', 7, []),
        ('Back up D:\\Work daily and keep 5 copies', 5, []),
        # Asking for more than the number is not taken as understood.
        ('Back up D:\\Work daily and keep the newest 5 copies on my phone', 7, ['keep the newest 5 copies on my phone']),
    ],
)
def test_a_number_in_a_later_part_belongs_to_the_step_before(text, keep, unclear):
    x = made(text)
    assert (x.values['keep'], x.unclear) == (keep, unclear)


def test_the_name_says_the_work_and_not_the_time():
    assert made('Every day at 8 PM back up my Documents folder and keep the newest 3 copies').app.name == 'Back up Documents folder'


def test_what_is_not_possible_is_said_and_not_replaced():
    assert compose('Book a flight to Paris') is None
    x = made('Check my websites every hour and book a flight to Paris')
    assert x.unclear == ['book a flight to Paris']


def test_an_unfinished_part_of_an_email_request_is_named():
    """Without the Jira extension the n8n capability is chosen, which exists. Nothing unrelated takes its place."""
    x = made('When an exception email arrives, analyse it, check for duplicates and prepare a Jira ticket.')
    ids = [s.capability for s in x.app.steps]
    assert ids[:3] == ['mail.read', 'history.first_time', 'person.approve']
    assert ids[3].startswith(('jira.', 'autopilot.jira'))
    assert x.app.trigger.pattern == '*.eml'


@pytest.mark.parametrize(
    'text',
    [
        'When an exception email arrives, analyse it and create a Jira ticket after my approval',
        'When an exception email arrives, analyse it, ask me first, then create a Jira ticket',
        'When an exception email arrives, analyse it and create a Jira ticket. Wait for my confirmation.',
        'Do not create a Jira ticket without my permission when an email arrives',
    ],
)
def test_a_wish_to_be_asked_is_never_passed_over(text):
    ids = [s.capability for s in made(text).app.steps]
    ticket = next(n for n, i in enumerate(ids) if 'jira' in i)
    assert 'person.approve' in ids[:ticket], ids


def test_nobody_is_asked_without_the_wish():
    assert 'person.approve' not in [s.capability for s in made('When an email arrives, create a Jira ticket').app.steps]


def test_it_says_where_duplicates_are_looked_for():
    assert 'does not search Jira' in made('When an email arrives, analyse it, check Jira for duplicates and create a Jira ticket').notes[0]


def filled(x, tmp_path, n=3):
    for i in range(n):
        (tmp_path / f'r{i}').mkdir(exist_ok=True)
    rows = [{'folder': str(tmp_path / f'r{i}'), 'source': 'main', 'target': 'feature'} for i in range(n)]
    return apps.clean_values(x.app, x.values | {'repositories': rows})


def test_rows_become_steps_and_blank_or_disabled_rows_do_not(tmp_path):
    x = made(FIVE)
    values = filled(x, tmp_path)
    values['repositories'] += [{'on': True, 'folder': '', 'source': 'main', 'target': ''}, {'on': False, 'folder': 'C:/x', 'source': 'main', 'target': 'y'}]
    flow = apps.build(x.app, values)
    assert [s.id for s in flow.steps] == ['reverse_merge_1', 'reverse_merge_2', 'reverse_merge_3']
    assert flow.steps[0].title.endswith('r0')
    assert not apps.gaps(x.app, values)
    assert not validation.problems(flow)


def test_a_result_of_every_row_reaches_a_later_step(tmp_path):
    x = made('Check my websites every hour and notify me if it fails')
    values = apps.clean_values(x.app, x.values | {'addresses': [{'name': 'a', 'url': 'https://a.example'}, {'name': 'b', 'url': 'https://b.example'}]})
    flow = apps.build(x.app, values)
    assert flow.steps[-1].after == ('check_1', 'check_2')
    assert flow.steps[-1].params['text'] == '[[check_1]]\n[[check_2]]'
    assert not validation.problems(flow)


@pytest.mark.parametrize(
    'wish, expected',
    [
        ('Show failed repositories at the top.', 'Interface: Results'),
        ('Add a chart of execution duration.', 'Interface: How long it took'),
        ('Send the report to Teams as well.', 'New step: Send a Teams message'),
        ('Change the schedule to weekdays only.', 'When it runs: Every day at 09:00 → Every weekday at 09:00'),
        ('Run it at 7 pm', 'When it runs: Every day at 09:00 → Every day at 19:00'),
        ('Call it Morning merge', 'Name: Reverse merge repositories → Morning merge'),
    ],
)
def test_a_wish_changes_only_what_it_says(wish, expected):
    x = made(FIVE)
    y = change(x.app, x.values, wish)
    assert y
    found = apps.differences((x.app, x.values), (y.app, y.values))
    assert found[0].startswith(expected)
    assert [s.id for s in y.app.steps][:1] == ['reverse_merge']
    if not wish.startswith(('Send', 'Call')):
        assert len(found) == 1


@pytest.mark.parametrize(
    'wish, dropped',
    [
        ('Also email me the report every Friday.', ['Also email me the report every Friday']),
        ('Run it every night, skip old files and tell me about it', ['skip old files', 'tell me about it']),
        ('Please run it every weekday at 6 pm instead', []),
        ('Change the schedule: Mondays at 7:30', []),
    ],
)
def test_a_wish_about_more_than_the_time_says_what_it_did_not_do(wish, dropped):
    x = made(FIVE)
    y = change(x.app, x.values, wish)
    assert y and y.unclear == dropped


def test_adding_a_filter():
    x = made('Check the status of my repository "C:/x"')
    y = change(x.app, x.values, 'Add a repository filter.')
    assert any(b.component == 'results' and b.filter for t in y.app.view for b in t.blocks)


def test_a_view_cannot_carry_code_or_unknown_parts():
    x = made(FIVE)
    body = x.app.model_dump(mode='json')
    for block in (
        {'component': 'html', 'html': '<script>1</script>'},
        {'component': 'text', 'text': 'x', 'onclick': 'alert(1)'},
        {'component': 'form', 'inputs': []},
    ):
        with pytest.raises(ValueError):
            App.model_validate(body | {'view': [{'title': 'x', 'blocks': [block]}]})


@pytest.mark.parametrize(
    'damage',
    [
        lambda b: b['steps'][0]['params'].update(folder={'row': 'nothing'}),
        lambda b: b['steps'][0].update(each='schedule'),
        lambda b: b['trigger'].update(schedule='repositories'),
        lambda b: b['view'][0]['blocks'].append({'component': 'form', 'inputs': ['nothing']}),
        lambda b: b['steps'].append(b['steps'][0]),
        lambda b: b['view'][0]['blocks'].append({'component': 'chart', 'value': 'nothing'}),
    ],
)
def test_parts_that_do_not_fit_are_refused(damage):
    body = made('Monitor my APIs every five minutes').app.model_dump(mode='json') if 'chart' in str(damage) else made(FIVE).app.model_dump(mode='json')
    damage(body)
    if any(b.get('value') == 'nothing' for b in body['view'][0]['blocks']):
        body['steps'][0]['capability'] = 'web.check'
    with pytest.raises(BadApp):
        apps.check(App.model_validate(body))


def test_settings_of_a_wrong_kind_are_refused():
    x = made(FIVE)
    for bad in ({'nothing': 1}, {'push': 'yes'}, {'repositories': 'x'}, {'repositories': [{'strange': 1}]}, {'schedule': {'cron': 'x'}}):
        with pytest.raises(ValueError):
            apps.clean_values(x.app, bad)


def test_every_template_works_as_an_application():
    for t in TEMPLATES:
        app, values = apps.design(apps.plan_from(t.workflow))
        apps.check(app)
        assert {s.capability for s in app.steps} == {s.capability for s in t.workflow.steps}, t.id
        assert values.keys() == {i.name for i in app.inputs}


def test_every_capability_can_be_an_application():
    """A form, a table and a workflow come from what a capability says about itself, also for one that is new."""
    for c in CATALOGUE.values():
        steps = [apps.PlanStep(capability=c.id)]
        if c.needs_files:
            steps.insert(0, apps.PlanStep(capability='files.find'))
        app, _ = apps.design(apps.Plan(name='x', steps=tuple(steps)))
        shown = {n for t in app.view for b in t.blocks if b.component == 'form' for n in b.inputs}
        assert shown == {i.name for i in app.inputs}, c.id


# Tables.


def test_duplicates_go_and_rows_are_split(tmp_path):
    source, target = tmp_path / 'people.csv', tmp_path / 'out'
    target.mkdir()
    source.write_text('Name,Department\nAnn,Sales\nann,sales\nBo,IT\nCy,Sales\nDi,\n', encoding='utf-8')
    files, counts = process(source, [{'op': 'dedupe', 'by': ''}, {'op': 'split', 'by': 'department'}], target)
    assert counts == {'rows': 4, 'removed': 1, 'files': 3}
    assert {f.name for f in files} == {'people - Sales.csv', 'people - IT.csv', 'people - Empty.csv'}
    assert read(target / 'people - Sales.csv')[1] == [['Ann', 'Sales'], ['Cy', 'Sales']]
    again, _ = process(source, [{'op': 'split', 'by': 'Department'}], target)
    assert all('(2)' in f.name for f in again)


def test_a_workbook_keeps_its_kinds_and_brings_in_no_formula(tmp_path):
    from openpyxl import Workbook, load_workbook

    book = Workbook()
    book.active.append(['Name', 'Amount'])
    book.active.append(['a', 12.5])
    cell = book.active.cell(3, 1, '=1+1')
    cell.data_type = 's'
    book.active.cell(3, 2, 3)
    book.save(tmp_path / 'x.xlsx')
    (tmp_path / 'out').mkdir()
    (done,), _ = process(tmp_path / 'x.xlsx', [{'op': 'sort', 'by': 'Amount'}], tmp_path / 'out')
    sheet = load_workbook(done).active
    values = {row[0].value: (row[1].value, row[0].data_type) for row in sheet.iter_rows(min_row=2)}
    assert values['a'] == (12.5, 's')
    assert values['=1+1'] == (3, 's')


def test_a_missing_column_names_the_ones_there_are(tmp_path):
    (tmp_path / 'x.csv').write_text('A,B\n1,2\n', encoding='utf-8')
    with pytest.raises(ValueError, match='It has: A, B'):
        process(tmp_path / 'x.csv', [{'op': 'split', 'by': 'Department'}], tmp_path)


# Runs.


@pytest.fixture
def engine(executor):
    return LocalEngine(executor)


def test_only_what_failed_is_done_again(executor, engine, tmp_path):
    from helpers import approved

    good, bad = repository(tmp_path, 'good'), repository(tmp_path, 'bad', dirty=True)
    x = made(FIVE)
    rows = [{'folder': str(p), 'source': 'main', 'target': 'feature'} for p in (good, bad)]
    saved = approved(executor, apps.build(x.app, apps.clean_values(x.app, x.values | {'repositories': rows})))
    first = finished(executor, engine.start(saved, 'test', 'a', []))
    assert first.state == 'Needs attention'
    (bad / 'feature.txt').write_text('mine\n', encoding='utf-8')
    second = finished(executor, engine.start(saved, 'test', 'b', [], first.id))
    steps = executor.runs.steps(second.id)
    assert steps[0].detail.startswith('Done in the earlier run.')
    assert 'earlier run' not in steps[1].detail
    assert second.state == 'Completed'
