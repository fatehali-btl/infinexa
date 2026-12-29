# The team

<!-- Made by scripts/team.py from docs/team/roles. Change the role, then run: python scripts/team.py write -->

20 roles. Each is an agent of Claude Code in `.claude/agents`, called by its name. The main session is the lead and calls only those that a task needs: [AGENT_ROUTING](AGENT_ROUTING.md). How they work together: [COLLABORATION](COLLABORATION.md).

| Role | Name | Group | Access | Model | Called when |
|---|---|---|---|---|---|
| [Product Manager](roles/01-product-manager.md) | `product-manager` | Product | read | sonnet | Use before a new feature is planned, to decide scope, value and order against the roadmap, and to find what exists already. |
| [Business Analyst](roles/02-business-analyst.md) | `business-analyst` | Product | read | sonnet | Use to turn a goal into requirements, rules, edge cases and acceptance criteria that a test can check. |
| [Solution Architect](roles/03-solution-architect.md) | `solution-architect` | Architecture | read | opus | Use before a change that touches several modules, adds a table, a contract, a dependency or a new way of doing something. |
| [Technical Lead](roles/04-technical-lead.md) | `technical-lead` | Architecture | read | sonnet | Use to cut a large designed change into tasks with owners, order and contracts. The main session does the coordinating itself. |
| [UI/UX Designer](roles/05-ui-ux-designer.md) | `ui-ux-designer` | Experience | read | sonnet | Use before a screen or a flow is added or rearranged, and to judge whether a screen fits the design system. |
| [Frontend Engineer](roles/06-frontend-engineer.md) | `frontend-engineer` | Experience | write | sonnet | Use to build or repair the web interface in React and TypeScript. |
| [Backend Engineer](roles/07-backend-engineer.md) | `backend-engineer` | Engineering | write | sonnet | Use to build or repair routes, services and business rules in Python. |
| [AI Engineer](roles/08-ai-engineer.md) | `ai-engineer` | Engineering | write | sonnet | Use for providers, prompts, planner, streaming, context and memory of the assistant. |
| [Automation Engineer](roles/09-automation-engineer.md) | `automation-engineer` | Engineering | write | sonnet | Use for the executor, triggers, schedules, retries, recovery and n8n. |
| [Integration Engineer](roles/10-integration-engineer.md) | `integration-engineer` | Engineering | write | sonnet | Use for extensions, their SDK, MCP servers, connectors and the catalogue of capabilities. |
| [Database Engineer](roles/11-database-engineer.md) | `database-engineer` | Engineering | write | sonnet | Use for tables, migrations, queries, transactions, backup and restore. |
| [Desktop and Platform Engineer](roles/12-platform-engineer.md) | `platform-engineer` | Engineering | write | sonnet | Use for the background process, guard, operating system, files, programs and portability. |
| [Security Engineer](roles/13-security-engineer.md) | `security-engineer` | Quality | test | opus | Use after a change of rights, isolation, credentials, AI context, approvals, extensions, scripts, backup or input from outside. Read-only. |
| [Functional QA Engineer](roles/14-functional-qa.md) | `functional-qa` | Quality | test | sonnet | Use after an implementation to check it against its criteria in the running program, apart from who wrote it. Does not change files of the product. |
| [Visual and Accessibility QA Engineer](roles/15-visual-qa.md) | `visual-qa` | Quality | test | sonnet | Use after every visible change to look at the real pictures and judge layout, themes, sizes and accessibility. |
| [Performance Engineer](roles/16-performance-engineer.md) | `performance-engineer` | Quality | test | sonnet | Use when a change can make start, memory, queries, rendering or streaming slower, and before a release. |
| [Independent Code Reviewer](roles/17-code-reviewer.md) | `code-reviewer` | Quality | test | sonnet | Use after every significant implementation, by somebody who did not write it. Reads the change and the code around it. |
| [DevOps and Build Engineer](roles/18-devops-engineer.md) | `devops-engineer` | Delivery | write | sonnet | Use for the package, installer, dependencies, checks and CI. |
| [Technical Documentation Engineer](roles/19-documentation-engineer.md) | `documentation-engineer` | Delivery | write | haiku | Use at the end of a change to make the documents true again: decisions, results, backlog, handover, help. |
| [Release Manager](roles/20-release-manager.md) | `release-manager` | Delivery | test | sonnet | Use before a build is given to anybody, to judge from the evidence whether it is ready. |

| Access | Means |
|---|---|
| read | Reads. Changes nothing and runs nothing. |
| test | Reads, and runs checks and own probes. Writes only below `.work`. |
| write | Reads, runs checks, and writes the files that the lead claimed for it, and below `.work`. |

The model is where a role begins. The lead gives a stronger or a lighter one with the call when the task needs it: [Models and effort](../engineering/47-models-and-effort.md). Nobody commits, pushes, publishes or installs but the lead, within what the owner allowed.
