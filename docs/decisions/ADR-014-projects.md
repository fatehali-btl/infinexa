# ADR-014 Projects are borders inside a workspace

Accepted, 2026-12-28. Adds to [ADR-007](ADR-007-web-first.md) and [ADR-011](ADR-011-records.md).

**Question.** Chats, apps, folders and knowledge of one matter belong together, and must not turn up in another one. Where is that enforced?

**Decision.** A project belongs to one workspace. Apps and chats have a project or none, so everything from before goes on working. The border is in
`persistence`: a signed-in person carries a `Space`, the workspace together with who asks, and each question about apps, projects and chats of projects
adds the condition of `visible()`. A page or route that forgets to check gets no rows, instead of rows of others.

| Way | Why not |
|---|---|
| A check in each route | One forgotten check shows everything |
| A database for each project | Search, runs and approvals would have to join them, and an app could not move |
| A workspace for each project | People, extensions and settings would be needed again for each one |
| **A column and one condition** | **Chosen** |

**Rights.** A role in a project narrows what the workspace allows and never widens it. A private project is seen by its people and by those who manage the
workspace; they could give themselves access anyway, so the program says it openly. An archived project can be looked at only, and its automations are off.

**Deleting** needs three things: archived first, the name typed, and a choice what becomes of its apps. Apps that are kept have no project afterwards, so
everybody in the workspace sees them. The dialog says so. Folders and repositories are only pointed at and never touched.

**Context of the assistant.** `app/context.py` alone decides what it is told, at most 12,000 letters: instructions, resources, memory of the places that the
chat is in, the open page, and the knowledge that fits the words. What does not fit is named. A person can look at it before sending, and each answer says
what was used. “Remember that …” in a chat of a project is kept in that project, never for the person, because it would then reach other projects.

**Not covered.** A chat that is moved takes its messages along; the dialog says so. The runs of an app belong to the app and move with it. There are no teams.
