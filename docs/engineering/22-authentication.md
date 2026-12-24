---
covers: 22 authentication
paths:
  - "src/autopilot_next/server/sessions.py"
  - "src/autopilot_next/server/api.py"
  - "src/autopilot_next/persistence/people.py"
  - "web/src/pages/Login.tsx"
checks:
  - python scripts/quiet.py python -m pytest tests/test_server.py -n 6 -q
---
# Signing in

## Purpose

Only the people of this installation get in, and they can see and end where they are signed in.

## Mandatory

- Sessions are random, server side, in an `HttpOnly`, `SameSite=Strict` cookie. Passwords are stored with scrypt.
- A session ends after the time in `security.hours`. A person sees and ends only their own.
- Wrong passwords slow down further tries.
- A key that starts an app from elsewhere starts only that app and hands over nothing.

## Recommended

- Use a new ticket for each start on this computer.

## Prohibited

- A password or ticket in a log or an address that stays in the history

## Shared components and services

- `Sessions` for tickets, sessions and slowing down guesses

## Definition of done

- A test tries it without a session, with an old one and as another person

## Related rules

[21-security](21-security.md), [23-credentials](23-credentials.md)
