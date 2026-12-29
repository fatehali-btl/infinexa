---
covers: 39 code review
paths:
  - "src/**"
  - "web/src/**"
  - "scripts/**"
  - ".github/**"
checks:
  - .\dev.ps1 test
---
# Reviewing a change

## Purpose

A second look finds what the first one took for granted.

## Mandatory

- Read your own final diff once from beginning to end before you call the work done: correctness, permissions, unused code, wording.
- Look at each file with the rules that fit it.
- A reviewer says what was looked at, tried and found. The lead keeps the result with `python scripts/task.py review`.
- Try to break it: another workspace, a role without the right, no network, the same thing twice.

## Recommended

- Report the fault with input and result, not as an opinion.

## Prohibited

- Approving a change whose tests were not run

## Shared components and services

- `python scripts/rules.py for changed`

## Definition of done

- Each finding is fixed, or is in [BACKLOG](../sdlc/BACKLOG.md)

## Related rules

[00-global](00-global.md), [30-testing](30-testing.md)
