---
covers: 33 packaging
paths:
  - "packaging/**"
  - "scripts/package.py"
  - "scripts/check_install.py"
  - "src/autopilot_next/self_check.py"
  - "src/autopilot_next/__init__.py"
  - "src/autopilot_next/__main__.py"
checks:
  - .\dev.ps1 build
  - python scripts/check_install.py
---
# Package and installation

## Purpose

A folder that works on a computer without Python and Node, and that can be updated and undone.

## Mandatory

- The build uses the locked libraries, contains the built interface and the licences of everything in it, and proves itself with `--self-check` before it replaces the last one.
- n8n is not part of it.

## Recommended

- Add a check to `self_check.py` for everything that only fails in a package.

## Prohibited

- Calling a system verified on which the package never ran

## Shared components and services

- `dist/build.json`, `dist/install-check.json`

## Definition of done

- Both commands passed for this build, and its hash is in [TEST_RESULTS](../testing/TEST_RESULTS.md)

## Related rules

[02-coding-standards](02-coding-standards.md), [30-testing](30-testing.md)
