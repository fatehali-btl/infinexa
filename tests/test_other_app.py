"""An app as a step of another one: approval of both, circles, stopping, failures, repeating and a lost process."""

import pytest

from helpers import approved, finished, wait_for
from infinexa.agent.executor import Executor, NotAllowed
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain import validation
from infinexa.domain.apps import App, AppStep, AppTrigger, Input
from infinexa.domain.workflow import FileTrigger, RunTrigger, ScheduleTrigger, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.status import Status
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence.runs import RunState, step_key


@pytest.fixture
def engine(executor):
    return LocalEngine(executor)


@pytest.fixture
def studio(root) -> Studio:
    return Studio(Services(root, MemoryVault()))


def note(ident, text, **more) -> Step:
    return Step(id=ident, capability='notify.show', params={'text': text}, **more)


def space(folder, minimum=0, ident='space', **more) -> Step:
    return Step(id=ident, capability='system.disk_space', params={'folder': str(folder), 'minimumGB': minimum}, **more)


def other(ident, app, **more) -> Step:
    return Step(id=ident, capability='app.run', params={'app': app.id}, **more)


def flow(name, *steps, **more) -> Workflow:
    return Workflow(name=name, steps=steps, **more)


def states(executor, run):
    return {s.step: s.state for s in executor.runs.steps(run)}


def said(executor) -> list[str]:
    return [r[0] for r in executor._database.read('select text from notices order by id')]


# Running.


def test_the_other_app_runs_with_a_history_of_its_own(executor, engine):
    inner = approved(executor, flow('Inner', note('say', 'inside')))
    outer = approved(executor, flow('Outer', other('do', inner), note('then', '[[do]]', after=('do',))))
    run = finished(executor, engine.start(outer, 'test', 'k', []))
    assert run.state is RunState.COMPLETED
    began = executor.runs.inner(run.id, 'do')
    assert (began.workflow, began.state, began.reason) == (inner.id, RunState.COMPLETED, 'Step of Outer')
    first, second = said(executor)
    assert first == 'inside'
    assert second.startswith('Completed.') and 'Notify me: Completed' in second


def test_a_problem_inside_goes_through(executor, engine, tmp_path):
    inner = approved(executor, flow('Inner', space(tmp_path, 10**6)))
    steps = (other('do', inner), note('next', 'no', after=('do',)), note('rescue', 'rescued', after=('do',), when='failure'))
    run = finished(executor, engine.start(approved(executor, flow('Outer', *steps)), 'test', 'k', []))
    assert run.state is RunState.ATTENTION
    assert states(executor, run.id) == {'do': Status.FAILED, 'next': Status.CANCELLED, 'rescue': Status.COMPLETED}
    assert '“Inner” had a problem at “Check free space”' in executor.runs.step(run.id, 'do').detail


def test_it_waits_for_a_run_that_is_going_on(executor, engine):
    inner = approved(executor, flow('Inner', Step(id='ask', capability='person.approve', params={'text': 'Go on?'})))
    outer = approved(executor, flow('Outer', other('do', inner)))
    first = engine.start(inner, 'test', 'a', [])
    run = engine.start(outer, 'test', 'b', [])
    wait_for(lambda: 'still busy' in executor.runs.step(run, 'do').detail)
    assert executor.runs.inner(run, 'do') is None
    yes(executor, first)
    finished(executor, first)
    second = wait_for(lambda: executor.runs.inner(run, 'do'))
    yes(executor, second.id)
    assert finished(executor, run).state is RunState.COMPLETED


def yes(executor, run):
    wait_for(lambda: executor._database.read('select 1 from decisions where run=?', run))
    with executor._database.write() as c:
        c.execute("update decisions set answer='yes' where run=?", (run,))


# Approval.


def test_the_approval_covers_the_content_of_the_other_app(executor, engine):
    inner = approved(executor, flow('Inner', note('say', 'one')))
    outer = approved(executor, flow('Outer', other('do', inner)))
    executor.workflows.save(flow('Inner', note('say', 'two')), inner.id)
    with pytest.raises(ValueError, match='has to be approved first'):
        engine.start(outer, 'test', 'k1', [])
    approved(executor, flow('Inner', note('say', 'two')), inner.id)
    with pytest.raises(NotAllowed, match='was changed since you approved'):
        engine.start(outer, 'test', 'k2', [])
    assert said(executor) == []
    approved(executor, outer.workflow, outer.id)
    assert finished(executor, engine.start(outer, 'test', 'k3', [])).state is RunState.COMPLETED
    assert said(executor) == ['two']


