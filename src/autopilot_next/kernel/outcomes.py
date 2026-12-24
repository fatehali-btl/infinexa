"""Ways in which a step or a start ends that are not faults of Studio."""

from autopilot_next.kernel.status import Status


class Outcome(Exception):
    """Ends a step with a result of its own. The text is shown to the user."""

    status = Status.FAILED


class Conflict(Outcome):
    """Changes of two people do not fit together. The user has to decide."""

    status = Status.CONFLICT


class Skip(Outcome):
    """The step did not start, because it would not be safe or useful now."""

    status = Status.SKIPPED


class Cancelled(Outcome):
    """The user stopped the step."""

    status = Status.CANCELLED
