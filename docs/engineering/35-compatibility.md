---
covers: 35 backward compatibility
paths:
  - "src/autopilot_next/domain/workflow.py"
  - "src/autopilot_next/domain/apps.py"
  - "src/autopilot_next/domain/preferences.py"
  - "src/autopilot_next/extensions/manifest.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_product.py tests/test_apps.py tests/test_extensions.py -n 6 -q
---
# Backward compatibility

## Purpose

Apps, extensions and settings of an earlier version keep working.

## Mandatory

- Versions of apps and workflows are never overwritten. A change adds a version.
- A new field has a default, and a definition without it keeps its fingerprint and its approval.
- An unknown choice in a stored preference counts as the standard, never as an error.

## Recommended

- Add a name instead of giving an old one a new meaning.

## Prohibited

- Removing a capability, a field or a key that stored definitions may use

## Shared components and services

- `kernel/encoding.py` for fingerprints

## Definition of done

- A definition stored by the version before opens, and runs without new approval

## Related rules

[08-database-migrations](08-database-migrations.md), [18-dynamic-applications](18-dynamic-applications.md)
