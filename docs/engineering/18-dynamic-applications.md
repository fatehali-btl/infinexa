---
covers: 18 dynamic applications
paths:
  - "src/autopilot_next/domain/apps.py"
  - "src/autopilot_next/domain/capabilities.py"
  - "src/autopilot_next/ai/composer.py"
  - "web/src/view/**"
  - "web/src/pages/AppPage.tsx"
  - "src/autopilot_next/ui/toolkit/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_apps.py -n 6 -q
  - python scripts/quiet.py npm --prefix web run e2e -- journey others tables
---
# Apps made at runtime

## Purpose

One definition holds what an app asks, does and shows. No use case needs code.

## Mandatory

- An app is data: inputs, steps with bindings, trigger, view. `domain/apps.py` is the only description of it, version `autopilot.app/1`.
- The view uses the fixed blocks: form, text, results, summary, chart, files, history. A new block is general, checked on the server and drawn in `AppView.tsx`.
- Normal and technical view show and change the same definition.
- A saved app opens and runs without AI.
- A change of behaviour makes a version that needs approval. A change of the view alone does not.
- Clean and check every definition on the server, also from our own interface and from an import.

## Recommended

- Improve the description of a capability before you teach the composer an exception.
- Try a new block with an app that nobody planned.

## Prohibited

- A page, component or branch for a named use case
- JavaScript, HTML, CSS or handlers inside a definition
- A template that is not an ordinary definition

## Shared components and services

- `design`, `check`, `build`, `clean_values`, `differences`, `gaps`

## Definition of done

- `others.spec.ts` still builds a combination that no code names

## Related rules

[13-ai-integration](13-ai-integration.md), [19-extension-development](19-extension-development.md), [04-frontend](04-frontend.md)
