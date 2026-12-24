# ADR-010 Extensions describe, they do not contain programs

Accepted, 2026-12-24.

**Decision.** An extension is a package with one checked description (`autopilot-extension/1`). Its actions are of three kinds that our own code
carries out: a request over HTTPS, a reading Git command from a fixed list, an operation on tables. Details: [EXTENSIONS](../architecture/EXTENSIONS.md).

| Way | Result |
|---|---|
| **Description only** | Permissions can be computed and are therefore true. Covers REST services, which are most wishes |
| Python in our process | Every extension could do everything. Refused |
| Python in another process | Has all rights of the user as well. A process is no sandbox. Refused until there is a real one |
| WebAssembly | Possible later for calculations ([TASK-207](../sdlc/BACKLOG.md)) |

**Publisher.** The program shows the name that a package claims, and says that it is not verified. Signatures need a public registry, which does not exist.

**MCP servers** (added in 0.4.0). The tools of a server become a description with actions of a fourth kind, so they pass the same agreement and approval.
Only Streamable HTTP is spoken (revision 2026-07-28, with the handshake of 2025-06-18 for older servers). A server that is started as a program (stdio)
would run foreign code with all rights of the user, so it is not offered. Every tool counts as sending to another service. A mark of each tool is kept;
a tool that differs is not called until the server is connected again, and changed behaviour asks for a new approval. Tried only against a server
written for the tests.
