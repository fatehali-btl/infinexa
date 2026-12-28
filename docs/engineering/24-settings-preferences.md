---
covers: 24 settings and preferences
paths:
  - "src/autopilot_next/domain/preferences.py"
  - "web/src/pages/Settings.tsx"
  - "web/src/commands.ts"
  - "web/src/pages/Palette.tsx"
  - "web/src/places.ts"
checks:
  - python scripts/quiet.py python -m pytest tests/test_server.py -n 6 -q
  - npm --prefix web test
  - python scripts/quiet.py npm --prefix web run e2e -- shell
---
# Preferences and shortcuts

## Purpose

Settings that can be found, understood, reset, and that all have an effect.

## Mandatory

- A preference is one entry in `PREFERENCES`: type, default, limits, scopes, section, words for the search. The page is made from it.
- Order of values: what the person chose, then the workspace, then the default. The page says so when it is not the standard.
- A category has a symbol and a sentence in `GROUPS`, a section a symbol in `SECTIONS`, both in `Settings.tsx`.
- A row has the label and below it the description on the left, the control on the right, all ending at one line. Going back to the standard is in the menu behind it.
- How something looks is chosen by pictures (`Choices`) and applies at once, so that the interface itself is the preview.
- The search is in the sidebar and finds settings, parts and shortcuts of all categories.
- A test fails when nothing in the interface reads a preference.
- What works only on this computer is not offered elsewhere.

## Recommended

- Choose a good default instead of adding a setting.

## Prohibited

- A setting for something that is not built

## Shared components and services

- `useStudio().preference`, `problemWith`, `shortcutOf`

## Definition of done

- It has an effect at once and after a restart

## Related rules

[04-frontend](04-frontend.md), [09-ui-ux](09-ui-ux.md)
