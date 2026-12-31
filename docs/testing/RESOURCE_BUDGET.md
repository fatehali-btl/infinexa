# Resource budget

2026-12-31. What each kind of work may take of memory and processors on the development computer (24 processors, 32 GB). The numbers live in `scripts/budget.py`;
`tests/test_budget.py` fails when the table below and the code differ, so a limit is only made larger after a measurement is written here first.

## Measured

| Source | Result |
|---|---|
| Free memory when 525 recorded parts of checks began (`.git/infinexa/events.jsonl`, 2026-12-28 to 2026-12-31) | median 7.7 GB, lower tenth 4.6 GB, least 0.8 GB, most 14.9 GB. An earlier reading by the lead: median 5.3 GB, least 0.1 GB |
| Free memory by part, median / least | tests 6.6 / 0.8, browser 8.4 / 1.0, web build 6.8 / 1.5, types 8.0 / 3.0, package 8.3 / 7.2, live n8n 9.7 / 8.9 |
| All processes of this computer, sampled every 5 s during one `check.py all` (6 Python and 6 browser workers; 393 s) | `python` 69 processes, peak 3.05 GB, median 2.22; `node` 15 processes, peak 2.97, median 2.31; `msedge` 48 processes, peak 4.05, median 2.62 (includes the Edge of the person at this computer); `claude` 42 processes, peak 5.44 (the app and three sessions with their agents) |
| One Python worker | median 2.22 GB for 6 workers: 0.37 GB each, with the processes that their tests start |
| One browser worker | node 2.31 and Edge about 2.6 for 6 workers: about 0.8 GB each |
| The owner's own `ng serve` | about 12.8 GB of the 13.9 GB of node seen on 2026-12-29. It is not ours and is never counted or ended |
| n8n | not measured here: a real n8n runs only with `--live` (three workers, 2.4 GB installed). Its limit stays the earlier one: three workers |

## Limits that follow

| Name | GB | What it holds |
|---|---|---|
| `DEVELOPMENT_GB` | 1.5 | A session with the tools of one task. The measured 5.44 GB of `claude` is for three sessions and the app together, so 1.5 is not loosened |
| `PYTHON_WORKER_GB` | 0.5 | One pytest worker (measured 0.37, rounded up) |
| `BROWSER_WORKER_GB` | 1.0 | One Playwright worker with node and Edge (measured 0.8, rounded up) |
| `JOB_GB` | 1.0 | One other part of a check: build, types, style |

How they are used:

- **Development capacity** (`parallel.capacity`): tasks that run at the same time, three at most, one per 4 processors and per 1.5 GB. The memory that a running full check holds
  (`parallel.holding`, written while the lock `heavy` is held) counts as free here. A task is taken and developed while a full check runs, and the check is not squeezed by it.
- **Test capacity** (`check.py`): the free memory is shared out in pairs of one Python and one browser worker (1.5 GB), at most 6 pairs, and at most half of the processors,
  or in Python workers alone (unit, integration) up to 12, or browser workers alone up to 8. `--jobs` or `INFINEXA_JOBS` still sets a number by hand.
- **Review agents** run as sessions of their own under `DEVELOPMENT_GB`: two or three at a time ([rule 47](../engineering/47-models-and-effort.md)).
- **Builds** (`vite`, PyInstaller) run as parts of a check, so they take `JOB_GB`, and the package check runs alone under the lock `heavy`.

What changed against the earlier rule (jobs = free GB, half of them for each side): nothing in the worker counts. They are the smaller of the earlier rule and what the measured numbers allow, and the earlier rule is
always the smaller (it budgets 2 GB for a pair that was measured at 1.2 GB), so `tests/test_budget.py` checks that none is larger. A first version with a reserve of 2 GB gave fewer workers at 5 to 7 GB free
and a full check of 466 and 489 s against 404 s with the earlier rule, so the reserve was taken out again. The measured margin is a reason for a later task to measure more workers on the whole check, not a licence now.
Only a task in work counts more: the memory of a running check is the room of the tests, so it is not taken from the tasks.
