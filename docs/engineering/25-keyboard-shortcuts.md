---
covers: 25 keyboard shortcuts
paths:
  - "web/src/commands.ts"
  - "web/src/App.tsx"
  - "web/src/pages/Palette.tsx"
  - "web/src/pages/Settings.tsx"
checks:
  - npm --prefix web test
  - python scripts/quiet.py npm --prefix web run e2e -- shell workspace apps
---
# Commands and shortcuts

## Purpose

Everything frequent works from the keyboard, and each person decides with which keys.

## Mandatory

- Commands are one list in `commands.ts`. Pages say with `useCommand` what a command does while they are open.
- A shortcut that is taken, or kept by the browser, is refused with the reason.
- A command with `field: true` leaves its keys to the text while somebody types.
- Every command is in the search of commands and in Settings.

## Recommended

- Give keys only to what is done often.

## Prohibited

- A command that approves, deletes or confirms
- `addEventListener("keydown")` in a page

## Shared components and services

- `COMMANDS`, `useCommand`, `shortcutOf`, `problemWith`, `shown`

## Definition of done

- `units.test.ts` finds no conflict, and [SHORTCUTS](../architecture/SHORTCUTS.md) is made again

## Related rules

[24-settings-preferences](24-settings-preferences.md), [11-accessibility](11-accessibility.md)
