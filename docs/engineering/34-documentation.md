---
covers: 34 documentation
paths:
  - "docs/**"
  - "*.md"
checks:
  - python scripts/rules.py check
---
# Documents

## Purpose

Documents are short, and true today.

## Mandatory

- Update the documents that the change makes wrong, in the same change.
- A list that follows from the code is made from it: `python scripts/catalogue.py write`.

## Recommended

- Write documents in tables and short sentences. Link instead of repeating.

## Prohibited

- Describing planned work as if it existed

## Shared components and services

- `scripts/rules.py`, `scripts/catalogue.py`

## Definition of done

- Every link leads somewhere

## Related rules

[00-global](00-global.md)
