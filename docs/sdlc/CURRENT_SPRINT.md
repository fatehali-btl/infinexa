# Current sprint

**Sprint 5, workspace evolution (0.6).** Order and state of all phases: [ROADMAP](ROADMAP.md).

| Work | State |
|---|---|
| Phase 1, preview apart from execution | Verified |
| Phase 2, projects | Verified |
| Phase 3, context and memory | In progress. All places have an interface |
| Phase 4, one description of capabilities, finding what is there | Verified for built-in ones |
| Phase 5, the assistant beside every page | In progress, live AI not tried with it |
| Phase 10, unknown results | Verified |
| Phase 8, own templates | Verified |
| **Conversation that is really live** (priority of the owner) | Verified, also in the built program and once with Claude Code |
| Pictures of every change, gallery | Verified |
| Phase 8, an app as a step of another one (TASK-302) | Verified |
| Phase 8, a step for each found row (TASK-303) | Verified |
| A proposed correction for a failed run (TASK-305) | Verified, with a simulated model |
| Backup and restore by a person (TASK-306) | Verified |
| Older words of a long chat (TASK-307) | Verified, with a simulated model |
| An app started by a record, seven kinds of events (TASK-308, 313) | Verified |
| Going on after a correction, without doing anything twice (TASK-314) | Verified on this computer, with simulated services |
| A project as a place of work (TASK-309) | Verified with the built-in guide and real Git |
| Memory of long chats (TASK-315) | Verified with a simulated model |
| Backups with a password and kept backups (TASK-317) | Verified on this computer |
| The chosen record, the settings and what changed, for the assistant beside a page (TASK-316, 320, 321) | Verified with the built-in guide, Tested with a simulated model |
| The team of 20 roles as real agents ([ADR-015](../decisions/ADR-015-team.md)) | Used for TASK-309. Called by name with `claude -p`, and the guard refused |
| A gate that opens without a person ([ADR-016](../decisions/ADR-016-gates.md)) | Tested in `test_task.py`. No real task has gone through it yet |
| Next | `python scripts/task.py next`, from the [backlog](BACKLOG.md) |

Sprints 1 to 4 (0.1 to 0.5) are finished, except what waits for a person: TASK-101, 109, 110, 208 and 209 in the [blockers](../progress/BLOCKERS.md).
