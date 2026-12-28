---
covers: 11 accessibility
paths:
  - "web/src/**"
  - "web/e2e/looks.spec.ts"
checks:
  - python scripts/quiet.py npm --prefix web run e2e -- looks
---
# Accessibility

## Purpose

Everything works with a keyboard, a screen reader, large text and high contrast.

## Mandatory

- Every control has a name. An icon button has a tooltip with `relationship="label"`.
- Two controls on one page never have the same name. The generated form adds the step in brackets.
- Everything can be reached and used with the keyboard, and the focus is visible.
- axe finds nothing on any page in light, dark and high contrast.
- Nothing is cut off at 375 pixels, at 768 pixels and at 200 %.
- A choice by picture is a group of radio buttons: arrow keys choose, the picture is hidden from screen readers, and the name says all.
- A sidebar is a `nav` with a name, and its chosen entry has `aria-current`.
- Headings go in order: one `h1` for the page, `h2` for sections.
- Charts have a table with the same numbers.

## Recommended

- Take Fluent controls as they are: focus and roles are solved there.
- Announce what appears by itself with a live region.

## Prohibited

- Taking a finding out of the test without a reason written beside it
- Movement that ignores `appearance.motion`

## Shared components and services

- `looks.spec.ts` checks new pages when they are added to its list

## Definition of done

- `looks.spec.ts` passes in all three themes

## Related rules

[09-ui-ux](09-ui-ux.md), [04-frontend](04-frontend.md)
