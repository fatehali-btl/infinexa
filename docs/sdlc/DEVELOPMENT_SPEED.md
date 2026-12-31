# Development speed

Why development is slow, what is done about it, and what is still unproven. Written 2026-12-31 from `python scripts/parallel.py report`; the numbers are measured, not guessed.

## Where the time goes

Writing the change is the small part. Most of a task is waiting.

| Cost | Measured |
|---|---|
| One full check | 8 to 15 minutes, up to 25 when other tasks run too |
| Waiting for the lock `heavy` and for memory | 9 to 38 minutes per task (BUG-140: 38 of 85) |
| Review rounds | 3 or 4 per task, median 30 reviewer minutes |
| A check again because main moved | once or twice per task (TASK-411: two full checks) |
| A red check that is not the task's own | a flaky browser spec held two tasks for hours (BUG-144, TASK-424) |

## What is done

| Step | State | Task |
|---|---|---|
| Up to three tasks at the same time, each in a worktree | Works | TASK-384 |
| Records-only pushes do not restart a running integration | Works | TASK-407 |
| A bundle of up to three related tasks: one mark, one check, one review round, one integrate, each task its own ID and commit | On main; first real use runs | TASK-420 |
| Reviews of one task start together on one mark | In work | TASK-385 |
| A resource budget from measured memory, and faster checks without skipping any | In work as one bundle | TASK-386, 387 |
| A merge train: four to six tasks that passed their own reviews share one full heavy check; a red train is halved | Waits for the bundle | TASK-425 |
| Flaky specs found and repaired | BUG-144 repaired, TASK-424 watches the rest | BUG-144, TASK-424 |

## Rules that keep the speed honest

- Reviews are never merged into one and never weakened to be faster. A change after a review voids it.
- A threshold is not loosened without a measurement. A test is not skipped or weakened.
- A red check that is not the task's own is explained first, proven on a clean main, and becomes its own bug. `done --blocked` is not used for it.
- Parts of the gate (`scripts/task.py`, `scripts/team.py`), the agents and the skills need three reviewers and, where `task.py state` names it, the recorded yes of the owner.

## What is not proven

- `parallel.py report` says factor 2.03 for 10 tasks (38.5 hours one after the other, 19.0 as they ran). The hours include nights in which a task only waited (BUG-144 14.7 h, TASK-420 15.2 h), so the factor is too high. There is no run of the same tasks one by one to compare with.
- Bundles: none has been checked yet, so the gain of the bundle is a guess until `parallel.py report` shows its check time against separate tasks.
- The gain of TASK-387 is measured only by `check.py all` before and after on the same machine.

The next measurement that matters: the first bundle (TASK-386 with 387) against the median of separate tasks.
