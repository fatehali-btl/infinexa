# Who has to look at what

`python scripts/team.py for changed` works this out from the paths. The paths are in `scripts/team.py`.

| Change | Has to look at it | Stops the change |
|---|---|---|
| Any code | `code-reviewer` | A wrong result, P0 or P1 |
| What a function does | `functional-qa` | A criterion that is not met |
| Rights, isolation, sessions, vault, what the AI gets, extensions, MCP, approvals, execution, backup | `security-engineer` | Any P0 or P1 |
| Something that a person sees | `visual-qa`, with the new pictures | Cut off or unreadable in one of the themes or sizes |
| Queries, polling, prompts, long lists | `performance-engineer`, when it adds work that grows with the data | More than the [limits](../sdlc/NON_FUNCTIONAL_REQUIREMENTS.md) |
| Borders of modules, tables, contracts | `solution-architect` | `tests/test_architecture.py` |
| New dependency | `devops-engineer`, and the owner when it costs or has a special licence | |
| A build for others | `release-manager` | A line of the [checklist](../sdlc/RELEASE_CHECKLIST.md) without evidence |

Who wrote a change never is the only one who looked at it. A repair is looked at again by who found the fault.
