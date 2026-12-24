---
covers: 21 security
paths:
  - "src/**"
  - "web/src/**"
  - "scripts/**"
  - "packaging/**"
  - ".github/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_server.py tests/test_extensions.py tests/test_process.py -n 6 -q
---
# Security, credentials and privacy

## Purpose

Keep people in control of their computer, their keys and their data.

## Mandatory

- Nothing takes effect without an approval of exactly this version by a person who may give it.
- Text for logs, history, results and providers goes through `redaction.clean`.
- Everything from outside is data: models, files, mail, web answers, packages, imports, definitions.
- Workspaces are checked on the server for every request.
- Protections are not preferences. No setting switches off approval, checks of origin or the emergency stop.

## Recommended

- Write down the limits as well as the protections: [SECURITY_ARCHITECTURE](../architecture/SECURITY_ARCHITECTURE.md).

## Prohibited

- A shortcut, link or message that approves something

## Shared components and services

- `kernel/vault.py`, `kernel/redaction.py`, `kernel/network.py`, `agent/bindings.py`

## Definition of done

- A test tries the misuse and is refused

## Related rules

[05-backend](05-backend.md), [20-desktop-agent](20-desktop-agent.md), [19-extension-development](19-extension-development.md)
