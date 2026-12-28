---
covers: 12 chat experience
paths:
  - "web/src/pages/Chat.tsx"
  - "web/src/view/Talk.tsx"
  - "web/src/view/Assistant.tsx"
  - "web/src/view/blocks.ts"
  - "web/src/writing.ts"
  - "web/src/kept.ts"
  - "src/infinexa/app/answers.py"
  - "web/src/view/Safe.tsx"
  - "web/src/view/Surface.tsx"
  - "src/infinexa/app/conversation.py"
checks:
  - python scripts/quiet.py python -m pytest tests/test_ai.py tests/test_streaming.py tests/test_starts.py -n 6 -q
  - python scripts/quiet.py npm --prefix web run e2e -- --project=streaming --project=restart --project=chat --project=journey
---
# Chat

## Purpose

A conversation that never loses anything and never acts by itself.

## Mandatory

- Text of the person stays until it is sent. A new answer never replaces what was typed into the draft.
- The message of the person is on the screen at once, also before the server has it. It comes back into the box when it could not be sent.
- An answer appears as it arrives, from the provider to the screen, in one element that stays the same when it is complete. Text that is complete already is never played in pieces. A provider that answers in one piece is named as such.
- What is shown as activity was sent by the part of the program that began it. Never thoughts of a model, prompts or keys, and never a step that did not happen.
- Stop works at once, also before the first word and before the chat has a number. It closes the connection to the provider. What came stays, with the reason why the answer ended.
- Each answer has a number in its chat. A part of an older or stopped answer, or of another chat, is never shown.
- An app, a form or a proposal is checked and shown only when it is complete. Until then the activity says that it is being designed.
- An ordinary question gets an ordinary answer and changes no draft.
- In a window up to 900 pixels the chat has all the room, and the app lies over it when it is asked for.
- The view follows the answer only while the person is at the end. Scrolling up or marking text ends that at once, and a button leads back.
- Markdown goes through `Safe`: no HTML, no pictures from elsewhere, code only coloured and copied.
- The list of chats is a `Sidebar`. A new chat has question, box and examples together in the middle. Afterwards the box is below and the name of the chat above.
- Usage is shown only when the provider said it.
- The assistant has one name, `ASSISTANT` in `brand.py` and `brand.ts`. Beside a page it is the same chat, and it never shows the chat of another project.

## Recommended

- Ask for what is missing with a form instead of a question in text.

## Prohibited

- A button in an answer that approves or runs

## Shared components and services

- `Safe`, `Code`, `useCopy`, `Surface`, `PlaceDialog`, `Talk`, `useTalk`, `useFollow`, `useKept`, `Shared`, `Assistant`

## Definition of done

- The chat works without AI, with the built-in guide
- `streaming.spec.ts` passes: the first words are on the screen while the model waits at a gate
- After a change of the way from the provider to the screen, `measure.spec.ts` was compared with [PERFORMANCE_BASELINE](../testing/PERFORMANCE_BASELINE.md)

## Related rules

[13-ai-integration](13-ai-integration.md), [15-a2ui](15-a2ui.md), [43-memory-suggestions](43-memory-suggestions.md)
