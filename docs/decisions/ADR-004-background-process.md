# ADR-004 A separate background process with local HTTP

Accepted. The window may close or crash while automations go on, and n8n must be able to ask for a step.

n8n can only speak HTTP, so the agent has an HTTP server on 127.0.0.1. The window uses the same server with another key instead of a
second mechanism. Protection is in [SECURITY](../architecture/SECURITY_ARCHITECTURE.md).

Price: about 40 MB more memory than one process. Rejected: a Windows service (needs an administrator and runs as another user),
orders through the database (no authentication, no direct answer).
