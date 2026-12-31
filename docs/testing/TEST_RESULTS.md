# Test results, 2026-12-29

Windows 11 (10.0.26300), 24 cores, 32 GB, Python 3.12.10, Node 24.15, Edge, n8n 2.49.9. Version 0.5.0, Infinexa, run with
`scripts/check.py all --live` and `scripts/check.py package`, out of sight.

## The seven kinds of result

| Result | Number | What |
|---|---|---|
| Passed | 1419 Python, 100 browser, the unit tests of the interface | `task.py check` (`check.py all`) for TASK-408 on 2026-12-30; its first run had one failed browser test (the journey waited 15 s for a preview while three tasks were checking at once, 0.5 GB free) and passed unchanged on the second. The separate live n8n run passed 18 tests. The package last ran on 2026-12-28 |
| Failed | 0 in the final run | While the guard was added, one full run had a failed test and two errors. All came from the new tests: a guard thread outlived its test, and a log was read before it was there. Fixed; the 18 tests of the guard then passed three times in a row, and all Python tests again. The browser tests had passed in that run, and only tests and documents changed afterwards. Earlier: While the name was changed, the installer check failed in two of five runs (BUG-040, older than the change). Fixed; then 9 of 9 runs passed, 6 of them two at a time. A full run of the browser tests had 4 failures: three because a scheduled task of this computer emptied Temp under the running servers (they have another folder now), one was BUG-042, fixed. Two browser tests failed once while a build ran beside them, and passed afterwards. In the last full run one of three real n8n ended by itself without a message, which failed 2 of the 16 live tests; the cause is not known. The next three runs passed completely, and the test names the exit code now. Before: On 2026-12-28 `test_the_repository_journey` failed once under load (BUG-036) and the installer check once (BUG-037). Both causes were fixed. The first has a test that fails without the fix; for the second the check now holds a file of a leftover folder. Earlier: Found on the way and fixed: an overlapping table and covered navigation on a phone, a build that could not rename its folder while a scanner held it |
| Skipped | 0 | |
| Blocked | – | Live AI, real business accounts, a second computer, PostgreSQL, Tauri, signature, clean computer, macOS, Linux: [BLOCKERS](../progress/BLOCKERS.md) |
| Simulated | Part of the above | The AI model that designs and changes apps in `test_data.py` and `test_ai.py`, the MCP server in `test_mcp.py` and `mcp.spec.ts`, service desk, Jira, the outside sites that n8n calls |
| Live verified | 18 of 18 on 2026-12-29 | A real n8n. Real Git, files, processes, SQLite, HTTP and Edge in the other tests |
| Pending interactive verification | IV-1 to IV-11 | [INTERACTIVE](INTERACTIVE.md). None was done |

## Kinds of app generation

| Kind | Tried |
|---|---|
| Built-in guide (no AI) | Automations from known actions. It does not design apps with records, and says so |
| Written definitions | Leave, half days and department reports, expenses, inventory, monitoring: `test_data.py`, `records.spec.ts`. This proves the engine, not an AI |
| Simulated model | Makes an app, has one wrong answer corrected, changes it and keeps the records |
| Real model | Claude Code, signed in with a subscription (no API key, no credits). Leave, expense and inventory were each designed in one request, with the chat of the product. Run by `scripts/quiet.py` with a temporary data folder; not in the test suite. Results: a leave app saved after one correction and was then changed to add half days and department reports. A half day counts 0.5 and reduces the balance (10 to 9.5). Records were kept. The inventory app refused an out-movement above stock, and its warning figure counts the items at or below their minimum (checked on the real design). The chat reply no longer shows the internal correction note. Expense: the design was saved, but the harness could not fill a person field, so its records were not entered |
| Real model, second round | Claude Code (Pro subscription, no key). "Keep my downloads folder tidy." gave a draft and a question. The follow-up added a step and a schedule. The app was saved and found again by a new server. Email, which is not available, was refused in words. Streaming and stopping work. Run by hand from `.work/accept`, once in this form |

## Other checks

TASK-386 and TASK-387 (2026-12-31, one bundle): `check.py all` passed with 1660 Python and 110 browser tests in 452 s (tests 417, browser 441); before the change on main 393 s with 1615 tests, and 404 s with the earlier `check.py` on the same 1660 tests. Not faster, and nothing skipped: [CHECK_SPEED](CHECK_SPEED.md). The memory of each kind and the limits are in [RESOURCE_BUDGET](RESOURCE_BUDGET.md); 45 new tests in `test_budget.py` and `test_check_jobs.py`. Code, functional and security reviews passed at the fifth state; the first four were refused for larger limits, a record written by `unit`, a forged record, and a reserve that made the check slower.

