---
covers: 32 dependency management
paths:
  - "pyproject.toml"
  - "requirements/**"
  - "web/package.json"
  - "web/package-lock.json"
checks:
  - .\dev.ps1 test unit
  - python scripts/package.py
---
# Libraries

## Purpose

Few libraries, each of them known, pinned and allowed.

## Mandatory

- Python libraries: change `requirements/*.in`, then `uv pip compile` with hashes. Web libraries: exact versions and the lock file.
- A new library needs a licence that allows distribution, and a task that is not a few lines of our own.

## Recommended

- Look at the size of the package after adding one.

## Prohibited

- A version range, or a library without a licence file in the package

## Shared components and services

- `requirements/*.in`, `web/package-lock.json`

## Definition of done

- The package contains its licence

## Related rules

[02-coding-standards](02-coding-standards.md), [33-packaging-deployment](33-packaging-deployment.md)
