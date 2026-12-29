---
covers: 17 n8n integration
paths:
  - "src/infinexa/engine/n8n/**"
  - "scripts/dev_n8n.py"
  - "tests/test_n8n_live.py"
checks:
  - .\dev.ps1 test -Live
---
# n8n

## Purpose

Business services through an n8n of the user, without depending on it.

## Mandatory

- Only `engine/n8n` knows n8n. It uses the public API and webhooks.
- n8n names a step of an approved run. It never sends what to do.
- Node types, versions and fields come from the installed n8n, checked by `test_n8n_live.py`.
- n8n is not included and not bundled ([ADR-002](../decisions/ADR-002-n8n-licence.md)).
- The key of n8n is in the vault and never leaves the server.
- What n8n and this computer each can do with a workflow is one table, `domain/engines.py`. Validation, the planner and the engine read it. A new limit goes there and into `tests/test_engines.py`.

## Recommended

- Say in the test which outside site is simulated.

## Prohibited

- Invented nodes or fields
- Calling a simulated answer a result of n8n
- A schedule in both places

## Shared components and services

- `client.py` waits for publishing, `compiler.py` translates, `adapter.py` implements `engine/port.py`

## Definition of done

- The live tests passed against the version named in [TEST_RESULTS](../testing/TEST_RESULTS.md)

## Related rules

[16-workflow-engine](16-workflow-engine.md), [21-security](21-security.md)
