# Functional requirements

State: V verified, S verified with simulated services only, P partly, – not built. Test names are in [TEST_CASES](../testing/TEST_CASES.md).

Understanding of language, conversation and generation are to come from supported AI models, local first; deterministic code validates and executes. The built-in guide may not grow and is to become guidance only, after verified replacements; rows that say V without AI describe what it does today ([ADR-020](../decisions/ADR-020-ai-understands-code-validates.md)).

| ID | Requirement | From | State |
|---|---|---|---|
| REQ-101 | Several conversations: rename, delete, search, resume, stop, regenerate, edit a prompt, copy | REQ-001 | S |
| REQ-102 | Attach text files and folder names, only by choice of the user | REQ-001 | V |
| REQ-103 | Providers: built-in guide, Claude Code, Ollama, Claude API, OpenAI, compatible. Billing is shown, consent is stored, no automatic change | REQ-006 | S, guide V |
| REQ-104 | A proposal is data, checked against the catalogue. Unknown actions, fields, versions and expressions are refused | REQ-001 | V |
| REQ-105 | Missing values become an A2UI form | REQ-001 | V |
| REQ-106 | Review with steps, risk and destination. Preview without effect. Approve or reject | REQ-002 | V |
| REQ-107 | An approval covers one version, its programs, files and Git addresses. A material change needs a new one | REQ-002 | V |
| REQ-108 | Local actions: backup, sort, find, copy, move, check tables, folder sizes, free space, repository status, reverse merge, open application, run script | REQ-003 | V |
| REQ-109 | Schedules with time zone, missed starts and clock changes. Files that arrive | REQ-003 | V |
| REQ-110 | Order, branches on failure, parallel steps, time limits, retries | REQ-009 | V |
| REQ-111 | List and diagram edit the same data. Undo, versions, validation while editing | REQ-009 | V |
| REQ-112 | Activity, step results, notifications, audit list | REQ-004 | V |
| REQ-113 | Emergency stop, pause, cancel | REQ-007 | V |
| REQ-114 | n8n: connect, publish, start, cancel, recover | REQ-008 | V with a real n8n |
| REQ-115 | Jira, Slack, Teams, Gmail, Outlook | REQ-008 | P: node, version and credential type checked, never sent |
| REQ-116 | GitHub and GitLab issues, web calls | REQ-008 | S: the real connector against a simulated site |
| REQ-117 | Google Drive, OneDrive, incoming email or webhook as a trigger, search for duplicate issues | REQ-008 | – ([TASK-104](BACKLOG.md), [TASK-105](BACKLOG.md)) |
| REQ-118 | Values passed between steps: files, text and named outputs | REQ-009 | V. No conditions on values, by [decision](../decisions/ADR-003-workflow-model.md) |
| REQ-119 | Place nodes freely in the diagram | REQ-009 | –: positions follow from the order. Dragging connects steps |
| REQ-120 | An app and its interface are made from words by capabilities, without code for a use case | REQ-011 | V without AI, S with AI |
| REQ-121 | Normal and technical view on one definition. Lists of rows, bindings, seven kinds of blocks | REQ-011 | V |
| REQ-122 | Versions: compare, restore. Export without settings, import needs approval. Duplicate, archive | REQ-012 | V |
| REQ-123 | Change a saved app in words, see differences, apply. New approval only when behaviour changes | REQ-012 | V without AI, S with AI |
| REQ-124 | Try again takes over what worked | REQ-003 | V |
| REQ-125 | Web interface with search, commands, own shortcuts, settings, notices, help | REQ-013, REQ-016 | V |
| REQ-126 | Extensions: install, permissions, update, roll back, switch off, remove, tools for authors, OpenAPI | REQ-014 | V. Real outside services were not reached |
| REQ-127 | Workspaces, members, six roles, sign-in | REQ-015 | V on one computer |
| REQ-128 | Questions during a run | REQ-002 | V |
| REQ-129 | Find repositories in a folder, choose branches from a list | REQ-009 | V |
| REQ-130 | Several computers with pairing, central server, PostgreSQL | REQ-013 | – ([TASK-203](BACKLOG.md), [TASK-204](BACKLOG.md)) |
| REQ-131 | Memory of the assistant for a person, workspace, project, app or chat | REQ-001 | V with the built-in guide |
| REQ-132 | Triggers by webhook, incoming email account, sign-in, end of another app | REQ-003 | – ([TASK-104](BACKLOG.md), [TASK-107](BACKLOG.md)). Emails work as files that arrive |
| REQ-133 | Projects with resources, people, history, archive, copy, and a border on the server | REQ-015 | V on one computer |
| REQ-134 | The assistant beside every page, and a look at what it is told | REQ-001 | V with the built-in guide |
| REQ-135 | Find an app, template or action that is there already | REQ-001 | V |
| REQ-136 | A person says what became of a step with an unknown result | REQ-006 | V |
| REQ-137 | Go back to the build before, with data that it can open | REQ-012 | V |
| REQ-138 | Save an app as a template, without what is personal | REQ-001 | V |
| REQ-139 | Answers appear while the provider writes them, with the real steps, stop at once, and are kept when they break off | REQ-001 | V. Claude Code for real, the others against a simulated server |
| REQ-140 | Approve, start and follow an app inside its chat, and go on talking meanwhile | REQ-005 | V with the built-in guide |
| REQ-141 | Run an approved app as a step of another one, with one approval that shows both | REQ-006 | V |
| REQ-142 | Run a step for each row or file that was found, up to a limit, with a result for each | REQ-006 | V on this computer, and in n8n for steps on this computer (live test); a step of n8n is not run for each row |
| REQ-143 | Propose a correction for a failed run as a draft, compared with the app and approved like any change | REQ-006 | V with a simulated model |
| REQ-144 | Make a backup and put it back into an empty data folder, without keys, passwords or approvals | REQ-006 | V |
| REQ-146 | Start an app when a record is added, changed or deleted, reaches a state, changes one field, begins to meet a condition or a balance gets low, once for each, with its values | REQ-006 | V on this computer, not with n8n |
| REQ-147 | Go on with a run after its app was changed, without repeating what took effect, or say why that is not possible | REQ-006 | V on this computer, with simulated services. Not with n8n |
| REQ-145 | In a long chat the older words of the person still reach the model in short, and the answer says so | REQ-006 | V with a simulated model |
