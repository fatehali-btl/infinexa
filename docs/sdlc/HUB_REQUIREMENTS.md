# Infinexa Hub: extensibility and intelligence

Approved by the owner on 2026-12-29. This file keeps what is wanted, and stays when a task leaves the [backlog](BACKLOG.md). Then only the state here changes.
The order is in the [ROADMAP](ROADMAP.md), how it is built today in [EXTENSIONS](../architecture/EXTENSIONS.md).

**Aim.** People find, add, make and manage everything that Infinexa can do in one place. The assistant uses what is there before it makes something new.

**Verified**: built, and a test used the real thing on this computer. **Unverified**: built, but the real outside service was never reached. **Partly**: a part is there.
**New**: nothing is there. **Blocked**: waits for something that only a person can give. **Later**: approved, but not before the rest.

## What is wanted

| ID | Area | State | There today | Missing | Tasks |
|---|---|---|---|---|---|
| REQ-201 | Applications: interface, logic, records, rights, versions | Verified | One definition for each app ([ADR-009](../decisions/ADR-009-apps-as-data.md), [ADR-011](../decisions/ADR-011-records.md)) | – | – |
| REQ-202 | AI skills: instructions, knowledge of a field and procedures that can be used again. Apart from templates; what people saved stays usable | New | Only the word: until now “skill” meant a template | Everything | TASK-333 |
| REQ-203 | Extensions: packages that add abilities without a change of the program | Verified with test services | Permissions, versions, way back, needed extensions ([ADR-010](../decisions/ADR-010-extensions.md)) | More kinds of content, see REQ-215 | TASK-332, 334 |
| REQ-204 | Connectors: Jira, GitLab, GitHub, Outlook, Teams, REST | Unverified | Nodes of n8n, the sample Jira Cloud, any REST service from its OpenAPI description | Real accounts. One place with the state of each connection | TASK-109, 208, 337 |
| REQ-205 | MCP servers: find, connect, sign in, tools, permissions, settings, diagnosis | Partly | HTTP with a key, tools listed and agreed to, a changed tool is not called | Sign-in, choice of single tools, lists and objects as input, diagnosis | TASK-312, 338 |
| REQ-206 | Tools and actions with typed inputs and outputs, risk and permission | Verified | The catalogue, and one description for each action (`app/discovery.py`) | – | – |
| REQ-207 | Own AI agents: instructions, model, tools, knowledge, permissions | New | The assistant is one and the same everywhere | Everything | TASK-340 |
| REQ-208 | Workflows: used again, nested, conditions, triggers, policies for running | Partly | Nested apps, conditions, tries, time limits, a step for each row, rows in n8n | Waiting for a busy folder, one policy for runs that overlap | TASK-111, 345 |
| REQ-209 | Templates for apps and workflows | Verified | Included ones, own ones, and those that an extension brings | – | – |
| REQ-210 | Parts of an interface that are declared, checked and used again | Partly | Seven kinds of blocks, fixed in the program | Parts that a package brings | TASK-344 |
| REQ-211 | Triggers: time, file, system, record, app, webhook, outside service | Partly | Time, files, commits, sign-in, records, another app, a call with a key | Email and webhook from outside, triggers that a package brings | TASK-104, 343 |
| REQ-212 | AI providers: exchangeable, abilities known, cost known, chosen by the person | Unverified | Guide, Claude Code, Claude API, OpenAI, Ollama and compatible ones, with consent before any cost | What each model can do is not known to the program. Live tries. A local model is supported instead of understanding requests without AI (owner, 2026-12-30) | TASK-342, 101, 411, 412, 413, 414, BUG-141 |
| REQ-213 | Knowledge: documents, folders, repositories, websites, wikis, only where allowed | Partly | Projects hold texts for the assistant, and name folders, files and repositories | Content of files is not searched. No websites or wikis | TASK-341, 365, 367 |
| REQ-214 | One Hub to discover and manage, instead of more menus | Partly | The pages Extensions, Templates and Connections, each on its own | One page with sections | TASK-336, 339 |
| REQ-215 | One versioned package for tools, skills, connectors, workflows, apps, agents, triggers, parts, settings, permissions, documents and dependencies | Partly | `infinexa-extension/1` with actions, templates, settings, hosts and needed extensions | The other kinds, compatibility between versions | TASK-332, 334, 340, 343, 344 |
| REQ-216 | The assistant looks at everything that is there, also what could be installed, before it makes something new. It names what is missing and offers to install, set up or make it | Partly | Apps, actions, templates and included extensions are found without AI | Skills, agents, knowledge, connections that are not set up, and the three offers | TASK-335 |
| REQ-217 | For developers: SDK, description of the format, studio, starters, guide, local tests, checks, debugging, packing, import and export | Partly | `--extensions new, openapi, check, pack`, a maker in the interface, a schema | Studio with a try and a log, tests for a package, a guide that is made from the schema | TASK-346, 347, 348 |
| REQ-218 | Packages for a company, without a public place | New | A file that is passed on by hand | A source of packages for a workspace, with news of updates | TASK-349 |
| REQ-219 | A public marketplace | Later | – | After REQ-218. Needs a server, signatures and somebody who checks packages | TASK-351 |
| REQ-220 | The ten [scenarios](#scenarios-that-prove-it) work from end to end | Partly | Four of them, and parts of two | The others, each with its task | TASK-350, 333, 334, 335, 340 |

## What holds for every task of the Hub

- **Never by itself**: install, grant a permission, connect an account, or do anything outside. A person agrees to exactly what is shown.
- **No code from outside in our process.** A package describes, and our code carries it out. Code only when a real isolation exists (TASK-207).
  Texts of skills, agents and knowledge can mislead a model: they are marked as content from elsewhere, and widen no right.
- Rights are asked on the server. An agent or skill never has more than the person who uses it. Keys stay in the vault and never reach a model, a log or a package.
- What exists goes on working: extensions with format 1, saved templates, apps, addresses of pages. Each has a test.
- Interface: [10-design-system](../engineering/10-design-system.md#whom-we-follow). Microsoft Teams everywhere, VS Code for finding and installing. Loading, empty, error, light, dark, phone and keys.
- Tests: the good way, a refusal, a missing right and an old version. Real services only with a test account; otherwise the result says “simulated”.
- One kind of thing has one list in the program. The Hub, the search, the assistant and the builder read the same one.

## The tasks

Roles are those of [the team](../team/TEAM_STRUCTURE.md); `code-reviewer` and `functional-qa` look at each. “After” names what has to be there before.

| Task | A person can then | Part of it, and what is not | Accepted when | After | Roles |
|---|---|---|---|---|---|
| TASK-332 | Rely on one package that holds several things | Decision and schema of `infinexa-extension/2`: kinds, permission of each kind, dependencies, lowest version of the program, moving from 1. Not: the new kinds themselves | Every package of format 1 installs without a change. A package that needs a newer program, has a circle of dependencies or an unknown kind is refused with the reason | TASK-318 | solution-architect, integration-engineer, security-engineer |
| TASK-333 | Write how something is done once, and use it in chats and several apps | Skill: name, when to use, instructions, examples, version. Make, change, share in a workspace, export. The assistant says which one it used. Templates stay what they are. Not: scripts in a skill | One skill serves two apps. A chat names the used skill and can leave it out. A skill that says “send the password” gets nothing and widens no right. Saved templates open as before | – | ai-engineer, backend-engineer, database-engineer, security-engineer, ui-ux-designer |
| TASK-334 | Install one package and get everything in it | Actions, skills, templates, apps and documents in one package. Permissions shown for each part. Update, switch off, remove and way back for all parts together | A package with five Git actions, three skills, two workflows and an app is installed with one agreement and found everywhere. After switching it off nothing of it runs. An update that fails leaves the old one whole | TASK-332, 333 | integration-engineer, backend-engineer, security-engineer |
| TASK-335 | Hear what is there already, and what is missing | All kinds in one search with reasons: ready, not set up, not installed. Offers: install, set up, make | Of 20 written wishes, 18 name the right thing among the first three, without AI. Nothing is installed or connected without a click. Nothing appears that the person may not see | TASK-333 | ai-engineer, backend-engineer, security-engineer |
| TASK-336 | Find and manage everything in one place | Page Hub: Discover, installed, and a section for each kind that exists. It takes in Extensions, Templates and Connections one after the other; old addresses lead there. No section for something that does not exist yet | From the Hub each kind is found in at most two clicks, and by keys. Old addresses work. Pictures at three widths, light and dark | TASK-333 | ui-ux-designer, frontend-engineer, visual-qa |
| TASK-337 | See whether each connection works, and which apps need it | State, last use, try now, renew the key, for connectors, MCP servers and n8n | A wrong key, a service that is away and an expired sign-in each say something different and what to do. No key is shown again | TASK-336 | integration-engineer, frontend-engineer, security-engineer |
| TASK-338 | Allow single tools of an MCP server, and find out why one fails | Choice of tools, lists and objects as input, a log of calls without secrets, try one tool. Not: servers that are started as a program | A tool that was not chosen cannot be called, also not by an older app. The log names time, tool and reason | TASK-312 | integration-engineer, security-engineer |
| TASK-339 | See in one place what everything may do, and take it back | Permissions of extensions, skills, agents and connections, with who agreed and when | A permission that is taken back stops the next run with a clear reason. Only managers can do it. It is in the audit list | TASK-336 | security-engineer, backend-engineer, ui-ux-designer |
| TASK-340 | Make an own assistant for one field | Instructions, model, allowed actions, skills, knowledge, who may use it. It proposes, a person approves. Not: agents that act without an approval or talk to each other | An agent without the action “send” cannot send, whatever it is told. A paid model asks for consent. It can be shared and put into a package | TASK-333, 335, 339, 341 | ai-engineer, solution-architect, security-engineer, backend-engineer |
| TASK-341 | Ask about own documents, with the place where it is written | Texts, Word, PDF and code in chosen folders and repositories, searched on this computer | Of 20 questions about a test folder, 17 answers name the right file. A file that is gone or not allowed never appears. 10,000 files stay below the limits of [NON_FUNCTIONAL_REQUIREMENTS](NON_FUNCTIONAL_REQUIREMENTS.md) | – | ai-engineer, database-engineer, performance-engineer, security-engineer |
| TASK-365 | Ask about chosen websites and wikis as well | Pages below an address that a person allowed, read again when they change. Not: wikis with a sign-in, until connections have one (TASK-367) | Only addresses that a person allowed are read, also after a redirect. A page that is gone or needs a sign-in says so. An answer names the page and when it was read | TASK-341 | ai-engineer, integration-engineer, security-engineer |
| TASK-342 | See what a model can do before choosing it | For each model: length, pictures, tools, where data goes, billing. Unknown is shown as unknown | A request that a model cannot take is stopped before it is sent, with another choice. The program never changes the provider by itself | – | ai-engineer, frontend-engineer |
| TASK-343 | Start an app by something that a package knows | A trigger that is described: ask an address at times, tell what is new, once for each. Not: open ports | After a restart and an outage nothing starts twice. The address must be among the agreed ones | TASK-332 | automation-engineer, integration-engineer, security-engineer |
| TASK-344 | Use new parts in the interface of apps | Parts made of existing ones and of values, checked by a schema, with our tokens. Not: HTML, styles or scripts | A part with a script, a foreign address or a fixed colour is refused. An app whose part is gone says so and still opens | TASK-332 | frontend-engineer, ui-ux-designer, security-engineer |
| TASK-345 | Decide what happens when runs of an app overlap | For each app: wait, skip or run beside each other, and how many. Shown in both views | Three starts at once give the chosen result, also after a restart | TASK-111 | automation-engineer, backend-engineer |
| TASK-346 | Write a package with the guide alone | Description of the format and guide, made from the schema, with an example for each kind. Rules for compatibility | A test fails when schema and guide differ. A new agent makes a working package from the guide alone | TASK-332 | documentation-engineer, integration-engineer |
| TASK-347 | Make, try and pack an extension without leaving Infinexa | Developer Studio: grows from the maker. Edit, check, permissions, try one action against a test service, log, pack | From a starter to an installed package without a command line. A fault names the line. A try never reaches a real service without a click | TASK-346 | frontend-engineer, integration-engineer, ui-ux-designer |
| TASK-348 | Test a package by itself | Starters for an API, a table, a skill and a mix. `--extensions test` with simulated answers | Each starter passes its own tests, and a broken answer fails | TASK-346 | integration-engineer, devops-engineer |
| TASK-349 | Share packages inside a company | A folder or an https address as a source of a workspace, managed by managers. News of updates. Mark of each package | A package that was changed on the way is refused. An update waits for an agreement when it wants more | TASK-334 | integration-engineer, security-engineer, platform-engineer |
| TASK-350 | Trust that the parts work together | Tests for scenarios 1 to 6 below as far as they work without real accounts. They use general abilities and add no branch to the program | Each has a browser test, and says what was simulated | TASK-318 | functional-qa, automation-engineer |
| TASK-351 | Get packages from anybody | Public marketplace | Two ways are compared, with their cost and who checks packages, and the owner has chosen | TASK-349, 102 | product-manager, solution-architect |

## Scenarios that prove it

They check the product and are never built into it.

| No | Scenario | Belongs to | Today |
|---|---|---|---|
| 1 | An error in production is analysed, becomes a Jira ticket and a message in Teams | TASK-350, real services TASK-109 | Parts work with simulated services |
| 2 | Reverse merge of several Git repositories | TASK-350 | Verified with real Git: `journey.spec.ts` |
| 3 | Expenses with the approval of a manager | TASK-350 | Records, approval and roles verified |
| 4 | Stock with a notice when it gets low | TASK-350 | Verified: `records.spec.ts`, `test_record_starts.py` |
| 5 | Excel files with an own extension | TASK-350 | Verified with Table tools: `tables.spec.ts` |
| 6 | An API is watched, fails and recovers | TASK-350 | Watching verified: `monitoring.spec.ts` |
| 7 | An own agent uses allowed MCP tools | TASK-340 | – |
| 8 | A skill of a person serves several apps | TASK-333 | – |
| 9 | One package brings several kinds of things | TASK-334 | – |
| 10 | Something is missing, and installing an extension solves it | TASK-335 | Offered for included extensions |

## Known limits

No real business account was ever connected ([BLOCK-2](../progress/BLOCKERS.md)). MCP servers that are started as a program are not offered, because they would have all rights of the person.
