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

**Limits.** Working days are Monday to Friday, without public holidays. The built-in guide cannot design a data model: that needs a connected AI. Until
now only a simulated model has done it.
