# What to run after a change

`python scripts/task.py check` runs all tests, and by the changed files also n8n, the package and the measured limits (`check.py speed`). What it needs and cannot run it reports as blocked.

`.\dev.ps1 test` always (a few minutes, out of sight; `unit`, `integration` or `ui` for work in between). In addition:

| Changed | Also run |
|---|---|
| `engine/n8n`, `agent/server.py`, `domain/capabilities.py`, version of n8n | `.\dev.ps1 test -Live` |
| Dependencies, `kernel`, `agent/process.py`, `packaging` | `.\dev.ps1 build`, `python scripts/check_install.py` |
| `web` | `.\dev.ps1 screenshots`, and look at the changed pictures |
| `ui` | `python scripts/screenshots.py` and look at the pictures, also at 150 and 200 % |
| `kernel/programs.py`, `kernel/losses.py`, `agent/guard.py`, `agent_client.py`, `server/main.py` | `python scripts/check_lifecycle.py` on a new build |
| `ui/main.py`, icon | `python scripts/check_window.py` |
| `packaging`, before a build is given to somebody | `python scripts/check_install.py --before <copy of the installed build>` |
| Start, database, imports | `python scripts/benchmark.py`, compare with [the baseline](PERFORMANCE_BASELINE.md) |
| A table | A new migration, `test_migrations_keep_data_and_run_as_a_whole` |
