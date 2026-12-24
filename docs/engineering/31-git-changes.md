---
covers: 31 Git and change management
paths:
  - ".gitignore"
  - ".github/**"
  - "docs/progress/**"
checks:
  - git status --short
---
# Changes in Git

## Purpose

The owner decides what becomes part of the history.

## Mandatory

- Look at `git status` before you start. Changes you did not make stay as they are.
- Commit, push or publish only after the owner said so for this change.
- A changed file is saved with the line endings that it had.

## Recommended

- Keep a change to one purpose. Propose the unrelated fault that you noticed instead of mixing it in.

## Prohibited

- Changing the history, forcing, or cleaning files that somebody else made

## Shared components and services

- `docs/progress/CHANGELOG.md`

## Definition of done

- The working tree holds only what belongs to the change

## Related rules

[00-global](00-global.md), [39-code-review](39-code-review.md)
