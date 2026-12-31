# ADR-005 The AI yields text, code decides

Accepted. Tool calling and structured output differ between providers and versions. A block of JSON in the text works with all of
them, also with Claude Code and small local models, and the same checks apply.

LangGraph holds the loop write → check → correct. State lives in our own tables, not in a checkpointer, so that a conversation can be
opened without any AI library, and resuming can never repeat a side effect: planning has none.

Rejected: letting the model make the forms (a model could ask for a password), agents with tools on the computer.

Extended by [ADR-020](ADR-020-ai-understands-code-validates.md): language and intent come from models, local first; AI proposes, the application validates, the person approves, the engine executes.
