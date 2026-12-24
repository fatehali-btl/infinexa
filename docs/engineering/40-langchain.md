---
covers: 40 LangChain
paths:
  - "src/autopilot_next/ai/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_ai.py -n 6 -q
---
# LangChain

## Purpose

LangChain Core gives messages and streams a common form, and nothing more.

## Mandatory

- Only LangChain Core and LangGraph are used. Providers are called through their own official library or HTTP.
- The path of LangGraph is the only use of LangChain. It keeps no conversation of its own.

## Recommended

- Use a plain function where a chain has one link.

## Prohibited

- Tools, agents or loaders of LangChain that act or read by themselves
- Sending traces to a service

## Shared components and services

- `ai/planner.py`, `ai/providers.py`

## Definition of done

- The answer of each provider is tested with a simulated server that says so

## Related rules

[13-ai-integration](13-ai-integration.md), [14-langgraph](14-langgraph.md)
