# ADR-009 An app is one definition, and its interface is made from it

Accepted, 2026-12-24.

**Decision.** An app is data in the format `autopilot.app/1` (`domain/apps.py`): inputs, steps whose parameters are bound to inputs, rows or
earlier results, a trigger, and a view made of seven general blocks (form, text, results, summary, chart, files, history). The normal view, the
technical view, the assistant and an import all work on this one definition. `build` turns it with the settings into the workflow of [ADR-003](ADR-003-workflow-model.md).

- The assistant chooses capabilities. The interface follows from their inputs and outputs, so a use case that nobody planned also gets one.
- Nothing in a definition is executed. Unknown blocks, HTML, scripts and handlers are refused by the schema.
- A saved app needs no AI to open or to run.
- Settings are kept beside the definition. An exported app contains none.
- Behaviour has a fingerprint. If it changes, a new approval is needed. A chart or another order needs none.

**A2UI** is used where it fits: questions in the chat, a passing form that the assistant sends. For apps it was not used, because an app needs
bindings to steps, versions and results of runs. Our schema is therefore ours and does not carry the name.

**Rejected**: letting a model write React or HTML. It would run foreign code in a page that can start automations.
