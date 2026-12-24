# ADR-008 Engines compared again: keep our own engine and n8n

Accepted, 2026-12-24. Extends [ADR-001](ADR-001-hybrid-architecture.md). Read on 2026-12-24 in the official documents. Only n8n and our own
engine were run.

| | Good at | Why not the engine here |
|---|---|---|
| **Own engine** | Local work, approval and ledger for each step, nothing to install | – It is the choice for everything on the computer |
| **n8n** | Business services | Optional, behind `engine/port.py`. The licence forbids bundling ([ADR-002](ADR-002-n8n-licence.md)) |
| Windmill | Scripts and generated forms on servers | AGPLv3 or commercial. Needs PostgreSQL. Workers on Windows and remote agents are Enterprise only. Exactly the part we need costs money |
| Power Automate | Desktop flows, attended and unattended, groups of machines | Closed service of Microsoft, licence for each user or bot, cannot be a part of another product |
| UiPath | Automation of screens, tenants, folders, roles, central control | Closed and commercial. The pages read did not answer the licence questions |
| OpenClaw (MIT) | An assistant with paired devices | An agent that acts freely. Here a person approves a fixed workflow |

**No trial of Windmill**, because a trial is only worth it with a meaningful advantage, and the Enterprise limit decides before that.

**Taken over as ideas**, not as code: forms made from a description (Windmill), roles and run history (UiPath), pairing a device with a confirmation on
both sides (OpenClaw, for [TASK-203](../sdlc/BACKLOG.md)).

Sources: windmill.dev/docs/advanced/self_host, windmill.dev/pricing, windmill.dev/docs/misc/windows_workers, learn.microsoft.com (desktop flows),
docs.uipath.com, docs.openclaw.ai (architecture, pairing, security).
