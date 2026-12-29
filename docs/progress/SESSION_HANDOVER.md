# Handover

2026-12-29. Read [STATUS](STATUS.md) first.

**State.** Everything is on `main` and pushed. The owner allowed on 2026-12-28 that finished and tested work is committed and pushed without asking again. Since `18c727d` (0.5.0): the workspace evolution, phases 1 to 5, a part of 8, and 10 of the [roadmap](../sdlc/ROADMAP.md).
The live conversation and the pictures of every change ([sprint](../sdlc/CURRENT_SPRINT.md)). Projects, scoped memory, the assistant beside every page, finding what is there, own templates, unknown results, the way back for data. All checks passed, see [TEST_RESULTS](../testing/TEST_RESULTS.md#workspace-evolution-2026-12-28).
`dist` holds the checked build `28c156e73935`, which is older than TASK-302, 303, 305, 306, 307, 308, 309, 313, 314, 315 and 317. The owner's computer still has `5de145be0521`; a copy is in `.work/builds`.

**To continue.** `git status`, then the two points of TASK-316 to verify, TASK-320 and 321 in the [backlog](../sdlc/BACKLOG.md). Migration 6 is in the build in `dist`, so it stays. Migrations 7 and 8 may be changed until a build with them is given to somebody. The open question is whether a real model can design good apps ([ADR-011](../decisions/ADR-011-records.md)).

**Worth knowing**

- Agents run with the model of their role, two or three at a time ([rule](../engineering/47-models-and-effort.md)). `python scripts/usage.py` measures what a session used. The weekly limit of the subscription was at 83 % on 2026-12-29, after TASK-317 was pushed (`1b9aed3`).
- Still waiting for a yes of the owner: one start of `claude -p` (subscription, Haiku) that shows whether the agents are found by name and the guard refuses. The command of the first try lacked `--` before the prompt.

- Work goes through [the team](../team/COLLABORATION.md). A session finds the agents by name only when `.claude/agents` was there at its start. Try that first and write the result into [TEST_RESULTS](../testing/TEST_RESULTS.md#task-309-with-the-team).
- The folder is `D:\Utilities\Infinexa` since 2026-12-28. `dist/AutoPilotStudioNext` is the old program of 0.4; ask the owner before it is deleted.
- `.work/infinexa` holds the state before the change of the name: `before.bundle` (all of Git), `before.patch`, and the build of 0.4 for `check_install.py --earlier .work/infinexa/legacy/AutoPilotStudioNext`.
- The interface must be built before the server can show it: `.\dev.ps1 build-web`. `test` and `build` do it themselves.
- To look at it with empty data: set `INFINEXA_HOME` to a scratch folder, then `.\dev.ps1 start`. Without it the program uses the real data folder. It returns at once and the program goes on without the terminal; `--quit` with the same variable ends it.
- `.\dev.ps1 screenshots` makes the pictures ([46](../engineering/46-visual-review.md)). For that the tests use `C:\Users\Public\Example`, because no picture may show a name. It is removed afterwards.
- `INFINEXA_PROGRAM=<exe>` lets the browser tests use the built program: `streaming` and `measure` were run this way.
- Somebody works at this computer. Everything runs through `scripts/quiet.py`; its watcher fails a run when a window opens, and says what a message box said.
- Two runs of Playwright at the same time delete each other's files in `.work/e2e`. Run one, or give the second `--output`.
- `check.py unit` and `integration` can run at the same time (80 seconds). `ui` needs 2 to 4 minutes, `package` about 8 minutes.
- Browser tests use the installed Edge. Each file starts its own server and data folder.
- Tests that start processes end them. If a run was interrupted, look for `infinexa` with a test folder and end only those.
- A real n8n 2.49.9 for tests is installed by `.\dev.ps1 services` (about 24 minutes, 2.4 GB). Publishing in n8n is asynchronous. `client.py` waits; do not remove that.
- Do not run the tests while a package is being checked. Both start many processes.
- `check_install.py` opens the data of the build before as that build knows them. With today's code it would convert them under the running program.
- `.work/builds` holds real builds of 0.5.0, also `5de145be0521` for `check_install.py --before`: `installed-25f5` (what the owner had installed) and `81931b7`.
- The program is up to three processes: server, agent and guard. Kill only what a test started; `--quit` with its `INFINEXA_HOME` ends all three.
- `check_install.py` found faults that all other tests missed. Run it before you call a build good.
- PyInstaller does not see `win32timezone`, the built interface and the sample extensions by itself. `scripts/package.py` names them.
- `docs/engineering/RULE_INDEX.md`, `CLAUDE.md`, `.claude/rules` and `.cursor/rules` are made by `scripts/rules.py write`. Do not edit them. `SETTINGS_CATALOGUE.md` and `SHORTCUTS.md` are made by `scripts/catalogue.py write`.