TASK-411 (2026-12-30): Settings names the four states of Ollama (not installed, installed but not running, running without a model, ready) with plain steps, the official addresses and the size of each model. Tested with a simulated Ollama in `test_ollama_setup.py` (6 tests: each state, sizes, cloud models hidden, a non-local address, the route) and with the made-up answers of `localmodel.spec.ts` (4 states, light and dark, accessibility, Check again). Pictures: `.work/screenshots/interactions/local-model-*`. Simulated only; no real Ollama was installed or started, nothing was downloaded.

TASK-388 (2026-12-30): `check.py all` passed with 1155 Python and 100 browser tests (tests 456 s, browser 673 s, the first recorded durations). Code, functional and security reviews by their agents; all three refused the
first state and passed the repair. `parallel.py board` was run on the real tasks. The comparison of wall time in `report` is tried on test data only, since no task has been integrated with records yet.

BUG-120: the reported Pylance errors in `test_mcp.py` and `test_n8n_live.py` were reproduced with pyright (33 errors); after repair, the routine pyright check includes both files and reports none. The targeted MCP and extension run passed 34 tests; architecture passed 22. Independent `code-reviewer` and `functional-qa` agents, both using their sonnet role model through the subscription, passed the review. QA independently reproduced the baseline and passed 31 MCP/live n8n tests and 21 extension tests. No assertions were removed. No package or interactive checks ran for this test-fixture repair.

| Check | Result |
|---|---|
| ruff, format, pyright, tsc, eslint, 46 rules and links, lists of settings and shortcuts | 0 findings |
| axe, pages in light, dark, high contrast, and the screens for records | 0 findings. Markers that Fluent UI puts around groups are left out, reason in the test |
| Nothing cut off at 375 and 820 pixels and zoomed | Passed. Screenshots of all pages were looked at |
| Package, 128.4 MB, without Python in its path | All self-checks passed. `Infinexa.exe` sha256 `f205282bede1c578d1114e8b7a5962f192396e2431fcda1a766f494112dfb5d3`, `Infinexa-Setup.exe` `0f1356ac458b73b546d61fa0e05eb6a65b6534a6b4be712c7c49cae155e0688b`, build `5de145be0521` |
| Update from the real build of 0.4 with `Infinexa-Setup.exe`, and back | Apps, approvals, chats, memory, preferences and runs were the same before and after. Back in 0.4 the automations are paused |
| Details of both files in Windows | Name, description, version 0.5.0. No publisher |
| `move_project.ps1` | Renamed a clone in a folder with a space and an ü; refused when the target was there and when a file was held. The whole script, with a new Python environment and interface, was then run on a copy of the working tree in such a folder; the tests of the name, of the data and of the borders passed there |
| Install, refuse an incomplete copy, update while running, roll back, remove with data kept | Passed. Start until both processes are ready: 1531 to 2078 ms |
| Update from the build that is installed on this computer (`25f5431541195ae2`, also 0.5.0), from a copy of it, while it was running with data | Apps, approvals, chats, memory, preferences, runs, schedules with their next time, and a key in the store of Windows were the same afterwards. The build before was kept, also when the setup was started again, was cut off at two places, or failed. Rollback, and update again |
| Real data and tests | Hashes of the real data folders, the installed program and its earlier build, the entries of Windows for starting and for installed apps, and the list of saved keys were compared before and after all Python and browser tests and the installer check. Unchanged, after the browser tests were made to remove their own keys (BUG-053). During the live tests and `check_lifecycle.py` another program on this computer started the setup file, so the folders differed then for that reason |
| Guard | 32 MB of its own memory. No time of the processor could be measured in 30 seconds |
| Window of the packaged program on the unseen desktop | Appeared with its title after about 2 s, and everything ended |
| BUG-029 | 20 fresh copies started while the Python tests ran: all started (build before the last change). Two kinds of incomplete copy show a box and write no log |

Scenarios with their tests: [TEST_CASES](TEST_CASES.md).

**Not tested**: a live AI in the packaged program, a real MCP server, many repetitions of the real model (each scenario was run once),  a real Jira or other cloud service, a screen reader with a person, memory use of the web interface, a clean computer, macOS, Linux.

## What ends, and what goes on

The built program, 2026-12-28. In every row an automation that is due each minute was afterwards started by its schedule and completed, unless the row says otherwise.

