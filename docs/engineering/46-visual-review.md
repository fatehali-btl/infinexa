---
covers: 46 visual review
paths:
  - "web/src/**"
  - "web/e2e/**"
  - "scripts/gallery.py"
  - "scripts/gallery.html"
checks:
  - .\dev.ps1 screenshots
---
# Pictures of every change

## Purpose

Nobody has to ask how it looks now. There is one place with the newest pictures, and somebody looked at them.

## Mandatory

- After each change that a person can see, also one of the server that shows in the interface: `.\dev.ps1 screenshots <tests>` for what it concerns, for example `streaming moments`, or `--pages chat,home`. After a milestone without names, for all.
- Look at the changed pictures: alignment, type, symbols, cut or overlapping things, empty room, light and dark, every width, order, scrolling, contrast, same controls for the same thing. Fix what is wrong and take the pictures again before you report.
- The only place is `.work/screenshots`: `desktop`, `tablet` and `mobile` with `light` and `dark`, and `interactions`. The name says the page or state. The command replaces a picture only when its test passed and the picture is good, and removes those of screens that are gone.
- A new page is added to `sizes.spec.ts`, a new state, dialog or menu to `states.spec.ts` or `moments.spec.ts`. What moves gets a sequence or a recording.
- Pictures are taken with `picture` in `web/e2e/pictures.ts`. It refuses one with the name of the person, the computer, a home folder or an e-mail address.
- A report shows the pictures themselves, with before and after for a larger change (`--before`), what was wrong and what is still open, and names the gallery `.work/screenshots/index.html`.

## Recommended

- Remove `.work/screenshots-before` after the comparison was shown.

## Prohibited

- Folders with a date or number, or a second collection
- Pictures in Git
- Deleting a file in the folder that the command did not make
- Taking pictures of the desktop of the person, or with their data

## Shared components and services

- `scripts/gallery.py`, `web/e2e/pictures.ts`, `web/e2e/compare.mjs`

## Definition of done

- The pictures of the change were taken, looked at and shown

## Related rules

[09-ui-ux](09-ui-ux.md), [10-design-system](10-design-system.md), [41-headless-testing](41-headless-testing.md), [42-non-intrusive-development](42-non-intrusive-development.md)
