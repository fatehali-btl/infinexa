---
covers: 20 desktop agent
paths:
  - "src/infinexa/agent/**"
  - "src/infinexa/kernel/**"
  - "src/infinexa/app/agent_client.py"
  - "src/infinexa/server/computer.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_process.py tests/test_lifecycle.py tests/test_guard.py tests/test_engine.py -n 6 -q
---
# Work on the computer

## Purpose

The one part that touches files, programs and repositories of a person.

## Mandatory

- Loopback only, a new key for each start, sealed for the account, `Origin` and `Host` checked, fixed routes.
- A caller names a workflow or a step that was approved. There is no route for a command, a path or a script.
- Git: never touch a working tree with open changes, merge in a detached worktree, never force.
- Files: write beside and rename, do not follow links, do not replace what was not approved.
- Programs start without a shell, in a job object, with a time limit.
- Whoever ends the background process on purpose uses `AgentClient.quit`. Any other end is a loss, and the guard starts it again, also one that ended before the guard's first look (its note is still there and no end was asked for).

## Recommended

- Report progress often enough that a person sees it moves.

## Prohibited

- Reading keys, windows or the screen of the user

## Shared components and services

- `kernel/losses.py`, `kernel/itself.py`, `kernel/programs.py`, `kernel/single.py`, `kernel/sealed.py`, `kernel/vault.py`

## Definition of done

- Real files and repositories in temporary folders prove it, and also the failure in the middle

## Related rules

[16-workflow-engine](16-workflow-engine.md), [21-security](21-security.md)
