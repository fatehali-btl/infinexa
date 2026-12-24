---
covers: 06 API contracts
paths:
  - "src/autopilot_next/server/api.py"
  - "web/src/types.ts"
  - "web/src/api.ts"
checks:
  - python scripts/quiet.py python -m pytest tests/test_server.py -n 6 -q
  - npm --prefix web run check
---
# Contracts of the API

## Purpose

Both sides agree on every shape.

## Mandatory

- Bodies are pydantic models. An answer with a new shape is added to `web/src/types.ts` in the same change.
- An error is a status and `{"message": "a sentence for a person"}`. `ValueError` is 400, `PermissionError` 403, no agent 503, a review that is needed 409.
- Requests with a body stay below the limit of the server and always say their length.

## Recommended

- Add a field rather than change the meaning of one.

## Prohibited

- An answer whose shape depends on the text of an error

## Shared components and services

- `web/src/api.ts`: `get`, `post`, `put`, `patch`, `remove`, `download`

## Definition of done

- A test reads the new answer, and the type is used in the interface

## Related rules

[05-backend](05-backend.md), [35-compatibility](35-compatibility.md)
