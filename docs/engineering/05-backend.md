---
covers: 05 backend
paths:
  - "src/autopilot_next/server/**"
  - "src/autopilot_next/app/**"
  - "web/src/types.ts"
  - "web/src/api.ts"
checks:
  - python scripts/quiet.py python -m pytest tests/test_server.py -n 6 -q
---
# Web server and API

## Purpose

A small, typed border between the interface and the application.

## Mandatory

- Every route takes `who: Member` through `view`, `run`, `edit`, `approve`, `manage` or `computer`, and passes `who.workspace` on. Only `/open`, `/api/login` and files have none.
- Requests that change something need the right `Origin`, `Host` and `X-AutoPilot`. The middleware checks this for all.
- Approving names the version that was on the screen.

## Recommended

- Keep routes to a few lines. Use cases belong to `app/studio.py`.

## Prohibited

- A route that takes a command, a script or an address and carries it out
- Sending a key, a password or a token to the interface, also not shortened
- Listening on anything but the loopback address. See [ADR-007](../decisions/ADR-007-web-first.md)

## Shared components and services

- `Studio`, `Services`, `AgentClient`

## Definition of done

- A test shows that another workspace and a role without the right are refused

## Related rules

[21-security](21-security.md), [27-error-handling](27-error-handling.md), [07-database](07-database.md)
