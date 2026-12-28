---
covers: 35 backward compatibility
paths:
  - "src/infinexa/brand.*"
  - "web/src/brand.ts"
  - "src/infinexa/kernel/legacy.py"
  - "src/infinexa/persistence/older.py"
  - "src/infinexa/domain/workflow.py"
  - "src/infinexa/domain/apps.py"
  - "src/infinexa/domain/preferences.py"
  - "src/infinexa/extensions/manifest.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_product.py tests/test_apps.py tests/test_extensions.py tests/test_older.py tests/test_brand.py -n 6 -q
---
# Product identity and backward compatibility

## Purpose

Apps, extensions and settings of an earlier version keep working, also across a change of the name.

## Mandatory

- Who the product is stands only in `src/infinexa/brand.json`. Python reads it through `brand.py`, the interface through `brand.ts`, the build and the installer directly.
- Names that data, keys or other programs still use stand in `kernel/legacy.py`. They are read and never written for anything new.
- Versions of apps and workflows are never overwritten. A change adds a version.
- A new field has a default, and a definition without it keeps its fingerprint and its approval.
- An unknown choice in a stored preference counts as the standard, never as an error.

## Recommended

- Add a name instead of giving an old one a new meaning.

## Prohibited

- The name of the product as text in code, and an invented publisher, address or owner
- Renaming tables, ids or keys only because the product has another name
- Removing a capability, a field or a key that stored definitions may use

## Shared components and services

- `brand.json`, `kernel/legacy.py`, `persistence/older.py`
- `kernel/encoding.py` for fingerprints

## Definition of done

- A definition stored by the version before opens, and runs without new approval

## Related rules

[08-database-migrations](08-database-migrations.md), [18-dynamic-applications](18-dynamic-applications.md)
