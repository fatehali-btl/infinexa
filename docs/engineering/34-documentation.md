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
- Only what is true now stays. Replace the old number, state or plan; do not add the new one below it. Git has the history. Decisions stay, and one that no longer holds says what replaced it.
- What is finished leaves the backlog. What a user notices goes into the changelog, in one line.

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
