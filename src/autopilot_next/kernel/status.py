"""What became of a step. Shared by operations, engines and screens. The values are stored and must not change."""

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
LIVE = frozenset({Status.PENDING, Status.RUNNING})
# May be started again without a review. UNKNOWN is left out on purpose.
RETRYABLE = frozenset({Status.CONFLICT, Status.FAILED, Status.SKIPPED, Status.CANCELLED})
