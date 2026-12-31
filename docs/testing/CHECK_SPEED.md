# Speed of the checks

2026-12-31, same computer (24 processors, 32 GB), same tests, nothing skipped or weakened. `check.py all` runs the static parts, then the Python tests and the browser tests side by side.

## Before

`check.py all` on `main` (8f4a135): **393 s** (6 min 33 s). Static parts 12 s, Python tests 353 s (1615 tests), browser tests 380 s (110 tests, 6 workers).

| Measured | Result |
|---|---|
| Slowest Python tests (6 workers, alone, 247 s) | `test_the_repository_journey` 45 s, `test_a_schedule_starts_by_itself` 26 s, `test_repositories_that_do_not_answer…` 22 s, the lifecycle tests 7 to 19 s, and 20 tests of `test_task.py` of 6 to 12 s each |
| Why `test_task.py` is slow | One of them, profiled: 151 started Git processes in 8 s, about 30 ms each. This is the gate itself, a file of the gate that TASK-385 changes, so it is left alone |
| The two parts at the same time | Python alone 247 s, together with the browser 353 s: they share the processors, so more workers are not faster |
| Browser tests, seconds of each file, summed | `sizes` 453 (10 tests of 45 s, parallel), `looks` 253, `streaming` 68, `journey` 54, `projects` 40; 1299 s of work in all. Ideal for 6 workers 216 s, measured 304 s: the long files began late, because the projects ran in the order of their names |

## Tried

| Try | Alone, against its own baseline | Kept |
|---|---|---|
| Python tests with `--dist worksteal` | 287 s against 247 s (another run was on the computer) | No |
| Python tests with the whole-process files first | 292 s against 247 s (1630 tests, 15 more) | No |
| Browser: the five slowest files first (`web/playwright.config.ts`) | 291 s against 304 s | Yes |
| Workers by a memory budget with a reserve of 2 GB | `check.py all` 466 and 489 s, against 404 s with the earlier `check.py` on the same 1660 tests | No: the reserve gave fewer workers at 5 to 7 GB free |
| Workers by the budget without a reserve ([RESOURCE_BUDGET](RESOURCE_BUDGET.md)) | the same counts as the earlier rule at every free memory, never larger | Yes, for the record and for the room of tasks, not for speed |

Not measured: repeated start of the application and creation of the browser inside the browser tests (each file starts its server once, by design); building is 2.5 s for the web and 97 s for the package check, which is not part of `all`.

## After

Same computer and the same 1660 tests (1615 of the first row and 45 new ones), other sessions working beside, so the load is not the same in every row. Nothing was skipped or weakened.

| `check.py all` | Seconds |
|---|---|
| Before: main, 1615 tests, a quiet computer | 393 (tests 353, browser 380) |
| Earlier `check.py` with the new browser order, 1660 tests, one run | 404 (tests 393, browser 387) |
| After, the bundle check of this change | 452 (tests 417, browser 441) |

**The checks are not faster.** The one repair that was measured alone, the browser order, gained 13 s of 304, which is inside the difference between runs here (404 and 452 s for nearly the same work). The two real causes are named for the next task
(TASK-451): 151 Git processes of about 30 ms in each gate test (20 tests of 6 to 12 s), and the ten `sizes` tests that need 45 s each.
