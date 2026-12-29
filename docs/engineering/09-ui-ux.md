---
covers: 09 UI and UX
paths:
  - "web/src/**"
  - "src/infinexa/ui/**"
checks:
  - python scripts/quiet.py npm --prefix web run e2e -- shell looks
---
# Interface and language

## Purpose

People see what will happen, what happened and what to do next, without knowing the technology.

## Mandatory

- Microsoft Teams is the reference for the whole product, others only for one ability: [whom we follow](10-design-system.md#whom-we-follow).
- One frame: navigation on the left, search at the top, page in the middle. Up to 760 pixels the navigation is at the bottom.
- The structure follows [10-design-system](10-design-system.md): which layout a page has, its sidebar, symbols, type and controls. A new page is added to the table there.
- A notice waits while somebody points at it or is in it. An error stays until it is closed.
- The title of a page stays while it loads and when it cannot be read.
- Every page has a state for loading, for nothing there, for an error with a next step. `Loading` shows what could not be read by itself.
- Use one primary button for a page. What cannot be undone is confirmed with the name of the thing.
- Words for people: “app”, “step”, “approve”. Technical words only in the technical view.
- State is shown with symbol and word, never by colour alone.
- Our own infinity sign and violet. Nothing looks like the mark of another product.

## Recommended

- Say what happens with the button: “Approve version 3”, not “OK”.

## Prohibited

- Names, logos or pictures of other products as if they were ours
- A setting or button that does nothing yet
- Showing a finished state before the server confirmed it

## Shared components and services

## Definition of done

- [46-visual-review](46-visual-review.md) was followed: the pictures were taken anew and looked at. Tests that pass do not replace looking

## Related rules

[04-frontend](04-frontend.md), [11-accessibility](11-accessibility.md), [46-visual-review](46-visual-review.md)
