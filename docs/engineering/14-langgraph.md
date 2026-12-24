---
covers: 14 LangGraph
paths:
  - "src/autopilot_next/ai/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_ai.py -n 6 -q
---
# LangGraph

## Purpose

The path of an answer is written down, bounded and can be stopped.

## Mandatory

- LangGraph runs write → check → at most one correction. Its state holds no secrets and is not a second store.

## Recommended

- Keep a node to one job, and test it without the graph.

## Prohibited

- A loop without an upper limit
- A node that changes files, programs or the database

## Shared components and services

- `ai/planner.py`

## Definition of done

- A test covers the correction, its limit and stopping

## Related rules

[13-ai-integration](13-ai-integration.md), [40-langchain](40-langchain.md)
