# Non-functional requirements

| ID | Requirement | Evidence |
|---|---|---|
| REQ-201 | The window appears in under one second (median). Numbers are of the first window; for the web interface only the start of both processes was measured: 1.2 s | 0.68 s from source, about 0.95 s packaged with both processes. [Baseline](../testing/PERFORMANCE_BASELINE.md) |
| REQ-202 | A known page opens in under 50 ms (p90) | 30 ms |
| REQ-203 | At most 200 MB when idle, all processes counted, without n8n | 146 MB |
| REQ-204 | The window never waits for the network, Git or an AI | These calls run on other threads |
| REQ-205 | A crash loses no recorded result and repeats nothing by itself | TC-14, TC-16, TC-17 |
| REQ-206 | Secrets only in the vault of the system, taken out of logs, history and prompts | TC-19 |
| REQ-207 | Light, dark, high contrast, 375 pixels to 200 %, keyboard, names for assistive technology | `looks.spec.ts`: axe finds nothing on 16 pages in three themes, nothing is cut off. No test with a real screen reader yet |
| REQ-208 | No type errors, no silenced warnings | pyright, ruff, tsc, eslint clean |
| REQ-209 | Same build from the same lock files | Hashes in `requirements/*.txt`. The files are not identical byte by byte |
| REQ-210 | Windows 11 first, no design that prevents macOS and Linux | Only Windows 11 was tested |
