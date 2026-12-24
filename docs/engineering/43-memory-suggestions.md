---
covers: 43 memory and suggestions
paths:
  - "src/autopilot_next/app/suggestions.py"
  - "src/autopilot_next/app/conversation.py"
  - "src/autopilot_next/persistence/**"
  - "web/src/pages/Settings.tsx"
  - "web/src/pages/Home.tsx"
checks:
  - python scripts/quiet.py python -m pytest tests/test_starts.py tests/test_server.py -n 6 -q
---
# Memory and suggestions

## Purpose

The assistant knows only what the person told it, and only offers.

## Mandatory

- Memory holds names that the person taught it. They see, change and delete each entry, and others cannot.
- A secret is refused.
- Suggestions are off until they are switched on, and look only at runs of the person’s own apps.
- A suggestion opens a proposal in the chat. Its change needs review and approval like any other.

## Recommended

- Say from what a suggestion follows.

## Prohibited

- Watching keys, windows, files or programs to find suggestions
- Learning something without being told

## Shared components and services

- `suggestions.current`, `conversation.recall`

## Definition of done

- Tests cover another person, a secret, declining and putting off

## Related rules

[37-data-privacy](37-data-privacy.md), [12-chat-experience](12-chat-experience.md)