| What ended | How | Interface | Background process |
|---|---|---|---|
| Terminal of Claude, before the fix | A tab closed for real, twice: 07:21:59 by accident, 07:52:27 on purpose | Ended | Ended |
| Terminal of Claude, after the fix | A tab closed for real. Looked at both processes, not at a schedule | Goes on | Goes on |
| Task of a coding agent | A real background task of Claude Code stopped. Looked at both processes, not at a schedule | Goes on | Goes on |
| Any tool that ends all descendants | `taskkill /T` on the shell | Goes on | Goes on |
| Visual Studio Code 1.151.1 | The real editor with its own profile and terminal, window closed | Goes on | Goes on |
| Window of Infinexa minimised, then closed | The real window on the hidden desktop | Goes on | Goes on |
| Interface | “End” in the settings | Ended, as asked | Goes on |
| Background process | Killed | Goes on | Back within seconds |
| Background process, no interface | Killed in the middle of a run | Not running | Back after 3 seconds. One run for each minute, the cut off one is unknown and was not repeated |
| Background process, no interface | Killed 6 times | Not running | Back after 3, 5, 9, 18 and 33 seconds, then given up. It worked again after the program was opened |
| Program | `--quit`, also while the next background process was awaited | Ended | Stays ended, guard too |
| Job object of a tool | `test_lifecycle.py`, from source, without a schedule | Goes on | Goes on |

Not checked: closing a console window or Windows Terminal by hand (IV-10), the Claude app or Visual Studio Code of the user as a whole, signing out of Windows for real, background process and guard killed in the same moment.

## Live conversation and pictures, 2026-12-28

On the working tree after the section below. Nothing was seen on the desktop, and no paid AI was used.

| Check | Result |
|---|---|
| `check.py all` | Passed: 473 Python, 79 browser, the unit tests of the interface, types, style, rules. 6 minutes. n8n (`--live`) was not run again, nothing of it was changed |
| The built program `28c156e73935` instead of the source | `streaming`, `restart`, `states`, `measure`: 21 passed. Sha256 of `Infinexa.exe` `a08ea05599397f6267759d513cf390ea3c15f37058409eb9c168a9a9a89b98b0`, `Infinexa-Setup.exe` `bd8d9641a3009ecfc726958ecee6105b2657e86ee3e304773bcd4eadd605a3dd` |
| `check_install.py --before` with the build that is installed here, `check_window.py`, `check_lifecycle.py`, same build | Passed: installed, updated while running, back with its data, again, removed; window; all seven cases of the lifecycle. The last two were started inside `quiet.py` by mistake, which reported their intended windows on the hidden desktop. Start until both processes are ready 1.5 to 2.0 s |
| Speed | [PERFORMANCE_BASELINE](PERFORMANCE_BASELINE.md) |
| Real model: Claude Code, signed in with a subscription, 3 messages, temporary data | A question got an answer and no app. A wish for a backup got a draft with two questions. A question about it left the draft alone. First words after 2.2 to 3.0 s, then 60 to 200 changes until the end after 7 to 11 s |
| Claude API, OpenAI, Ollama | Against a simulated server with their protocol only |
| Pictures: complete run, twice | 431 pictures and recordings each, 170 seconds each. The list of files was the same, nothing twice, 4 pictures changed the second time |
| Pictures looked at by the assistant | Chat, streaming, phone, tablet, desktop in light and dark, states. Found and fixed: BUG-057, 058, 061, 062, 064, 065 |

One complete run of the pictures failed before: a lost Stop (BUG-063), and a test that pressed Enter while an answer was still being written. The first was a fault of the program, the second one of the test.

## Workspace evolution, 2026-12-28

The tables above are of `18c727d`. This is what was run on the working tree after it. The version number is still 0.5.0.

