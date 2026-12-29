"""A step for each row or file that an earlier step found: the limit, results of their own, repeating, questions and a lost process."""

import datetime as dt
import threading

import pytest
from openpyxl import Workbook

from helpers import approved, finished, wait_for
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain import apps, validation
from infinexa.domain.apps import App, AppStep
from infinexa.domain.workflow import FileTrigger, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.status import Status, combined
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.runs import RunState


@pytest.fixture
def engine(executor):
    return LocalEngine(executor)


@pytest.fixture
def studio(root) -> Studio:
    return Studio(Services(root, MemoryVault()))


def find(folder, pattern='*.csv', **more) -> Step:
    return Step(id='find', capability='files.find', params={'folder': str(folder), 'pattern': pattern}, **more)


def each(ident, capability, over='find', most=10, **more) -> Step:
    return Step(id=ident, capability=capability, params=more, after=(over,), over=over, most=most)


def tell(text='[[row.name]]', over='find', ident='tell', most=10) -> Step:
    return each(ident, 'notify.show', over, most, text=text)


def flow(*steps, **more) -> Workflow:
    return Workflow(name='Rows', steps=steps, **more)


def said(executor) -> list[str]:
    return [r[0] for r in executor._database.read('select text from notices order by id')]


def results(executor, run, step) -> dict[str, Status]:
    return {r.title: r.state for r in executor.runs.rows(run, step).get(step, [])}


def files(folder, **texts):
    folder.mkdir(exist_ok=True)
    for name, text in texts.items():
        (folder / f'{name}.csv').write_text(text, encoding='utf-8')
    return folder


def go(executor, engine, workflow, key='k', retry=''):
    saved = executor.workflows.get(workflow) if isinstance(workflow, str) else approved(executor, workflow)
    return finished(executor, engine.start(saved, 'test', key, [], retry))


# Running.


def test_each_file_gets_a_result_of_its_own(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='Name\nx', b='Name\ny')
    run = go(executor, engine, flow(find(folder), tell('Got [[row.name]] in [[row.folder]], [[find.files]] in all')))
    assert run.state is RunState.COMPLETED
    assert sorted(said(executor)) == [f'Got a.csv in {folder}, 2 in all', f'Got b.csv in {folder}, 2 in all']
    assert results(executor, run.id, 'tell') == {'a.csv': Status.COMPLETED, 'b.csv': Status.COMPLETED}


def test_more_than_allowed_does_nothing_at_all(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='1', b='2', c='3')
    run = go(executor, engine, flow(find(folder), tell(most=2)))
    assert run.state is RunState.ATTENTION
    assert '3 were found, and this step may run for 2 at most. Nothing was done.' in executor.runs.step(run.id, 'tell').detail
    assert said(executor) == [] and executor.runs.rows(run.id) == {}


def test_nothing_found_is_no_failure(executor, engine, tmp_path):
    run = go(executor, engine, flow(find(files(tmp_path / 'in')), tell()))
    assert run.state is RunState.COMPLETED
    assert 'nothing to do' in executor.runs.step(run.id, 'tell').detail


def test_trying_again_repeats_only_the_rows_that_failed(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='Name\nx', b='Other\ny', c='Name\nz')
    steps = find(folder), each('check', 'files.check_table', columns='Name'), tell(over='check')
    one = go(executor, engine, flow(*steps, on_failure='continue'))
    assert one.state is RunState.ATTENTION
    assert results(executor, one.id, 'check') == {'a.csv': Status.COMPLETED, 'b.csv': Status.FAILED, 'c.csv': Status.COMPLETED}
    assert said(executor) == []
    (folder / 'b.csv').write_text('Name\ny', encoding='utf-8')
    two = go(executor, engine, one.workflow, 'again', one.id)
    assert two.state is RunState.COMPLETED
    done = {r.title: r.detail for r in executor.runs.rows(two.id, 'check')['check']}
    assert {k for k, v in done.items() if v.startswith('Done in the earlier run.')} == {'a.csv', 'c.csv'}
    assert sorted(said(executor)) == ['a.csv', 'b.csv', 'c.csv']


