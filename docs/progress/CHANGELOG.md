# Changelog

## 0.6, being made

- A workflow of n8n with a step that may take very long for many rows no longer fails at once with “The connection was aborted” (BUG-100). One that was published before: switch it off and on once.
- **Files in records.** Each record can keep up to 10 documents, pictures and text files of at most 10 MB, with names in any writing. Who may see or change the record may see or change its files. They are in a backup, go with their record and are never sent to an AI.
- A password or key is now also hidden when its name is written in Gujarati or Japanese, or in Hindi before the value, and in forms such as “Password (admin):” and “Secret value:” (BUG-115).
- **One look in the manner of Microsoft Teams.** On a phone, records are cards with a menu and can be sorted, and the head of an app has a menu “…”. Tables sort with the keyboard. A notice waits while you point at it, and an error stays until you close it.
- **One sentence is enough in a project.** "Reverse merge all my repositories every morning at 9." takes the repositories of the project and their branches: those that you entered, or the ones that are open now. The answer says which. It asks only for what neither the project nor Git knows.
- **A project shows what starts next**, stays beside its apps, marks a folder that is gone, and can decide for its apps in which view they open, whether a run is asked about first, and the time limit of new steps.
- A repository can no longer make Git start a program or fetch something when its branches are only looked at (BUG-079).
- Settings that two people change at the same moment are both kept (BUG-080).
- **Related chats.** A chat shows the other chats of yours that are about the same words, found without AI. Only chats that you may see are offered.
- **Rows in n8n.** A step on this computer can run for each row or file that an earlier step found, also in a workflow that n8n runs. A step of n8n itself still cannot. n8n waits as long as all rows may take.
- **Go on with a run after you corrected its app.** Each step is compared: what worked stays, and only the rest is done. If something that took effect would have to happen twice, it says so and does not go on. A completely new run lists what happens a second time and asks first.
- **An app can start when something happens to a record**: it is added, changed or deleted, reaches a state such as “Approved”, one field changes, it begins to meet a condition, or a balance such as stock gets low. A filter says which records count. It starts once for each record, one after the other, and its steps can use the values of the record, also those before the change. What happened while the program was closed or paused follows; what happened while the app was off does not.
- **Long chats remember more.** What you wrote more than 20 messages ago still reaches the assistant, in short, and the answer says so.
- **Keep a message in mind.** A pin on your message sends it along for the whole chat. Older words are chosen by what you ask, and what you corrected is marked for the assistant.
- A password or key that you say in a sentence is hidden before it is stored or sent. Messages from before stay as they are.
- A preview starts no program that a repository names, also not through Git LFS, a submodule, a local remote or an extension.
- **A backup can have a password**, and a few can be kept on the computer. Without the password nobody can open it.
- **Make a backup** under Settings, System: one file with apps, chats, projects, records, extensions and history. It is put back into a data folder where nothing was made yet. Stored keys, sign-in passwords and addresses are asked for again, automations are off, and each app needs approval again.
- The owner of the computer can set a new password for another person.
- After the interface ended, the page says so at once (BUG-073).
- **Propose a correction** on the page of a failed run. Where the run recorded that a limit stopped it, the draft needs no AI. Otherwise the chosen assistant is asked. You see what changes, apply it and approve it again.
- A change in words touches only what differs. Labels, limits and the interface that you set by hand stay (BUG-072).
- **A step can run for each file or row that an earlier one found**, up to a number you set. Each has its own result, and trying again does only what did not work. “Ask me first” can ask about each, and only what you agree to goes on.
- **Read rows of a spreadsheet** hands on the columns you name.
- Trying again also does the steps that were left out because of the failure (BUG-070).
- **An app can run another one as a step.** The approval shows everything both do and asks again when either changes. Stop, failures and unknown results go through, and trying again goes on inside the other app.
- An approval shows the text of a notification or question. Names under the pointer can be read better in the dark theme.
- **Answers appear while they are written**, up to 60 times a second instead of 6, and the first words come a second earlier. The chat shows what is really being done, stops at once, and keeps what came when an answer breaks off.
- Messages appear at once, can be changed and sent again, and unsent text stays, also after closing the page. Proposals for the next message, folders and files with a look inside, long messages folded.
- An app can be approved, started and followed inside its chat. On a phone the chat has the whole window.
- Ordinary questions get ordinary answers.
- **Projects** hold folders, files, repositories with their branches, extensions, variables, knowledge, chats, apps, people and a history. What belongs to one does not turn up in another ([ADR-014](../decisions/ADR-014-projects.md)).
- **Infinexa AI** opens beside every page with Alt+A, knows what is open, and says why a run failed without asking an AI.
- Memory for a workspace, project, app or chat, with an end and a switch. “What the assistant knows here” shows all that is sent.
- Extensions, **All actions** lists everything the program can do. The chat points out an app or template that does the same already.
- When the result of a step is unknown, a person says what became of it, and the rest can be tried again.
- “Save as a template” under My Apps. Folders and addresses are left out and asked again, also in exported files (BUG-055, BUG-056).
- Going back to the build before also brings back data that it can open (BUG-054).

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

Defects found on the way: `git show cedc699:docs/sdlc/BACKLOG.md`.
