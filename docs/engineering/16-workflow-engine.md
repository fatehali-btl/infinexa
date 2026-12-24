---
covers: 16 workflow engine
paths:
  - "src/autopilot_next/engine/*.py"
  - "src/autopilot_next/scheduling/**"
  - "src/autopilot_next/domain/workflow.py"
  - "src/autopilot_next/domain/validation.py"
  - "src/autopilot_next/agent/executor.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_engine.py tests/test_scheduling.py tests/test_domain.py -n 6 -q
---
# Workflows, triggers and recovery

## Purpose

A step takes effect once, only when approved, and its result is known or said to be unknown.

## Mandatory

- `Executor.run_step`: check approval and bindings, reserve folders, write “Running”, act, write the result.
- A start has a key that is unique for good. A schedule time or a set of files starts once.
- An outcome that is not known is “Unknown” and never repeated by itself.
- Repeating a run takes over what worked. Only failed and skipped steps run again.
- A step may retry by itself only when its capability is `repeatable`.
- One owner for each workflow, `local` or `n8n`. Only the owner keeps its schedule.
- A preview changes nothing and says what it could not check.

## Recommended

- Keep the engine small: order, conditions on results of steps, rows, parallel steps, retries.

## Prohibited

- Promising exactly once for an outside service
- An expression language inside definitions

## Shared components and services

- `run_step`, `Bindings`, `Calendar`

## Definition of done

- Tests kill, repeat and cancel the new behaviour

## Related rules

[17-n8n-integration](17-n8n-integration.md), [20-desktop-agent](20-desktop-agent.md), [07-database](07-database.md)
