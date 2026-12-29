# Backlog

Source files are below `src/infinexa/`, tests below `tests/`. Tests that ran and their results: [TEST_RESULTS](../testing/TEST_RESULTS.md).
Every finished task was also used in the running program. "Blocker –" means none. States and priorities P0 to P4: [COLLABORATION](../team/COLLABORATION.md#states-of-a-task).

## Finished

| ID | Objective | Depends on | Prio | Accepted when | Status | Source | Tests | Blocker |
|---|---|---|---|---|---|---|---|---|
| TASK-001 | Audit, requirements | – | 1 | Every part of the old product is classified | Verified | – | – | – |
| TASK-002 | Prove n8n | 001 | 1 | Five scenarios run in a real n8n | Verified | `engine/n8n` | `test_n8n_live.py` | – |
| TASK-003 | Foundation, data, migrations | 001 | 1 | Data survives restart and update | Verified | `kernel`, `persistence` | `test_product.py` | – |
| TASK-004 | Workflow model and validation | 003 | 1 | Unknown and dangerous input is refused | Verified | `domain` | `test_domain.py` | – |
| TASK-005 | Local actions and executor | 004 | 1 | No effect without approval, none twice | Verified | `agent` | `test_engine.py` | – |
| TASK-006 | Background process | 005 | 1 | Survives kill, refuses strangers | Verified | `agent/process.py`, `server.py` | `test_process.py` | – |
| TASK-007 | Schedules and files | 005 | 1 | Starts once, handles missed starts and clock changes | Verified | `scheduling` | `test_scheduling.py` | – |
| TASK-008 | Conversations, providers, planner | 004 | 1 | Draft from words, one correction, consent | Testing | `ai`, `app/assistant.py` | `test_ai.py` (simulated servers) | BLOCK-1 |
| TASK-009 | Window and design | 003 | 1 | All pages, both themes, 100 to 200 % | Verified | `ui` | `test_ui.py` | – |
| TASK-010 | Builder with list and diagram | 004, 009 | 1 | Both change the same data | Verified | `ui/pages/builder.py`, `ui/diagram.py`, `domain/editing.py` | `test_editing.py`, `test_ui.py` | – |
| TASK-011 | Review, approval, rejection, activity | 006, 009 | 1 | Exactly the approved version runs | Verified | `app/services.py`, `ui/pages` | `test_ui.py` | – |
| TASK-012 | Business actions through n8n | 002 | 2 | A real account receives one entry | Implemented | `engine/n8n/compiler.py` | `test_n8n_live.py` (simulated sites) | BLOCK-2, BLOCK-3 |
| TASK-013 | Performance | 009 | 2 | Not slower than before, [REQ-201 to 203](NON_FUNCTIONAL_REQUIREMENTS.md) | Verified | – | `scripts/benchmark.py` | – |
| TASK-014 | Package, install, update, go back | all | 1 | Works without Python, data stays | Verified | `packaging`, `scripts` | `scripts/check_install.py` | – |
| TASK-015 | Apps as definitions with generated interface | 004 | 1 | A request that no code names gets an app and runs | Verified | `domain/apps.py`, `ai/composer.py`, `app/studio.py` | `test_apps.py`, `web/e2e/others.spec.ts` | – |
| TASK-016 | Web server, sessions, roles, workspaces | 003 | 1 | Misuse is refused, workspaces are apart | Verified | `server`, `persistence/people.py` | `test_server.py` | – |
| TASK-017 | Web interface | 015, 016 | 1 | The first journey works in a real browser | Verified | `web` | `web/e2e` | – |
| TASK-018 | Extensions | 015 | 1 | Whole life of an extension, bad packages refused | Verified | `extensions`, `agent/operations/declared.py` | `test_extensions.py`, `service.spec.ts` | Real services: BLOCK-2 |
| TASK-019 | Engineering rules with selection and check | – | 1 | A changed file finds its rules, a broken link fails | Verified for Claude Code. The format for Cursor could not be checked | `docs/engineering`, `scripts/rules.py` | `.\dev.ps1 test` | Pages of Cursor were not reachable |
| TASK-020 | Tests and builds that nobody notices | – | 1 | No window, sound, focus or clipboard on the desktop of the person | Verified | `scripts/quiet.py`, `scripts/check.py` | A watcher in every run | Interactive checks: a person |
| TASK-021 | Shell, chat and settings of the directive | 017 | 1 | Panels, history, own keys, model choice, 38 preferences with an effect | Verified | `web` | `workspace`, `chat`, `apps`, `looks` in `web/e2e` | – |
| TASK-022 | Steps edited by hand in the technical view | 015 | 1 | Add, connect, map, try, undo | Verified | `web/src/view/Steps.tsx`, `app/studio.py` | `apps.spec.ts` | – |
| TASK-103 | Keep history for a chosen time | 003 | 1 | Old runs go, start keys stay unique | Verified | `app/services.py` | `test_starts.py` | – |
| TASK-107 | More triggers, condition on found files | 007 | 2 | Same cases as in the earlier product | Verified | `scheduling`, `engine/local.py` | `test_starts.py`, `test_engine.py` | – |
| TASK-202 | Suggestions from repeated work | – | 3 | Only from data of this program, never started by itself | Verified | `app/suggestions.py` | `chat.spec.ts` | – |
| TASK-205 | Personal memory | – | 2 | Never a secret, nothing without being told | Verified with the built-in guide | `app/conversation.py` | `test_starts.py` | Use by a live AI: BLOCK-1 |
| TASK-106 | Find repositories in a folder, choose branches from a list | 010 | 2 | Five repositories are added in one go | Verified | `server/computer.py`, `web/src/view/fields.tsx` | `journey.spec.ts` | – |
| TASK-023 | Apps that keep records: model, rules, approvals, balances, reports, roles, import, changes that keep data | 015 | 1 | Leave, expense, inventory and monitoring apps through the same code | Verified with written definitions; designed once each by Claude Code (leave, expense, inventory) | `domain/data.py`, `app/data.py`, `web/src/view/DataView.tsx` | `test_data.py`, `records.spec.ts`, `.work/live` (not in the suite) | Repeats and the packaged program |
| TASK-206 | Tools of MCP servers as capabilities | 018 | 2 | Each tool has permissions and an approval | Verified against a test server only | `kernel/mcp.py`, `extensions/mcp.py` | `test_mcp.py`, `mcp.spec.ts` | A real server to try |
| TASK-024 | The product is called Infinexa | 014 | 1 | Data, keys, apps, extensions and the way back work from a real 0.4; the earlier name stands only where a list explains it | Verified | [ADR-012](../decisions/ADR-012-infinexa.md), [migration](INFINEXA_MIGRATION.md) | `test_brand.py`, `test_older.py`, `brand.spec.ts`, `check_install.py --earlier` | `scripts/move_project.ps1` |

## Open

| ID | Objective | Depends on | Prio | Accepted when | Status | Source | Blocker |
|---|---|---|---|---|---|---|---|
| TASK-101 | Try live AI: Claude Code, Claude API, Ollama | 008 | 1 | 20 requests in three languages give a sensible draft or question; faults corrected | Blocked | `ai` | BLOCK-1 |
| TASK-102 | Sign the program | 014 | 2 | Windows shows the publisher | Blocked | `scripts/package.py` | Certificate must be bought |
| TASK-104 | Start by email or webhook through n8n | 012 | 2 | One message starts one run | Backlog | `domain/workflow.py`, `engine/n8n` | BLOCK-2 |
| TASK-105 | Google Drive, OneDrive, search before creating a ticket | 012 | 3 | Second mail makes no second ticket | Backlog | `domain/capabilities.py` | BLOCK-2 |
| TASK-108 | Saved scripts made with AI | 101 | 3 | A script never runs without review | Backlog | `ai`, `ui` | Decide if wanted |
| TASK-109 | One real business account from end to end | 012 | 1 | Entry seen in a test project | Blocked | – | BLOCK-2 |
| TASK-110 | Clean Windows 11, screen reader, display at 125 % on a real screen | 014 | 1 | Install and first automation without help | Blocked | – | Test computer |
| TASK-111 | A run waits for a busy folder instead of skipping the step | 005 | 3 | Two runs finish one after the other | Backlog | `agent/executor.py` | – |
| TASK-201 | Desktop window with own icon and sign beside the clock (Tauri) | 017 | 2 | Same pages, own identity in the taskbar | Blocked | `web` | Rust is not installed |
| TASK-203 | Several computers: pairing with a confirmation on both sides | 016 | 2 | A second computer runs a step, and can be removed | Backlog | `server`, `agent` | A second computer for the test |
| TASK-204 | Central server: TLS, PostgreSQL, sign-in of a company | 203 | 2 | Two people on two computers work in one workspace | Backlog | `persistence`, `server` | No PostgreSQL or Docker here |
| TASK-207 | Calculations in extensions with WebAssembly | 018 | 3 | Limits of time and memory hold | Backlog | `extensions` | Decide if wanted |
| TASK-208 | Search for tickets that exist in Jira before creating one | 018 | 2 | Works with a real project | Blocked | `extensions/samples/jira-cloud` | BLOCK-2 |
| TASK-209 | Change longer apps in words: add, move and remove any step | 101 | 1 | Twenty wishes with a live AI | Blocked | `ai/composer.py` | BLOCK-1 |
| TASK-210 | Remove the first window | 017 | 3 | Nobody misses anything in it | Backlog | `ui` | Decision of the owner |

## Defects found and fixed

All are fixed and have a test unless noted.

| ID | Defect |
|---|---|
| BUG-001 | An automation that was rejected went on asking for approval |
| BUG-002 | A refused request could end without an answer when much was sent with it. Windows closes such connections |
| BUG-003 | The packaged program could not read a stored key, so every start after the first failed. Found by the package check |
| BUG-004 | A background process that could not start hung behind a hidden message and was started again and again |
| BUG-005 | A key for n8n was stored although n8n was never used |
| BUG-006 | Python crashed when it tidied up a heading that belonged to no window |
| BUG-007 | The built-in guide ignored "make it every day at 7 PM" as a follow-up |
| BUG-008 | Pages of the window were missing in the package |
| BUG-009 | Slow start, because the database was opened again for each read and libraries were loaded early |
| BUG-010 | The rules for workflows depended on the code of the agent. Found by `test_architecture.py` |
| BUG-011 | “… after my approval” was ignored, and the ticket would have been created without asking |
| BUG-012 | A search for duplicates “in Jira” used only the memory of the app without saying so |
| BUG-013 | Ending the program right after its start left the background process running |
| BUG-014 | An open page kept the server from ending |
| BUG-015 | Starting an app in the first seconds failed, because the background process was still on its way |
| BUG-016 | The page was wider than a phone. The first version of the test did not notice |
| BUG-017 | Two fields of a generated form could have the same name |
| BUG-018 | An update could stop halfway without a program, when Windows still held a copied file |
| BUG-019 | A file that arrived within about a second after approval was taken for an old one and ignored. Found by a browser test that failed once |
| BUG-020 | After switching an automation off and on, files that had arrived in between were all started |
| BUG-021 | Removing the program also removed the entry for signing in of another copy |
| BUG-022 | The choice of the model was often missing in the chat: the checks of all providers took 4.5 seconds and began again at each change |
| BUG-023 | A duplicate of an app lost its group |
| BUG-024 | Error texts of Windows showed doubled backslashes |
| BUG-025 | Fast key presses on the line between two panels were lost |
| BUG-026 | "Copy this folder" and "web address" were not understood |
| BUG-028 | The picture of the steps could stay empty: React Flow hides steps until it has measured them, and the sizes got lost when the page drew itself again. Found by an accessibility test that failed once |
| BUG-030 | A wish with a time in it ("also email me the report every Friday") changed the schedule and dropped the rest in silence. An earlier acceptance run had counted this as a success |
| BUG-031 | Answers of the built-in rules carried the name of the chosen assistant |
| BUG-032 | On a phone the last labels of the navigation were cut off |
| BUG-033 | Two fast key presses on the line between two panels counted as one, although BUG-025 was closed |
| BUG-034 | The built-in guide reported "keep the newest 7 copies" as not possible, although the step for backups has that setting, and named the app after the time |
| BUG-035 | A change was lost when the page was loaded again or closed directly after it |
| BUG-036 | A chat that was read just when an answer ended came back with the old draft and "finished". Found by a test that failed once under load |
| BUG-037 | When a scanner held a file while the installer removed an incomplete copy, a folder without the program was left, and every later installation refused. Found by `check_install.py` once |
| BUG-038 | On a phone the tabs of the technical view made the page wider than the window |
| BUG-039 | The days of a schedule needed two lines beside the drawing of the steps. `sizes.spec.ts` checks it now |
| BUG-040 | When Windows refused for a moment to move the program folder, the installer moved it file by file, stopped halfway, and put the rest inside of the half at the next try. The program then did not start. Older than the change of the name. Found by `check_install.py`, which holds a file during an update now |
| BUG-041 | `dev.ps1` refused its own commands, because only the second parameter had a position. Found by running `move_project.ps1` completely |
| BUG-045 | The program and its background process ended, without a word in the log, with the terminal that had started them. Seen on 2026-12-28 at 07:21:59: the terminal of Claude was closed, which ends all descendants of its shell. The same was done again on purpose with the same result. `test_lifecycle.py`, `check_lifecycle.py` |
| BUG-046 | The server did not start a lost background process again, although DESKTOP_AGENT.md said so; only the first interface did. Schedules waited until somebody pressed “Start it”. `test_lifecycle.py` |
| BUG-047 | The window check forgave WinError 10054 at any time and overlooked errors without a traceback. It forgives only the exact note, only after it closed the browser. `test_program_log.py` |
| BUG-048 | A background process that was lost while the interface was closed did not come back. A guard starts it now ([ADR-013](../decisions/ADR-013-guard.md)). `test_lifecycle.py`, `test_guard.py`, `check_lifecycle.py` |
| BUG-049 | Files of a watched folder started a second run when the background process was lost right after their first one was written down and another file had arrived meanwhile. `test_files_are_handed_over_once…` |
| BUG-050 | A start that was missed more than a day ago was never caught up, so a weekly automation stayed out without a word, although it was set to run once afterwards. `test_a_weekly_start…` |
| BUG-051 | Starting the setup file twice replaced the build to go back to with a copy of the new one. This happened on the computer of the owner. The build before was also deleted before the new one was in place, and an update that failed left a copy behind. `check_install.py` |
| BUG-052 | A process that only looked whether a lock was held could make a background process end that wanted it in the same moment. It tries for a second now |
| BUG-053 | The browser tests left two made-up keys in the store of Windows with every run. They had names of their own, so nobody read them. The tests remove theirs now. Only the tests were wrong |
| BUG-054 | After an update that converts the database, “go back” brought back a build that could not open the data. A copy is made before converting and is put back now. Found before any such build was given to anybody. `test_copies.py`, `check_install.py --before` |
| BUG-055 | A template of an extension with a schedule could not be used: its empty schedule counted as an answer. `test_an_app_becomes_a_template…` |
| BUG-056 | An exported app could hold folders and addresses that stood in a step or a default, although export promises to leave settings out. Same test |
| BUG-043 | Stop had no effect while a provider had not answered at all yet. Found after one failure of `test_stop_ends_an_answer…` in a full run |
| BUG-044 | The setup file ended with OK only, so its user expected the program to open and started the setup again. It asks now, checked by `check_window.py` |
| BUG-042 | Of two quick changes of one setting, the first could win, and two settings changed at the same moment could undo each other. Found by `workspace.spec.ts` once in a full run |
| BUG-027 | Browser tests shared a server with other files, so that settings of one test changed another. Only the tests were wrong |
| BUG-057 | A page whose data could not be read said “Loading” for ever. `Loading` shows the reason and tries again. `moments.spec.ts` |
| BUG-058 | On a phone and tablet, a chat with an app had only a strip for the conversation. `streaming.spec.ts` |
| BUG-059 | An answer that broke off was lost, and after Stop the chat was sometimes blocked until the provider had ended. `test_streaming.py`, `streaming.spec.ts` |
| BUG-060 | Text could be typed only after the server had answered, and nothing showed that a message was sent. `streaming.spec.ts` |
| BUG-061 | A website that did not answer was reported with an error of Python. `moments.spec.ts` |
| BUG-062 | “Skip to content” had no background and lay over the name. Chosen days of the week looked like days that are not chosen. Found by looking at the pictures |
| BUG-063 | Stop was lost when it was pressed while a message was handed over, or in the moment before a new chat had its address. Found once under load. `streaming.spec.ts`, “Stop is never lost…” |
| BUG-064 | In the panel beside a chat, a list of rows hid its last columns and the button that removes a row. Below 430 pixels a row is a small form now. `states.spec.ts` |
| BUG-065 | A new chat was called “New chat” in the list until its answer was complete, and the notice “Checking the assistant” was cut to “Ch” |
| BUG-066 | `check_install.py` without `--before` made an earlier build whose list of files was wrong, and the setup rightly refused it. Only the check was wrong |
| TASK-302 | Done: an app as a step of another one. `test_other_app.py`, `nested.spec.ts`, one test with a real n8n |
| BUG-067 | In the dark theme the name of a table row under the pointer was too weak to read (3 to 1). Links had the same colour. Found by the check of `nested.spec.ts`; `units.test.ts` measures it now for every accent |
| BUG-068 | An approval showed an empty line instead of the text of a notification or question |
| BUG-069 | An app shared with another workspace took along folders that were written into a step instead of asked for. They are asked again now, as in exported files |
| TASK-303 | Done: a step for each found row or file, and reading rows of a spreadsheet. `test_found_rows.py`, `rows.spec.ts`. Not in workflows of n8n, which refuse it in words |
| TASK-305 | Done: a proposed correction for a failed run, as a draft with a comparison. `test_corrections.py`, `corrections.spec.ts`. Not tried with a real model |
| TASK-306 | Done: a person makes a backup and puts it back into an empty data folder. Keys and passwords are not in it, and nothing counts as approved afterwards. `test_backups.py`, `backup.spec.ts` |
| TASK-307 | Done, without a model that summarises: the person's older words are sent in short and the answer says so. Measured before and after in [AI](../architecture/AI_ARCHITECTURE.md). `test_ai.py`, `long.spec.ts`. Not tried with a real model |
| TASK-308 | Done: a record that is added or reaches a state starts an approved app once, also after a crash in between, and its steps can use the values. `test_record_starts.py`, `starts.spec.ts`. Not tried with a real model |
| TASK-314 | Done: a run goes on after its app was corrected. Each step is compared and stays, is done, or stands in the way with a reason. Rows, questions and an app inside follow the same rules, and a new run says what happens twice. `test_recovery.py` (mail, tickets and requests are simulated), `recovery.spec.ts`. A run in n8n cannot go on in the middle |
| TASK-309 | Done: a project as a place of work. One sentence takes its repositories with the branches that the project or Git knows and says which. Next start of each automation, three preferences for its apps, marks for what is gone, its places beside its apps. `test_projects.py`, `place.spec.ts`. Roles: lead, `code-reviewer`, `security-engineer`, `functional-qa`, `visual-qa`; findings and results in [TEST_RESULTS](../testing/TEST_RESULTS.md#task-309-with-the-team) |
| BUG-076 | A step whose rows were taken over handed none of them to the next one, so that one did nothing. `test_recovery.py` |
| BUG-077 | A run that was tried again already could be tried again once more, which did the rest twice. `test_recovery.py` |
| BUG-078 | After an app inside another one was changed, trying again began it from the start and repeated what had worked. `test_recovery.py` |
| TASK-313 | Done: also changed, deleted, one field, a condition that begins to be met and a low balance, with a filter and the values before. Results of an automation become records and start others while nobody has the app open. What meets a condition only between two looks (about a second), or while the program is closed, is not seen. `test_record_starts.py`, `starts.spec.ts`. A Jira issue still needs a sign-in or a call with a key |
| BUG-082 | P1. “Try this step” started programs that the repository names in its own settings, before anybody had approved something, and for an operator too. Such a repository is refused with the reason, and trying needs the right to edit. `test_trying_a_step_starts_no_program_of_the_repository` |
| BUG-083 | P1. A second folder in a request was dropped without a word. It is named as not done now. `test_a_folder_that_was_named_and_not_used_is_said` |
| BUG-084 | P1. The next message changed a branch that the person had named. `test_a_branch_that_a_person_named_stays_with_the_next_message` |
| BUG-085 | “every morning at 8” ran at 9, and “make it 8 am” was not understood. `test_the_hour_that_was_named_counts` |
| BUG-086 | “When a file arrives in A, copy it to B” copied to A. `test_the_folder_that_is_watched_is_not_the_one_to_copy_to` |
| BUG-090 | P1. A preview still ran a program of a repository that was reached through a local remote, Git LFS, a submodule or an extension's Git action. `test_trying_a_step_starts_no_program_of_the_repository` |
| BUG-091 | P1. A password said in a sentence (“my password is …”) was stored and sent to the model. `test_redaction.py`. Messages stored before stay as they are |
| BUG-092 | P2. The draft of a chat kept the words of a message that was edited away. `test_words_said_when_a_draft_was_made_are_gone_with_the_message` |
| BUG-093 | Open, P3. A password on the line below its name is hidden in older messages only, not in the newest 20 |
| BUG-095 | Open, P3. Some ordinary sentences lose words (“Passcode: ask Marta”), and some ways of saying a password still pass (“Winter-77-Elk is the password”) |
| BUG-096 | Open, P4. A preview does not check the branches of a remote that is a folder on this computer, and says so. The run does |
| BUG-097 | P1. The guard of the agents did not run in `claude -p`, and nothing said so: hooks in agent files are skipped there. It is a hook of the project now and was seen to refuse. `test_the_hook_of_the_project_holds_our_agents_and_nobody_else` |
| BUG-094 | Open, P3. After a message was edited, a draft that an earlier answer also made can keep words of the old one |
| BUG-081 | Folder names with words such as “from”, “and” or a comma were read as part of the request. `test_each_repository_that_does_not_fit_gets_its_own_sentence` |
| BUG-080 | P1. Two preferences saved at the same moment: one was lost, also one of another person. All are changed in one transaction now. `test_choices_of_two_people_at_once_are_both_kept` |
| BUG-079 | P1. Looking at the branches of a repository could start a program that its own `.git/config` names, because Git fetched a missing commit by itself. `test_a_look_at_branches_starts_no_program_of_the_repository` |
| BUG-075 | A branch that is typed and not in the list was emptied when the field was left. `starts.spec.ts` |
| BUG-074 | The stand-in for a model in the browser tests ended with an error when a question was stopped before it had arrived, so `streaming.spec.ts` failed once under load. Only the test was wrong |
| BUG-073 | After “End this interface” the page loaded itself again while the server was ending, and a page that ended with an open question stayed hidden from screen readers. `backup.spec.ts` |
| BUG-072 | A change by an assistant designed the whole app anew, so longest times, repeats and labels set by hand were lost. `test_a_change_in_words_touches_only_what_differs` |
| BUG-070 | Trying again took over a step that had been left out because an earlier one failed as if it had worked, so it never ran. `test_trying_again_repeats_only_the_rows_that_failed` |
| BUG-071 | After trying again, an app that keeps records added a second record for each step that had worked the first time |

## Open defects

| ID | Defect | State |
|---|---|---|
| BUG-029 | Once, directly after a build and while other tests ran, the freshly installed program showed a box "Error" and did not start, without a log | Cause not proven. A copy without `python312.dll` or `base_library.zip` shows such a box and writes nothing (reproduced), so an incomplete folder is the likeliest cause. 20 fresh copies under load all started. Since 0.4.0 the build swaps its folder by renaming, and the installer refuses a copy whose files are missing or of the wrong size. A file locked by a virus scanner is not ruled out |

## Workspace evolution

The phases and their state are in the [roadmap](ROADMAP.md). What can be done next without waiting:

| ID | Task | Accepted when |
|---|---|---|
| TASK-319 | The same time format in the words of a schedule and beside them. Focus stays in the choice of the project. The main navigation marks Projects while an app of a project is open. The chosen tab of a project scrolls into view on a phone. Names of apps such as “Reverse merge all repositories main”. A local link to a folder on the network is not recognised as such. Up to eight looks at folders that do not answer can delay the end of the program | Found by `visual-qa`, `functional-qa` and `security-engineer` in TASK-309, P3 and P4 |
| TASK-315 | Done: older words of a long chat are chosen by what is asked, a message can be kept in mind, what was corrected is marked. Roles: `ai-engineer`, `code-reviewer`, `functional-qa`, `security-engineer`, `visual-qa`; findings and numbers in [TEST_RESULTS](../testing/TEST_RESULTS.md#task-315-and-317) |
| TASK-316 | Tested: each point has a test, see [TEST_RESULTS](../testing/TEST_RESULTS.md#task-320-and-321). Open: a live model | Each point has a test or is named as missing |
| TASK-320 | Done: the record that a person chose in its row, and the settings of the open app, in what the assistant beside a page gets. Roles: `code-reviewer`, `security-engineer`, `visual-qa`; findings in [TEST_RESULTS](../testing/TEST_RESULTS.md#task-320-and-321) | Only what the person may see, within the budget of the context; a test |
| TASK-321 | Done: “Show me what changed” for an app, a run or a draft. Roles and findings as for TASK-320 | Computed from the stored versions, not written by a model |
| TASK-322 | Memory, entries of a project and details of a run go to a provider without `redaction.clean`; only settings and records are cleaned. `clean` misses labels such as “Password (admin):” and “Secret value:” | Found by `security-engineer` in TASK-320, P3. New rules need examples of ordinary sentences that stay |
| TASK-323 | On a phone the actions of a table of records are beyond the right edge, without a hint. Two symbols stand for the assistant (`Sparkle`, `BotSparkle`). “What it knows here” is not there before the first message of a chat. A change of a label or description is not named in a comparison | Found by `visual-qa`, `code-reviewer` and the lead in TASK-320, P3 |
| TASK-317 | Done: a password for a backup, a look before putting back, damaged and cut files, kept backups. Roles: `database-engineer`, `security-engineer`, `code-reviewer`, `functional-qa`, `visual-qa`; results in [TEST_RESULTS](../testing/TEST_RESULTS.md#task-315-and-317) |
| TASK-318 | What each engine can do, in one table that the planner reads, and rows in n8n | A test compares the table with the engines. Nothing changes the engine by itself |
| TASK-310 | Related chats | Found without AI, and never one that the person may not see |
| TASK-311 | Files in records | Limits on size and kind, in the backup as well, gone with the record |
| TASK-312 | An MCP server with a sign-in | The key is in the vault, tried against a real server of our own |
