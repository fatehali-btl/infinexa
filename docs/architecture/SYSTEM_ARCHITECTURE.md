# System architecture

```mermaid
flowchart LR
  User --> Page[Page in browser or window]
  Page -->|"127.0.0.1, session"| Server[Web server]
  Server -->|"yields text only"| AI[AI provider, chosen by the user]
  Server -->|"127.0.0.1, own key"| Agent
  Server --- DB[(SQLite)]
  Agent --- DB
  Agent --> Executor
  Executor --> PC[Files, Git, programs, scripts]
  Executor --> Ext[Actions that extensions describe] --> Rest[REST services]
  Agent -->|"public API, webhook"| N8N[n8n of the user, optional]
  N8N -->|"127.0.0.1, other key: run step X of run Y"| Agent
  N8N --> Business[Jira, Teams, GitHub …]
```

Two processes: the **web server**, which serves the pages and a typed API, and the **agent**, which does all work and goes on when the page and
the server are closed. n8n is a third party that the user installs, only for steps that need it.

- One definition of an app ([ADR-009](../decisions/ADR-009-apps-as-data.md)) becomes one workflow that knows no engine ([ADR-003](../decisions/ADR-003-workflow-model.md)).
- Each workflow has exactly one owner, local or n8n. Only the owner keeps its schedule, so nothing starts twice.
- Each step on the computer goes through `Executor.run_step`, whoever asks. It checks the approval, writes the ledger, then acts.
- An AI never reaches the executor: text → plan → checks → app → review → approval → run.
- Workspaces and roles are checked by the server for each request.

Parts: [COMPONENT](COMPONENT_ARCHITECTURE.md). Pages: [UI](UI_ARCHITECTURE.md). Data: [DATA](DATA_ARCHITECTURE.md). Why: [decisions](../decisions/).
