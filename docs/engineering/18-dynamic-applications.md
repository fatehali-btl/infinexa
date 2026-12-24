---
covers: 18 dynamic applications
paths:
  - "src/autopilot_next/domain/apps.py"
  - "src/autopilot_next/domain/capabilities.py"
  - "src/autopilot_next/domain/data.py"
  - "src/autopilot_next/domain/formula.py"
  - "src/autopilot_next/app/data.py"
  - "src/autopilot_next/ai/composer.py"
  - "web/src/view/**"
  - "web/src/pages/AppPage.tsx"
  - "src/autopilot_next/ui/toolkit/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_apps.py tests/test_data.py -n 6 -q
  - python scripts/quiet.py npm --prefix web run e2e -- journey others tables records
---
# Apps made at runtime

## Purpose

One definition holds what an app asks, does and shows. No use case needs code.

## Mandatory

- An app is data: inputs, steps with bindings, trigger, view. `domain/apps.py` is the only description of it, version `autopilot.app/1`.
- The view uses the fixed blocks: form, text, results, summary, chart, files, history. A new block is general, checked on the server and drawn in `AppView.tsx`.
- Normal and technical view show and change the same definition.
- A saved app opens and runs without AI.
- Records are part of the same definition (`data`): entities, fields, rules, states, roles, balances, reports. The server checks every value, right and rule; the screen only shows them.
- A change of the data model keeps every record. What cannot be converted is refused, and nothing changes.
- Formulas are read and worked out by `domain/formula.py`. They are never executed as code.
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
- For records: `DataApps`, `domain/data.py` (`problems`, `migrate`), `DataView.tsx`

## Definition of done

- `others.spec.ts` still builds a combination that no code names
- `test_data.py` still passes unrelated apps through the same code

## Related rules

[13-ai-integration](13-ai-integration.md), [19-extension-development](19-extension-development.md), [04-frontend](04-frontend.md)
