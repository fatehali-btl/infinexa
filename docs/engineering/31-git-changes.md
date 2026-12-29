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

Only what was checked and looked at becomes part of the history, without waiting for a person.

## Mandatory

- Look at `git status` before you start. Changes you did not make stay as they are.
- Commit and push after `python scripts/task.py done` allowed it, with its lines at the end of the message. Nobody has to be asked. A hook refuses a push to `main` without them, and the first step on GitHub fails.
- The first line of a commit names its TASK or BUG.
- After a push, look at the result of the checks on GitHub when it can be reached. A failure there is the next task.
- A changed file is saved with the line endings that it had.

## Recommended

- Keep a change to one purpose. Propose the unrelated fault that you noticed instead of mixing it in.

## Prohibited

- Changing the history, forcing, `--no-verify`, or cleaning files that somebody else made
- Releases, tags and the installed program of the owner without the owner's word

## Shared components and services

- `scripts/task.py`, `docs/progress/CHANGELOG.md`

## Definition of done

- The working tree holds only what belongs to the change

## Related rules

[00-global](00-global.md), [39-code-review](39-code-review.md)
