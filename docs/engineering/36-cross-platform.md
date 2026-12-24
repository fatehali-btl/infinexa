---
covers: 36 cross-platform
paths:
  - "src/autopilot_next/kernel/**"
  - "src/autopilot_next/agent/**"
  - "packaging/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_architecture.py -q
---
# Several systems

## Purpose

Windows works today, and nothing stands in the way of the others.

## Mandatory

- Everything that depends on the system is in `kernel`. Say “not verified” for a system on which it never ran.
- A preference or capability of one system names it and is not shown on the others.

## Recommended

- Use `pathlib` and the places in `kernel/places.py`.

## Prohibited

- Interfaces of Windows outside `kernel` and `agent/operations`

## Shared components and services

- `kernel/places.py`, `kernel/desktop.py`, `kernel/programs.py`

## Definition of done

- [BLOCKERS](../progress/BLOCKERS.md) names every system that was not tried

## Related rules

[20-desktop-agent](20-desktop-agent.md), [33-packaging-deployment](33-packaging-deployment.md)
