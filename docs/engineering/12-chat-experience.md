---
covers: 12 chat experience
paths:
  - "web/src/pages/Chat.tsx"
  - "web/src/view/Safe.tsx"
  - "web/src/view/Surface.tsx"
  - "src/autopilot_next/app/conversation.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_ai.py tests/test_starts.py -n 6 -q
  - python scripts/quiet.py npm --prefix web run e2e -- chat journey
---
# Chat

## Purpose

A conversation that never loses anything and never acts by itself.

## Mandatory

- Text of the person stays until it is sent. A new answer never replaces what was typed into the draft.
- An answer that is being written can be stopped, and what came stays.
- The view follows the answer only while the person is at the end.
- Markdown goes through `Safe`: no HTML, no pictures from elsewhere, code only coloured and copied.
- The list of chats is a `Sidebar`. A new chat has question, box and examples together in the middle. Afterwards the box is below and the name of the chat above.
- Usage is shown only when the provider said it.

## Recommended

- Ask for what is missing with a form instead of a question in text.

## Prohibited

- A button in an answer that approves or runs

## Shared components and services

- `Safe`, `Code`, `useCopy`, `Surface`, `PlaceDialog`

## Definition of done

- The chat works without AI, with the built-in guide

## Related rules

[13-ai-integration](13-ai-integration.md), [15-a2ui](15-a2ui.md), [43-memory-suggestions](43-memory-suggestions.md)
