---
covers: 09 UI and UX
paths:
  - "web/src/**"
  - "src/autopilot_next/ui/**"
checks:
  - python scripts/quiet.py npm --prefix web run e2e -- shell looks
---
# Interface and language

## Purpose

People see what will happen, what happened and what to do next, without knowing the technology.

## Mandatory

- One frame: navigation on the left, search at the top, page in the middle. Below 640 pixels the navigation is at the bottom.
- Every page has a state for loading, for nothing there, for an error with a next step.
- Use one primary button for a page. What cannot be undone is confirmed with the name of the thing.
- Words for people: “app”, “step”, “approve”. Technical words only in the technical view.
- State is shown with symbol and word, never by colour alone.
- Our own infinity sign and violet. Nothing looks like the mark of another product.

## Recommended

- Say what happens with the button: “Approve version 3”, not “OK”.

## Prohibited

- Names, logos or pictures of Microsoft products
- A setting or button that does nothing yet
- Showing a finished state before the server confirmed it

## Shared components and services

## Definition of done

- Pictures of the page in light and dark were looked at (`SHOTS=<folder>` for the browser tests)

## Related rules

[04-frontend](04-frontend.md), [11-accessibility](11-accessibility.md)
