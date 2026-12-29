---
covers: 16 workflow engine
paths:
  - "src/infinexa/engine/*.py"
  - "src/infinexa/scheduling/**"
  - "src/infinexa/domain/workflow.py"
  - "src/infinexa/domain/validation.py"
  - "src/infinexa/agent/executor.py"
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
- What a run may go on with is decided in one place, `persistence/recovery.py`, also after a change of the app and inside another app. It is
  worked out when it is shown and again at the start. A step keeps its result only when its settings, its approval and all it was built on are the same.
- What took effect is never repeated by going on. Where that would follow, going on is refused with the reason. A new run then says what happens
  a second time, and the server wants a clear yes (`again`).
- A run is gone on with once. A yes of a person counts only for what was shown.
- A step may retry by itself only when its capability is `repeatable`.
- An app that is a step has a run of its own, tied to that step by its start key. What became of it is what became of the step, also after a crash.
- A step for each found row needs a limit. More than that is refused before the first one, never cut off. Each row has its own result in `run_rows`, and all rows are written before the first one is done.
- Only the row that was at work when the process ended is unknown. A person answers for each such row.
- A proposed correction is a draft. It is never applied or approved by itself. Without AI only what the run recorded counts as a cause, and no other is guessed.
- The approval of an app covers what the apps do that it runs (`Workflows.covered`). A change at any depth asks again.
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
