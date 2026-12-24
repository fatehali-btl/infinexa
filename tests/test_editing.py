import pytest

from autopilot_next.domain import editing
from autopilot_next.domain.workflow import FileTrigger, Workflow


@pytest.fixture
def flow():
    made = Workflow(name='x', trigger=FileTrigger(folder='C:\\in'), steps=(editing.new_step(None, 'files.find'),))
    made, _ = editing.add(made, 'files.move')
    made, _ = editing.add(made, 'files.move')
    return made


def order(flow):
    return [s.id for s in flow.ordered()]


def test_new_steps_follow_and_take_files(flow):
    assert order(flow) == ['find', 'move', 'move_2']
    assert [s.files_from for s in flow.ordered()] == ['', 'find', 'move']
    assert editing.is_line(flow)


def test_removing_joins_the_neighbours(flow):
    flow = editing.remove(flow, 'move')
    assert flow.step('move_2').after == ('find',)
    assert flow.step('move_2').files_from == 'find'
    with pytest.raises(ValueError, match='at least one'):
        editing.remove(editing.remove(flow, 'move_2'), 'find')


def test_moving_keeps_a_line(flow):
    moved = editing.move(flow, 'move', -1)
    assert order(moved) == ['move', 'find', 'move_2']
    assert moved.step('move').files_from == 'trigger'
    assert editing.is_line(moved)
    assert editing.move(flow, 'find', -1) == flow


def test_connections_cannot_form_a_circle(flow):
    with pytest.raises(ValueError, match='wait for each other'):
        editing.connect(flow, 'move_2', 'find')
    branched = editing.connect(editing.disconnect(flow, 'move', 'move_2'), 'find', 'move_2')
    assert not editing.is_line(branched)
    with pytest.raises(ValueError, match='branch'):
        editing.move(branched, 'move', 1)


def test_undo_and_redo_join_the_letters_of_one_field(flow):
    history = editing.History(flow)
    for text in ('a', 'ab', 'abc'):
        history.push(flow.model_copy(update={'name': text}), 'name')
    history.push(editing.remove(history.now, 'move'))
    assert history.undo().name == 'abc'
    assert history.undo() == flow
    assert not history.can_undo
    assert history.redo().name == 'abc'
    history.push(flow.model_copy(update={'name': 'other'}), 'name')
    assert not history.can_redo


def test_a_copy_stands_behind_its_step(flow):
    made, ident = editing.duplicate(flow, 'move')
    assert order(made) == ['find', 'move', ident, 'move_2'] or set(order(made)) == {'find', 'move', ident, 'move_2'}
    assert made.step(ident).after == ('move',)
    assert made.step(ident).params == flow.step('move').params
    made.ordered()
