---
covers: 38 localisation
paths:
  - "web/src/**"
  - "src/infinexa/ai/composer.py"
checks:
  - npm --prefix web test
  - python scripts/quiet.py python -m pytest tests/test_domain.py tests/test_starts.py -n 6 -q
---
# Language

## Purpose

Infinexa is for people in any language. No language is special in the code, no list of languages decides what a person may write, and what is offered is what is implemented. The interface is in English today; the words for other languages are added in one place, not spread through the code.

## Mandatory

- No rule, regular expression or word list decides the language of a person as a whole. A language word list is a known example for the built-in guide only, never the way a request is understood.
- Unicode is the default: text is normalised (NFKC) and case folded before it is compared, letters are Unicode letters (`\w` with the Devanagari and other ranges as needed), and combining marks stay with their letters.
- Paths, commands, URLs, branch and repository names, file names and identifiers are never translated, and they are kept whatever language the sentence uses.
- The language of the answer follows the message, or the language the person chose. It is a separate setting from the display language, the regional format and the time zone.
- Text that is not understood gets an honest answer and a question. Nothing switches to a paid provider by itself.
- A language is offered only when its texts are complete and tested. Help and the provider capability list say which languages the provider supports.
- Times follow `times.ts`: the chosen form, else the language of the browser.
- The language cases are examples in the tests: English, Hindi in Devanagari, Hinglish, Gujarati, mixed sentences, Japanese, right-to-left text, Unicode file names and language changes during a conversation. They are not a supported list.

## Recommended

- Add a sentence as a test together with every new wording of the interface and of validation. Request wordings of the built-in guide are not added ([ADR-020](../decisions/ADR-020-ai-understands-code-validates.md)).

## Prohibited

- Claiming a language in the interface that has no complete texts

## Shared components and services

- `plain`, `ago`, `timeOf`

## Definition of done

- The sentence is a case in the tests, in each language that the change concerns

## Audit of 2026-12-29

What was found, and the task that does each part. Related: [BACKLOG](../sdlc/BACKLOG.md).

| Where | What was there | Task |
|---|---|---|
| `ai/planner.py` prompt, `ui/pages/home.py` | A fixed list of three languages | Done in TASK-383 |
| `ai/composer.py` `_HINDI` | One manual table of Hindi and Hinglish words for the built-in guide | ADR-020, TASK-434 (no growth, audit); TASK-375 is superseded |
| `app/conversation.py`, `app/context.py` | Regular expressions for remember, question, change and apps requests in Hindi and English | ADR-020, TASK-434 (no growth, audit); TASK-376 is superseded |
| `domain/related.py`, `ai/recall.py` | Stop words in English and Hindi; related chats | TASK-377, BUG-106, BUG-108, BUG-110, BUG-105, BUG-111 |
| `kernel/redaction.py` | Labels of secrets in English and Hindi | BUG-115, TASK-322, BUG-095 |
| `extensions/manifest.py`, `domain/capabilities.py` | Only Latin and Devanagari letters in search | TASK-378 |
| Settings | No explicit AI response language | TASK-379 |
| Interface and locale | No translatable resources, time-zone and format preferences apart | TASK-380 |
| Regression tests | Examples for the languages above | TASK-381 |
| `ai/guide.py` offline | Honest clarification when a request is not understood | BUG-116 |

## Related rules

[09-ui-ux](09-ui-ux.md), [13-ai-integration](13-ai-integration.md)