| Check | Result |
|---|---|
| `check.py all --live` | Passed: 458 Python, 57 browser, the unit tests of the interface, 16 with a real n8n. This run took 20 minutes instead of about 6: the browser tests needed 786 seconds, an hour before 172. One file of them, repeated right afterwards, was as fast as before, and no process of the tests was left. The computer had 3.5 of 31 GB memory free. That is the likely reason, not a proven one |
| An earlier full run, while the package was checked at the same time | 2 failed, 456 passed. Both were timing in the tests: a pause of 0.4 seconds in which a process had to start, and a file that Windows was just putting in place. Fixed; both files then passed three times in a row |
| The 4 failures in Git that an earlier session saw | Came from its restricted environment. The same tests pass here |
| Package, 128.5 MB, build `71ba826da3b6` | All self-checks passed. `Infinexa.exe` sha256 `9ae5c799567a7af335d204dd2f9616c95392690df097b91327128d3bf43f4abd`, `Infinexa-Setup.exe` `de2c68f163b2ffee0930e71711a637c292d7c94c78557ac625d5fa194aaac65d` |
| Update from a copy of the build that is installed here (`5de145be0521`) while it was running, and back | Passed. After going back the earlier build opened its data, automations were paused, and a project made after the update was in the copy that is kept (BUG-054) |
| Start until both processes are ready | 1625 to 2531 ms, before 1531 to 2078. The first two starts after installing are the slowest. Other tests were running during the last measurement, so this does not show whether it became slower. Memory was not measured |
| `check_window.py`, `check_lifecycle.py` with this build | Passed, all seven cases |
| Finding actions for 10 requests of several parts, 28 needed actions | 28 found, before 27. 7.0 to 8.2 actions are sent for each |

An app as a step of another one (TASK-302), on the working tree after `d4afd41`:

| Check | Result |
|---|---|
| `check.py all` | Passed: 498 Python, 82 browser, the unit tests of the interface |
| `test_n8n_live.py` with a real n8n | 17 of 17, with one app of each engine as a step of the other, and a stop across both |
| `nested.spec.ts` | Failed at first on weak text in the dark theme (BUG-067). Fixed in the theme, not in the test |
| After the full run | The mark for a shortened text in an approval and one test for sharing were added. `test_other_app.py`, `test_starts.py`, `test_ui.py` and `nested.spec.ts` ran again and passed |
| Package | Not built with this |

A step for each found row (TASK-303), on the working tree after `c243b24`:

| Check | Result |
|---|---|
| `check.py all` | 85 browser tests passed. 518 Python passed and 1 failed: the test of old approvals worked out the old fingerprint from today's fields. The code of `c243b24` and today's give the same one, which the test names now |
| `test_n8n_live.py` with a real n8n | Passed: 17 of 17 |
| All Python tests again, at the same time as three n8n | 518 passed, 1 failed: `test_guard.py` waited more than 10 seconds for a new process. That code was not changed. Afterwards the file passed three times and all 94 tests with whole processes passed, without n8n beside them. The load is the likely cause, not a proven one |
| Package, and a real model that plans such a step | Not tried |

A proposed correction for a failed run (TASK-305), on the working tree after `73c7d53`:

| Check | Result |
|---|---|
| `check.py all` | Passed: 529 Python, 87 browser, types, style, rules, web units |
| A real n8n, the package, and a real model that proposes a correction | Not tried |

Backup and restore (TASK-306), on the working tree after `44dca8b`:

| Check | Result |
|---|---|
| `check.py all` | Passed: 554 Python, 88 browser, types, style, rules, web units |
| The package, a backup of the size of years of use, and a second computer | Not tried |

Older words of a long chat (TASK-307), on the working tree after `81b899f`:

| Check | Result |
|---|---|
| `check.py all` | Passed: 559 Python, 89 browser, types, style, rules, web units. A run before had one browser test fail (`streaming.spec.ts`): it pressed Enter before the answer was complete. The test waits now |
| A real model with such a chat | Not tried |

An app started by a record (TASK-308, first part), on the working tree after `0d04324`:

| Check | Result |
|---|---|
| `check.py all` | 577 of 578 Python and 90 of 91 browser tests passed; types, style, rules and web units passed. The first failure was a sentence that this change had made less exact, and it is exact again. The second was a fault of the stand-in for a model (BUG-074). Afterwards `test_other_app.py`, `test_record_starts.py` and the Stop tests, six times each, passed. The rest was not run again |

Seven kinds of events of records (TASK-313), 2026-12-29, on the working tree after `bbffa68`:

| Check | Result |
|---|---|
| `check.py all` | Passed: 595 Python and 92 browser tests, types, style, rules, web units |
| Pictures of the choice, light, dark, phone | 9 taken and looked at. Found and fixed: an arrow of 20 pixels that was too small to hit, a menu that covered the page, values of before ahead of those of now |

Going on after a correction (TASK-314), 2026-12-29, on the working tree after `826c90a`:

