# Infinexa Platform SDK and embedded automation

Approved by the owner on 2026-12-29. This file keeps what is wanted, and stays when a task leaves the [backlog](BACKLOG.md). Then only the state here changes.
The order is in the [ROADMAP](ROADMAP.md). The words for the states are those of [HUB_REQUIREMENTS](HUB_REQUIREMENTS.md).

**Aim.** Infinexa stays a product of its own, and other software can use the same engine, rules and interface. There is one engine, one definition of an app, one check of
rights and one way of approving. No second engine is built for it.

## What the code is today

Read on 2026-12-29. “Borders” are checked by `tests/test_architecture.py`.

| Part | Can be used again as it is | Has to change first |
|---|---|---|
| Engine and definitions | `domain`, `engine`, `agent`, `scheduling` and `persistence` know neither Qt nor the web server. An app is data, checked by a schema. An engine is exchanged through `engine/port.py` | The list of actions (`CATALOGUE`) is one for the whole process: two hosts or tenants in it would see each other's actions |
| Python package | `pyproject.toml` with borders and locked versions | One package that always brings Qt, the AI libraries and the web server. Only Python 3.12. No public functions: everything is internal |
| Desktop | Start by itself, vault, guard and hidden desktop are in `kernel` and `agent` | Windows is the only system on which it was tried. Without a desktop some actions make no sense and have to say so |
| Interface for programs | About 145 typed routes, events while something runs, answers that arrive in parts | They belong to our own pages and change with them: no version, no description. Only this computer is served. A program can only start an app, with the key of that app |
| Who may do what | Workspaces, six roles, every right asked on the server, approval of one exact version, audit list | A person signs in by cookie. No access for a program, no identity from a host, no limited rights of a key |
| Assistant | `ai` and `app` do not know the interface. Providers are exchangeable | Its use cases are bound to the services of the whole program |
| Web interface | React and Fluent, forms and apps are drawn from data | 36 files use one common state of the whole app. The address `/api`, zoom and colour are set for the whole page. English only. Showing it inside another page is forbidden on purpose |
| Extensions | Actions from a description, with permissions | A host cannot bring its own actions while the program runs |
| Licences | n8n is not part of the product ([ADR-002](../decisions/ADR-002-n8n-licence.md)) | Its licence does not allow that customers of a product build workflows through it without an agreement ([BLOCK-3](../progress/BLOCKERS.md)): embedded use runs without n8n. Infinexa itself has no licence text yet, so nobody else may use a package |

## What is wanted

| ID | Requirement | State | Tasks |
|---|---|---|---|
| REQ-301 | One core for every way of use, with borders and a public contract that stays stable | Partly | TASK-352, 353 |
| REQ-302 | Ways of use: own program, interface inside another one, without interface, over the network, runtime on the same computer, on an own server | Own program: Verified. The others: New | TASK-353, 354, 355, 356, 357, 358, 359, 360, 361, 204 |
| REQ-303 | Packages for npm, pip and NuGet with ASP.NET Core. Each brings only what is needed, and installs from a local file | New | TASK-357, 358, 361 |
| REQ-304 | Parts of the interface for others: chat, workflow builder, forms, app, settings of a workflow and trigger, progress, approval, history, connections. React, Angular, Vue and plain pages. Theme, brand, language, events and settings come from the host | New | TASK-359, 360 |
| REQ-305 | A public interface with a version for workflows, checks, preview, approval, runs, cancelling, schedules, triggers, history, apps, abilities of extensions, chat in parts, progress | New | TASK-354 |
| REQ-306 | A host brings its own actions, events, data, steps, parts, connectors, tools and skills. People then combine them without a change of Infinexa | New | TASK-356 |
| REQ-307 | Identity of the host, tenants kept apart, roles, limited keys, audit, approval, safe events, nothing done twice | Partly: roles, audit, approval, nothing twice | TASK-355, 356 |
| REQ-308 | Versions by meaning, locked dependencies, checks of compatibility, controlled changes of the database, licences checked | Partly: locked versions, database, build before | TASK-352, 353, 363 |
| REQ-309 | Four real applications use packages that were built here: Angular with the builder, React with the chat, ASP.NET Core with own actions, Python without interface | New | TASK-362 |

## What holds for every task

- What works stays: installing, updating and going back of the program, data, apps. `check_install.py` proves it.
- Never trust who somebody is, or what they may do, because a browser says so. The server of the host vouches for its people. A key of the runtime never reaches a browser.
- A host adds actions but never goes round the approval. An action of a host is approved like any other, for one exact version of an app.
- An outcome that is unknown stays unknown and is not repeated. Each start carries a mark of its caller, so that a second request starts nothing.
- What is public is written down, tested as a contract, and only taken away with a new main version. Everything else may change at any time.
- A part of the interface changes nothing outside itself: no global style, state or key. The look follows [the design system](../engineering/10-design-system.md), with the theme of the host.
- Tests install a package that was built, in an empty folder outside the repository. A path into the sources proves nothing.
- Nothing is published on npm, PyPI or NuGet without an explicit yes of the owner. `@infinexa/automation`, `infinexa` and `Infinexa.Automation` are proposals; whether they are free is
  looked up only then. The names come from `brand.json`.

