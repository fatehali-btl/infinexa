# Implementation gap matrix, version 0.4.0

What the directive of the owner asks for, against what the code does. **Verified**: a test used the real thing on this computer. **Unverified**: built, but
tested only against simulated services. Tests: [TEST_RESULTS](../testing/TEST_RESULTS.md). Tasks: [BACKLOG](BACKLOG.md).

| Area (section) | State | What is there | What is missing |
|---|---|---|---|
| Development that nobody notices (1) | Verified | Hidden desktop, own clipboard, low priority, bounded, a watcher that fails when a window opens | [Interactive checks](../testing/INTERACTIVE.md) wait for a person |
| Engineering rules (3) | Verified | 46 areas, one file each, chosen by changed files, checked | The format for Cursor could not be checked |
| Web first, one interface (5) | Partial | One React interface for browser and window, SQLite | PostgreSQL, central server (TASK-204), Tauri (TASK-201) |
| Shell and design (7) | Verified | Navigation, panels, five accents, four themes, workspaces, 375 pixels to desktop width | – |
| Chat (8) | Verified with the built-in guide | Streaming, stop, again, edit, folders, files, model, usage, memory, pinned, search | Live AI (TASK-101). Voice is not offered |
| My Apps (9) | Verified | Groups, sorting, sharing, duplicates, versions, export, from an earlier automation | – |
| Interface made for each app, technical view (10) | Verified | Steps, lines, conditions, mapping, trying a step, comparing versions | Free expressions and loops: on purpose only results of earlier steps as `[[step.value]]` |
| Apps that keep records | Partial | Own entities and fields, relations, forms, checks, calculations, tables, filters, bar charts, reports, approvals, roles, balances, import, export, changes that keep data | Designed by Claude Code for leave, expense and inventory. A balance can have a low level, and a number can count the low balances. Public holidays, other chart kinds, large data sets |
| Extensions (11) | Verified | Manifest, permissions, install to rollback, developer mode, OpenAPI, examples | MCP over HTTP is tried only against a test server, stdio is not offered. Extensions cannot add AI providers, triggers or blocks. No public registry |
| Settings (12) | Partial | 38 preferences, search, scopes, dependencies, devices, restoring | [Not offered](#settings-that-are-not-offered) |
| Commands and shortcuts (13) | Verified | [One list of commands](../architecture/SHORTCUTS.md), own keys, conflicts | – |
| Suggestions, memory (14 A, B) | Verified | Off until wanted, accept, decline, put off. Memory can be seen, changed, deleted | – |
| Triggers (14 C) | Partial | Time, files, commits, other apps, sign-in, call with a key | Email and webhooks from outside (TASK-104) |
| Recovery, trying without effect (14) | Verified | Try again without repeating, unknown results stay unknown, preview | – |
| Several devices (14) | Blocked | This computer with its state and settings | Pairing (TASK-203) needs a second computer |
| Workspaces, search, templates (14) | Verified on one computer | Six roles, sharing as a copy, search over everything, templates in groups | – |
| AI and billing safeguards (15) | Unverified | Consent, no silent change of provider, no script without approval | Live AI |
| n8n (6) | Verified for running | A real n8n 2.49.9 runs workflows | Real business accounts (TASK-109) |
| Journeys (16) | Verified | Five repositories, monitoring, Excel, backup, applications, an extension, a combination that nobody planned | – |

Conflicting with the directive: nothing known.

## Settings that are not offered

A setting without an effect would be a promise that nobody keeps, so these are left out: language of the interface (only English exists), sign beside the clock,
start minimised and closing behaviour (need the own window, TASK-201), default device (there is one), time zone as a general setting (each schedule has
one), code font, streaming off, answer language (the assistant answers in the language of the question).
