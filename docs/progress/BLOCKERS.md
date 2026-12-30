# Blockers

| ID | What is missing | What it holds up | What to do |
|---|---|---|---|
| BLOCK-1 | Sign-in solved for Claude Code on 2026-12-24 (subscription). Live model tests are still open: Ollama and API keys are not tried | TASK-101, 209: only repetitions and other models | Run more requests; repeat the scenarios with the packaged program |
| BLOCK-2 | No test accounts for Jira, Teams, Slack, Gmail, Outlook, GitHub, GitLab | Live proof of business actions | Connect one test account in n8n, or a test project with the extension Jira Cloud |
| BLOCK-3 | n8n licence for customers | Selling the business part | Decide who will use the product. For customers, ask n8n ([ADR-002](../decisions/ADR-002-n8n-licence.md)) |
| BLOCK-4 | No certificate, no clean computer, no macOS or Linux | Signature, tests there | Owner of the product |
| BLOCK-5 | Rust | Own desktop window with Tauri (TASK-201) | Install Rust, or stay with the window of the browser |
| BLOCK-6 | A second computer, PostgreSQL | Several devices and central server (TASK-203, 204) | Name a computer and a database for tests |
| BLOCK-7 | Publisher, website and support address of Infinexa | These details in `brand.json` | The owner names them, if there are any |
| BLOCK-8 | The owner's yes to a download: Ollama and a small model, for the live check of a local model. Infinexa names file, source and size first | TASK-414: real proof that a local model can answer and make apps | Say yes when it asks, or say no and the task stays open |

Nothing blocks the local part.
