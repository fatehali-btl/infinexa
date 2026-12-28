# Performance baseline

## Answers in the chat, 2026-12-28

`web/e2e/measure.spec.ts`: a simulated model on this computer that speaks the protocol of OpenAI, everything after it real, Edge without a window. All times in
milliseconds. “Built” is the packaged program `28c156e73935`.

| | Before | After | Built |
|---|---|---|---|
| Sending until the model is asked, first answer after a start | 1152 | 42 | 47 |
| Sending until the first words are on the screen, first answer (the model needs 32 to 43 of it) | 1333 | 87 | 102 |
| The same for the next answer | 543 | 56 | 68 |
| A piece from the model to the screen, median (95 %) | 75 (141) | 9 (17) | 10 (18) |
| Changes of the text on the screen in a second, model with 30 and with 100 pieces a second | 6.5 and 6.5 | 32 and 59 | 31 and 59 |
| Stop until the chat is free, median (worst) of 6 | not measured | 91 (121) | 68 (93) |
| Stop until the connection to the model is closed | not measured | 8 (46) | 5 (25) |
| Longest frame | 17 | 17 | 17 |

A chat with 400 messages: open in 0.4 s, 15 MB of memory for the page (6 when empty), 17 after a further answer of 600 pieces. First words 0.1 s after sending, 11 (37) ms for a
piece, longest frame 50 to 67 ms. With all messages drawn it was 1.0 s, 43 MB and 450 ms, so the newest 60 are drawn and the others on request.

What took the time: the certificates of Windows were read for every message (260 ms), and the planner was loaded with the first one (0.5 s). Now both happen once, when a chat opens.
A real answer of Claude Code (subscription) began after 3.0 s and grew for 7 s in about 100 changes. Its start is the time of the provider.

## The first window

**These numbers are of the first window (0.1, `--classic`).** For the web interface only the packaged start was measured: until server and agent answer 1.2 s, first two starts after
installing 1.8 and 2.1 s, quit 1.7 s (5 starts, 4 ends, `dist/install-check.json`). Memory was not measured. The window of the browser needs its own.

`python scripts/benchmark.py`: both products from source, in turn, eight starts each, own data folders, no screen. Raw numbers:
[performance.json](performance.json). All processes of a product are counted. Taken on 2026-12-24, shortly before the last small changes.

| | Earlier, median (p90) | Next, median (p90) |
|---|---|---|
| Window ready | 842 (886) ms | **680 (755) ms** |
| First start | 831 ms | 660 ms |
| Page shown again | 13.0 (15.0) ms | **6.8** (30.2) ms |
| Page shown for the first time | 16.6 (21.6) ms | 13.1 (38.6) ms |
| Idle working set | **107 (108) MB**, 1 process | 146 (146) MB, 2 processes |
| Idle private memory | **74 MB** | 98 MB |
| Peak working set | **108 MB** | 162 MB |
| Idle CPU, one core | **0.0 (2.1) %** | 0.5 (1.0) % |

Next starts faster and is mostly quicker, but **uses more memory**, and its slowest pages take longer (p90).
The extra memory is the background process, which was running in this comparison only for Next.

"First start" is the first of the series. The computer was not restarted, so a start after switching on was **not** measured.

| Only Next | Median (p90) |
|---|---|
| Check a workflow of 50 steps | 1.9 (2.2) ms |
| Draw 50 steps | 2.1 (3.5) ms |
| Open a conversation of 200 messages | 11.9 (20.7) ms |
| Run one small step, with its history | 27.2 (43.3) ms |
| Packaged: start until both processes are ready | 0.9 to 1.0 s, first two starts after installing 1.8 to 2.1 s |
| Packaged: quit until both processes ended | 0.95 to 1.06 s, 4 runs |

n8n needs 530 MB and 7.5 to 10.5 s more, but only when it is used: [N8N_INTEGRATION](../architecture/N8N_INTEGRATION.md).
