# Changelog

## 0.5.0, 2026-12-28

Not released.

- The product is called **Infinexa** now, before AutoPilot Studio Next ([ADR-012](../decisions/ADR-012-infinexa.md)). Entries below use the name of their time.
- The first start takes over the data of the earlier name: apps, chats, memory, schedules, history, settings, extensions. The earlier data stay as they are, paused.
- `Infinexa-Setup.exe`, an entry under Installed apps, and a way back to the earlier version.
- The browser tab shows the square icon, and the page can be installed as an app of the browser.
- Fixed: an update could leave half a program when a virus scanner held one of its files (BUG-040).
- Fixed: the program and its automations ended with the terminal, editor or tool that had started it (BUG-045). `.\dev.ps1 start` returns at once now; `--quit` ends the program.
- Fixed: when the background process was lost, automations waited until somebody started it again (BUG-046).
- A background process that is lost comes back within seconds, also while the interface is closed, but not for ever and never after it was ended on purpose (BUG-048, [ADR-013](../decisions/ADR-013-guard.md)).
- Fixed: a weekly or monthly start that was missed more than a day ago is caught up when the automation says so (BUG-050). Files are handed over once also when the background process is lost at that moment (BUG-049).
- Fixed: installing the same build twice keeps the build to go back to (BUG-051). **Settings, About** shows the build.
- The setup file asks at its end whether to open Infinexa.
- Fixed: Stop now also ends a question that the provider has not begun to answer (BUG-043).
- Fixed: two quick changes of a setting could end with the earlier one (BUG-042), and `dev.ps1` refused its commands (BUG-041).
- Fixed: the seven days of a schedule needed two lines beside the drawing of the steps.

## 0.4.0, 2026-12-24

Not released.

- Apps can keep records: own entities and fields, checks, calculations, approvals, roles, balances, reports, import and export. A change of the model
  keeps the records. A connected AI designs them; this has been tried only with a simulated model.
- MCP servers over HTTP can be connected as extensions. Each tool is agreed to and approved.
- The installer refuses an incomplete copy. The build replaces its folder by renaming it.
- One look for all pages: larger small text, softer lines, separate surfaces for navigation, lists and pages, one search field, one message box.
  The message box holds the attachments, the assistant with its state, the model and Send. On a phone the places that do not fit are under More.
- Layouts: every page uses the width of the window through one of a few shared layouts. Settings have a sidebar of their own beside the navigation,
  with search, a symbol for each category, sections and pictures to choose the look. A run has the others beside it. Rules and a test for five sizes.
- Fixed: the guide said it could not do "keep the newest 7 copies", and named an app "Every day". A change is saved also when the page is closed at once.
  A page could show an old draft as finished. The installer could be stuck on a rest of an earlier try.
- Claude Code: a reached limit and a lost sign-in are told apart, and each says what to do.
- Fixed: "email me the report every Friday" changed only the schedule and dropped the rest without a word. What the rules do not cover now goes to
  the chosen assistant, or is named. Each answer says who wrote it.
- Fixed: fast key presses on the line between two panels were lost again. The build no longer needs the earlier copy to be closed.
- Fixed: the table of automations overlapped on a phone, and messages covered the navigation there.

## 0.3.0, 2026-12-24

Not released.

- Tests, builds and browsers run where nobody sees or hears them. One command with a mode for each kind of test.
- Technical view: add, connect, map, try and remove steps by hand, undo and redo. Conditions on whether files were found.
- Apps start after another app, a commit, a changed, renamed or deleted file, signing in, or a call with a key.
- Chat with panels that can be moved or closed, choice of the model, folders, pinned chats. Memory that the person controls.
- Suggestions that are off until wanted. Do not disturb, quiet hours, sound. Accents, text of code, dates and times.
- Settings in groups with search, places where a person is signed in, keeping runs and chats for a chosen time.
- Extensions can be written, checked and packed in developer mode. My Apps with groups, sharing and more templates.
- One engineering rule for each of 46 areas. Lists of settings and shortcuts are made from the code.

## 0.2.0, 2026-12-24

Not released.

- One web interface for browser and desktop: Home, Chat, My Apps, Automations, Activity, Approvals, Templates, Extensions, Connections, Devices, Settings, Help.
- The assistant makes apps with their own interface from the capabilities that are installed. Normal and technical view, versions, export, import, duplicate.
- Changes in words with a list of differences. Try again after a failure without repeating what worked.
- Extensions with computed permissions, update, rollback, tools for authors, OpenAPI. Four examples.
- Web checks with charts, notices, reading of saved emails, duplicates, questions during a run, work with Excel and CSV.
- Workspaces, six roles, sign-in with password. Search and commands with Ctrl+K, own shortcuts, preferences for person and workspace.
- Engineering rules with a tool that finds and checks them. All checks run with one command.
- The first window stays available with `--classic`.

## 0.1.0, 2026-12-24

First version. Not released.

- Window with Home, Assistant, My automations, Templates, Approvals, Activity, Integrations, Settings; light and dark.
- Assistant with six providers and a built-in guide that needs none. Questions in forms.
- Review, preview without effect, approval of one exact version, rejection, audit list.
- Background process with 12 local actions, schedules, arriving files, pause, emergency stop.
- Builder with list and diagram, undo, versions, 11 templates.
- Optional n8n with web calls, Jira, GitHub, GitLab, Slack, Teams, Gmail, Outlook.
- Package with installation, update, rollback and removal.

Defects found on the way: [BACKLOG](../sdlc/BACKLOG.md#defects-found-and-fixed).
