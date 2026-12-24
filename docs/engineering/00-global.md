---
covers: 00 global
paths:
  - "**"
checks:
  - .\dev.ps1 test
---
# Global rules

## Purpose

What holds for every change, whoever makes it.

## Mandatory

- Read [AGENTS.md](../../AGENTS.md) first. Its “Rules that never change” stand above everything here.
- Find the rules for your files with `python scripts/rules.py for changed` and read only those.
- Search for an existing part before you write a new one.
- Say exactly which checks ran and what they showed. Keep simulated, live, blocked, failed and verified apart.

## Recommended

- Prefer removing code to adding an option.

## Prohibited

- Weakening, skipping or deleting a test so that the result looks good
- Changing anything of the earlier product `D:\Utilities\AutoPilotStudio`

## Shared components and services

- `dev.ps1` is the only entry for install, start, test and build
- `scripts/check.py` runs all checks, `scripts/rules.py` finds the rules

## Definition of done

- `.\dev.ps1 test` passes on the final state
- [BACKLOG](../sdlc/BACKLOG.md), [TEST_RESULTS](../testing/TEST_RESULTS.md) and [SESSION_HANDOVER](../progress/SESSION_HANDOVER.md) are true again

## Related rules

[01-architecture](01-architecture.md), [02-coding-standards](02-coding-standards.md), [30-testing](30-testing.md)
