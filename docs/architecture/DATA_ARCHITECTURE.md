# Data

`%LOCALAPPDATA%\AutoPilotStudioNext` (or `AUTOPILOT_NEXT_HOME`): `studio-next.sqlite`, `logs/`, `work/`, `agent.json`, `web.json`, `extensions/`, lock files.
Nothing is shared with the earlier product.

| Table | Holds |
|---|---|
| `workflows`, `versions` | Name, owner, every version as canonical JSON with a fingerprint of its behaviour, rejected version |
| `approvals` | Version, behaviour, what programs, folders and Git addresses it was bound to |
| `apps`, `app_versions` | Apps of a workspace, every version with definition and settings, and the workflow made from it |
| `extensions` | Installed version, checksum, accepted permissions, earlier versions |
| `users`, `workspaces`, `members` | People, workspaces, roles. Passwords only as scrypt |
| `decisions`, `notices` | Questions that a run waits for, and messages to people |
| `remembered` | Fingerprints of what an app has handled, to find duplicates |
| `runs` | One row for each start. `start_key` is unique for good: a schedule time or a set of files cannot start twice |
| `run_steps` | The ledger: written before a step acts and after it ended, with the data that charts and later steps use |
| `watching` | Until when schedules and files were handled |
| `engine_links` | The workflow in n8n |
| `conversations`, `messages` | Chats with their draft |
| `settings`, `audit` | Settings, also the [preferences](../sdlc/SETTINGS_CATALOGUE.md) of people and workspaces, and what was approved, rejected, withdrawn, paused, stopped |

- WAL mode with full synchronisation. The server reads while the agent writes. Each process keeps one idle connection open, which makes small reads several times faster.
- Migrations run once, all or nothing. A database of a newer version is refused with an explanation.
- A run ends as Completed, Needs attention, Cancelled or **Unknown**. Unknown is never repeated by itself.
- Secrets are in the Windows Credential Manager under `AutoPilotStudioNext/<profile>/`.
- History grows without limit so far ([TASK-103](../sdlc/BACKLOG.md)).
