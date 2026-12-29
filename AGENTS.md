# Instructions for every development session

Infinexa turns a description in ordinary language into an automation app with its own interface. It runs on the user's own computer,
in the browser or a window. Up to version 0.4 it was called AutoPilot Studio Next ([ADR-012](docs/decisions/ADR-012-infinexa.md)).
The product in `D:\Utilities\AutoPilotStudio` is another one and only a reference.

## Start of a session

Go on with the next executable task without restarting finished phases.

1. This file, then [STATUS](docs/progress/STATUS.md) and [SESSION_HANDOVER](docs/progress/SESSION_HANDOVER.md)
2. `git status` and the changes in the working tree
3. The task in [CURRENT_SPRINT](docs/sdlc/CURRENT_SPRINT.md), and the [decisions](docs/decisions/) that concern it
4. The rules for the files you will change, and only those: `python scripts/rules.py for <files>`, or `for changed` later. All: [RULE_INDEX](docs/engineering/RULE_INDEX.md)
5. The code and tests that concern the task, and what can be reused

## Rules that never change

- Never change, delete, start or stop anything of the earlier AutoPilotStudio: its files, executable, database, settings, credentials and running processes. It always uses the user's real data folder, so do not start it for tests.
- Never commit, push or publish without explicit approval. Keep unrelated changes.
- Never buy anything, use paid AI credits, or change to a paid provider by itself.
- Never bundle n8n. See [ADR-002](docs/decisions/ADR-002-n8n-licence.md).
- Never run a script that an AI wrote without a person having approved it, and never code, HTML or handlers from a model or an extension. Never store secrets outside the vault of the operating system.
- Never repeat an operation whose earlier outcome is unknown.
- Never disturb the person at this computer: run tests, builds and browsers only through `dev.ps1`, `scripts/check.py` or `scripts/quiet.py`. See [the rule](docs/engineering/42-non-intrusive-development.md).
- Never write the name, tagline, publisher or address of the product anywhere but in `src/infinexa/brand.json`. Earlier names only in `kernel/legacy.py`. See [the rule](docs/engineering/35-compatibility.md).
- Never add a page or a branch for one use case. Apps are made from capabilities ([ADR-009](docs/decisions/ADR-009-apps-as-data.md)).
- Never call simulated results live, report an untested system as verified, or weaken a test to make it pass.
- Tests use temporary folders and `INFINEXA_HOME`, never real repositories or data.

## The team

The main session is the technical lead of 20 roles that are real agents in `.claude/agents`. It calls the two to six that a task needs, never all, and nobody reviews only their own work.
`python scripts/team.py for <files>` names owners and reviewers. Two or three run at a time, each with the model of its role, and `opus` only for risk: [the rule](docs/engineering/47-models-and-effort.md). Never paid credits.
Before two agents write at the same time: `team.py claim`. Only the lead commits. See
[COLLABORATION](docs/team/COLLABORATION.md), [AGENT_ROUTING](docs/team/AGENT_ROUTING.md) and [when a task is done](docs/sdlc/DEFINITION_OF_DONE.md).

## Work

`.\dev.ps1 install | start | services | build-web | test [unit|integration|ui|package] [-Live] | rules | build | screenshots`. After a build also run
`python scripts/check_install.py`, which found faults that no other test could.

`test` checks style, types, borders between the parts, rules and documents, and runs all tests. What a tool can check is checked there and
not left to attention. Rules are written once, in `docs/engineering`. After changing one: `python scripts/rules.py write`.

Who changes what a person sees also takes and looks at the pictures: `.\dev.ps1 screenshots`, always in `.work/screenshots`, never in a second folder. The work is not
done before, and the report shows them. See [the rule](docs/engineering/46-visual-review.md).

## End of a session

Look at your final diff. Update the tasks in [BACKLOG](docs/sdlc/BACKLOG.md), the tests that really ran in [TEST_RESULTS](docs/testing/TEST_RESULTS.md),
defects, decisions, [BLOCKERS](docs/progress/BLOCKERS.md), [NEXT_STEPS](docs/progress/NEXT_STEPS.md) and
[SESSION_HANDOVER](docs/progress/SESSION_HANDOVER.md). Leave the project so that `.\dev.ps1 test` passes.
