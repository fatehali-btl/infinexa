---
name: ui-review
description: Compare the newest pictures of Infinexa with well-known apps and propose changes of UI and UX.
disable-model-invocation: true
---

# Look at the interface, by hand of a developer

Only a developer starts this, with `/ui-review [page …] [like <app>]`, after the work is done and the pictures are new. No other skill or agent calls it.

1. **Are the pictures new?** `.work/screenshots/index.html` has to be younger than the last change below `web/src` (`git log -1 --format=%cI -- web/src`, and `git status` for what is not committed).
   If not, say so and stop. `.\dev.ps1 screenshots` makes them.
2. **Choose the reference.** What the developer named, otherwise:

| Place | Compared with |
|---|---|
| Chat, assistant beside a page | Claude, Codex and ChatGPT |
| Navigation, sidebars, lists with details, notices | Microsoft Teams |
| Technical view, steps | n8n, Power Automate |
| Records, tables, forms | Airtable, Notion |
| Activity, runs, approvals | GitHub Actions, Linear |
| Settings | Windows 11, VS Code |

   A reference shows how a thing is solved: order, spacing, states, keys, feedback. Never take logos, pictures, icons, texts or a whole look. Say for each whether you opened a public page of it
   today or know it from before, which can be out of date. Never sign in anywhere for it, and never send our pictures out.
3. **Look.** `ui-ux-designer` judges flow and order, `visual-qa` the pictures: both themes, phone, tablet, desktop, and the states in `interactions`. The
   [design system](../../../docs/engineering/10-design-system.md) decides between two good ways. What is better here than in the reference stays.
4. **Propose** at most ten, the most useful first:

| | |
|---|---|
| Where | Page, state, name of the picture |
| Now | What is seen, and whom it slows down |
| Better | What exactly changes |
| Seen at | App, and how it solves it |
| Worth, effort | High, middle, low |

   Show the pictures concerned. Leave out matters of taste. A change of the design system itself is a proposal of its own.
5. **Tasks.** The ones that the developer takes, or all if they said so, go into the backlog as `ui` with the skill `create-task`. Nothing is built here.
