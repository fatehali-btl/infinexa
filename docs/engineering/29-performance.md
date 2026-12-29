---
covers: 29 performance
paths:
  - "src/**/*.py"
  - "web/src/**"
  - "scripts/benchmark.py"
checks:
  - python scripts/benchmark.py
---
# Performance

## Purpose

It feels immediate and does not slow the computer down.

## Mandatory

- Nothing in the interface waits for the network, Git, files or a model without showing it.
- Heavy libraries load where they are used, not at the start.
- Changes reach the page through one stream of events, and only the data that changed is asked for again.
- Measure before and after a change that is meant to be faster. For what runs, stores, draws or streams `task.py check` measures by itself, against the limits in `scripts/benchmark.py`.

## Recommended

- Draw at most a few hundred rows, and let the server filter.

## Prohibited

- Asking again in short intervals from the page
- A cache without a rule for when it ends

## Shared components and services

- `scripts/benchmark.py`, [PERFORMANCE_BASELINE](../testing/PERFORMANCE_BASELINE.md)

## Definition of done

- Numbers are written down with how they were measured

## Related rules

[04-frontend](04-frontend.md), [02-coding-standards](02-coding-standards.md)
