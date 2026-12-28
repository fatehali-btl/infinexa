# Status, 2026-12-28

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
| Assistant | Verified with the built-in guide. Claude Code (subscription) used once per scenario for leave, expense and inventory: see TEST_RESULTS. **Live AI not repeated** |
| Business services | A real n8n runs them. **Real accounts Blocked** |
| Package | Verified: installs, updates, goes back, removes, also from a real build of 0.4 with data in it. Not signed |
| Folder of the project | `D:\Utilities\Infinexa`, renamed by the owner on 2026-12-28 with `scripts/move_project.ps1` |
| Triggers, memory, suggestions, steps by hand | Verified |
| Several computers, central server, PostgreSQL | Planned |
| Focus, taskbar, real notifications, screen reader | [Pending](../testing/INTERACTIVE.md), needs a person |
| Own desktop window (Tauri) | Blocked. A window of Edge or Chrome is used |
| Tests | [TEST_RESULTS](../testing/TEST_RESULTS.md) |
| Known defects | One open, seen once: BUG-029 in the [backlog](../sdlc/BACKLOG.md#open-defects) |
| Git | Local commits 0.3.0 (`5b6224d`) and 0.4.0 (`1fc76da`). Then the new layouts (`f489f11`), pushed to `infinexa` by the owner. Then the change of the name to Infinexa (0.5.0) |

What is missing for a release: [BLOCKERS](BLOCKERS.md) and the [backlog](../sdlc/BACKLOG.md). All gaps: [GAP_MATRIX](../sdlc/GAP_MATRIX.md). Next: [NEXT_STEPS](NEXT_STEPS.md).
