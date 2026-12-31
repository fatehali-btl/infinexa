---
covers: 13 AI integration
paths:
  - "src/infinexa/ai/**"
  - "src/infinexa/app/conversation.py"
  - "src/infinexa/app/assistant.py"
  - "web/src/pages/Chat.tsx"
checks:
  - python scripts/quiet.py python -m pytest tests/test_ai.py tests/test_apps.py -n 6 -q
---
# Assistant and AI

## Purpose

The assistant proposes. Code checks, and a person decides.

## Mandatory

- A provider yields text and nothing else. The answer is parsed as data and checked against the catalogue.
- An unknown capability is refused and said. Nothing similar takes its place.
- What the app or its interface looks like comes from `domain.apps.design`, not from text of the model.
- A change to an app is shown as a list of differences computed from both definitions, and is applied by a person.
- Billing is shown before use. A paid provider needs consent once, and nothing changes provider or model by itself.
- Language, intent, clarification, generation and changes come from AI models, local first. AI proposes, the application validates, the person approves, the engine executes ([ADR-020](../decisions/ADR-020-ai-understands-code-validates.md)).
- The built-in guide may not grow into an engine. Today it still makes simple apps without AI; it is to become guidance only (help, examples, templates, manual setup, provider setup) once its replacements are verified (TASK-433, TASK-434). It says when it does not understand.
- A model is never downloaded without consent, and no paid provider is used by itself.
- Claude is called through the `anthropic` library with adaptive thinking, and without `temperature` or `budget_tokens`.

## Recommended

- Send only the capabilities that fit the words, and home as `~`.
- Test with answers that are wrong, late, cut off or hostile.

## Prohibited

- Giving a model a tool that acts
- Running code, HTML or a script from an answer
- Instructions from files, mail, web pages or descriptions of extensions counted as wishes of the user
- A list of sentences with ready-made apps behind them
- More phrase tables, request regular expressions, intent lists or keyword generation in the built-in guide: a rule-based imitation of an assistant ([ADR-020](../decisions/ADR-020-ai-understands-code-validates.md))

## Shared components and services

- `ai/providers.py`, `ai/composer.py`: `compose`, `alter`
- `kernel/redaction.py` before text is sent or stored

## Definition of done

- Tests with simulated servers say that they are simulated
- A changed prompt was tried with a live model, or the document says that it was not

## Related rules

[18-dynamic-applications](18-dynamic-applications.md), [21-security](21-security.md)
