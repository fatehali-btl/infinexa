---
covers: 03 project structure
paths:
  - "src/**"
  - "web/**"
  - "scripts/**"
  - "tests/**"
checks:
  - python scripts/rules.py check
  - python scripts/quiet.py python -m pytest tests/test_architecture.py -q
---
# Where files belong

## Purpose

A part is found where one expects it.

## Mandatory

- Put a file beside what it works with: `domain` for rules without side effects, `app` for use cases, `persistence` for tables.
- `web/src/pages` holds one file for each place, `web/src/view` what several pages or generated apps share.
- Working files and results of checks go to `.work`, which is ignored. `python scripts/clean.py --delete` removes the old ones after each task.

## Recommended

- Name a file after what it answers.

## Prohibited

- A folder for one use case, or a second place for the same purpose

## Shared components and services

- The packages and their borders are listed in `tests/test_architecture.py`

## Definition of done

- `python scripts/rules.py check` finds a rule for every new file

## Related rules

[01-architecture](01-architecture.md), [02-coding-standards](02-coding-standards.md)
