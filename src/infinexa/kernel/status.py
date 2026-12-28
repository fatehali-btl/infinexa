"""What became of a step. Shared by operations, engines and screens. The values are stored and must not change."""

from collections.abc import Iterable
from enum import StrEnum


class Status(StrEnum):
    PENDING = 'Pending'
    RUNNING = 'Running'
    COMPLETED = 'Completed'
    UP_TO_DATE = 'Up to date'
    PREVIEW = 'Preview'
    NOT_APPLICABLE = 'Not applicable'
    FAILED = 'Failed'
    CONFLICT = 'Conflict'
    SKIPPED = 'Skipped'
    CANCELLED = 'Cancelled'
    # Nothing new, so what follows is not needed. That is no failure.
    KNOWN = 'Already handled'
    # The process ended while the step was at work. Nobody knows whether its effect took place.
    UNKNOWN = 'Unknown'


SUCCESS = frozenset({Status.COMPLETED, Status.UP_TO_DATE, Status.PREVIEW, Status.NOT_APPLICABLE})
# Worked, or was found to need nothing. Not done again when the rest is tried again.
DONE = SUCCESS | {Status.KNOWN}
LIVE = frozenset({Status.PENDING, Status.RUNNING})
# May be started again without a review. UNKNOWN is left out on purpose.
RETRYABLE = frozenset({Status.CONFLICT, Status.FAILED, Status.SKIPPED, Status.CANCELLED})


def combined(states: Iterable[Status]) -> Status:
    """What became of a step that worked on several rows. The worst of them decides, so that nothing is overlooked."""
    found = set(states)
    for state in (Status.UNKNOWN, Status.FAILED, Status.CANCELLED, Status.SKIPPED):
        if state in found or (state is Status.FAILED and Status.CONFLICT in found):
            return state
    return Status.COMPLETED if not found or found & SUCCESS else Status.KNOWN


# Kept with the result of a step that one of its own limits stopped: the seconds it had, and how many rows were found.
TIME, NUMBER = 'time_limit', 'found_too_many'
