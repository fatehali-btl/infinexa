# Feature parity

✔ available, ◐ partly, ✘ missing. "Earlier" comes from its README and code.

| Feature | Earlier | Next | Note |
|---|---|---|---|
| Chat in English, Hindi, Hinglish | ✔ | ✔ | Live AI not tried here |
| Work without AI | ◐ example only | ✔ | Built-in guide |
| Claude API, OpenAI, Ollama, compatible | ✔ | ✔ | Simulated servers in tests |
| Claude Code subscription | ✔ embedded console | ✔ in the chat | |
| Consent before paid use | ✔ | ✔ | |
| Attachments, several conversations, search | ✔ | ✔ | |
| Saved context, history as script step | ✔ | ◐ | Memory of names and folders yes, history as a step no |
| AI writes own tools, "My tools" | ✔ | ✘ | Scripts are written by the user. TASK-108 |
| Undo for drafts | ✔ | ✔ | |
| Backup with number of copies | ✔ | ✔ | |
| Sort, find, copy, move, folder sizes, free space | ✔ | ✔ | |
| Check spreadsheets | ✔ | ✔ | |
| Several folders for one step | ✔ | ✔ | Rows of an app |
| Reverse merge of many projects | ✔ | ✔ | |
| Discover repositories, choose branches from a list | ✔ | ✔ | |
| Open application | ✔ | ✔ | |
| Run any command | ✔ | ✘ | Retired, use a script |
| PowerShell, Python, Bash scripts with review | ✔ | ✔ | |
| Schedule, time zone, missed starts | ✔ | ✔ | |
| Start when a file arrives | ✔ | ✔ | |
| Start on changed, renamed, deleted file, at sign-in, at launch | ✔ | ✔ | Also after commits, other apps, and by a key |
| Conditions on success, failure, always | ✔ | ✔ | |
| Condition on an output (list empty or not) | ✔ | ✔ | Whether files were found |
| Parallel steps, time limits, retries | ✔ | ✔ | |
| Diagram | ◐ map | ✔ | Edits the same data |
| Version history | ✔ | ✔ | |
| Run history kept for 90 days | ✔ | ✔ | 30, 90, 365 days or for ever |
| Export and import | ✔ | ◐ | Apps yes, settings no |
| Run in the background, tray, sign-in | ✔ | ✔ | |
| Emergency stop from every page | ◐ while running | ✔ | |
| Approval bound to programs and Git addresses | ✔ | ✔ | |
| Approval list with rejection, audit list | ✘ | ✔ | |
| Business services | ✘ | ✔ through n8n or an extension | Real accounts not tried |
| Failure notice with Jira, Slack, Teams, mail | ✘ | ◐ | Accounts not tried |
| Global search (Ctrl+K) | ✔ | ✔ | |
| Interface made for each automation, in the browser and on the desktop | ✘ | ✔ | |
| Extensions with permissions | ✘ | ✔ | |
| Workspaces and roles | ✘ | ✔ | One computer |
| Icon beside the clock | ✔ | ◐ | Only with `--classic`. TASK-201 |
| Installer | ◐ script, needs Inno Setup | ✔ PowerShell script | With update, rollback, removal |

So Next is **not yet a full replacement**. People who use the ✘ and ◐ rows should keep the earlier product; both can run side by side.
