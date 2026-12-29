# Backlog

What is still to be done, and nothing else. The first line that is open is the next one. `scripts/task.py` adds, marks and removes lines; a finished task leaves this list and
lives on in its tests, the [changelog](../progress/CHANGELOG.md) and Git. Everything finished up to 2026-12-29: `git show cedc699:docs/sdlc/BACKLOG.md`.

Kinds: feature, change, fault, ui, upkeep. Priorities P0 to P4: [COLLABORATION](../team/COLLABORATION.md#states-of-a-task). BLOCK numbers: [BLOCKERS](../progress/BLOCKERS.md).

Next free numbers: TASK-331, BUG-100 <!-- next -->

| ID | Kind | Prio | What | Accepted when | State |
|---|---|---|---|---|---|
| TASK-318 | change | P2 | What each engine can do, in one table that the planner reads, and rows in n8n | A test compares the table with the engines. Nothing changes the engine by itself | Open |
| TASK-310 | feature | P2 | Related chats | Found without AI, and never one that the person may not see | Open |
| TASK-311 | feature | P2 | Files in records | Limits on size and kind, in the backup as well, gone with the record | Open |
| BUG-029 | fault | P2 | Once, directly after a build and while other tests ran, the freshly installed program showed a box “Error” and did not start, without a log. An incomplete folder is the likeliest cause; the installer refuses one since 0.4.0. 20 fresh copies under load all started | The cause is proven and has a test | Blocked: seen once, waits for a second time |
| TASK-101 | upkeep | P2 | Try live AI: more requests with Claude Code, then Claude API and Ollama, and what was finished without a live model (TASK-316) | 20 requests in three languages give a sensible draft or question; faults corrected | Blocked: BLOCK-1 |
| TASK-209 | feature | P2 | Change longer apps in words: add, move and remove any step (`ai/composer.py`) | Twenty wishes with a live AI | Blocked: BLOCK-1 |
| TASK-109 | upkeep | P2 | One real business account from end to end | Entry seen in a test project | Blocked: BLOCK-2 |
| TASK-110 | upkeep | P2 | Clean Windows 11, screen reader, display at 125 % on a real screen | Install and first automation without help | Blocked: BLOCK-4 |
| TASK-102 | upkeep | P2 | Sign the program (`scripts/package.py`) | Windows shows the publisher | Blocked: BLOCK-4 |
| TASK-104 | feature | P2 | Start by email or webhook through n8n | One message starts one run | Blocked: BLOCK-2 |
| TASK-208 | feature | P2 | Search for tickets that exist in Jira before creating one (`extensions/samples/jira-cloud`) | Works with a real project | Blocked: BLOCK-2 |
| TASK-201 | feature | P2 | Desktop window with own icon and sign beside the clock (Tauri) | Same pages, own identity in the taskbar | Blocked: BLOCK-5 |
| TASK-203 | feature | P2 | Several computers: pairing with a confirmation on both sides | A second computer runs a step, and can be removed | Blocked: BLOCK-6 |
| TASK-204 | feature | P2 | Central server: TLS, PostgreSQL, sign-in of a company. After TASK-203 | Two people on two computers work in one workspace | Blocked: BLOCK-6 |
| TASK-322 | fault | P3 | Memory, entries of a project and details of a run go to a provider without `redaction.clean`; only settings and records are cleaned. `clean` misses labels such as “Password (admin):” and “Secret value:” | A test for each place and label, and examples of ordinary sentences that stay | Open |
| BUG-095 | fault | P3 | Some ordinary sentences lose words (“Passcode: ask Marta”), and some ways of saying a password still pass (“Winter-77-Elk is the password”) | A test for both kinds. Do it with TASK-322 | Open |
| BUG-093 | fault | P3 | A password on the line below its name is hidden in older messages only, not in the newest 20 | A test with a new message. Do it with TASK-322 | Open |
| BUG-094 | fault | P3 | After a message was edited, a draft that an earlier answer also made can keep words of the old one | A test that failed before | Open |
| TASK-319 | ui | P3 | The same time format in the words of a schedule and beside them. Focus stays in the choice of the project. The main navigation marks Projects while an app of a project is open. The chosen tab of a project scrolls into view on a phone. Names of apps such as “Reverse merge all repositories main”. A local link to a folder on the network is not recognised as such. Up to eight looks at folders that do not answer can delay the end of the program | Each point has a test or a picture | Open |
| TASK-323 | ui | P3 | On a phone the actions of a table of records are beyond the right edge, without a hint. Two symbols stand for the assistant (`Sparkle`, `BotSparkle`). “What it knows here” is not there before the first message of a chat. A change of a label or description is not named in a comparison | Each point has a test or a picture | Open |
| TASK-312 | feature | P3 | An MCP server with a sign-in | The key is in the vault, tried against a real server of our own | Open |
| TASK-324 | upkeep | P3 | Shorten TEST_RESULTS, CHANGELOG, STATUS, SESSION_HANDOVER and INFINEXA_MIGRATION to what is true now, as the rule for documents says | Each number is of the last run. No link is broken. What is still open is in the backlog | Open |
| TASK-111 | change | P3 | A run waits for a busy folder instead of skipping the step (`agent/executor.py`) | Two runs finish one after the other | Open |
| TASK-105 | feature | P3 | Google Drive, OneDrive, search before creating a ticket (`domain/capabilities.py`) | Second mail makes no second ticket | Blocked: BLOCK-2 |
| TASK-108 | feature | P3 | Saved scripts made with AI | A script never runs without review | Blocked: the owner decides if it is wanted |
| TASK-207 | feature | P3 | Calculations in extensions with WebAssembly | Limits of time and memory hold | Blocked: the owner decides if it is wanted |
| TASK-210 | upkeep | P3 | Remove the first window (`ui`) | Nobody misses anything in it | Blocked: the owner decides |
| BUG-099 | fault | P3 | The cleaning does not see that a program uses a `.node` file, so a part of its folder can go (`scripts/clean.py`) | A test with a loaded library of that name: the folder stays whole | Open |
| TASK-327 | ui | P3 | Results of the search in groups with symbols, as in VS Code and Microsoft Teams (web/src/pages/Palette.tsx) | Commands, apps, chats and places have a heading and a symbol, and keys still work | Open |
| BUG-096 | fault | P4 | A preview does not check the branches of a remote that is a folder on this computer, and says so. The run does | A test, without starting a program of the repository | Open |
| TASK-328 | ui | P4 | One row for a setting everywhere: label left, control right (Devices, Project settings) | The row of the settings is used on both pages | Open |
| TASK-329 | ui | P4 | Pictures of the sign-in page, an installed extension and the extension maker | They are in the gallery, light and dark | Open |
| TASK-330 | upkeep | P4 | The gate counts a report of an agent also when handing it over failed (scripts/usage.py) | A test with a failed hand-over | Open |
