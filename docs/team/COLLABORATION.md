# How the team works together

The main session is the technical lead. It talks to the owner, calls the agents, joins their work, and is the only one that commits. Agents are real: each has
its own context, tools and guard, and is defined in `.claude/agents`, which `scripts/team.py` makes from [roles](roles/). Nobody plays several roles in
one conversation and calls it a team. When no agent ran, the report says so.

## The way of a change

| Stage | Who | Comes out of it |
|---|---|---|
| 1 Discovery | `product-manager` | Goal, scope, priority, what exists already |
| 2 Requirements | `business-analyst` | Rules, edges, criteria. [Ready?](../sdlc/DEFINITION_OF_READY.md) |
| 3 Architecture | `solution-architect` | Files, data, contracts, an ADR when it is hard to undo |
| 4 Design | `ui-ux-designer` | Screen, states and words |
| 5 Plan | The lead, or `technical-lead` for large work | Tasks, order, claimed files, checks |
| 6 Implementation | The engineers who own the files | Code with tests |
| 7 Review | `code-reviewer`, never who wrote it | Findings |
| 8 Security | `security-engineer`, when [REVIEW_MATRIX](REVIEW_MATRIX.md) says so | Findings |
| 9 Quality | `functional-qa`, `visual-qa` | Criteria tried, pictures looked at |
| 10 Speed | `performance-engineer`, when the matrix says so | Numbers before and after |
| 11 Build | `devops-engineer`, `release-manager` | Package, [release checklist](../sdlc/RELEASE_CHECKLIST.md) |
| 12 Documents | `documentation-engineer` | True documents, handover. [Done?](../sdlc/DEFINITION_OF_DONE.md) |

Stages that a change does not need are left out: [AGENT_ROUTING](AGENT_ROUTING.md). No stage waits for a person: `scripts/task.py` holds the
gate before the commit, a refusal leads back to the work, and what three tries do not solve is blocked.

## Writing at the same time

1. The lead settles the contract between the parts first: names, types, routes, columns.
2. `python scripts/team.py claim <role> <path> …` gives each writer its files. It refuses a file that another role has.
3. The guard refuses an agent every other file, also from the shell, and everything in Git. Agents that only review can write below `.work` alone.
4. All work in one checkout, because the interface and the server are tested together. A worktree of its own is for work that may be thrown away. It begins at the pushed `main`, without what is not committed.
5. While `check.py all` runs, nobody writes. Only one agent at a time runs browser tests or a full run.
6. `release` when an agent is done. The lead reads the difference, joins it and runs the whole.

The guard reads commands. It keeps an agent within its task and is no sandbox. It is a hook of the project in `.claude/settings.json`, which `team.py` writes. Look at what an agent changed all the same.

## Handing over

| To an agent | From an agent |
|---|---|
| Goal and criteria, files, contract, what is known already, how it will be checked. Not the whole story | What was done or found, with files and lines. Checks with results. What is open, and whom it concerns |

A finding goes back to the agent that wrote the part, or to the owner of the file. It repairs it with a test that fails without the repair. Who found it looks again. P0 and P1
stop the change. A disagreement is settled by a test or by the code, and then by the lead.

## Saving effort

- An agent gets the files that matter and not the whole project. What one found is handed on and not looked for again.
- Two agents at a time, three when their work is independent. An agent that knows the part is asked again.
- Which model does what, when a stronger one is called, and what is reported: [Models and effort](../engineering/47-models-and-effort.md). The one of each role is in [TEAM_STRUCTURE](TEAM_STRUCTURE.md). Never paid credits.

## States of a task

Backlog → Analysis → Ready → In Development → Code Review → Security Review → QA → Ready for Release → Verified → Done. Beside them Blocked, with a reason, and
Reopened. The [backlog](../sdlc/BACKLOG.md) says Open, In work or Blocked.

| Priority | Means |
|---|---|
| P0 | Security, lost data, or something is done that nobody approved |
| P1 | A core function does not work |
| P2 | Hard to use, or not reliable |
| P3 | A small fault |
| P4 | Would be nice |
