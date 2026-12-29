# ADR-018: Several tasks at the same time, each in a worktree

2026-12-29. Asked for by the owner: independent tasks should not wait for each other. A session that waited for one task's reviews and full check blocked the next one, and a second task in the same folder
took the files of the first into its gate (TASK-382 could not be reviewed at all, because its files lay there when it was started).

**Decision.** One worktree and branch for each task in work ([rule](../engineering/48-parallel-work.md), `scripts/parallel.py`). The gate already keeps its state below the checkout it runs in, so a worktree separates marks,
checks and test data without a second system. What all of them share lies in the common folder of Git: who holds which task, the next free numbers, and file locks that end with their process.
The backlog is joined by a merge driver that works line by line of the table, and the changelog and test results by union. Integration goes one task at a time, rebased on `origin/main`,
and checked again whenever main moved. `task.py adopt` repairs a task whose files lay there before it began: it only widens what is reviewed.

| Alternative | Why not |
|---|---|
| Several agents in one checkout | One working tree, one gate state and one build: the problem that was seen |
| A clone for each task | Copies the dependencies (more than 2.4 GB), and branches and locks are not shared |
| A queue that only reorders | Still one task at a time for the checks and reviews |

**Consequences.** Dependencies are shared links, so a change of them is a task that runs alone. Full checks still take turns, because three of them at once would slow the computer and fail for that. The pictures
that the owner looks at are taken again on main after integration. The lock and the claims protect against honest mistakes; they are no protection against a forged record (see [ADR-016](ADR-016-gates.md)).
