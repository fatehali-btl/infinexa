"""How check.py shares its workers: a number that was asked for is kept, else the budget of the computer decides, and the lock heavy tells the others."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import budget
import check


@pytest.fixture
def memory(monkeypatch):
    monkeypatch.setattr(check, 'free', lambda: 7.7)
    monkeypatch.setattr(check.os, 'cpu_count', lambda: 24)


def test_a_number_that_was_asked_for_is_shared_as_it_always_was(memory):
    assert check.workers(8, 'all') == (8, 4, 4)
    assert check.workers(8, 'unit') == (8, 8, 0)
    assert check.workers(8, 'integration') == (8, 8, 0)
    assert check.workers(20, 'ui') == (20, 0, budget.MOST_BROWSER)
    assert check.workers(1, 'all') == (1, 1, 1)


def test_without_a_number_the_budget_decides_for_each_kind(memory):
    most, python, browser = check.workers(0, 'all')
    assert (python, browser) == budget.pairs(7.7, 24)
    assert most == budget.jobs(7.7, 24)
    assert check.workers(0, 'unit')[1:] == (budget.python_workers(7.7, 24), 0)
    assert check.workers(0, 'ui')[1:] == (0, budget.browser_workers(7.7, 24))


def test_gallery_asks_for_the_parts_it_may_run(memory):
    assert check.jobs(0) == budget.jobs(7.7, 24)
    assert check.jobs(3) == 3
