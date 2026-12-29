# Data

`%LOCALAPPDATA%\Infinexa` (or `INFINEXA_HOME`): `infinexa.sqlite`, `logs/`, `work/`, `agent.json`, `web.json`, `extensions/`, lock files.
Nothing is shared with AutoPilotStudio.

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
| `run_rows` | The same for each row or file of a step that runs for several. All are written before the first one is done |
| `watching` | Until when schedules and files were handled |
| `engine_links` | The workflow in n8n |
| `conversations`, `messages` | Chats with their draft |
| `projects`, `project_members`, `project_items`, `project_events` | [Projects](../decisions/ADR-014-projects.md), their people, resources and history. `apps` and `conversations` have a project or none |
| `memories` | What the assistant was told to remember, for a person, workspace, project, app or chat, with a switch and an end |
| `settings`, `audit` | Settings, also the [preferences](../sdlc/SETTINGS_CATALOGUE.md) of people and workspaces, and what was approved, rejected, withdrawn, paused, stopped |

- WAL mode with full synchronisation. The server reads while the agent writes. Each process keeps one idle connection open, which makes small reads several times faster.
- Migrations run once, all or nothing, after a copy of the data was made in `backups`. A database of a newer version is refused with an explanation.
- A run ends as Completed, Needs attention, Cancelled or **Unknown**. Unknown is never repeated by itself.
- Secrets are in the Windows Credential Manager under `Infinexa/<profile>/`. In a folder whose data were taken over, a key that is not there is read under `AutoPilotStudioNext/<profile>/`.
- History grows without limit so far ([TASK-103](../sdlc/BACKLOG.md)).

## A backup by a person

With a password the file is encrypted (`persistence/sealed.py`): AES-256-GCM of the OpenSSL that Python brings along, in parts of 1 MiB with their number and an end mark, and a key from scrypt. The unencrypted form is
never written to the disk for that. Nobody can open it without the password. A few backups can stay in `backups/made`; how many is a preference, and only files that the program made there itself and has not seen changed are deleted.

`persistence/backups.py`. The file is a zip with `about.json`, `data.sqlite` and the descriptions of extensions. Passwords, addresses of services and what belongs to one computer are taken out, and the
copy is written anew so that nothing deleted stays in it. Keys are in the vault and never in the data. The file is not encrypted.

1. Only an empty data folder takes one. Only the owner of the computer makes one or puts one back.
2. The file is read at once: known names, sizes, checksum, integrity. Its rows go into a database that our own migrations made, so triggers and views of the file have no effect. The result waits in `restore/`.
3. Approvals are withdrawn, automations and extensions are off, links to n8n are gone, open runs end as Unknown.
4. After the person agreed, the interface ends. The next start ends the background process, checks again that the folder is empty, keeps a copy in `backups/` and puts everything back in one transaction.
   When that does not work, nothing changed and the page says why. When it breaks off, the next start does it again.

## Data of the earlier name

`persistence/older.py` runs before server, agent or window opens the data, and acts only when there is no `infinexa.sqlite` yet and a `studio-next.sqlite` exists.

1. One start at a time (`moving.lock`). The others wait.
2. "Pause all" is set in the earlier data. The earlier server and agent are asked to end; their locks are held until the move is done.
   An automation that is running, an open window or a program that does not end stops the move, and the earlier data are resumed.
3. The database is copied with the backup function of SQLite into `moving/` and checked: integrity, relations, and number and content of the rows of every table.
4. A second copy goes to `backups/`, extensions are copied and compared, `taken-over.json` says what came from where.
5. The checked database is renamed to `infinexa.sqlite`. Only this makes it count. Whatever breaks off before is done again by the next start.

The earlier folder stays complete, with its automations paused, so that nothing starts twice. A folder chosen with `AUTOPILOT_NEXT_HOME` is still used and is converted in place.
