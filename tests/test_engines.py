"""What each engine can do. The table in domain/engines.py is compared with what validation and the n8n engine really refuse."""

from typing import Any, cast

import pytest

from infinexa.domain.apps import App, AppStep, differences
from infinexa.domain.engines import LIMITS, Limits, text
from infinexa.domain.validation import problems
from infinexa.domain.workflow import Owner, Step, Workflow
from infinexa.engine.n8n.adapter import N8nEngine
from infinexa.engine.n8n.compiler import Target, compile_workflow
from infinexa.kernel.vault import MemoryVault


def refused(flow: Workflow, owner: Owner, words: str) -> bool:
    return any(words in p.text for p in problems(flow.model_copy(update={'owner': owner}), check_resources=False))


def notify(ident: str, after: tuple[str, ...] = (), text: str = 'x', **more: Any) -> Step:
    return Step(id=ident, capability='notify.show', params={'text': text}, after=after, **more)


def found(ident: str = 'find') -> Step:
    return Step(id=ident, capability='files.find', params={'folder': 'C:\\Users\\Public\\Example', 'scope': 'This folder only', 'minimumMB': 0})


def test_the_table_has_the_agreed_values():
    # Pinned literally, so that a change of the table is a visible change of this test. Validation and the planner read the table,
    # so comparing them with the table alone could not show a wrong value.
    assert LIMITS[Owner.LOCAL] == Limits(several_before=True, on_found=True, each_row=True, each_row_service=False, going_on=True)
    assert LIMITS[Owner.N8N] == Limits(several_before=False, on_found=False, each_row=True, each_row_service=False, going_on=False)


@pytest.mark.parametrize('owner', list(Owner))
def test_a_step_follows_several_steps_only_where_the_table_says(owner):
    flow = Workflow(name='W', steps=(notify('a'), notify('b'), notify('c', after=('a', 'b'))))
    assert refused(flow, owner, 'follow only one other step') == (not LIMITS[owner].several_before)


@pytest.mark.parametrize('owner', list(Owner))
def test_a_step_depends_on_found_files_only_where_the_table_says(owner):
    flow = Workflow(name='W', steps=(found(), notify('c', after=('find',), when='found')))
    assert refused(flow, owner, 'depend on whether') == (not LIMITS[owner].on_found)


@pytest.mark.parametrize('owner', list(Owner))
def test_a_step_on_this_computer_runs_for_each_row_only_where_the_table_says(owner):
    flow = Workflow(name='W', steps=(found(), notify('c', after=('find',), over='find', most=5, text='[[row.name]]')))
    assert refused(flow, owner, 'cannot run for each row') == (not LIMITS[owner].each_row)


def test_a_step_of_n8n_runs_for_each_row_only_where_the_table_says():
    web = Step(
        id='send', capability='http.request', params={'url': 'https://example.com/x', 'method': 'POST', 'body': '{}'}, after=('find',), over='find', most=5
    )
    flow = Workflow(name='W', steps=(found(), web))
    assert refused(flow, Owner.N8N, 'cannot run for each row') == (not LIMITS[Owner.N8N].each_row_service)


def test_no_wait_is_longer_than_a_timer_of_node():
    # The longest step for the most rows. Node fires a timer above 2^31-1 milliseconds after 1 millisecond.
    find = Step(id='find', capability='files.find', params={'folder': 'C:\\Users\\Public\\Example', 'scope': 'This folder', 'minimumMB': 0})
    flow = Workflow(name='W', owner=Owner.N8N, steps=(find, notify('c', after=('find',), over='find', most=500, timeout=14400, text='[[row.name]]')))
    assert not problems(flow, check_resources=False)
    body = compile_workflow('w', 1, flow, Target('http://127.0.0.1:1', 'g', 'w', 'p', {}))
    waits = {n['name']: n['parameters']['options']['timeout'] for n in body['nodes'] if n['name'] in ('find', 'c')}
    assert waits['c'] == 2**31 - 1
    assert waits['find'] == 630_000


def test_n8n_refuses_to_go_on_from_a_run_as_the_table_says():
    # The table says no, and this engine must refuse before it touches anything. A change of the table needs a new engine and this test.
    assert LIMITS[Owner.N8N].going_on is False
    engine = N8nEngine(cast(Any, None), MemoryVault(), lambda: 'http://127.0.0.1:1')
    with pytest.raises(ValueError, match='cannot go on'):
        engine.start(cast(Any, None), 'test', 'k', [], retry='earlier')


def test_the_planner_is_told_what_the_table_says():
    said = text()
    limits = LIMITS[Owner.N8N]
    assert ('follow only one other step' in said) == (not limits.several_before)
    assert ('whether files were found' in said) == (not limits.on_found)
    assert ('cannot go on' in said) == (not limits.going_on)
    assert ('a step in n8n cannot' in said) == (not limits.each_row_service)


def test_a_change_to_n8n_is_named_before_anybody_approves_it():
    old = App(name='Look', steps=(AppStep(id='a', capability='notify.show', params={'text': 'x'}),))
    new = App(
        name='Look',
        steps=(
            AppStep(id='a', capability='notify.show', params={'text': 'x'}),
            AppStep(id='b', capability='http.request', params={'url': 'https://example.com', 'method': 'POST', 'body': '{}'}, after=('a',)),
        ),
    )
    assert 'It runs in n8n now, and no longer on this computer.' in differences((old, {}), (new, {}))
    assert 'It runs on this computer now, and no longer in n8n.' in differences((new, {}), (old, {}))
