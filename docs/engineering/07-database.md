---
covers: 07 database
paths:
  - "src/autopilot_next/persistence/**"
  - "src/autopilot_next/domain/workflow.py"
  - "src/autopilot_next/domain/apps.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_product.py tests/test_apps.py -n 6 -q
---
# Database and compatibility

## Purpose

No version of the program loses what an earlier one stored.

## Mandatory

- SQLite in WAL mode. Changes happen in `with database.write()`, all or nothing.
- Tables with content of people carry `workspace`, and every question filters by it.
- Start keys stay unique for good, also after the history was cleaned.

## Recommended

- Keep SQL inside `persistence`, bound with parameters.
- Store times as seconds in UTC.

## Prohibited

- A write that waits for the network or a person

## Shared components and services

- `Database.write`, `Database.read`, `Database.audit`

## Definition of done

- Migration, reading of old data and refusal of newer data are tested

## Related rules

[05-backend](05-backend.md), [21-security](21-security.md)
