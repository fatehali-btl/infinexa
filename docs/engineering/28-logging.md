---
covers: 28 logging and observability
paths:
  - "src/**/*.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_process.py -n 6 -q
---
# Logs

## Purpose

The cause of a fault can be found without asking the person to repeat it.

## Mandatory

- Unexpected errors are logged with their trace and shown as one calm sentence.
- What a person approved, changed, installed or stopped is in the audit list.

## Recommended

- Log the number of a run, so that one can follow it.

## Prohibited

- Content of files, messages or keys in a log

## Shared components and services

- `kernel/places.start_log`, `Database.audit`, `kernel/redaction.py`

## Definition of done

- The log of a failed run was read once

## Related rules

[27-error-handling](27-error-handling.md), [37-data-privacy](37-data-privacy.md)