## The tasks

Roles are those of [the team](../team/TEAM_STRUCTURE.md); `code-reviewer` and `functional-qa` look at each. “After” names what has to be there before.

| Task | Somebody can then | Part of it, and what is not | Accepted when | After | Roles |
|---|---|---|---|---|---|
| TASK-352 | Know what is public and what is not | Decision about borders, ways of use, packages, versions and licences, with two ways compared and a small try. Not: code of the product | The decision names every public object and what stays private. Every dependency has its licence and says whether it may be passed on | – | solution-architect, integration-engineer, security-engineer |
| TASK-353 | Run a workflow from Python without a window | Qt and AI become choices when installing. The list of actions belongs to a runtime and not to the process. A small public entry to make, check, approve, start and stop | In a fresh environment without Qt a workflow runs. Two runtimes in one process do not see each other's actions. The program installs and updates as before. Data of the version before are taken over or refused with the reason | TASK-352 | backend-engineer, platform-engineer, automation-engineer |
| TASK-354 | Do from another program what the pages can do | Interface with version 1 beside the private one, on the same use cases, with a description (OpenAPI), errors with a code, events of progress, chat in parts | Everything in REQ-305 works through it alone. A test fails when a public field changes without a new version. A start sent twice runs once | TASK-352, 355 | backend-engineer, solution-architect, security-engineer |
| TASK-355 | Use the people and customers of an own application | Keys for programs with limited rights and an end. The host vouches for a person, with role and tenant. A tenant is a workspace. All of it in the audit list | A key for reading starts nothing. A person of one tenant finds nothing of another, by any route. A changed or old statement of the host is refused | TASK-352 | security-engineer, backend-engineer, database-engineer |
| TASK-356 | Offer own actions, events and data | A host registers actions with inputs, outputs, risk and right. Infinexa calls them signed, once, and takes signed events. Skills and parts come through packages of the [Hub](HUB_REQUIREMENTS.md) | “Generate Payroll” and four more actions are found by the assistant and the builder and combined to an app. When the host is away, the outcome is unknown and nothing is repeated. An event without a right signature does nothing | TASK-332, 353, 354, 355 | integration-engineer, automation-engineer, security-engineer |
| TASK-357 | Install the Python package for one purpose | Wheel with choices for server, AI and desktop, typed client, local runtime, guide | From the built file in an empty environment: make, approve, run, follow and stop a workflow. Without Qt in the list of installed packages | TASK-353, 354 | platform-engineer, devops-engineer, documentation-engineer |
| TASK-358 | Use Infinexa from JavaScript and TypeScript | Client without interface, made from the description, with events and stopping. For browser and Node | The types fit the description, checked by a test. No key of the runtime can be given in a browser | TASK-354 | frontend-engineer, integration-engineer |
| TASK-359 | Put single parts into a React application | Parts get client, theme, language, brand and events from outside. Our own program uses the same parts. Chat first, then app, forms, progress and approval, then builder, history and connections | Two chats with two themes on one page do not disturb each other. Texts can be exchanged. Our own browser tests pass without a change of what they check | TASK-354, 358 | frontend-engineer, ui-ux-designer, visual-qa |
| TASK-360 | Use the parts in Angular, Vue or a plain page | Web Components around the parts, only where the try shows that styles, focus and dialogs work in them | Keys, focus, dialogs and high contrast work in Angular and on a plain page. The styles of the host change nothing, and ours change nothing there | TASK-359 | frontend-engineer, visual-qa |
| TASK-361 | Use Infinexa from .NET | NuGet client, registration in ASP.NET Core, actions as methods, identity from the signed-in person | An action written in C# runs as a step. A person without the right cannot start it | TASK-354, 356 | integration-engineer, security-engineer |
| TASK-362 | See four applications that really work | The applications of REQ-309 in `examples/`, each installed from built packages in an empty folder, in one command. Payroll with made-up people | Each shows installing, settings, making, approval, run, progress and stopping. A test refuses paths into the repository | TASK-357, 360, 361 | functional-qa, devops-engineer |
| TASK-363 | Get the packages from outside | Free names, licence of Infinexa, signature, rules for versions and for the end of old ones | The owner has said yes to each place | TASK-362 | release-manager, devops-engineer |

An own server for several computers is TASK-204 and stays blocked until there is a second computer and PostgreSQL ([BLOCK-6](../progress/BLOCKERS.md)).

## Order

TASK-352 comes early, before the Hub adds more kinds of things, because borders get harder to draw later. Then 353 and 355, 354, and after them 356 together with the packages of the Hub.
The parts of the interface follow when the public interface is stable.
