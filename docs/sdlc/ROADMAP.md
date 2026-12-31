# Roadmap

The only plan of what comes in which order. Tasks and defects are in the [backlog](BACKLOG.md), results in [TEST_RESULTS](../testing/TEST_RESULTS.md).

**Planned**: nothing is there. **In progress**: a part is there and works. **Implemented**: built, but not tried in the way that counts. **Verified**: a test
used the real thing on this computer. **Blocked**: waits for something that only a person can give, see [BLOCKERS](../progress/BLOCKERS.md).

## The workspace, phase by phase

| Phase | State | There | Missing, in the order of work |
|---|---|---|---|
| 1 Architecture | Verified | One program with checked borders. Preview is apart from execution (`agent/review.py`) | – |
| 2 Projects | Verified | [ADR-014](../decisions/ADR-014-projects.md): instructions, folders, files, repositories with branches, extensions, variables, knowledge, chats, apps, memory, people, history. Create, change, copy, archive, restore, delete. Kept apart where rows are read. Next start of each automation, preferences for its apps | – |
| 3 Context and memory | In progress | Memory of a person, workspace, project, app and chat, with an end and a switch. A budget, and a look at what is sent | Teams: there is no such group, the people of a project are one. Summaries of long chats by a model: the person's older words are sent in short instead |
| 4 Capabilities | Verified for built-in ones | One description for each action. What is there already is found without AI | The same for an MCP server that is not ours |
| 5 Infinexa AI everywhere | In progress | Beside every page and as a page, one chat, knows page, app, run and project. Answers why a run failed without AI | Live AI with the new context. Related chats |
| 6 Orchestration | Verified | Answers appear as they are written, with what is really being done, stop at once, kept after a break, a loss of the connection and a restart. Approval, progress and result in the chat. Tried with Claude Code | The other providers only against a simulated server |
| 7 Apps and records | Verified with written definitions | [ADR-011](../decisions/ADR-011-records.md) | Steps that are started by a record |
| 8 Workflows and skills | In progress | Builder, conditions, parallel steps, tries, time limits, trying one step, versions, an app after another one, a step for each row that a person entered (at most 40), own templates, an app as a step of another one, a step for each row or file that was found, an app started by a record | In n8n a run cannot go on from where it stopped, and a step of n8n cannot run for each row |
| 9 Extensions | Verified against test services | Manifest, permissions, versions, way back, OpenAPI, MCP over HTTP | MCP with a sign-in |
| 10 Recovery | Verified | States, reasons, trying again without repeating, and a person says what became of an unknown result. A failed run proposes a correction | The correction with a live AI |
| 11 Suggestions | Verified | Off until wanted, with a reason, accept, decline, later | More kinds of patterns |
| 12 Further AI | Planned | – | Judged only after 1 to 10 |
| Pictures of every change | Verified | One command, one place with the newest pictures, a gallery: [46](../engineering/46-visual-review.md) | – |
| 13 Companies | In progress | Roles, workspaces, projects, audit, backup and restore by a person | A central server (TASK-204), signature |

## The next directions

Requirements, state and all tasks: [Hub](HUB_REQUIREMENTS.md), [platform](PLATFORM_REQUIREMENTS.md). 
A stage says what belongs together. Which task is next, the [backlog](BACKLOG.md) decides alone, so parts of two stages can take turns.

| Stage | Milestone | A person can then | Tasks |
|---|---|---|---|
| 1 | Platform: borders | Nothing new. What comes later stays separable | TASK-352, 353 |
| 2 | **Infinexa Hub — Extensibility and Intelligence Ecosystem** | Make a skill, install one package with many things, find all of it in one place | TASK-332 to 336, 339, 350 |
| 3 | **Infinexa Platform SDK and Embedded Automation** | Use Infinexa from another program, with its own people and actions | TASK-354 to 358 |
| 4 | Hub: agents, knowledge, connections, and tools for developers | Make an own agent, ask own documents, make and share packages in a company | TASK-337, 338, 340 to 349, 365 |
| 5 | Platform: parts of the interface | Put chat, builder and apps into React, Angular, Vue and .NET applications | TASK-359 to 362 |
| 6 | For everybody | Get packages from public places | TASK-351, 363 |

## How it is developed

[Engineering requirements](ENGINEERING_REQUIREMENTS.md): the process observes itself and improves. It goes on beside the product, except that milestone G goes first.

| Milestone | Tasks |
|---|---|
| A Baseline and observability | TASK-451 |
| B Engineering memory | TASK-393 |
| C Automatic improvement | TASK-394 |
| D Adaptive orchestration | TASK-395 |
| E Governance and validation | TASK-464 (the rest of REQ-405 is in milestone B) |
| F Reusability: the developer kit, first after A | TASK-397, 406, 403 (border decided in ADR-019; the protections of the gate are in) |
| G Ecosystem foundation, before the product roadmap goes on ([ADR-022](../decisions/ADR-022-ecosystem-foundation.md)) | TASK-443 to 449, with 397, 444, 406, 403, 445, 446, 448, and the reconciliation of the directive: TASK-454 to 463 ([ADR-023](../decisions/ADR-023-forge-intelligence-platform.md)) |

## Versions

| Step | Content | Needs |
|---|---|---|
| 0.1 to 0.5 | Automations, web interface, generated apps, extensions, records, Infinexa | Done |
| 0.6 (now) | Phases 1 to 5 and 10 of the workspace | – |
| 0.7 | Rest of 3, 5, 6 and 8. Stage 1 and 2 | – |
| 0.8 | Stage 3 and 4. One real business account, live AI with projects | Sign-in or key, test accounts |
| 0.9 | Stage 5. Several computers, central server | Second computer, PostgreSQL |
| 1.0 | Signed installer, macOS and Linux or a clear no. Stage 6 after a yes of the owner | Certificate, test computers |
