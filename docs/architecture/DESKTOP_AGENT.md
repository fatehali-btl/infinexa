# Desktop agent

`python -m infinexa --agent`, started by the web server, with the rights of the user. One per data folder, held by a lock that ends
with the process. It keeps working when page and server are closed or crash. It ends with `--quit`, or when Windows signs out. **Devices** can start it with Windows.

It is no descendant of what started it. Terminals of development tools end a program with all its descendants, so a short-lived process
(`--apart`) starts it, takes it out of the job of the tool where that is allowed, and ends (`kernel/programs.py`, `Apart`). The server
does the same for itself when a terminal, an editor or an agent started it, and not when Windows did. With `--no-window` the server stays with its terminal.

| Route | Caller | |
|---|---|---|
| `/control/state, start, cancel, pause, stop_all, publish, withdraw, n8n, quit` | Web server | New key at each start. The page never gets it |
| `/gateway/begin, step` | n8n | Own key, none until n8n is used |

There is no route that takes a command, a path or a script. A caller names a workflow or a step that a person approved.

**A step**: check the approval and its bindings → reserve its folders → write "Running" → act → write the result.
A second request for the same step gets the recorded result. A folder in use by another run makes the step skip.

**Failures**

| Event | Result |
|---|---|
| Agent killed or computer off during a step | "Unknown" at the next start, not repeated |
| A run ended with failures | “Try again” starts a new run that takes over what worked. Only failed and skipped steps run |
| Agent dies, with or without a server | Its guard starts it again within seconds, at most 5 times within an hour ([ADR-013](../decisions/ADR-013-guard.md)) |
| The guard dies | The agent starts another one within 10 seconds |
| Both die | The server starts the agent. Without a server nothing does until the program is opened, or Windows signs in and **Devices** says so |
| Ended with `--quit`, the setup file or signing out | Stays ended |
| Lost right after a start was written down | The start has a key, so it is not started again. For watched folders the files that were handed over are noted first |
| Agent cannot start | Says so at once and names the log |
| Schedule missed | Runs once for the latest missed time, up to a year back, or is skipped, as the workflow says. Up to 3 minutes late counts as on time |
| Watched folder gone | Reported, and watched again when it returns |

Operations are in `agent/operations`. Merges happen in a detached worktree and reach the branch only when they succeeded. Backups
appear under their final name only when complete. Moves never replace a file.
