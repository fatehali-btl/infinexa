# Handover

2026-12-28. Read [STATUS](STATUS.md) first.

**State.** Version 0.5.0, committed: the change of the name to Infinexa ([ADR-012](../decisions/ADR-012-infinexa.md)). Earlier: The owner approved one local checkpoint of 0.3.0 (`5b6224d`); 0.4.0 is committed locally as `1fc76da`; the redesign (look, then layouts and settings) was committed on 2026-12-28, when the owner asked for a push. `.work/` is scratch and ignored by Git.

**To continue.** `.\dev.ps1 test`, then [NEXT_STEPS](NEXT_STEPS.md). The open question is whether a real model can design good apps ([ADR-011](../decisions/ADR-011-records.md)).

**Worth knowing**

- The folder is `D:\Utilities\Infinexa` since 2026-12-28. `dist/AutoPilotStudioNext` is the old program of 0.4; ask the owner before it is deleted.
- `.work/infinexa` holds the state before the change of the name: `before.bundle` (all of Git), `before.patch`, and the build of 0.4 for `check_install.py --earlier .work/infinexa/legacy/AutoPilotStudioNext`.
- The interface must be built before the server can show it: `.\dev.ps1 build-web`. `test` and `build` do it themselves.
- To look at it with empty data: set `INFINEXA_HOME` to a scratch folder, then `.\dev.ps1 start`. Without it the program uses the real data folder. It returns at once and the program goes on without the terminal; `--quit` with the same variable ends it.
- `SHOTS=<folder>` makes the browser tests write pictures of every page. The pictures can contain names of the computer.
- Somebody works at this computer. Everything runs through `scripts/quiet.py`; its watcher fails a run when a window opens, and says what a message box said.
- Two runs of Playwright at the same time delete each other's files in `.work/e2e`. Run one, or give the second `--output`.
- `check.py unit` and `integration` can run at the same time (80 seconds). `ui` needs 2 to 4 minutes, `package` about 8 minutes.
- Browser tests use the installed Edge. Each file starts its own server and data folder.
- Tests that start processes end them. If a run was interrupted, look for `infinexa` with a test folder and end only those.
- A real n8n 2.49.9 for tests is installed by `.\dev.ps1 services` (about 24 minutes, 2.4 GB). Publishing in n8n is asynchronous. `client.py` waits; do not remove that.
- `.work/builds` holds two real builds of 0.5.0 for `check_install.py --before`: `installed-25f5` (what the owner had installed) and `81931b7`.
- The program is up to three processes: server, agent and guard. Kill only what a test started; `--quit` with its `INFINEXA_HOME` ends all three.
- `check_install.py` found faults that all other tests missed. Run it before you call a build good.
- PyInstaller does not see `win32timezone`, the built interface and the sample extensions by itself. `scripts/package.py` names them.
- `docs/engineering/RULE_INDEX.md`, `CLAUDE.md`, `.claude/rules` and `.cursor/rules` are made by `scripts/rules.py write`. Do not edit them. `SETTINGS_CATALOGUE.md` and `SHORTCUTS.md` are made by `scripts/catalogue.py write`.
