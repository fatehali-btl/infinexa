# Desktop agent

`python -m autopilot_next --agent`, started by the web server, with the rights of the user. One per data folder, held by a lock that ends
with the process. It keeps working when page and server are closed or crash. It ends with `--quit`, or when Windows signs out. **Devices** can start it with Windows.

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
| Agent dies while the server runs | Started again within seconds |
| Agent cannot start | Says so at once and names the log |
| Schedule missed | Runs once or is skipped, as the workflow says |
| Watched folder gone | Reported, and watched again when it returns |

Operations are in `agent/operations`. Merges happen in a detached worktree and reach the branch only when they succeeded. Backups
appear under their final name only when complete. Moves never replace a file.
