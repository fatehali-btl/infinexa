---
covers: 10 design system
paths:
  - "web/src/theme.ts"
  - "web/src/parts.tsx"
  - "web/src/base.css"
  - "web/src/view/Splitter.tsx"
  - "web/src/pages/Showcase.tsx"
checks:
  - npm --prefix web test
  - python scripts/check.py ui
---
# Design system

## Purpose

One set of parts, in every theme, at every size.

## Mandatory

- Fluent UI 9 is the only library of parts. Colours, spacing and type come from its tokens.
- Each accent in `ACCENTS` keeps the contrast of 4.5 in both themes. `units.test.ts` calculates it.
- Panels between which a person divides the room use `Splitter`, which works with mouse and keys.
- A shared part is on `/components` with every state.

## Recommended

- Spacing in steps of 4 pixels from the tokens.

## Prohibited

- A fixed colour outside `theme.ts` and the colours of code in `base.css`
- A second library of parts or icons

## Shared components and services

- `parts.tsx`: `Page`, `Ask`, `Empty`, `Loading`, `StateMark`, `AppState`, `Icon`, `Soft`
- `/components` shows every shared part in the chosen theme
- `theme.ts` for the four themes

## Definition of done

- `looks.spec.ts` passes in light, dark and high contrast

## Related rules

[09-ui-ux](09-ui-ux.md), [11-accessibility](11-accessibility.md)
