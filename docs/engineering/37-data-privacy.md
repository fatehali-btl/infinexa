---
covers: 37 data privacy
paths:
  - "src/infinexa/persistence/**"
  - "src/infinexa/app/**"
  - "src/infinexa/server/main.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_server.py tests/test_starts.py tests/test_backups.py -n 6 -q
---
# Data and privacy

## Purpose

People know what is stored, and can delete it.

## Mandatory

- What leaves the computer is shown before: provider, address, content.
- What is stored about a person is theirs: shown, changed and deleted in Settings.
- What is hidden by `kernel/redaction.py` is lost for good. A new rule there needs examples of ordinary sentences that stay, in `tests/test_redaction.py`.
- A backup holds no key, password or address of a service. What comes from one is untrusted: rows go into a database of our own, approvals are withdrawn, nothing starts by itself (`persistence/backups.py`). A new table or setting that starts, allows or addresses something is handled there too.
- Old runs and chats are deleted after the time that was chosen. Runs with an unknown result stay.

## Recommended

- Store the smallest part that does the job.

## Prohibited

- Telemetry
- Names, addresses or paths of the user in tests, documents or requests

## Shared components and services

- `kernel/redaction.py`, `Services` for deleting after a time

## Definition of done

- A test deletes it and finds nothing left

## Related rules

[21-security](21-security.md), [23-credentials](23-credentials.md), [43-memory-suggestions](43-memory-suggestions.md)