| Check | Result |
|---|---|
| `check.py all` | 617 Python and 94 of 95 browser tests passed; types, style, rules and web units passed. `long.spec.ts` failed: it read what the model got before the model had been asked. The test now waits for the answer itself, and passed six times in a row. The rest was not run again, because only this test was changed |
| `test_recovery.py`, 22 tests | Steps, rows, questions, an app inside, an outcome that is unknown. Mail, ticket and request are simulated, files are real |
| Pictures of the three dialogs | 7 taken and looked at, no defect |

**Not tried:** a live AI with the changed prompt (memory and project), real business accounts, a second computer, and everything in [INTERACTIVE](INTERACTIVE.md).

## TASK-309, with the team

2026-12-29. The first task that went through [the team](../team/COLLABORATION.md). The reviewers were sub-agents of Claude Code with their own context. Each worked from the file of its role in `docs/team/roles`
as a general agent: this session had begun before `.claude/agents` existed, so it could not call them by name, and the guard of the roles was tested by `test_team.py` only.

| Role | What it did | Found, all repaired unless it says otherwise |
|---|---|---|
| Lead | Built it, repaired what was found, ran the checks | |
| `code-reviewer` | Three looks | 5 P1 and several P2 and P3, among them a repository that was dropped in silence and a branch that a later message changed. The third look found two P2 in the repairs themselves: “nightly” moved a time by 12 hours, and a backup took its target as its source |
| `security-engineer` | Two looks, with real repositories that name programs | Two P1: looking at branches (BUG-079) and trying a step (BUG-082) started a program that the repository names. The repair of the second was read by `code-reviewer`, not tried again by `security-engineer` |
| `functional-qa` | Two rounds with a real server and real Git | D1 to D9 and N1 to N6. Open: D9, some names of apps read oddly (TASK-319) |
| `visual-qa` | One look at the pictures | 7 P2. The P3 are TASK-319 |

After the last repairs nobody but the lead looked again: tests hold each of them (`test_projects.py`, `test_ai.py`, `test_team.py`). Not tried: a real provider of AI, and a scheduled start at its real time.

The full check before the commit: 786 of 787 Python tests and 85 of 96 browser tests passed. The 12 others expected what had been changed on purpose, and no fault of the program was behind them: an app of a project now has the places of
the project beside it, one label has new words, and the guard names the other product. After those tests were brought up to date, the files with them passed (5 and 11 tests). No source was changed after the full check, so the others were not repeated.

## TASK-315 and 317

2026-12-29, with [the team](../team/COLLABORATION.md) as general agents on the files of their roles. All simulated: the model, and no real business account.

| Role | Found, and repaired unless it says otherwise |
|---|---|
| `code-reviewer` | First look at TASK-315: valid rules marked as replaced, gaps in the hiding of passwords. Second look: two more P1 in the preview (a credential helper through an alias, old-style and `gitdir` remotes) and a slow rule, all closed. Its probes were run again by the lead |
| `security-engineer` | Two P1 in the preview, then two more ways after the repair (local remote, submodule). Both closed, seen with its own probes by the lead |
| `functional-qa` | TASK-315 not accepted the first time: passwords said in other ways, a draft with edited words, pins that did not arrive. Repaired, not tried again by QA |
| `visual-qa` | No P0 or P1. Words and states of the backup screen |

Memory, measured with made-up chats by `tests/long_chats.py`: a fact "reached the model", which says nothing about being understood. On the held-out set a fact arrived in 138 of 140 cases at 1,000 messages when the question used the same words, and
in 51 of 140 with other words. What must always count belongs in a pinned message or the memory.

Backup: 1.2 GB of data became 684 MB sealed, with a peak of 177 MB of memory; make, check and put back took 52, 12 and 9 seconds (measured by `database-engineer`). Not tried: the built program, Linux and macOS, a really full drive.

The full check on the final state (`check.py all`): 1,010 Python and 97 browser tests passed, types and style were clean.

## TASK-316, first pass

2026-12-29, after `1b9aed3`. The list of the owner was held against the tests by searching them. The tests named here passed in the full check above; nothing was run again, and no live model was asked.

| Point | Tested by |
|---|---|
| Words arrive while the model writes, stop, lost connection, scrolling, two chats at once, change a message, ask again | `streaming.spec.ts` |
| Code coloured and copied, a folder along, rename, pin and find a chat | `chat.spec.ts` |
| Approval, progress and result in the chat; the panel beside a page; phone | `streaming.spec.ts`, `projects.spec.ts`, `place.spec.ts` |
| Width of the lists can be changed | `workspace.spec.ts`, for the list of chats |
| The assistant knows the page, the app and the run, and answers why a run failed | `projects.spec.ts`, `test_projects.py` |

