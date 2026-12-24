---
covers: 26 notifications
paths:
  - "web/src/App.tsx"
  - "web/src/times.ts"
  - "src/autopilot_next/agent/operations/control.py"
checks:
  - npm --prefix web test
  - python scripts/quiet.py npm --prefix web run e2e -- chat
---
# Notifications

## Purpose

People hear what matters, once, and not at night.

## Mandatory

- A message in the corner is for what happened elsewhere or in the background, follows `notifications.results`, and is kept under the bell.
- Do not disturb and quiet hours hold corner, sound and system back. The list keeps everything.
- The browser asks for its permission only after the person switched it on.

## Recommended

- Take the open page into account: what is on the screen needs no message.

## Prohibited

- A message that asks for approval by a click on it
- A real sound or notification in a test

## Shared components and services

- `silent`, `tone`, `tell`

## Definition of done

- A test counts messages and tones with and without Do not disturb

## Related rules

[09-ui-ux](09-ui-ux.md), [42-non-intrusive-development](42-non-intrusive-development.md)
