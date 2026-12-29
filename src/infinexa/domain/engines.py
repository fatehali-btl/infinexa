"""What each engine can do with a workflow. Validation, the planner and the engines read this one table, and a test compares it with them.

A limit that is False is refused before anything is approved, so no engine finds out about it by failing in the middle of a run.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from infinexa.domain.capabilities import CATALOGUE
from infinexa.domain.workflow import Owner


@dataclass(frozen=True)
class Limits:
    # A step may follow several steps.
    several_before: bool
    # A step may depend on whether files were found, or none were.
    on_found: bool
    # A step on this computer may run for each row or file that an earlier step found.
    each_row: bool
    # A step of the engine's own service (for example Slack in n8n) may run for each row. It would be told only its name, not the rows.
    each_row_service: bool
    # A run may go on from the step where it stopped.
    going_on: bool


LIMITS: dict[Owner, Limits] = {
    Owner.LOCAL: Limits(several_before=True, on_found=True, each_row=True, each_row_service=False, going_on=True),
    Owner.N8N: Limits(several_before=False, on_found=False, each_row=True, each_row_service=False, going_on=False),
}


class _Stepped(Protocol):
    capability: str


def remote(steps: Iterable[_Stepped]) -> bool:
    """Whether a workflow with these steps runs in n8n. Any step of the service decides it."""
    return any(CATALOGUE[s.capability].runs_on == 'n8n' for s in steps if s.capability in CATALOGUE)


def text() -> str:
    """What the planner is told about the limits of a workflow in n8n. Written from the table, so the two cannot disagree."""
    limits, services = LIMITS[Owner.N8N], ', '.join(c.title for c in CATALOGUE.values() if c.runs_on == 'n8n')
    lines = [f'A workflow with a step in n8n ({services}) runs in n8n as a whole. In it:']
    if not limits.several_before:
        lines.append('- a step can follow only one other step;')
    if not limits.on_found:
        lines.append('- a step cannot depend on whether files were found or not;')
    if not limits.going_on:
        lines.append('- a run cannot go on from the step where it stopped, so it is started again as a whole;')
    if limits.each_row:
        lines.append('- a step on this computer can run for each row or file found by a step before it, but a step in n8n cannot.')
    return '\n'.join(lines)
