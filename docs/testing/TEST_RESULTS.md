# Test results, 2026-12-28

Windows 11 (10.0.26300), 24 cores, 32 GB, Python 3.12.10, Node 24.15, Edge, n8n 2.49.9. Version 0.5.0, Infinexa, run with
`scripts/check.py all --live` and `scripts/check.py package`, out of sight.

## The seven kinds of result

| Result | Number | What |
|---|---|---|
| Passed | 378 Python, 52 browser, the unit tests of the interface | |
| Failed | 0 in the final run | While the name was changed, the installer check failed in two of five runs (BUG-040, older than the change). Fixed; then 9 of 9 runs passed, 6 of them two at a time. A full run of the browser tests had 4 failures: three because a scheduled task of this computer emptied Temp under the running servers (they have another folder now), one was BUG-042, fixed. Two browser tests failed once while a build ran beside them, and passed afterwards. In the last full run one of three real n8n ended by itself without a message, which failed 2 of the 16 live tests; the cause is not known. The next three runs passed completely, and the test names the exit code now. Before: On 2026-12-28 `test_the_repository_journey` failed once under load (BUG-036) and the installer check once (BUG-037). Both causes were fixed. The first has a test that fails without the fix; for the second the check now holds a file of a leftover folder. Earlier: Found on the way and fixed: an overlapping table and covered navigation on a phone, a build that could not rename its folder while a scanner held it |
| Skipped | 0 | |
| Blocked | – | Live AI, real business accounts, a second computer, PostgreSQL, Tauri, signature, clean computer, macOS, Linux: [BLOCKERS](../progress/BLOCKERS.md) |
| Simulated | Part of the above | The AI model that designs and changes apps in `test_data.py` and `test_ai.py`, the MCP server in `test_mcp.py` and `mcp.spec.ts`, service desk, Jira, the outside sites that n8n calls |
| Live verified | 16 of 16, three times in a row, after one run with 14 | A real n8n. Real Git, files, processes, SQLite, HTTP and Edge in the other tests |
| Pending interactive verification | IV-1 to IV-9 | [INTERACTIVE](INTERACTIVE.md). None was done |

## Kinds of app generation

| Kind | Tried |
|---|---|
| Built-in guide (no AI) | Automations from known actions. It does not design apps with records, and says so |
| Written definitions | Leave, half days and department reports, expenses, inventory, monitoring: `test_data.py`, `records.spec.ts`. This proves the engine, not an AI |
| Simulated model | Makes an app, has one wrong answer corrected, changes it and keeps the records |
| Real model | Claude Code, signed in with a subscription (no API key, no credits). Leave, expense and inventory were each designed in one request, with the chat of the product. Run by `scripts/quiet.py` with a temporary data folder; not in the test suite. Results: a leave app saved after one correction and was then changed to add half days and department reports. A half day counts 0.5 and reduces the balance (10 to 9.5). Records were kept. The inventory app refused an out-movement above stock, and its warning figure counts the items at or below their minimum (checked on the real design). The chat reply no longer shows the internal correction note. Expense: the design was saved, but the harness could not fill a person field, so its records were not entered |
| Real model, second round | Claude Code (Pro subscription, no key). "Keep my downloads folder tidy." gave a draft and a question. The follow-up added a step and a schedule. The app was saved and found again by a new server. Email, which is not available, was refused in words. Streaming and stopping work. Run by hand from `.work/accept`, once in this form |

## Other checks

| Check | Result |
|---|---|
| ruff, format, pyright, tsc, eslint, 46 rules and links, lists of settings and shortcuts | 0 findings |
| axe, pages in light, dark, high contrast, and the screens for records | 0 findings. Markers that Fluent UI puts around groups are left out, reason in the test |
| Nothing cut off at 375 and 820 pixels and zoomed | Passed. Screenshots of all pages were looked at |
| Package, 128.1 MB, without Python in its path | All self-checks passed. `Infinexa.exe` sha256 `25f5431541195ae2c0c515ad29abaa0318ff5aee4f8a82e80248634da4ebd2dd`, `Infinexa-Setup.exe` `f65435000d471e9b6b4e7ddb96462faca4c63653975be7237203310cecc4cfe2` |
| Update from the real build of 0.4 with `Infinexa-Setup.exe`, and back | Apps, approvals, chats, memory, preferences and runs were the same before and after. Back in 0.4 the automations are paused |
| Details of both files in Windows | Name, description, version 0.5.0. No publisher |
| `move_project.ps1` | Renamed a clone in a folder with a space and an ü; refused when the target was there and when a file was held. The whole script, with a new Python environment and interface, was then run on a copy of the working tree in such a folder; the tests of the name, of the data and of the borders passed there |
| Install, refuse an incomplete copy, update while running, roll back, remove with data kept | Passed. Start until both processes are ready: 1234 to 1953 ms |
| Window of the packaged program on the unseen desktop | Appeared with its title after about 2 s, and everything ended |
| BUG-029 | 20 fresh copies started while the Python tests ran: all started (build before the last change). Two kinds of incomplete copy show a box and write no log |

Scenarios with their tests: [TEST_CASES](TEST_CASES.md).

**Not tested**: a live AI in the packaged program, a real MCP server, many repetitions of the real model (each scenario was run once),  a real Jira or other cloud service, a screen reader with a person, memory use of the web interface, a clean computer, macOS, Linux.
