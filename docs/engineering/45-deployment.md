---
covers: 45 deployment
paths:
  - "scripts/check_install.py"
  - "packaging/**"
  - "src/autopilot_next/__main__.py"
checks:
  - python scripts/check.py package
---
# Installing and updating

## Purpose

An update can be undone, and nobody loses data.

## Mandatory

- Installing needs no administrator, ends the running program properly, and keeps the version before.
- Data and keys stay when the program is removed.
- Removing takes away the entry for signing in only when it belongs to this installation.

## Recommended

- Try update and going back with data of the version before.

## Prohibited

- Ending processes by name
- Publishing or signing without a yes of the owner

## Shared components and services

- `scripts/check_install.py`

## Definition of done

- Install, update, going back and removing passed in a temporary folder

## Related rules

[33-packaging-deployment](33-packaging-deployment.md), [36-cross-platform](36-cross-platform.md)
