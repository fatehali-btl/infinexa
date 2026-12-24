# ADR-003 A small workflow model of our own

Accepted. Steps with an action, plain values, `after`, `when` (success, failure, always) and `files_from`. Versioned, immutable, canonical
JSON, with a fingerprint of all that changes behaviour.

No expressions, free variables or loops: an approval must show in plain words what will happen, and an AI must not be able to hide
something in a formula. The one exception is `[[step]]`, the result text of an earlier step inside a message.

Consequence: some workflows of n8n cannot be expressed. They can be built in n8n itself.
