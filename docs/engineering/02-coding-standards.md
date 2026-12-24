---
covers: 02 coding standards
paths:
  - "**/*.py"
  - "**/*.ts"
  - "**/*.tsx"
  - "pyproject.toml"
  - "requirements/**"
  - "web/package.json"
  - "web/package-lock.json"
  - "web/tsconfig.json"
  - "web/eslint.config.js"
  - "dev.ps1"
checks:
  - .\dev.ps1 test unit
---
# Code and libraries

## Purpose

Code that the next person understands and that the tools can check.

## Mandatory

- Python 3.12 with types everywhere, checked by pyright. TypeScript in strict mode with `noUncheckedIndexedAccess`.
- Names are ordinary words. Comments say why, not what.
- Data that crosses a border is a pydantic model that refuses unknown fields, or a frozen dataclass inside.
- Python: modules and functions `snake_case`, classes `PascalCase`. Web: components and their files `PascalCase`, hooks `useX`, other files lower case.
- Errors for people are `ValueError` with a full sentence. Tests are named as statements: `test_a_change_after_approval_needs_a_new_one`.

## Recommended

- Split a file when it has two reasons to change, not at a number of lines.
- Pass what a class needs into its constructor.

## Prohibited

- `# type: ignore`, `@ts-ignore` or a rule switched off to hide an error. A `noqa` names one rule and its reason
- A limit of allowed errors or warnings
- `except` that neither acts nor logs
- Code that nothing uses, and placeholders

## Shared components and services

- `kernel/encoding.py`, `kernel/programs.py`, `kernel/places.py`
- `web/src/api.ts`, `web/src/studio.tsx`, `web/src/parts.tsx`

## Definition of done

- ruff, pyright, tsc and eslint report nothing

## Related rules

[00-global](00-global.md), [29-performance](29-performance.md)
