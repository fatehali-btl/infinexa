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

**MCP servers** are not connected yet ([TASK-206](../sdlc/BACKLOG.md)): a tool of an MCP server is foreign code with its own rights, so it needs its own permission model.
