# ADR-011 Apps that keep records are definitions too

Accepted, 2026-12-24.

**Decision.** The definition of an app may hold a data model: entities and fields, relations, checks, calculated fields, states with moves, roles of the
app, balances, reports and figures. One engine (`app/data.py`) and one screen (`web/src/view/DataView.tsx`) serve every such app. A connected model writes
the definition; it is checked like any other input, and a wrong one is sent back once for correction.

| Way | Result |
|---|---|
| **Definition interpreted by our code** | Rights, checks and migrations can be proved once for all apps |
| Generated SQL or interface code | Every app would need its own review. Refused |
| A screen for each use case | Ends at the cases somebody thought of. Refused |

**Storage.** Records are JSON rows in SQLite, filtered in memory. Limit 20,000 records per entity. A later central server needs indexed queries.

**Files.** Any record can keep files; nothing in the definition says so, so no saved app changes or asks for a new approval.
They lie in the database (`record_files`), not in folders.

| Way | Result |
|---|---|
| **Content in the database** | A record, its files and a backup are one transaction. A name never becomes a path, in any writing |
| Files in the data folder, names in the database | Smaller database. Two places that can disagree after a crash, names and hashes to check on restore. Refused at these sizes |

Limits (`domain/files.py`): 10 MB a file, 10 a record, 500 MB in all, so that a backup stays possible. Kinds: documents, sheets, slides, pictures, text;
the content has to fit the name. A backup is held to the same limits. Who may see the record may see its files; adding and deleting is a change of the record
(right to change it, state still open, new revision). Files are only ever saved by the browser, never shown inside the program, and are part of nothing that
a provider, a step or a start gets. They are deleted with their record or app and written over in the database; a backup made before still holds them.

**Limits.** Working days are Monday to Friday, without public holidays. The built-in guide cannot design a data model: that needs a connected AI. Until
now only a simulated model has done it.
