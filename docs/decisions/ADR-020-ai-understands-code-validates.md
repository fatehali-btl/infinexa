# ADR-020: AI understands, code validates

2026-12-31. Decided by the owner on 2026-12-30 and confirmed on 2026-12-31 ("Record this as a permanent architecture and product decision so future agents do not reintroduce the same development direction"). Until now the earlier form lived only as notes in the backlog (TASK-375, TASK-376, BUG-116, TASK-411).
It extends [ADR-005](ADR-005-ai-as-text.md) and keeps to [ADR-009](ADR-009-apps-as-data.md) and [ADR-016](ADR-016-gates.md).

**Decision.**

1. **No significant effort goes into an own natural language engine.** Understanding a request, conversation, follow-up questions, understanding in several languages, intent recognition, making a workflow, an app and its interface, clarification, AI-assisted changes, explaining a failure and suggesting a correction come from supported AI models.
2. **Local first.** Ollama and OpenAI-compatible local endpoints come first: private, offline, without a subscription. Cloud providers stay available by choice of the person ([ADR-005](ADR-005-ai-as-text.md), billing shown, consent stored).
3. **What is not built or grown any more:** hardcoded parsers of requests, keyword-based workflow generation, phrase tables of one language, manual combinations of intents, regular expressions as conversational intelligence, and any rule-based imitation of an AI assistant.
4. **What deterministic code keeps:** parsing of structured commands, validation, safety, and explicit configuration. These do not guess what a person meant.
5. **The built-in guide is limited to** product guidance, onboarding, examples that can be discovered, choosing a template, help with manual configuration and help to set up an AI provider. It is never an engine that competes with a model. When no capable AI exists, the product offers four ways: set up a local model, connect an existing provider, create by hand, start from a template (TASK-433). It does not pretend to understand.
6. **The engine does not depend on AI where no inference is needed.** An approved workflow runs without any model: by hand, by schedule, by file and system trigger, with conditions, branches, permissions, approvals, recovery, history and reports (to be proved by TASK-437).
7. **The principle: AI understands and proposes, the application validates, the person approves, the deterministic engine executes.** AI output never bypasses permissions, validation, approval or the borders of execution (to be proved by TASK-438).
8. **Consent and money.** No model is downloaded without the explicit consent of the person, with file, source and size named first. No switch to a paid provider by itself. No paid credits for tests. Tests that need determinism use simulated providers and say so; real local models are used for proof when they are available (TASK-414, BLOCK-8), and the result is marked live.
9. **Nothing is taken away before its replacement is verified.** Saved automations, chats, templates and compatibility are kept. A rule of the built-in guide is removed only after a verified replacement and a migration; until then the rules may not grow (ratchet, TASK-434).

**Consequences.** TASK-375 and TASK-376 (more language-neutral rules for the built-in guide) are superseded: they would improve an engine that is not to be improved. BUG-116 and TASK-433 make the guide honest about what it does not do; TASK-411..413 and TASK-435..436 make local models the way to understand; TASK-434 stops growth of the old rules.
A new wish that asks the built-in guide to understand more of a language, or to recognise one more kind of request, is declined with this ADR, or becomes a task for a model, its check and its validation. The risk is that a weak local model understands less than a rule did. That is met by the model check (TASK-412), clear advice on model size (TASK-436) and the way to build by hand, not by a rule engine beside the model.

| Alternative | Why not |
|---|---|
| Keep growing the built-in guide until it understands as much as a model | Endless: every language, wording and combination needs more rules; it is always behind, wrong in silence, and decides in what languages a person may write (rule 38) |
| A rule engine first, a model only for what it fails to read | Two engines to keep equal; the rules answer wrongly and confidently where a model would ask; the limit between them is invented anew for every request |
| Cloud models only | Not private or offline, costs for each use, and needs an account; against the aim of one computer without subscription |
| A built-in small model shipped inside the product | Size, licences and updates for every computer, and a download or a bundle nobody agreed to; weaker than a model the person chooses |
| Remove the built-in guide at once | Saved chats, templates and the first start would break, and a person without a model would have no way in; it stays, limited to guidance, until each part has a verified replacement |
| Let the model act directly (tools, scripts) | Breaks [ADR-005](ADR-005-ai-as-text.md): output is data that is checked, never a program, and nothing runs without approval |
| Download a recommended model for the person | Needs consent, file, source and size first; the product only advises (TASK-436) |