def test_a_name_or_another_time_needs_no_new_approval(executor, engine):
    """Neither changes what happens when it is a step."""
    inner = approved(executor, flow('Inner', note('say', 'one')))
    outer = approved(executor, flow('Outer', other('do', inner)))
    approved(executor, flow('New name', note('say', 'one'), trigger=ScheduleTrigger(cron='0 9 * * *')), inner.id)
    assert finished(executor, engine.start(outer, 'test', 'k', [])).state is RunState.COMPLETED


def test_a_change_two_levels_down_is_noticed(executor, engine):
    deep = approved(executor, flow('Deep', note('say', 'one')))
    middle = approved(executor, flow('Middle', other('do', deep)))
    top = approved(executor, flow('Top', other('do', middle)))
    approved(executor, flow('Deep', note('say', 'two')), deep.id)
    run = finished(executor, engine.start(top, 'test', 'k1', []))
    assert run.state is RunState.ATTENTION, 'the middle one has no valid approval any more'
    approved(executor, middle.workflow, middle.id)
    with pytest.raises(NotAllowed, match='was changed since you approved'):
        engine.start(top, 'test', 'k2', [])
    assert said(executor) == []


def test_a_change_while_it_waits_is_noticed(executor, engine):
    """What was compared and what starts must be the same version."""
    ask = Step(id='ask', capability='person.approve', params={'text': 'Go on?'})
    inner = approved(executor, flow('Inner', ask))
    outer = approved(executor, flow('Outer', other('do', inner)))
    first = engine.start(inner, 'test', 'a', [])
    run = engine.start(outer, 'test', 'b', [])
    wait_for(lambda: 'still busy' in executor.runs.step(run, 'do').detail)
    approved(executor, flow('Inner', note('say', 'something else')), inner.id)
    yes(executor, first)
    assert finished(executor, run).state is RunState.ATTENTION
    assert 'was changed since you approved' in executor.runs.step(run, 'do').detail
    assert said(executor) == []


# Stopping, repeating and a lost process.


def waiting(executor, engine):
    """An outer run whose inner one waits for a person after a first step that worked."""
    ask = Step(id='ask', capability='person.approve', params={'text': 'Go on?'}, after=('say',))
    inner = approved(executor, flow('Inner', note('say', 'inside'), ask))
    outer = approved(executor, flow('Outer', other('do', inner), note('then', 'after', after=('do',))))
    run = engine.start(outer, 'test', 'k', [])
    began = wait_for(lambda: executor.runs.inner(run, 'do'))
    wait_for(lambda: states(executor, began.id)['ask'] is Status.RUNNING)
    return outer, run, began.id


def test_a_stop_reaches_the_other_app(executor, engine):
    _, run, inside = waiting(executor, engine)
    engine.cancel(run)
    assert finished(executor, run).state is RunState.CANCELLED
    assert executor.runs.get(inside).state is RunState.CANCELLED
    assert states(executor, run) == {'do': Status.CANCELLED, 'then': Status.CANCELLED}


def test_stopping_only_the_other_app_ends_the_step(executor, engine):
    _, run, inside = waiting(executor, engine)
    engine.cancel(inside)
    assert finished(executor, run).state is RunState.CANCELLED
    assert 'was stopped before its end' in executor.runs.step(run, 'do').detail


def test_the_time_limit_stops_the_other_app(executor, engine):
    inner = approved(executor, flow('Inner', Step(id='ask', capability='person.approve', params={'text': 'Go on?'})))
    run = engine.start(approved(executor, flow('Outer', other('do', inner, timeout=5))), 'test', 'k', [])
    assert finished(executor, run).state is RunState.ATTENTION
    assert 'Time limit reached' in executor.runs.step(run, 'do').detail
    assert executor.runs.inner(run, 'do').state is RunState.CANCELLED


def test_repeating_goes_on_inside_the_other_app(executor, engine, tmp_path):
    folder = tmp_path / 'late'
    folder.mkdir()
    file = folder / 'a.csv'
    file.write_text('Wrong\n1\n', encoding='utf-8')
    find = Step(id='find', capability='files.find', params={'folder': str(folder), 'pattern': '*.csv'}, after=('say',))
    test = Step(id='test', capability='files.check_table', params={'columns': 'name'}, after=('find',), files_from='find')
    inner = approved(executor, flow('Inner', note('say', 'once'), find, test))
    outer = approved(executor, flow('Outer', note('before', 'first'), other('do', inner, after=('before',))))
    first = finished(executor, engine.start(outer, 'test', 'a', []))
    assert first.state is RunState.ATTENTION
    file.write_text('name\n1\n', encoding='utf-8')
    second = finished(executor, engine.start(outer, 'again', 'b', [], first.id))
    assert second.state is RunState.COMPLETED, executor.runs.step(second.id, 'do').detail
    assert said(executor) == ['first', 'once'], 'what worked is not done again, outside or inside'


