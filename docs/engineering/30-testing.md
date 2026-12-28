---
covers: 30 testing
paths:
  - "tests/**"
  - "web/e2e/**"
  - "web/src/**/*.test.ts"
  - "scripts/check.py"
  - ".github/**"
checks:
  - .\dev.ps1 test
---
# Tests

## Purpose

Tests that would have found the fault, and reports that are true.

## Mandatory

- Data only in temporary folders with `INFINEXA_HOME`. Repositories, workbooks and sites are made by the test.
- A test ends every process that it started.
- Use the real thing where possible: Git, files, processes, SQLite, HTTP, the browser. Say in the name or text when it is simulated.
- Find controls like a person does, by role and name.
- What should happen before something else is tested with a gate that the test opens, not with time. `web/e2e/model.ts` is a model whose every piece can wait.
- A failure is explained before anything is run again. There are no automatic repetitions.
- Every fixed defect gets a test that failed before.
- `sizes.spec.ts` shows every page with real content at 1366×768, 1920×1080, 2560×1440, 820×1180 and 390×844 in light and dark. It fails when something is cut off, wider than the window, centred without need, or has another layout than the rules name. How pictures are taken and looked at: [46-visual-review](46-visual-review.md).

## Recommended

- Test one journey from beginning to end rather than ten pictures of it.
- Independent files run at the same time, so they share nothing.

## Prohibited

- Fixed waiting times instead of waiting for a state
- A paid provider or a real account in a test

## Shared components and services

- `tests/helpers.py`, `web/e2e/server.ts`, `web/e2e/build.ts`

## Definition of done

- It ran in the complete suite and is in [TEST_RESULTS](../testing/TEST_RESULTS.md)

## Related rules

[00-global](00-global.md), [11-accessibility](11-accessibility.md)
