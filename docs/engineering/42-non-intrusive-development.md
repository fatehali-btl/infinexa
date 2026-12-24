---
covers: 42 non-intrusive development
paths:
  - "scripts/**"
  - "dev.ps1"
  - "tests/**"
  - "web/e2e/**"
  - "src/autopilot_next/kernel/desktop.py"
checks:
  - python scripts/quiet.py python -c "print(1)"
---
# Working while somebody uses this computer

## Purpose

The person at this computer notices nothing of development and tests.

## Mandatory

- Start every test, build, packaged program and browser through `scripts/check.py`, `scripts/quiet.py` or `dev.ps1`: own window station and clipboard, low priority, bounded number of processes.
- With `AUTOPILOT_NEXT_QUIET` nothing opens Explorer, a browser, a sound or a notification.
- End only processes that you started, by their number.
- A test on the real desktop needs a yes of the person for this one time.

## Recommended

- Leave at least half of the processors free.

## Prohibited

- Moving mouse or focus, typing, the clipboard, or changing settings of Windows
- Starting or ending anything of the earlier product

## Shared components and services

- `scripts/quiet.py`, `scripts/check.py`, `kernel/desktop.py`

## Definition of done

- `tests/test_architecture.py` finds no visible start in tests and scripts

## Related rules

[41-headless-testing](41-headless-testing.md), [30-testing](30-testing.md)
