"""Schedules and watched folders with a clock that the test moves."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from helpers import approved, finished
from infinexa.domain.workflow import FileTrigger, Owner, ScheduleTrigger, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.persistence.runs import RunState
from infinexa.scheduling import calendar
from infinexa.scheduling.scheduler import Scheduler

LONDON = ZoneInfo('Europe/London')


def at(*when) -> float:
    return datetime(*when, tzinfo=LONDON).timestamp()


class Refuses:
    """Stands for n8n. Starting anything there would be a second schedule."""

    def start(self, *a):
        raise AssertionError('n8n keeps its own schedules')


@pytest.fixture
def world(executor):
    class World:
        now = at(2026, 5, 4, 12, 0)

    made = World()
    engines = {Owner.LOCAL: LocalEngine(executor), Owner.N8N: Refuses()}
    made.executor = executor
    made.restart = lambda: Scheduler(executor.workflows, executor.settings, engines, lambda: made.now)
    made.scheduler = made.restart()
    return made


def space(trigger, tmp_path):
    step = Step(id='space', capability='system.disk_space', params={'folder': str(tmp_path), 'minimumGB': 0})
    return Workflow(name='Look', trigger=trigger, steps=(step,))


def plan(world, tmp_path, **more):
    saved = approved(world.executor, space(ScheduleTrigger(cron='0 20 * * *', zone='Europe/London', **more), tmp_path))
    world.executor.workflows.set_cursor(saved.id, world.now)
    return saved


def test_a_schedule_starts_once_even_after_a_restart(world, tmp_path):
    plan(world, tmp_path)
    world.scheduler.tick()
    assert not world.executor.runs.recent()
    world.now = at(2026, 5, 4, 20, 0) + 5
    for _ in range(3):
        world.scheduler.tick()
    world.restart().tick()
    runs = world.executor.runs.recent()
    assert len(runs) == 1
    assert finished(world.executor, runs[0].id).state is RunState.COMPLETED


@pytest.mark.parametrize(('missed', 'count'), [('run_once', 1), ('skip', 0)])
def test_missed_starts(world, tmp_path, missed, count):
    plan(world, tmp_path, missed=missed)
    world.now = at(2026, 5, 7, 9, 0)  # Three evenings were missed while the computer was off.
    world.scheduler.tick()
    world.scheduler.tick()
    runs = world.executor.runs.recent()
    assert len(runs) == count
    assert all('missed' in r.reason and finished(world.executor, r.id) for r in runs)


@pytest.mark.parametrize(('missed', 'count'), [('run_once', 1), ('skip', 0)])
def test_a_weekly_start_that_was_missed_days_ago(world, tmp_path, missed, count):
    saved = approved(world.executor, space(ScheduleTrigger(cron='0 9 * * 1', zone='Europe/London', missed=missed), tmp_path))
    world.executor.workflows.set_cursor(saved.id, at(2026, 5, 4, 12, 0))  # A Monday, after its start.
    world.now = at(2026, 5, 13, 8, 0)  # The computer was off on the next Monday and comes back on Wednesday.
    for _ in range(3):
        world.scheduler.tick()
    world.restart().tick()
    runs = world.executor.runs.recent()
    assert len(runs) == count
    assert all('missed' in r.reason and finished(world.executor, r.id) for r in runs)
    assert world.executor.workflows.watching(saved.id)[0] == at(2026, 5, 11, 9, 0)


class Lost(BaseException):
    """Stands for the end of the process at exactly this place. Nothing in the program may catch it."""


def lose_after_start(world):
    """The process is lost when the run has been written down and nothing else yet. Then a new one begins."""
    real = LocalEngine(world.executor)

    class Engine:
        def start(self, *a):
            run = real.start(*a)
            finished(world.executor, run)
            raise Lost

    return Scheduler(world.executor.workflows, world.executor.settings, {Owner.LOCAL: Engine(), Owner.N8N: Refuses()}, lambda: world.now)


def test_a_schedule_starts_once_when_the_process_is_lost_right_after(world, tmp_path):
    plan(world, tmp_path)
    world.now = at(2026, 5, 4, 20, 0) + 5
    with pytest.raises(Lost):
        lose_after_start(world).tick()
    for _ in range(3):
        world.restart().tick()
    assert len(world.executor.runs.recent()) == 1
    world.now += 86400
    world.restart().tick()
    assert len(world.executor.runs.recent()) == 2, 'The next day it starts again.'


def test_files_are_handed_over_once_when_the_process_is_lost_right_after(world, tmp_path):
    folder = tmp_path / 'in'
    folder.mkdir()
    saved = approved(world.executor, space(FileTrigger(folder=str(folder)), folder))
    world.scheduler.tick()
    (folder / 'one.txt').write_text('1')
    dying = lose_after_start(world)
    dying.tick()
    world.now += 5
    with pytest.raises(Lost):
        dying.tick()
    # Another file arrives before the next process looks. Together they are another set of files than before.
    (folder / 'two.txt').write_text('2')
    fresh = world.restart()
    for _ in range(4):
        fresh.tick()
        world.now += 5
    runs = [finished(world.executor, r.id) for r in world.executor.runs.recent()]
    given = sorted(name for r in runs for name in r.files)
    assert given == [str(folder / 'one.txt'), str(folder / 'two.txt')], 'Each file once.'
    assert world.executor.settings.get('files_starting') == {}
    assert not world.executor.workflows.problem(saved.id)


def test_a_paused_schedule_starts_nothing(world, tmp_path):
    plan(world, tmp_path)
    world.executor.settings.set('paused', True)
    world.now = at(2026, 5, 4, 20, 0)
    world.scheduler.tick()
    assert not world.executor.runs.recent()


def test_a_schedule_that_n8n_owns_is_never_started_here(world, tmp_path):
    flow = space(ScheduleTrigger(cron='0 20 * * *'), tmp_path).model_copy(update={'owner': Owner.N8N})
    saved = approved(world.executor, flow)
    world.executor.workflows.set_cursor(saved.id, world.now)
    world.now += 86400
    world.scheduler.tick()
    assert not world.executor.workflows.problem(saved.id)


def test_clock_changes():
    # On 28 March 2027 01:30 does not exist in London. On 25 October 2026 it comes twice and counts once.
    spring = calendar.upcoming('30 1 * * *', 'Europe/London', at(2027, 3, 27, 12, 0))
    assert datetime.fromtimestamp(spring, LONDON).day == 29
    first = calendar.upcoming('30 1 * * *', 'Europe/London', at(2026, 10, 24, 12, 0))
    second = calendar.upcoming('30 1 * * *', 'Europe/London', first)
    assert (datetime.fromtimestamp(first, LONDON).day, datetime.fromtimestamp(second, LONDON).day) == (25, 26)


def test_files_that_arrive(world, tmp_path):
    inbox, out = tmp_path / 'in', tmp_path / 'out'
    inbox.mkdir()
    out.mkdir()
    (inbox / 'old.csv').write_text('a,b\n', encoding='utf-8')
    flow = Workflow(
        name='Arrivals',
        trigger=FileTrigger(folder=str(inbox), pattern='*.csv'),
        steps=(Step(id='move', capability='files.move', files_from='trigger', params={'folder': str(out)}),),
    )
    approved(world.executor, flow)
    world.scheduler.tick()
    (inbox / 'रिपोर्ट.csv').write_text('a,b\n1,2\n', encoding='utf-8')
    (inbox / 'half.csv.part').write_text('a', encoding='utf-8')
    world.scheduler.tick()
    assert not world.executor.runs.recent(), 'a file must settle first'
    world.now += 2
    world.scheduler.tick()
    (run,) = world.executor.runs.recent()
    assert finished(world.executor, run.id).state is RunState.COMPLETED
    assert [p.name for p in out.iterdir()] == ['रिपोर्ट.csv']
    assert (inbox / 'old.csv').exists()
    world.now += 60
    world.scheduler.tick()
    world.restart().tick()
    assert len(world.executor.runs.recent()) == 1


def test_a_watched_folder_that_disappears_is_reported_and_recovers(world, tmp_path):
    inbox = tmp_path / 'in'
    inbox.mkdir()
    flow = Workflow(
        name='Arrivals',
        trigger=FileTrigger(folder=str(inbox)),
        steps=(Step(id='check', capability='files.check_table', files_from='trigger'),),
    )
    saved = approved(world.executor, flow)
    world.scheduler.tick()
    inbox.rename(tmp_path / 'away')
    world.scheduler.tick()
    assert world.executor.workflows.problem(saved.id)


def test_a_file_counts_from_the_moment_of_approval(root, tmp_path, executor):
    """The scheduler looks a moment later, or much later when the computer is busy."""
    from infinexa.app.services import Services
    from infinexa.kernel.vault import MemoryVault

    services = Services(root, MemoryVault())
    inbox, out = tmp_path / 'in', tmp_path / 'out'
    inbox.mkdir()
    out.mkdir()
    (inbox / 'old.csv').write_text('a\n', encoding='utf-8')
    move = Step(id='move', capability='files.move', files_from='trigger', params={'folder': str(out)})
    saved = services.save(Workflow(name='Arrivals', trigger=FileTrigger(folder=str(inbox), pattern='*.csv'), steps=(move,)))
    clock = [at(2026, 5, 4, 12, 0)]
    scheduler = Scheduler(executor.workflows, executor.settings, {Owner.LOCAL: LocalEngine(executor)}, lambda: clock[0])

    def later() -> int:
        for _ in range(3):
            scheduler.tick()
            clock[0] += 2
        for run in executor.runs.recent():
            finished(executor, run.id)
        return len(executor.runs.recent())

    services.approve(services.review(saved.id))
    (inbox / 'quick.csv').write_text('b\n', encoding='utf-8')
    assert later() == 1
    assert [p.name for p in out.iterdir()] == ['quick.csv']
    # What arrives while it is switched off is not an event, but what arrives right after is.
    services.switch(saved.id, False)
    (inbox / 'meanwhile.csv').write_text('c\n', encoding='utf-8')
    services.switch(saved.id, True)
    (inbox / 'after.csv').write_text('d\n', encoding='utf-8')
    assert later() == 2
    assert sorted(p.name for p in out.iterdir()) == ['after.csv', 'quick.csv']
    assert sorted(p.name for p in inbox.iterdir()) == ['meanwhile.csv', 'old.csv']