def test_rows_are_remembered_over_a_stopped_attempt(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='Name\nx', b='Other\ny')
    one = go(executor, engine, flow(find(folder), each('check', 'files.check_table', columns='Name'), on_failure='continue'))
    executor.settings.set('paused', True)
    two = go(executor, engine, one.workflow, 'second', one.id)
    assert results(executor, two.id, 'check') == {'a.csv': Status.COMPLETED, 'b.csv': Status.CANCELLED}
    executor.settings.set('paused', False)
    three = go(executor, engine, one.workflow, 'third', two.id)
    row = next(r for r in executor.runs.rows(three.id, 'check')['check'] if r.title == 'a.csv')
    assert row.detail.startswith('Done in the earlier run.')


def test_the_first_problem_stops_the_rest_when_the_app_says_so(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='No\nx', b='No\nyy', c='No\nzzz')
    run = go(executor, engine, flow(find(folder), each('check', 'files.check_table', columns='Name')))
    assert sorted(results(executor, run.id, 'check').values()) == [Status.CANCELLED, Status.CANCELLED, Status.FAILED]
    assert run.state is RunState.ATTENTION


def test_rows_of_a_spreadsheet(executor, engine, tmp_path):
    book = Workbook()
    for row in (['Customer', 'Due', 'Amount', 'Private'], ['Ada', dt.datetime(2026, 5, 4), 12.0, 'x'], [None] * 4, ['Bo [[find]]', None, 7.5, 'y']):
        book.active.append(row)
    book.save(tmp_path / 'open.xlsx')
    read = Step(id='read', capability='files.read_rows', params={'columns': 'customer, Due,Amount'}, after=('find',), files_from='find')
    run = go(executor, engine, flow(find(tmp_path, '*.xlsx'), read, tell('[[row.customer]]: [[row.Amount]], [[row.Due]]', 'read')))
    assert run.state is RunState.COMPLETED
    # What a cell says is text and never a mention itself.
    assert said(executor) == ['Ada: 12, 2026-05-04', 'Bo [[find]]: 7.5, ']
    assert executor.runs.step(run.id, 'read').data['count'] == 2
    assert 'Private' not in str(executor.runs.step(run.id, 'read').data)


def test_two_equal_rows_are_two_rows(executor, engine, tmp_path):
    files(tmp_path / 'in', a='Name\nx\nx')
    read = Step(id='read', capability='files.read_rows', params={'columns': 'Name'}, after=('find',), files_from='find')
    go(executor, engine, flow(find(tmp_path / 'in'), read, tell('[[row.Name]]', 'read')))
    assert said(executor) == ['x', 'x']


# A person decides about each.


def test_only_what_somebody_agreed_to_goes_on(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='1', b='22')
    ask = each('ask', 'person.approve', text='Take [[row.name]]?')
    run = engine.start(approved(executor, flow(find(folder), ask, tell('Taken: [[row.name]]', 'ask'))), 'test', 'k', [])
    for _ in range(2):
        step, text = wait_for(lambda: executor._database.read('select step,text from decisions where run=? and answer is null', run), 15, 'a question')[0]
        with executor._database.write() as c:
            c.execute('update decisions set answer=? where run=? and step=?', ('yes' if 'a.csv' in text else 'no', run, step))
        wait_for(lambda s=step: not executor._database.read('select 1 from decisions where step=? and answer is null', s))
    assert finished(executor, run).state is RunState.COMPLETED
    assert said(executor) == ['Taken: a.csv']
    assert results(executor, run, 'ask') == {'a.csv': Status.COMPLETED, 'b.csv': Status.KNOWN}


def test_a_stop_leaves_the_other_rows_alone(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='1', b='2')
    run = engine.start(approved(executor, flow(find(folder), each('ask', 'person.approve', text='[[row.name]]?'))), 'test', 'k', [])
    wait_for(lambda: executor._database.read('select 1 from decisions where run=?', run))
    engine.cancel(run)
    assert finished(executor, run).state is RunState.CANCELLED
    assert set(results(executor, run, 'ask').values()) == {Status.CANCELLED}


