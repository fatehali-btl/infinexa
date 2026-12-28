"""Corrections that need no guess: the run itself recorded which limit stopped a step. Everything else is a question for an assistant.

A correction is a draft like any other. It is compared, saved by a person and approved again before it runs.
"""

import re
from collections.abc import Iterable
from typing import Any

from infinexa.domain.apps import App, AppStep
from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.workflow import MOST_FOUND
from infinexa.kernel.status import NUMBER, TIME

LONGEST = 14400


def limits(app: App, steps: Iterable[tuple[str, dict[str, Any]]]) -> tuple[App, list[str], list[str]]:
    """steps: the failed steps and rows of a run with what was recorded about them. Gives the app with room enough, why, and what cannot be raised."""
    changed: dict[str, AppStep] = {s.id: s for s in app.steps}
    why, not_possible = {}, {}
    for ident, data in steps:
        step = _of(app, ident)
        if step is None:
            continue
        title = step.title or CATALOGUE[step.capability].title
        if (spent := data.get(TIME)) and step.timeout <= spent:
            if spent >= LONGEST:
                not_possible[ident] = f'“{title}” used {spent} seconds, which is the longest time a step may have. Give it less to do.'
                continue
            wanted = min(LONGEST, spent * 2)
            changed[step.id] = changed[step.id].model_copy(update={'timeout': wanted})
            why[step.id, TIME] = f'“{title}” was stopped after {spent} seconds, its longest time. It gets {wanted} seconds.'
        if (found := data.get(NUMBER)) and step.over and step.most < found:
            if found > MOST_FOUND:
                not_possible[ident] = f'“{title}” got {found} rows, and a step may run for {MOST_FOUND} at most. Let the step before it find fewer.'
                continue
            changed[step.id] = changed[step.id].model_copy(update={'most': found})
            why[step.id, NUMBER] = f'“{title}” may run for {step.most} rows, and {found} were found. The change allows {found}.'
    return app.model_copy(update={'steps': tuple(changed.values())}), list(why.values()), list(not_possible.values())


def _of(app: App, ident: str) -> AppStep | None:
    """The step of the app. A step for each row of a table has the number of the row at its end."""
    named = {s.id: s for s in app.steps}
    if (step := named.get(ident)) and not step.each:
        return step
    step = named.get(re.sub(r'_\d+$', '', ident))
    return step if step and step.each else None
