# Test results, 2026-12-24

Windows 11 (10.0.26300), 24 cores, 32 GB, Python 3.12.10, Node 24.15, Edge, n8n 2.49.9. Final code of version 0.3.0, run with
`scripts/check.py all --live` and `scripts/check.py package`, out of sight.

## The seven kinds of result

| Result | Number | What |
|---|---|---|
| Passed | 294 Python, 34 browser, 33 units of the interface | No repetitions of failures |
| Failed | 0 in the final run | Found on the way and fixed: [BACKLOG](../sdlc/BACKLOG.md#defects-found-and-fixed). One seen once and not explained: BUG-029 |
| Skipped | 0 | |
| Blocked | – | Live AI, real business accounts, a second computer, PostgreSQL, Tauri, signature, clean computer, macOS, Linux: [BLOCKERS](../progress/BLOCKERS.md) |
| Simulated | Part of the above | AI providers in `test_ai.py`, service desk, Jira, the outside sites that n8n calls, loudspeaker of the browser |
| Live verified | 16 of 16 | A real n8n. Real Git, files, processes, SQLite, HTTP and Edge in the other tests |
| Pending interactive verification | IV-1 to IV-9 | [INTERACTIVE](INTERACTIVE.md). None was done |

## Other checks

| Check | Result |
|---|---|
| ruff, format, pyright, tsc, eslint, 46 rules and links, lists of settings and shortcuts | 0 findings |
| axe, pages in light, dark, high contrast | 0 findings. Markers that Fluent UI puts around groups are left out, reason in the test |
| Nothing cut off at 375 and 820 pixels and zoomed | Passed |
| Package, 127.8 MB, without Python in its path | All 8 self-checks passed. `AutoPilotStudioNext.exe` sha256 `6fa573bd5c2c1eb9c59da6e4b2a7aba918cfc9a203c5280ca98af2c29e0975af` |
| Install, update while running, roll back, remove with data kept | Passed for this build. Start until both processes are ready: 1266 to 1906 ms |
| Window of the packaged program on the unseen desktop | Appeared with its title after about 2 s, and everything ended |

Scenarios with their tests: [TEST_CASES](TEST_CASES.md).

**Not tested**: a live AI, a real Jira or other cloud service, a screen reader with a person, memory use of the web interface, a clean computer, macOS, Linux.
