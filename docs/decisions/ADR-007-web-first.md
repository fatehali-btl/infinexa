# ADR-007 One web interface, also on the desktop

Accepted, 2026-12-24. Replaces [ADR-006](ADR-006-desktop-framework.md) for the interface. Python, SQLite and the background process stay.

**Decision.** React, TypeScript and Fluent UI React v9 in `web/`, served by FastAPI on the loopback address. The desktop program opens
the same pages in a window of Edge or Chrome without browser bars (`--app`). With `--browser` they open in the browser.

| Wrapper | Why, why not |
|---|---|
| **Window of the installed browser** | Nothing to ship or to update, same pages, works now. No icon beside the clock, and it looks like Edge in the taskbar |
| Tauri | Small and good. Needs Rust, which is not on this computer, so it could be neither built nor tested. The pages would not change |
| Electron | A complete browser in the package, about 100 MB more |
| Qt WebEngine | About 100 MB more, and an older browser |

**Security.** A web page is reachable by other pages in the same browser. So: loopback only, a ticket that works once instead of a password
on this computer, `Origin`, `Host` and an own header checked, strict content policy, no foreign scripts. See [SECURITY](../architecture/SECURITY_ARCHITECTURE.md).

**Central operation** for several computers is prepared by workspaces, roles and sign-in, but not offered: the server refuses any other
address than loopback. It needs TLS, PostgreSQL and pairing of devices first ([TASK-203](../sdlc/BACKLOG.md), [TASK-204](../sdlc/BACKLOG.md)).

**The Qt window** of 0.1 stays available with `--classic` until everything in it was missed by nobody. It gets no new features.
