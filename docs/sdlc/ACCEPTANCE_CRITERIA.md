# Acceptance criteria

A feature is done when it is usable in the window, its errors are explained, permissions hold, its tests pass, it was used in the
running program, and the evidence is written down. A mock or a picture alone is no evidence.

| ID | Accepted when | Result |
|---|---|---|
| REQ-001 | A sentence becomes a draft, only missing values are asked, the result runs | Met with the built-in guide. Open with a live AI |
| REQ-002 | Nothing starts without an approval of this exact version | Met |
| REQ-003 | Starts on time once, also after a restart, with the window closed | Met. Restart of Windows itself not tried |
| REQ-004 | Every failure in the tests has a plain explanation | Met |
| REQ-005 | All local actions work without n8n, AI and internet (Git needs its remote) | Met |
| REQ-006 | A paid provider sends nothing before consent | Met |
| REQ-007 | A running script and everything it started end within seconds | Met |
| REQ-008 | A workflow runs in a real n8n and survives its outage | Met. Real business accounts open |
| REQ-009 | List and diagram change the same workflow without loss | Met |
| REQ-010 | Install, update while running, go back, remove, with data kept | Met on Windows 11 |
| REQ-011 | Five planned scenarios and one that no code names get an app with interface, run, and show a result | Met without AI: `web/e2e` |
| REQ-012 | A saved app opens after a restart without asking the assistant. A change in words is shown, applied and needs approval when it changes behaviour | Met |
| REQ-013 | The same pages at 375, 768 and 1360 pixels | Met. Real phones cannot connect, because only this computer is served |
| REQ-014 | Install → discover → use → switch off → update → roll back, bad packages refused | Met: `test_extensions.py` |
| REQ-015 | Another workspace and a missing right are refused | Met on one computer |
| REQ-016 | Search, commands and shortcuts without a mouse | Met: `shell.spec.ts` |
| REQ-139 | The first words are visible before the provider has finished, in the browser and in the built program | Met: `streaming.spec.ts`, with a model that waits at a gate |
| REQ-139 | Stop frees the chat within 0.2 s and closes the connection, also before the first word | Met: 0.12 s at worst of 12 |
| REQ-139 | Nothing of an answer turns up in another chat, twice, or after Stop | Met: `streaming.spec.ts`, `test_streaming.py` |
| Pictures | One command renews all pictures in one place and leaves nothing twice | Met: run twice, see [TEST_RESULTS](../testing/TEST_RESULTS.md) |

## The first complete journey

“I have five repositories. Every morning at 9 AM, reverse merge them, skip dirty repositories and show me a consolidated report.” Real Git repositories in temporary folders.

| Step | Evidence |
|---|---|
| 1 Conversation, 2 questions, 3 repositories, 4 branches, 5 capabilities, 6 app, 7 interface | `journey.spec.ts` |
| 8 Technical view, 9 check of settings, 10 preview, 11 approval, 12 Save as App | `journey.spec.ts` |
| 13 Start by hand, 15 progress, 16 report, 17 retry after a failure, 18 versions | `journey.spec.ts` |
| 14 Start by schedule | `test_a_schedule_starts_by_itself` (every minute instead of 9 AM) |
| 19 Restart, 20 open again without the assistant | `test_the_repository_journey` |
| 21 Change in words | `journey.spec.ts`. With the built-in guide, not with a live AI |
