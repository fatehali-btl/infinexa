# Blockers

| ID | What is missing | What it holds up | What to do |
|---|---|---|---|
| BLOCK-1 | Solved for Claude Code on 2026-12-24 (subscription sign-in). Ollama and API keys are not tried | Only repetitions and other models | Run more requests; repeat the scenarios with the packaged program |
| BLOCK-2 | No test accounts for Jira, Teams, Slack, Gmail, Outlook, GitHub, GitLab | Live proof of business actions | Connect one test account in n8n, or a test project with the extension Jira Cloud |
| BLOCK-3 | n8n licence for customers | Selling the business part | Decide who will use the product. For customers, ask n8n ([ADR-002](../decisions/ADR-002-n8n-licence.md)) |
| BLOCK-4 | No certificate, no clean computer, no macOS or Linux | Signature, tests there | Owner of the product |
| BLOCK-5 | Rust | Own desktop window with Tauri (TASK-201) | Install Rust, or stay with the window of the browser |
| BLOCK-6 | A second computer, PostgreSQL | Several devices and central server (TASK-203, 204) | Name a computer and a database for tests |
| BLOCK-7 | Publisher, website and support address of Infinexa. The folder of the project is in use | These details in `brand.json`; the new name of the folder | The owner names them, closes the earlier program and the editor, and runs `scripts/move_project.ps1` |

Nothing blocks the local part.
