# From AutoPilot Studio Next to Infinexa

2026-12-28. Why and how: [ADR-012](../decisions/ADR-012-infinexa.md). Evidence: [TEST_RESULTS](../testing/TEST_RESULTS.md).

## State before

| | |
|---|---|
| Git | Branch `main`, `f489f11`, four commits, `origin` = `https://github.com/fatehali-btl/infinexa.git`. Changed and not committed: `BACKLOG.md`, `sizes.spec.ts`, `fields.tsx` (the days on one line) |
| Build | 0.4.0, sha256 `489c3736636ef747a140f1fc59e2fa06e6004ae55226195c24d025f8664b433a` |
| In use | The program from `dist/AutoPilotStudioNext`, and an editor on the folder |
| Data of the owner | One database, version 5, intact. One person, four settings, nothing else. No keys in the vault, no start at sign-in, not installed |
| Kept | `.work/infinexa`: `before.bundle`, `before.patch`, the build of 0.4 |

## Checklist

| Part | Kind | Earlier | Now | The earlier one still works |
|---|---|---|---|---|
| Python package, distribution | Package | `autopilot_next`, `autopilot-studio-next` | `infinexa` | Not needed |
| Interface | Package | `autopilot-studio-next-web` | `infinexa-web` | Not needed |
| Titles, texts, sign-in, About, notifications, reports | Visible | AutoPilot Studio (Next) | From `brand.json` | – |
| Program, installer | Identity | `AutoPilotStudioNext.exe` | `Infinexa.exe`, `Infinexa-Setup.exe` | Updated, and the way back is kept |
| Taskbar, start menu, sign-in entry, Installed apps | Windows | `AutoPilot.StudioNext.Desktop` … | `Infinexa.Desktop` … | Start menu and sign-in entry are replaced |
| Data folder, database | Path | `AutoPilotStudioNext\studio-next.sqlite` | `Infinexa\infinexa.sqlite` | Taken over once |
| Keys | Vault | `AutoPilotStudioNext/…` | `Infinexa/…` | Read when missing |
| `AUTOPILOT_NEXT_HOME` | Environment | | `INFINEXA_HOME` | Yes |
| `AUTOPILOT_NEXT_QUIET`, `_JOBS` | Environment, development only | | `INFINEXA_…` | No |
| Header of agent and hooks | Contract | `X-AutoPilot-Token` | `X-Infinexa-Token` | Yes |
| Header of our own page | Internal | `X-AutoPilot` | `X-Infinexa` | Not needed, page and server come together |
| Credentials in n8n | Contract | AutoPilot Studio Next gateway | Infinexa gateway | Yes, existing ones keep name and header |
| Webhook paths in n8n | Contract | `autopilot-…` | `infinexa-…` for new ones | Yes, the path is stored |
| Format of apps, app files, extensions | Contract | `autopilot-…/1` | `infinexa-…/1` | Yes |
| Marker in finished backups | Contract | `.autopilot-backup.json` | `.infinexa-backup.json` | Yes, or old copies would never be cleared |
| Ids `autopilot.git-insights`, `.jira-cloud`, `.table-tools` | Contract | | Unchanged | Saved apps contain them |
| Tables, ids, preferences, API routes, session cookie | Internal | | Unchanged | They never contained the name |
| Folder of the project | Path | `D:\Utilities\AutoPilotStudioNext` | `D:\Utilities\Infinexa` | Done on 2026-12-28 with `scripts/move_project.ps1` |
| Publisher, website, support | Visible | – | Empty until the owner names them | – |

## What still contains the earlier name

`tests/test_brand.py` holds the list with a reason for each file, and fails for any other. In short: `kernel/legacy.py` and `persistence/older.py`, the readers of
the earlier formats, three ids of extensions, the installer for the update, tests, and documents that tell what happened.
`D:\Utilities\AutoPilotStudio` is another product and is named only to keep away from it.

## The 25 required cases

| Case | Where it is tried |
|---|---|
| 1 New installation | `check_install.py`, `test_a_new_computer_starts_empty` |
| 2 to 7 Update from 0.4 with database, settings, chats, apps, automations | `check_install.py --earlier`: the real program of 0.4 is used, then updated, and everything is compared through the interface of both. `test_everything_is_there_afterwards…` compares every row |
| 8 Schedules | The same, and `test_only_one_of_the_two_programs_plans` |
| 9 Keys | `test_keys_of_the_earlier_name…`, with a stand-in for the vault of Windows |
| 10 Extensions | `test_extensions_of_the_earlier_format_keep_their_approvals`, `test_files_of_the_earlier_formats_are_read` |
| 11 Interruption | `test_an_attempt_that_breaks_off…` at every step, `test_a_process_that_ends_in_the_middle…` with a killed process |
| 12, 13 Repeated start, taken over once | `test_it_happens_once`, `test_data_that_are_there_already_are_never_replaced`, `test_several_starts_at_the_same_time…` |
| 14, 15 One worker, one execution | `test_only_one_process_looks_after_a_folder`, `test_the_earlier_program_is_asked_to_end…`, `test_starts.py` |
| 16 to 18 Way back, update by the installer, removal | `check_install.py` |
| 19, 20 Other path, spaces, other letters | `check_install.py` (`Program files ü`, `Local ü`). `move_project.ps1` was tried on a clone in such a folder |
| 21 Browser title and icon | `brand.spec.ts`; `sizes.spec.ts` looks for the earlier name on every page |
| 22 Details of the program file | `scripts/package.py` writes them, read back with PowerShell |
| 23 AI providers | Settings: `--earlier`. Connections: `test_ai.py` with simulated models |
| 24 Automations without internet | `test_engine.py`, `journey.spec.ts` with the built-in guide |
| 25 Web and window | `web/e2e`, `check_window.py` on a desktop that nobody sees |
