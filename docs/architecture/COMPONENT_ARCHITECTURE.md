# Components

| Package (`src/infinexa/`) | Does | Must not |
|---|---|---|
| `web/` (React) | The interface: pages, generated apps, commands | Decide about permissions, know a key or a use case |
| `server` | Web server: session, typed API, events, folder dialog | Create an executor or run steps. Branch lookup uses the read-only review API |
| `extensions` | Packages, permissions, registry, tools for authors | Run code of a package |
| `ui` | The first window (Qt, `--classic`). Gets no new features | Load an engine or the network library before the window is shown |
| `ui/toolkit` | Design tokens, controls, A2UI renderer | Know the product |
| `app` | Use cases: `studio` for apps, `conversation` for the chat; review, approve, start, explain; client of the agent | Carry out steps or construct an executor |
| `ai` | Providers, planner, `composer` (from words to an app without AI) | Execute, choose the engine, read files by itself |
| `domain` | Apps and their view, workflow, preferences, roles, catalogue of capabilities, validation, templates, editing | Import Qt, SQL or HTTP |
| `agent` | Process, authenticated server, executor, operations | Import Qt |
| `engine` | `port.Engine`, the local engine, `n8n/` (client, compiler, adapter) | Act without the executor |
| `scheduling` | Calendar, folder watch, scheduler | Start what n8n owns |
| `persistence` | Database, migrations, workflows, runs, conversations, settings | Hold secrets |
| `kernel` | Vault, redaction, locks, places, encoding, processes | Know any of the above |

The read-only interface in `agent/review.py` exposes branch discovery to the server and preview, Git head and approval bindings to application services. Real execution remains in the worker. The architecture tests check static imports. They are not a sandbox for untrusted code.

**A new action** for a service: an [extension](EXTENSIONS.md), without a new version of the program.

**A new action** inside the program: one `Capability` in `domain/capabilities.py`, plus an operation in `agent/operations` or a case in
`engine/n8n/compiler.py`. Tests fail when one of the two is missing.

**A new engine**: implement `engine/port.py`. **A new AI provider**: yield text, say how it is billed.
