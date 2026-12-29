# Status, 2026-12-29

Infinexa 0.5.0 (up to 0.4 AutoPilot Studio Next) works on this Windows 11 computer. **Ready for a trial by its owner, not for general release.**

Verified: used for real by a test or by hand. Tested: passed against simulated services only.

| | State |
|---|---|
| Web interface, generated apps, search, shortcuts, settings | Verified in Edge |
| First journey with five repositories, monitoring, Excel, backup, applications, an unplanned combination | Verified |
| Local actions, schedules, files that arrive, approvals, recovery, retry | Verified |
| Apps that keep records | Verified with written definitions. Design by AI Tested with a simulated model only |
| Extensions | Verified on this computer. Outside services Tested |
| MCP servers | Tested against a test server |
| Workspaces and roles | Verified on one computer |
| Assistant | Verified with the built-in guide. Claude Code (subscription) used once per scenario for leave, expense and inventory: see TEST_RESULTS. With the new instructions three messages were tried, all three as wanted |
| Live conversation | Verified in Edge, in the built program with a simulated model, and once with Claude Code. Claude API, OpenAI and Ollama Tested only |
| Business services | A real n8n runs them. **Real accounts Blocked** |
| Package | Verified: installs, updates, goes back, removes, also from a real build of 0.4 with data in it. Not signed |
| Folder of the project | `D:\Utilities\Infinexa`, renamed by the owner on 2026-12-28 with `scripts/move_project.ps1` |
| Projects, memory by place, assistant beside pages, own templates, unknown results | Verified with the built-in guide. Live AI not tried with them |
| A project as a place of work: one sentence takes its repositories and branches | Verified with the built-in guide and real Git |
| Memory of long chats, pin a message, hiding of passwords | Tested with a simulated model |
| Backup with a password, kept backups | Verified on this computer |
| Triggers, suggestions, steps by hand | Verified |
| Several computers, central server, PostgreSQL | Planned |
| Focus, taskbar, real notifications, screen reader | [Pending](../testing/INTERACTIVE.md), needs a person |
| Own desktop window (Tauri) | Blocked. A window of Edge or Chrome is used |
| Tests | [TEST_RESULTS](../testing/TEST_RESULTS.md) |
| Known defects | One open, seen once: BUG-029 in the [backlog](../sdlc/BACKLOG.md#open-defects) |
| Git | Everything is on `main` and pushed |

What is missing for a release: [BLOCKERS](BLOCKERS.md) and the [backlog](../sdlc/BACKLOG.md). All gaps: [GAP_MATRIX](../sdlc/GAP_MATRIX.md). Next: [NEXT_STEPS](NEXT_STEPS.md).
