---
covers: 27 error handling
paths:
  - "src/**/*.py"
  - "web/src/api.ts"
  - "web/src/App.tsx"
checks:
  - python scripts/quiet.py python -m pytest tests/test_process.py tests/test_server.py -n 6 -q
---
# Errors and logs

## Purpose

A failure is noticed, explained, and leaves enough to find its cause.

## Mandatory

- A message says what happened and what to do next, without codes or class names.
- The result of each step is stored with state, text and data.
- When it is unknown whether something took effect, say so.

## Recommended

- Catch the narrowest error, where something can be done about it.

## Prohibited

- Going on silently

## Shared components and services

- `kernel/outcomes.py`, `kernel/places.start_log`, `Services.explain`, `Database.audit`

## Definition of done

- A test reads the message that a person would see

## Related rules

[21-security](21-security.md), [09-ui-ux](09-ui-ux.md)
