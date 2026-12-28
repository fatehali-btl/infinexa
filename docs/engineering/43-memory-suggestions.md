---
covers: 43 memory and suggestions
paths:
  - "src/infinexa/app/suggestions.py"
  - "src/infinexa/app/conversation.py"
  - "src/infinexa/persistence/**"
  - "web/src/pages/Settings.tsx"
  - "web/src/pages/Home.tsx"
checks:
  - python scripts/quiet.py python -m pytest tests/test_starts.py tests/test_server.py -n 6 -q
---
# Memory and suggestions

## Purpose

The assistant knows only what the person told it, and only offers.

## Mandatory

- Memory holds names that a person taught it, for themselves, a workspace, a project, an app or a chat. Whoever may see the place sees its entries, whoever may edit it changes, switches off and forgets them. Personal entries are seen by nobody else.
- What the assistant is told is put together in `app/context.py` only, within its budget. What was left out is named, and a person can look at all of it.
- Something said in a chat of a project is remembered in that project, never for the person.
- A secret is refused.
- Suggestions are off until they are switched on, and look only at runs of the person’s own apps.
- A suggestion opens a proposal in the chat. Its change needs review and approval like any other.

## Recommended

- Say from what a suggestion follows.

## Prohibited

- Watching keys, windows, files or programs to find suggestions
- Learning something without being told

## Shared components and services

- `suggestions.current`, `app/context.py`, `Remembered`, `Shared`

## Definition of done

- Tests cover another person, another project, a secret, declining and putting off

## Related rules

[37-data-privacy](37-data-privacy.md), [12-chat-experience](12-chat-experience.md)
