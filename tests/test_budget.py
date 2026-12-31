"""Each kind of work has a measured share of the memory, development and tests do not take each other's room, and no limit grows unnoticed."""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import budget
import parallel

DOCUMENT = Path(__file__).resolve().parents[1] / 'docs/testing/RESOURCE_BUDGET.md'


@pytest.fixture
def shared(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / 'shared'
    folder.mkdir()
    monkeypatch.setattr(parallel, 'shared', lambda: folder)
    return folder


def test_the_limits_in_the_code_are_the_limits_of_the_document():
    """A limit is only made larger after a measurement is written in the document, so the two are compared."""
    written = {m[1]: float(m[2]) for m in re.finditer(r'^\| `(\w+)` \| ([\d.]+) \|', DOCUMENT.read_text(encoding='utf-8'), re.M)}
    in_code = {name: getattr(budget, name) for name in written}
    assert in_code == written
    assert set(written) == {'DEVELOPMENT_GB', 'PYTHON_WORKER_GB', 'BROWSER_WORKER_GB', 'JOB_GB'}


@pytest.mark.parametrize('free', [0.1, 1.0, 3.0, 5.3, 7.7, 12.0, 30.0])
def test_the_workers_of_a_check_fit_into_the_free_memory(free):
    python, browser = budget.pairs(free, 24)
    assert 1 <= python <= 6 and 1 <= browser <= 6
    if free >= budget.PYTHON_WORKER_GB + budget.BROWSER_WORKER_GB:
        assert budget.check_gb(python, browser) <= free
    assert budget.python_workers(free, 24) <= 12
    assert budget.browser_workers(free, 24) <= budget.MOST_BROWSER


def test_less_memory_never_gives_more_workers():
    levels = [budget.pairs(g / 2, 24)[0] for g in range(0, 60)]
    assert levels == sorted(levels)
    assert [budget.python_workers(g / 2, 24) for g in range(0, 60)] == sorted(budget.python_workers(g / 2, 24) for g in range(0, 60))


def test_a_check_in_work_is_the_room_of_the_tests_and_not_taken_from_the_tasks():
    assert budget.development_capacity(1.0, 24) == 1
    assert budget.development_capacity(1.0, 24, check_gb=6.0) == 3
    assert budget.development_capacity(30.0, 24, check_gb=6.0) == budget.MOST_TASKS
    assert budget.development_capacity(30.0, 8) == 2


def test_the_memory_of_a_check_counts_only_while_somebody_holds_the_lock(shared):
    assert parallel.checking() == 0
    parallel.holding(5.5)
    assert parallel.checking() == 0, 'a record that nobody holds a lock for is stale'
    with parallel.locked('heavy'):
        assert parallel.checking() == 5.5
    parallel.holding(0)
    with parallel.locked('heavy'):
        assert parallel.checking() == 0


def test_a_task_is_taken_while_a_full_check_runs(shared, tmp_path, monkeypatch):
    where = tmp_path / 'one'
    where.mkdir()
    monkeypatch.setattr(parallel.sys, 'platform', 'linux')  # no memory is asked: capacity() then counts the memory of the check on top of 99 GB
    with parallel.locked('heavy'):
        parallel.holding(6.0)
        assert parallel.capacity() == budget.development_capacity(99.0, parallel.os.cpu_count() or 4, 6.0)
        parallel.claim('TASK-001', ['src/a.py'], str(where), most=parallel.capacity())
    assert 'TASK-001' in parallel.claims()


@pytest.mark.parametrize(
    'written',
    [
        '[]',
        'null',
        '"text"',
        '{"gb": NaN}',
        '{"gb": Infinity}',
        '{"gb": 1e999}',
        '{"gb": -50}',
        '{"gb": 1e300}',
        '{"gb": true}',
        '{"gb": "6"}',
        '{"gb": ',
        '',
        '{"gb": ' + '9' * 401 + '}',
        '[' * 200_000,
    ],
)
def test_a_damaged_record_of_a_check_counts_for_nothing(shared, written):
    (shared / 'check.json').write_text(written, encoding='utf-8')
    with parallel.locked('heavy'):
        assert parallel.checking() == 0


@pytest.mark.parametrize('free', [0.1, 1.0, 3.0, 5.3, 7.7, 9.0, 14.0, 30.0])
@pytest.mark.parametrize('cpus', [8, 24])
def test_no_worker_count_is_larger_than_the_old_rule_gave(free, cpus):
    old_most = min(12, cpus // 2, int(free))
    assert budget.python_workers(free, cpus) <= max(1, old_most)
    assert budget.browser_workers(free, cpus) <= max(1, min(old_most, 8))
    assert budget.pairs(free, cpus)[0] <= max(1, old_most // 2)
    assert budget.jobs(free, cpus) <= max(2, old_most)
