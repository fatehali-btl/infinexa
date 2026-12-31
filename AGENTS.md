# Instructions for every development session

Infinexa turns a description in ordinary language into an automation app with its own interface. It runs on the user's own computer,
in the browser or a window. Up to version 0.4 it was called AutoPilot Studio Next ([ADR-012](docs/decisions/ADR-012-infinexa.md)).
The product in `D:\Utilities\AutoPilotStudio` is another one and only a reference.

## The aim

A platform on which anybody describes routine work in their own words and gets a finished app for it, which they can trust: they see what it will do, approve it, and learn what happened.
From one person to a whole company. [Requirements](docs/sdlc/PRODUCT_REQUIREMENTS.md), [roadmap](docs/sdlc/ROADMAP.md).

Understanding comes from AI models, local first, and code validates ([ADR-020](docs/decisions/ADR-020-ai-understands-code-validates.md)).

Common engineering stays apart from the product, and a dependency points only from product to common ([ADR-022](docs/decisions/ADR-022-ecosystem-foundation.md)).

It grows in two directions: the [Infinexa Hub](docs/sdlc/HUB_REQUIREMENTS.md), where people find and make apps, skills, extensions, connections and agents, and the
[platform](docs/sdlc/PLATFORM_REQUIREMENTS.md), with which other software uses the same engine ([ADR-017](docs/decisions/ADR-017-hub-and-platform.md)).

The measure is the product of a large, established software company, in everything, and with the simplest means that reach it. What does not serve the aim is not built.

| Work | What holds |
|---|---|
| Research | Official sources of today, two or more ways compared, proven by a small try. The choice and its reason in a [decision](docs/decisions/) when it is expensive to undo |
| Development | The [rules](docs/engineering/RULE_INDEX.md) for the files, tests with the change, a review by somebody else |
| UI and UX | Microsoft Teams is the [reference for everything](docs/engineering/10-design-system.md#whom-we-follow), others for one ability. [Interface](docs/engineering/09-ui-ux.md), [design system](docs/engineering/10-design-system.md), [accessibility](docs/engineering/11-accessibility.md), and new [pictures](docs/engineering/46-visual-review.md) |
| Security and data | [Security](docs/engineering/21-security.md), [privacy](docs/engineering/37-data-privacy.md), and [limits that are measured](docs/sdlc/NON_FUNCTIONAL_REQUIREMENTS.md) |
| Deployment | [Package](docs/engineering/33-packaging-deployment.md), [update and way back](docs/engineering/45-deployment.md), [release checklist](docs/sdlc/RELEASE_CHECKLIST.md) |

A rule is followed, or changed in its file with a reason. It is never passed over in silence.

## Start of a session

Go on with the next executable task without restarting finished phases. Do not wait for a person: gates are passed by checks and other roles
([ADR-016](docs/decisions/ADR-016-gates.md)). What needs an account, money, a licence or another computer is Blocked: write it down and take the next task.

1. This file, then [STATUS](docs/progress/STATUS.md) and [SESSION_HANDOVER](docs/progress/SESSION_HANDOVER.md)
2. `git status`, the changes in the working tree, and `python scripts/parallel.py board`: what is in work elsewhere, and whether this folder is the worktree of a task
3. `python scripts/task.py next`: the task in work, or else the next one of the [backlog](docs/sdlc/BACKLOG.md). Then the [decisions](docs/decisions/) that concern it
4. The rules for the files you will change, and only those: `python scripts/rules.py for <files>`, or `for changed` later. All: [RULE_INDEX](docs/engineering/RULE_INDEX.md)
5. The code and tests that concern the task, and what can be reused

## What the owner wants is kept

No conversation is needed to go on: everything approved is in the requirements, and its work in the backlog. A new wish goes there with the skill `create-task` before anything is built.
A requirement stays when its task is finished, and only its state changes. An idea that is not approved is written down as one, and nobody builds it.

## Rules that never change

- Never change, delete, start or stop anything of the earlier AutoPilotStudio: its files, executable, database, settings, credentials and running processes. It always uses the user's real data folder, so do not start it for tests.
- Commit and push only what passed `python scripts/task.py done`; then do it without asking. Never publish a release, set a tag, rewrite history or change the installed program of the owner by yourself. Keep unrelated changes.
- Never buy anything, use paid AI credits, or change to a paid provider by itself.
- Never bundle n8n. See [ADR-002](docs/decisions/ADR-002-n8n-licence.md).
- Never run a script that an AI wrote without a person having approved it, and never code, HTML or handlers from a model or an extension. Never store secrets outside the vault of the operating system.
- Never repeat an operation whose earlier outcome is unknown.
- Never disturb the person at this computer: run tests, builds and browsers only through `dev.ps1`, `scripts/check.py` or `scripts/quiet.py`. See [the rule](docs/engineering/42-non-intrusive-development.md).
- Never write the name, tagline, publisher or address of the product anywhere but in `src/infinexa/brand.json`. Earlier names only in `kernel/legacy.py`. See [the rule](docs/engineering/35-compatibility.md).
- Never a language decides what a person may write. No list of languages in a prompt or a rule, no regular expression that only knows some scripts, and no language offered that is not implemented. See [the rule](docs/engineering/38-localisation.md).
- Never build or grow an own natural language engine: no parser of requests, phrase table, request regular expression or keyword generation that imitates an AI assistant. Language, intent and generation come from AI models, local first; AI proposes, the application validates, the person approves, the engine executes. See [ADR-020](docs/decisions/ADR-020-ai-understands-code-validates.md).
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

Each task goes from `task.py start` to `task.py done`, which opens when the checks and the reviewers passed exactly these files. Then commit, push, and take the next one.

Independent tasks run at the same time, each in a worktree and session of its own: `python scripts/parallel.py board` and [the rule](docs/engineering/48-parallel-work.md). The session in the main checkout leads them.

| Skill in `.claude/skills` | When |
|---|---|
| `work` | The owner says to work: task after task, as a team, until told to stop |
| `create-task` | Anything new, to change or to repair, from whomever it comes |
| `discuss-idea` | The owner brings a new thought or a doubt, also while other work runs |
| `fix-fault` | A BUG, a failed check, something unexpected |
| `tidy` | After a finished task, and when the project grows |
| `ui-review` | Only when a developer types it, with new pictures |

Only the newest stays, in documents, pictures and builds. Git has the history.

`test` checks style, types, borders between the parts, rules and documents, and runs all tests. What a tool can check is checked there and
not left to attention. Rules are written once, in `docs/engineering`. After changing one: `python scripts/rules.py write`.

Who changes what a person sees also takes and looks at the pictures: `.\dev.ps1 screenshots`, always in `.work/screenshots`, never in a second folder. The work is not
done before, and the report shows them. See [the rule](docs/engineering/46-visual-review.md).

## End of a session

Look at your final diff. Update the tasks in [BACKLOG](docs/sdlc/BACKLOG.md), the tests that really ran in [TEST_RESULTS](docs/testing/TEST_RESULTS.md),
defects, decisions, [BLOCKERS](docs/progress/BLOCKERS.md), [NEXT_STEPS](docs/progress/NEXT_STEPS.md) and
[SESSION_HANDOVER](docs/progress/SESSION_HANDOVER.md). Leave the project so that `.\dev.ps1 test` passes.