def test_a_lost_process_leaves_both_unknown_and_one_answer_settles_both(executor, engine):
    _, run, inside = waiting(executor, engine)
    LocalEngine(Executor(executor._database)).reconcile()
    assert states(executor, inside) == {'say': Status.COMPLETED, 'ask': Status.UNKNOWN}
    assert states(executor, run) == {'do': Status.UNKNOWN, 'then': Status.CANCELLED}
    with pytest.raises(ValueError, match='Open the run of “Inner”'):
        executor.runs.settle(run, 'do', True, 'Mia')
    executor.runs.settle(inside, 'ask', True, 'Mia')
    assert executor.runs.get(inside).state is RunState.COMPLETED
    assert states(executor, run)['do'] is Status.COMPLETED
    assert executor.runs.get(run).state is RunState.ATTENTION, 'what comes after was not done'


def test_a_result_that_was_there_before_the_loss_is_used(executor):
    """The other run had ended, only the step had not noted it yet."""
    inner = approved(executor, flow('Inner', note('say', 'inside')))
    outer = approved(executor, flow('Outer', other('do', inner)))
    run = executor.runs.begin(outer.id, outer.version, outer.workflow, 'test', 'k')
    assert executor.runs.claim(run, 'do')
    inside = executor.runs.begin(inner.id, inner.version, inner.workflow, 'Step of Outer', step_key(run, 'do'))
    assert executor.run_step(inside, 'say').ok
    executor.runs.finish(inside)
    LocalEngine(Executor(executor._database)).reconcile()
    assert executor.runs.get(run).state is RunState.COMPLETED
    assert said(executor) == ['inside']


def test_an_unknown_result_inside_stops_what_follows(executor, engine):
    _, run, inside = waiting(executor, engine)
    # The other engine lost sight of its run while this process went on.
    executor.runs.finish(inside, 'Lost', RunState.UNKNOWN)
    assert finished(executor, run).state is RunState.UNKNOWN
    assert states(executor, run) == {'do': Status.UNKNOWN, 'then': Status.CANCELLED}
    assert 'after' not in said(executor)


# Making and reviewing.


def app_of(name, *steps, inputs=(), trigger=None) -> App:
    return App(name=name, steps=steps, inputs=inputs, trigger=trigger or AppTrigger())


def saying(name, text='hello') -> App:
    return app_of(name, AppStep(id='say', capability='notify.show', params={'text': text}))


def running(name, workflow, **more) -> App:
    return app_of(name, AppStep(id='do', capability='app.run', params={'app': workflow}), **more)


def agree(studio, saved):
    studio.approve('personal', saved.id, studio.store.get('personal', saved.id).version)
    return studio.store.get('personal', saved.id)


def test_a_circle_is_refused_when_saving(studio):
    one = studio.save('personal', saying('One'), {}, 'Mia')
    two = studio.save('personal', running('Two', one.workflow), {}, 'Mia')
    with pytest.raises(ValueError, match='for ever'):
        studio.save('personal', running('One', two.workflow), {}, 'Mia', ident=one.id)
    with pytest.raises(ValueError, match='for ever'):
        studio.save('personal', running('One', one.workflow), {}, 'Mia', ident=one.id)
    follows = Input(name='follows', label='App to follow', kind='automation', required=True)
    after = running('Two', one.workflow, inputs=(follows,), trigger=AppTrigger(kind='run', follows='follows', result='any'))
    with pytest.raises(ValueError, match='for ever'):
        studio.save('personal', after, {'follows': one.workflow}, 'Mia', ident=two.id)
    assert studio.store.get('personal', one.id).version == 1


def test_following_the_app_that_runs_it_is_no_circle(studio):
    one = studio.save('personal', saying('One'), {}, 'Mia')
    two = studio.save('personal', running('Two', one.workflow), {}, 'Mia')
    flow_of_one = studio.services.workflows.get(one.workflow).workflow
    studio.services.no_circle(flow_of_one.model_copy(update={'trigger': RunTrigger(workflow=two.workflow)}), one.workflow)


