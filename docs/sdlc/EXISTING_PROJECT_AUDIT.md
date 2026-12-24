# Audit of the earlier AutoPilotStudio

Read only, version 0.2, about 24,400 lines in `src` and 52 test modules. Its tests were **not** run by this project; numbers from
its documents are marked "its docs". What users keep or lose is in [FEATURE_PARITY](FEATURE_PARITY.md).

## Structure

`ui → ai → core`, with `system` beside. PySide6, own design system, A2UI 1.0 subset, SQLite, Windows Credential Manager,
LangChain Core and LangGraph for planning, a separate worker process on Windows, PyInstaller.

| Part | Quality | Classification |
|---|---|---|
| Design system, icons, logo | Own drawings, good in both themes | **Reuse** (`ui/toolkit`) |
| A2UI renderer | Strict, small | **Reuse** |
| Reverse merge in a detached worktree | Careful, well tested | **Reuse** (`agent/operations/git.py`) |
| Backup, find, move, tables, script checks | Good | **Refactor** into one catalogue of actions |
| Schedule and folder watch | Good rules for clock changes | **Refactor** |
| Encoding, redaction, process tree, program identity | Good | **Reuse** (`kernel`) |
| Workflow model, store, worker | Tied together, approvals and runs in one place | **Redesign**: engine-independent model, durable ledger, authenticated agent |
| Provider code | Hand-written HTTP for all | **Replace with library** for Claude (`anthropic`), refactor the others |
| Planner | LangGraph with tools and interrupts | **Redesign**: write, check, one correction |
| Business integrations | None | **Replace with n8n** |
| Claude Code in an embedded console | Works, hard to follow for beginners | **Retire**: replaced by the official command line without tools |
| Command step (any program, any arguments) | Broad right | **Retire**: scripts with review cover it |
| Editor with several tabs and splitters | Powerful, crowded | **Redesign**: list and diagram |
| "My tools", saved context, global search | Useful | **Investigate further**: [TASK-108](BACKLOG.md) |

## The eight known concerns

| Concern | In the earlier product | Here |
|---|---|---|
| Unreviewed Claude Code draft discarded | Fixed there: it asks | Drafts are stored with the conversation. The builder asks before leaving |
| Failed notifications disappear | Fixed there | Stay under Activity until seen |
| Startup setting inconsistent | Its docs say fixed | The switch shows what Windows has, tested in the registry |
| Unicode in scripts and tests | Fixed there | Output with any letters, Hindi file names in the package check |
| UI type errors | Its docs say 0, not re-run | 0 errors, 0 warnings, no threshold |
| Temp folder permissions | Fixed there: own work folder | Same, with a tested fallback |
| Taskbar icon | Fixed there | Own identity `AutoPilot.StudioNext.Desktop`, icons read back from the real window |
| Duplicate execution and recovery | Fixed there by a transaction | Unique start keys and a step ledger, tested with a killed process |

## Architecture gaps that led to this product

1. No business integrations, and no boundary at which an engine could be added.
2. One model for editing, approving and running, so an engine could not be exchanged.
3. A worker that is steered through files and the database, without authentication for another caller.
4. Screens that show expert options to everybody.
