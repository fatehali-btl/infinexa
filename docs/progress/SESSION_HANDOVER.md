# Handover

2026-12-29. Read [STATUS](STATUS.md) first.

**State.** `python scripts/task.py next` says where Git stands, which task is in work and what comes next. No document repeats it. The owner allowed on 2026-12-28 that finished and tested work is
committed and pushed without asking again. The skill `work` goes through the [backlog](../sdlc/BACKLOG.md).

`dist` holds the checked build `28c156e73935`, which is older than migrations 7 and 8. The owner's computer still has `5de145be0521`; a copy is in `.work/builds`. Migration 6 is in the build in `dist`, so it
stays. Migrations 7 and 8 may be changed until a build with them is given to somebody. The open question is whether a real model can design good apps ([ADR-011](../decisions/ADR-011-records.md)).

**TASK-408 (gate protections for the developer kit, [ADR-019](../decisions/ADR-019-developer-kit.md)):** gate and kit files need code-reviewer, functional-qa and security-engineer, also by the tables of the merge base; a weakened table, a wider `RECORDS`, or a change of `AGENTS.md`, agents, skills, roles or settings is refused until the lead records the owner's yes (`task.py yes <ID> <key> <reason>`, the key is named by `state`); gate files never count as records. The guard fails closed for import and load errors. Open: a syntax error in `team.py` still gives exit 1 (TASK-415, needs the owner's yes for `.claude/settings.json`), and the smaller gaps in TASK-416.

**BUG-120:** the MCP and live n8n test fixtures now have compatible handler signatures, explicit server types and checks before optional values are used. Workflow owners use the enum, and the MCP log callback accepts objects. Both test files are included in the routine pyright check, with the scripts import path. The 33 reported errors were reproduced before the repair; pyright now reports none. Current checks and reviews are in `python scripts/task.py state` and [TEST_RESULTS](../testing/TEST_RESULTS.md). TASK-318 was already committed before this session.

**TASK-411 (local model setup):** `Ollama.setup()` in `ai/providers.py` gives one of four states; `GET /api/local-model` returns it; `web/src/local/LocalModel.tsx` shows it inside the Ollama card of Settings > Assistant. It looks and downloads nothing: the person follows the links. 'Installed' means `ollama` on the search path or `%LOCALAPPDATA%\Programs\Ollama\ollama.exe`. Next: TASK-412 (model check), TASK-413 (order of choice), TASK-417 (window setting).

**Parallel work** ([rule](../engineering/48-parallel-work.md)). `python scripts/parallel.py board` says which tasks are in work in which folder. To go on with one, start a session in that folder. The main checkout leads and integrates.

**Worth knowing**

- Agents run with the model of their role, two or three at a time ([rule](../engineering/47-models-and-effort.md)). `python scripts/usage.py` measures what a session used, and shows a model that is not the one of the role.

- Work goes through [the team](../team/COLLABORATION.md). A session finds the roles by name when its folder is `D:\Utilities\Infinexa`. One that began in the folder above finds them from the next turn after it moved here (tried on 2026-12-29).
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