def test_the_review_shows_what_the_other_app_does(studio, tmp_path):
    work, copies = tmp_path / 'work', tmp_path / 'copies'
    work.mkdir()
    copies.mkdir()
    backup = AppStep(id='b', capability='files.backup', params={'folder': str(work), 'destination': str(copies), 'keep': 3})
    one = studio.save('personal', app_of('One', backup), {}, 'Mia')
    two = studio.save('personal', running('Two', one.workflow), {}, 'Mia')
    review = studio.detail(two)['review']
    assert [p['text'] for p in review['problems']] == ['“One” has to be approved first.']
    with pytest.raises(ValueError, match='has to be approved first'):
        agree(studio, two)
    agree(studio, one)
    review = studio.detail(two)['review']
    assert review['problems'] == []
    assert review['risks'] == ['Can delete', 'Runs another app']
    assert [x['title'] for x in review['lines']] == ['Run another app', 'One: Back up a folder']
    assert review['lines'][0]['settings'] == 'One' and str(copies) in review['lines'][1]['settings']


def test_a_change_of_the_other_app_asks_again(studio):
    one = agree(studio, studio.save('personal', saying('One'), {}, 'Mia'))
    two = agree(studio, studio.save('personal', running('Two', one.workflow), {}, 'Mia'))
    assert studio.status(two)[0] == 'ready'
    one = studio.save('personal', saying('One', 'other words'), {}, 'Mia', ident=one.id)
    assert studio.status(two)[0] == 'review'
    agree(studio, one)
    assert studio.status(two)[0] == 'review', 'its own approval was for the earlier content'
    with pytest.raises(ValueError, match='Approve it again'):
        studio.start('personal', two.id)
    assert studio.status(agree(studio, two))[0] == 'ready'


def test_an_app_that_is_a_step_can_neither_go_nor_be_put_away(studio):
    one = studio.save('personal', saying('One'), {}, 'Mia')
    two = studio.save('personal', running('Two', one.workflow), {}, 'Mia')
    for act in (lambda: studio.remove('personal', one.id), lambda: studio.archive('personal', one.id, True)):
        with pytest.raises(ValueError, match='“Two” runs this app as a step'):
            act()
    studio.remove('personal', two.id)
    studio.remove('personal', one.id)


def test_only_an_app_of_this_workspace_can_be_a_step(studio):
    with pytest.raises(ValueError, match='does not exist in this workspace'):
        studio.save('personal', running('Two', '0' * 32), {}, 'Mia')


def test_an_app_that_lives_on_its_files_cannot_be_a_step(studio, tmp_path):
    copy = Step(id='c', capability='files.copy', params={'folder': str(tmp_path)}, files_from='trigger')
    inbox = studio.services.save(flow('Inbox', copy, trigger=FileTrigger(folder=str(tmp_path / 'root'))))
    found = studio.services.problems(flow('Outer', other('do', inbox)))
    assert ['works with the files that start it' in p.text for p in found] == [True]


def test_a_preview_goes_through_both_and_changes_nothing(studio):
    one = agree(studio, studio.save('personal', saying('One', 'inside'), {}, 'Mia'))
    two = studio.save('personal', running('Two', one.workflow), {}, 'Mia')
    assert studio.preview('personal', two.id) == {
        'good': True, 'steps': [{'id': 'do', 'title': 'Run another app', 'lines': ['One: Would show: inside']}],
    }  # fmt: skip
    assert not studio.services.runs.recent()


def test_a_copy_for_others_asks_for_the_app_again(studio):
    one = studio.save('personal', saying('One'), {}, 'Mia')
    two = studio.save('personal', running('Two', one.workflow), {}, 'Mia')
    text = studio.export('personal', two.id)
    assert one.workflow not in text
    taken = studio.read_file('personal', text, 'Mia')
    assert studio.status(taken)[0] == 'incomplete'


def test_changes_name_the_app_and_not_its_number(studio):
    one, three = (studio.save('personal', saying(n), {}, 'Mia') for n in ('One', 'Three'))
    which = Input(name='which', label='App to run', kind='automation', required=True)
    step = AppStep(id='do', capability='app.run', params={'app': {'input': 'which'}})
    two = studio.save('personal', app_of('Two', step, inputs=(which,)), {'which': one.workflow}, 'Mia')
    studio.save('personal', two.app, {'which': three.workflow}, 'Mia', ident=two.id)
    assert studio.compare('personal', two.id, 1, 2) == ['App to run: One → Three']


def test_the_assistant_never_chooses_the_app():
    from infinexa.domain.capabilities import CATALOGUE

    assert not CATALOGUE['app.run'].param('app').assistant
    assert validation.problems(flow('Outer', Step(id='do', capability='app.run')))[0].missing