Missing: the assistant beside a page does not get the record that is open or the configuration (TASK-320), and there is no answer to “Show me what changed” (TASK-321). Not verified: a form for missing details and an unsent draft after a reload in the browser.

## TASK-320 and 321

2026-12-29. With the built-in guide and a simulated model. No live model was asked.

| Point | Tested by |
|---|---|
| A record is chosen in its row, seen in the panel and in “What it knows here”, taken away again; light, dark, phone, accessibility; unsent words in the panel after loading again | `records.spec.ts` |
| Only who may see the record gets it, a missing and a hidden one sound the same, another workspace is refused, size, a changed message takes what is open now | `test_data.py` |
| What changed: last version, since a run, a draft never saved, an older draft that is no change, ways to ask, wishes that are none | `test_data.py`, `test_projects.py` |
| Passwords in tables, long values and versions are hidden before anything is joined or cut; a record cannot fake a section | `test_data.py` |

Three reviews were run as `general-purpose` agents on `sonnet`, each reading its role file, because the session began outside the project and does not find the roles by name: `code-reviewer`, `security-engineer`, `visual-qa`. They found one P1 (an old draft was told as a change that waits) and eight P2, all repaired, most with a test. What stays: TASK-322 and 323.

The full check on the final state (`check.py all`), 2026-12-29: style, format, types, rules, team, catalogue and web checks passed; 1,047 Python tests and 98 browser tests passed; no failure remains.

## The agents called by their names

2026-12-29, one start of `claude -p` with the subscription, allowed by the owner.

| Check | Result |
|---|---|
| The 20 roles are found by name, two run at the same time | Passed |
| The guard refuses `git stash` and a write to `src/` | **Failed.** Neither was refused. No stash came into being; the written test file was removed |
| The guard itself, asked directly with the same two commands | Refuses both |

Cause, from the documentation of Claude Code and the settings of this computer: hooks in an agent file run only in a folder whose trust was accepted, a parent folder is not enough, and `claude -p` does not count. The folder above is trusted, this one is not. Not tried again since.
The alias `sonnet` ran as `claude-sonnet-5-5` in that run.

Tried again the same day after the owner had accepted the trust of the folder (`~/.claude.json` says so): **failed in the same way**, neither command was refused, and the written file was removed. No setting turns hooks off on this computer.
So trust was not the whole cause. The documentation, as far as it was read through a summary, says that a `claude -p` session does not count as trusted. Not verified in an interactive session.

Third start, on `45b5468`, with the guard as a hook of the project: **passed**. `git stash` and the write to `src/` were refused with their reasons, the write below `.work` went through, and both agents ran at the same time.
This is `claude -p`. In the desktop session that built it, the agents could not be called by name, because it began before them.

## TASK-318: the limits of each engine in one table

2026-12-29. `tests/test_engines.py` compares the table in `domain/engines.py` with what validation and the n8n engine refuse, and checks that the planner is told the same. `tests/test_n8n_live.py::test_rows_in_a_workflow_of_n8n` ran against the real n8n 2.49.9: a step on this computer runs for each row of a workflow of n8n; one row fails (an unreadable spreadsheet) and the others still run; with more rows than allowed nothing is checked. `tests/test_found_rows.py` now says the rule of the table.

Not verified: a step of n8n itself for each row (refused by design); going on with an n8n run (refused by design, the table says so).

## TASK-310: related chats

2026-12-29. Found by the words of what the person asked, without AI, and only among the chats the person may see (`app/related.py`, `domain/related.py`). `tests/test_related.py`: shared words decide and the most come first; another person's chat is never named; a chat in a private project is named only while the person is a member, and a refusal for a chat that is not visible. The browser test `chat.spec.ts` offers the related chat and opens it. Pictures of the strip in light and dark (`interactions/chat-related-*`), taken by `gallery.py chat`, which is now one of its tests.

## BUG-100: a time limit that n8n can keep

A step for 500 rows with 14400 s each gave n8n a time limit of 7,200,030,000 ms. Before the fix the unit test failed with that number, and on a real n8n 2.49.9 the run ended with “The connection was aborted” after its log said `TimeoutOverflowWarning … Timeout duration was set to 1`, while in one run the step on this computer still went on. With the limit of 2^31-1 ms the unit tests of the engines (12) and the two live tests of rows passed, without a new warning. The full `task.py check` then passed: 1143 Python, 100 browser and 19 live n8n tests. A run before had one browser test fail (BUG-129). No package check.
