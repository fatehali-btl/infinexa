# ADR-016: A gate that opens without a person

2026-12-29. Asked for by the owner: development goes on by itself, without human gates, and without more process than it needs.

**Decision.** One backlog, and one gate before the commit. `scripts/task.py done` opens when all checks passed and every role that `team.py` names for the changed files passed them, for
exactly the files as they are. A later change closes it. Then commit and push follow without a question.

| Alternative | Why not |
|---|---|
| A person approves | The owner does not want it, and quick approvals protect little |
| No gate | The first independent reviews found three P1 faults that the own tests had not found |
| A folder for each task with spec, plan and evidence, and a gate for each stage | Built first, and taken back the same day: 470 lines, five ways to get stuck or slip through, and files that only grow |

**Consequences.** The lead writes down what the roles say, so it is no protection against a dishonest lead. Wrong goals are noticed later. Money, accounts, licences, releases and the installed
program of the owner stay closed: such a task is Blocked, and the work goes on elsewhere. The approvals inside of the product, for the people who use it, stay.
