---
covers: 44 triggers
paths:
  - "src/infinexa/scheduling/**"
  - "src/infinexa/domain/workflow.py"
  - "src/infinexa/agent/server.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_starts.py tests/test_scheduling.py -n 6 -q
---
# What starts an app

## Purpose

One event starts one run, and only of an approved app.

## Mandatory

- A new kind is one model in `domain/workflow.py`, one watcher or caller, and one line in the start chooser.
- Every start has a key that is unique for good, so that the same event cannot start twice.
- Circles of apps that start each other, by following or as a step, are refused when saving.
- What happened while the computer was off follows the choice of the person, and is never made up for silently.

## Recommended

- Wait until a file is complete before it counts as new.

## Prohibited

- A caller from outside that passes parameters, paths or commands
- A schedule in both engines

## Shared components and services

- `scheduling/watch.py`, `scheduling/scheduler.py`

## Definition of done

- Tests cover the same event twice, a restart in between and an app that was switched off

## Related rules

[16-workflow-engine](16-workflow-engine.md), [17-n8n-integration](17-n8n-integration.md)
