---
covers: 47 models and effort
paths:
  - "docs/team/**"
  - "scripts/team.py"
  - "scripts/usage.py"
checks:
  - python scripts/team.py check
---
# Models and effort

## Purpose

The owner has a Claude Pro subscription with a limit for five hours and one for a week. The least expensive model that does a task reliably gets it. Correctness, security and safe data
come before saving.

## Mandatory

- Each role names its model as an alias in `docs/team/roles`: `haiku`, `sonnet` or `opus`. Never `inherit`, which gives every agent the model of the session, and never a version, which gets old.
- The model fits the task and not the title. The lead gives another one with the call when the table says so, and writes down why it was `opus`.

| Model | For |
|---|---|
| `haiku` | Finding files, running known checks, summing up a log, documents, collecting evidence |
| `sonnet` | The main session. Analysis, implementation, debugging, tests, packaging, ordinary reviews |
| `opus` | A decision that is hard to undo, concurrency, a migration, data that could be lost, security of what starts programs or holds secrets, review of a change with such a risk, and what one focused try with `sonnet` did not solve |

- After the hard part the work goes back to `sonnet`. The same try is not made twice: a second one has a new idea, more knowledge or a stronger model.
- Two agents at a time, three when their work is independent. More only when the owner says so. Tasks that need each other run one after the other.
- An agent starts no agents.
- An agent gets files, criteria, what is known already and how it is checked. It gives back failures and evidence, never a whole log. Who knows the part is asked again, instead of a new agent.
- A script does what a script can: `team.py`, `rules.py`, `check.py`, `gallery.py`, `usage.py`.
- During the work only the tests that concern it run. `check.py all` runs once when parts are joined, and before a release.
- Before several agents start, look at the limits of the subscription. When little is left of the week, reviews of risk come first and what can wait does.
- Never an API key, extra usage or paid credits for the development. When a limit is reached, the work stops and is handed over.

## Recommended

- After a larger task run `python scripts/usage.py`. The report names agents, models, why `opus`, and the measured tokens.

## Prohibited

- Estimated savings or tokens told as measured
- A weaker model or fewer checks for what could harm data or security, only to save

## Shared components and services

- `scripts/usage.py` reads the numbers that Claude Code wrote down on this computer. It shows no text of a conversation

## Definition of done

- `team.py check` passes, and the report has the measured numbers or says that there are none

## Related rules

- [39 Review](39-code-review.md), [42 Not disturbing](42-non-intrusive-development.md), [how the team works](../team/COLLABORATION.md)
