---
covers: 41 headless testing
paths:
  - "tests/**"
  - "web/e2e/**"
  - "web/playwright.config.ts"
  - "scripts/check.py"
  - "scripts/quiet.py"
  - "scripts/check_window.py"
  - "scripts/check_lifecycle.py"
  - "scripts/program_log.py"
checks:
  - python scripts/check.py ui
  - python scripts/check.py package
---
# Tests without a window

## Purpose

Everything that can be tested without a person is tested where no person sees it.

## Mandatory

- The browser is headless, with a new and empty profile for each test.
- A program with a window runs on the desktop of `scripts/quiet.py`, never on the one of the person.
- What needs a real desktop, sound, screen reader or second screen is listed in [INTERACTIVE](../testing/INTERACTIVE.md) as pending, and is never counted as passed.

## Recommended

- Replace loudspeaker and clipboard in the browser by a counter.

## Prohibited

- `headless: false`, `--headed`, `slowMo` or a person’s own browser profile

## Shared components and services

- `web/e2e/server.ts`, `web/e2e/build.ts`, `tests/conftest.py`

## Definition of done

- The watcher in `quiet.py` saw no window

## Related rules

[30-testing](30-testing.md), [42-non-intrusive-development](42-non-intrusive-development.md)
