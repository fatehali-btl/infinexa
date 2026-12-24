---
covers: 23 credential management
paths:
  - "src/autopilot_next/kernel/vault.py"
  - "src/autopilot_next/kernel/redaction.py"
  - "src/autopilot_next/extensions/**"
  - "src/autopilot_next/ai/providers.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_extensions.py tests/test_ai.py -n 6 -q
---
# Credentials

## Purpose

A secret is in one place, and nobody has to see it again.

## Mandatory

- Secrets live only in the vault of the system. The interface learns whether one exists.
- Memory, chats, definitions and exports refuse or remove what looks like a secret.
- A secret is sent only to the address for which it was entered.

## Recommended

- Say “Saved” instead of a part of the value.

## Prohibited

- A secret in a table, also not for a short time
- Reading cookies or sign-in tokens of a browser or another program

## Shared components and services

- `kernel/vault.py`; `MemoryVault` in tests

## Definition of done

- A test searches the database and the answers for the secret and finds nothing

## Related rules

[21-security](21-security.md), [37-data-privacy](37-data-privacy.md)
