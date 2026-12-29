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
- A reviewer is an agent with the role, says what was looked at, tried and found, and ends with `REVIEW <ID> <mark> pass` or `fail`. `python scripts/task.py state` shows the mark, and the gate reads the answer itself.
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
