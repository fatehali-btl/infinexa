# Which agents a task needs

`python scripts/team.py for <files>` names the owners and who has to look at a change. The numbers count the lead and are a guide, not a duty. Never all twenty, and two or three at a time: [Models and effort](../engineering/47-models-and-effort.md).

| Change | Agents | Together |
|---|---|---|
| Words, documents | `documentation-engineer`, or the lead alone | 1 to 2 |
| Small fault | Owner of the file, `code-reviewer` | 2 to 3 |
| Screen | `ui-ux-designer`, `frontend-engineer`, `visual-qa` | 3 to 4 |
| Function of the server | `backend-engineer`, `code-reviewer`, `functional-qa` | 3 to 4 |
| Assistant, memory, prompts | `ai-engineer`, `security-engineer`, `code-reviewer`, `functional-qa` | 4 to 5 |
| Engine, triggers, recovery | `automation-engineer`, `security-engineer`, `code-reviewer`, `functional-qa` | 4 to 5 |
| Table or migration | `solution-architect`, `database-engineer`, `code-reviewer` | 3 to 5 |
| Extension, MCP | `integration-engineer`, `security-engineer`, `code-reviewer` | 4 |
| New part of the product | `business-analyst`, `solution-architect`, two engineers, `code-reviewer`, `functional-qa` | 5 to 7 |
| Release | `devops-engineer`, `security-engineer`, `functional-qa`, `performance-engineer`, `release-manager` | 5 to 7 |

Discovery, requirements and design can be left out when the owner or the backlog has settled them. Review by somebody else cannot.