# A lost process.


def cut_off(executor, folder, during: bool):
    """A run whose process ended after the first of three rows, or in the middle of the second."""
    saved = approved(executor, flow(find(folder), tell()))
    run = executor.runs.begin(saved.id, saved.version, saved.workflow, 'test', 'lost')
    executor.runs.claim(run, 'find')
    names = [str(folder / f'{n}.csv') for n in 'abc']
    executor.runs.close_step(run, 'find', Status.COMPLETED, '', names)
    executor.runs.claim(run, 'tell')
    about = [{'values': {'name': f'{n}.csv', 'path': p, 'folder': str(folder)}, 'file': p} for n, p in zip('abc', names, strict=True)]
    executor.runs.open_rows(run, 'tell', [(a['values']['name'], a, None) for a in about])
    executor.runs.start_row(run, 'tell', 1)
    executor.runs.close_row(run, 'tell', 1, Status.COMPLETED, 'done', [], {})
    if during:
        executor.runs.start_row(run, 'tell', 2)
    executor.runs.recover('local')
    return run, saved


def test_only_the_row_at_work_is_unknown_and_one_answer_frees_the_rest(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='1', b='2', c='3')
    run, saved = cut_off(executor, folder, during=True)
    assert executor.runs.get(run).state is RunState.UNKNOWN
    assert results(executor, run, 'tell') == {'a.csv': Status.COMPLETED, 'b.csv': Status.UNKNOWN, 'c.csv': Status.CANCELLED}
    with pytest.raises(ValueError, match='each row'):
        executor.runs.settle(run, 'tell', True, 'Mia')
    with pytest.raises(ValueError, match='known already'):
        executor.runs.settle(run, 'tell', True, 'Mia', 1)
    executor.runs.settle(run, 'tell', True, 'Mia', 2)
    # One row was never begun, so there is work left.
    assert executor.runs.get(run).state is RunState.ATTENTION
    assert 'Mia checked it: it took effect for row 2.' in executor.runs.step(run, 'tell').detail
    assert go(executor, engine, saved.id, 'again', run).state is RunState.COMPLETED
    assert said(executor) == ['c.csv']


def test_between_two_rows_nothing_is_unknown(executor, engine, tmp_path):
    folder = files(tmp_path / 'in', a='1', b='2', c='3')
    run, saved = cut_off(executor, folder, during=False)
    assert executor.runs.get(run).state is RunState.ATTENTION
    assert executor.runs.step(run, 'tell').state is Status.FAILED
    assert go(executor, engine, saved.id, 'again', run).state is RunState.COMPLETED
    assert said(executor) == ['b.csv', 'c.csv']


def test_the_worst_result_decides():
    assert combined([]) is Status.COMPLETED
    assert combined([Status.KNOWN, Status.KNOWN]) is Status.KNOWN
    assert combined([Status.KNOWN, Status.COMPLETED]) is Status.COMPLETED
    assert combined([Status.COMPLETED, Status.CANCELLED, Status.CONFLICT]) is Status.FAILED
    assert combined([Status.FAILED, Status.UNKNOWN]) is Status.UNKNOWN


# What is refused.


def problems(*steps, **more) -> str:
    return ' '.join(p.text for p in validation.problems(flow(*steps, **more)))


