---
covers: 38 localisation
paths:
  - "web/src/**"
  - "src/autopilot_next/ai/composer.py"
checks:
  - npm --prefix web test
  - python scripts/quiet.py python -m pytest tests/test_domain.py tests/test_starts.py -n 6 -q
---
# Language

## Purpose

Requests in English, Hindi and Hinglish mean the same. The interface is in English.

## Mandatory

- The built-in guide turns other wordings into the English ones in one table, `_HINDI`, never with a second path.
- Paths and quoted text are not translated.
- Times follow `times.ts`: the chosen form, else the language of the browser.

## Recommended

- Add a sentence as a test together with every new wording.

## Prohibited

- Claiming a language in the interface that has no complete texts

## Shared components and services

- `plain`, `ago`, `timeOf`

## Definition of done

- The sentence is a case in the tests in all three forms

## Related rules

[09-ui-ux](09-ui-ux.md), [13-ai-integration](13-ai-integration.md)
