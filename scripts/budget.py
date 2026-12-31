"""What each kind of work may take of the memory and the processors, so that development and tests do not take each other's room.

The numbers are measured, and docs/testing/RESOURCE_BUDGET.md says where. Nothing here asks the computer; callers give the free memory.
A number is only made smaller by itself. It is made larger by a new measurement written in that document first.
"""

# Gigabytes that one of each kind needs besides what runs already.
DEVELOPMENT_GB = 1.5  # a session and the tools of one task: python, node, git, an agent at a time
PYTHON_WORKER_GB = 0.5  # one pytest worker with the processes that its tests start (measured 0.37)
BROWSER_WORKER_GB = 1.0  # one Playwright worker with its node and Edge processes (measured 0.5 + 0.5)
JOB_GB = 1.0  # one other part of a check: a build, the types, the real n8n, one of three live workers
CPUS_PER_TASK = 4
MOST_TASKS = 3
MOST_BROWSER = 8
MOST_CHECK_GB = 24.0  # more than the workers of any check can hold; a larger record is not believed


def development_capacity(free_gb: float, cpus: int, check_gb: float = 0) -> int:
    """Tasks that can be developed at the same time. check_gb is what a running full check holds: that memory is the room of the tests and
    comes back to them, so a task is not refused while a check runs, and the check is not squeezed by a task that starts."""
    by_cpus = max(1, cpus // CPUS_PER_TASK)
    by_memory = max(1, int((free_gb + check_gb) / DEVELOPMENT_GB))
    return min(MOST_TASKS, by_cpus, by_memory)


def python_workers(free_gb: float, cpus: int) -> int:
    """Workers for tests that run alone: at most half of the processors, and what the free memory holds."""
    # Never more than the old rule gave (one worker for each free GB): a limit is only made larger by a measurement of the whole check.
    return max(1, min(cpus // 2, 12, int(free_gb), int(free_gb / PYTHON_WORKER_GB)))


def browser_workers(free_gb: float, cpus: int) -> int:
    """Workers for browser tests that run alone."""
    return max(1, min(cpus // 2, MOST_BROWSER, int(free_gb), int(free_gb / BROWSER_WORKER_GB)))


def pairs(free_gb: float, cpus: int) -> tuple[int, int]:
    """Python and browser workers that run together, as many of each as fit, so that the two parts end at about the same time."""
    # Never more than the old rule: half of the parts that the free GB allowed, at most half of the processors.
    old = max(1, min(12, cpus // 2, int(free_gb)) // 2)
    each = max(1, min(old, cpus // 4, 6, int(free_gb / (PYTHON_WORKER_GB + BROWSER_WORKER_GB))))
    return each, min(each, MOST_BROWSER)


def jobs(free_gb: float, cpus: int) -> int:
    """Parts of a check that run side by side (style, types, builds and so on)."""
    return max(2, min(cpus // 2, 12, int(free_gb / JOB_GB)))


def check_gb(python: int, browser: int) -> float:
    """What a check with these workers holds: written for the others while it runs."""
    return round(python * PYTHON_WORKER_GB + browser * BROWSER_WORKER_GB, 1)
