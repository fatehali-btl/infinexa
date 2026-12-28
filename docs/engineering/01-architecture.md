---
covers: 01 architecture
paths:
  - "src/**"
  - "web/src/**"
  - "tests/test_architecture.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_architecture.py -n 6 -q
---
# Architecture and structure

## Purpose

Keep the parts exchangeable: the interface, the assistant, the engines and the operating system.

## Mandatory

- Keep execution in the worker. The server and UI use the application layer. The scheduler depends on the engine protocol.
- Register every new top-level package in the architecture tests. Check both absolute and relative imports, including aliases.
- Extend the existing workspace and data model in place. Keep saved apps, approvals, history and preferences compatible across upgrades.
- Everything that changes something outside the database goes through `Executor.run_step`, whoever asked.
- One interface for browser and desktop: `web/`. The desktop window shows the same pages.
- The interface talks to `server/api.py` only. It never learns an address or key of the agent, n8n or a provider.
- An action is described once, as a `Capability`. Forms, validation, the prompt, risks, the preview and the n8n translation follow from it.
- A decision that is expensive to undo gets a record in `docs/decisions/`.

## Recommended

- Two processes are enough. A new one needs a reason that a thread cannot meet.

## Prohibited

- A second path that executes steps
- A screen for one use case. Extend the generic view instead
- Importing execution code in the server, app or UI. Only the named read-only queries in `agent/review.py` may cross this boundary, as listed in the architecture tests.

## Shared components and services

- `kernel/link.py`: what both processes must agree on
- `domain/capabilities.py`: `CATALOGUE`, `BUILT_IN`, `UNAVAILABLE`

## Definition of done

- `test_architecture.py` knows every new package
- The table in [COMPONENT_ARCHITECTURE](../architecture/COMPONENT_ARCHITECTURE.md) is right

## Related rules

[02-coding-standards](02-coding-standards.md), [16-workflow-engine](16-workflow-engine.md), [18-dynamic-applications](18-dynamic-applications.md)