def test_what_makes_no_sense_is_refused(tmp_path):
    ok = find(tmp_path)
    assert problems(ok, tell()) == ''
    assert 'at most' in problems(ok, tell(most=0))
    assert 'would do the same for each row' in problems(ok, tell('Hello'))
    assert 'a row has no “size”. It has: folder, name, path.' in problems(ok, tell('[[row.size]]'))
    assert 'only by a step that runs for each row' in problems(ok, Step(id='t', capability='notify.show', params={'text': '[[row.name]]'}, after=('find',)))
    assert 'only of the step it follows' in problems(ok, tell().model_copy(update={'after': ()}))
    assert 'does not find rows or files' in problems(Step(id='find', capability='git.status', params={'folder': str(tmp_path)}), tell())
    assert 'takes nothing from a row' in problems(ok, each('do', 'app.run', app='x'))
    # In n8n a step on this computer still runs for each row; a step of n8n itself does not, because n8n would be told only its name.
    assert problems(ok, tell(), owner='n8n') == ''
    web = Step(
        id='send', capability='http.request', params={'url': 'https://example.com', 'method': 'POST', 'body': '{}'}, after=('find',), over='find', most=10
    )
    assert 'cannot run for each row' in problems(ok, web, owner='n8n')
    assert 'does not exist' in problems(ok, each('copy', 'files.copy', folder=f'{tmp_path}\\[[row.name]]'))
    read = Step(id='read', capability='files.read_rows', params={'columns': 'A'}, after=('find',), files_from='find')
    assert 'these rows are no files' in problems(ok, read, each('copy', 'files.copy', 'read', folder=str(tmp_path)))


def test_a_file_that_starts_the_app_can_be_a_row(executor, engine, tmp_path):
    watched = files(tmp_path / 'in', a='1')
    saved = approved(executor, flow(tell(over='trigger').model_copy(update={'after': ()}), trigger=FileTrigger(folder=str(watched))))
    finished(executor, engine.start(saved, 'test', 'k', [str(watched / 'a.csv')]))
    assert said(executor) == ['a.csv']


def test_approvals_of_before_stay_valid(tmp_path):
    old = flow(find(tmp_path))
    assert '"over"' not in old.canonical() and '"most"' not in old.canonical()
    assert Workflow.model_validate_json(old.canonical()) == old
    one = flow(find(tmp_path), tell())
    assert one.behaviour() != flow(find(tmp_path), tell(most=11)).behaviour()


# In an app.


def test_the_app_says_what_it_may_do_and_reports_each_row(studio, tmp_path):
    folder = files(tmp_path / 'in', a='1', b='2')
    steps = (
        AppStep(id='find', capability='files.find', params={'folder': str(folder), 'pattern': '*.csv'}),
        AppStep(id='tell', capability='notify.show', params={'text': '[[row.name]]'}, after=('find',), over='find', most=5),
    )
    saved = studio.save('personal', App(name='Each', steps=steps), {}, 'Mia')
    review = studio.services.review(saved.workflow)
    assert review.lines[1][1] == 'For each one found by “Find files”, 5 at most: [[row.name]]'
    tried = studio.try_step(saved.app, {}, 'tell')
    assert tried['good'] and 'known only in a run' in tried['steps'][0]['lines'][0]
    with pytest.raises(apps.BadApp, match='needs most'):
        apps.check(App(name='Each', steps=(steps[0], steps[1].model_copy(update={'most': 0}))))
    with pytest.raises(apps.BadApp, match='uses the result of this step'):
        apps.without_step(saved.app, {}, 'find')


def test_a_plan_of_a_model_can_run_for_each_file(tmp_path):
    app, values = apps.design(apps.plan_from(flow(find(tmp_path), each('copy', 'files.copy', folder=str(tmp_path)).model_copy(update={'most': 0}))))
    copy = app.steps[1]
    assert (copy.over, copy.most, copy.files_from) == ('find', apps.USUAL_MOST, '')
    assert apps.build(app, values).step('copy').over == 'find'


def test_a_step_waits_for_its_folder_row_by_row(executor, engine, tmp_path):
    """The folder is free again between two rows, and both files arrive."""
    folder, target = files(tmp_path / 'in', a='1', b='2'), tmp_path / 'out'
    target.mkdir()
    run = go(executor, engine, flow(find(folder), each('copy', 'files.copy', folder=str(target))))
    assert run.state is RunState.COMPLETED and sorted(p.name for p in target.iterdir()) == ['a.csv', 'b.csv']
    assert len(executor.runs.step(run.id, 'copy').files) == 2
    assert not executor.busy() and threading.active_count() < 50
