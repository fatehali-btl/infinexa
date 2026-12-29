# ADR-015: Real agents with roles, and the main session as their lead

2026-12-29. Accepted by the owner, who asked for it.

**Context.** One session wrote, tested and judged its own work. The owner wants independent engineering roles, and no pretence of them.

**Decision.** Twenty roles are agents of Claude Code in `.claude/agents`, made by `scripts/team.py` from [docs/team/roles](../team/roles/). The main session leads, joins the work and is
the only one that commits. A task calls the two to six roles that it needs. Whoever wrote a change is never its only reviewer. Two writers never have the same file: `team.py claim`
refuses it, and a hook of the project (`.claude/settings.json`) refuses writes of an agent outside of what it was given. It was a hook of each agent file first; `claude -p` skips those (BUG-097).

| Alternative | Why not |
|---|---|
| Agent teams that talk to each other | Marked as experimental, and several sessions cost a multiple |
| A worktree for each agent | They begin without what is not committed, and interface and server are tested together. Allowed for work that may be thrown away |
| Rules in words only | An agent once needs a file that another one has. A hook refuses it, a sentence does not |

**Models.** Asked for by the owner on the same day: each role names its own model, `opus` only where a mistake is expensive or hard to undo, two or three agents at a time ([rule](../engineering/47-models-and-effort.md)).

**Consequences.** The roles are for one tool; the rules in `docs/engineering` stay for all of them. The hook takes a command apart and refuses what it cannot take apart. It prevents mistakes of an
honest agent and is no sandbox. The first change that went through it is TASK-309: the independent reviews found three P1 faults that its own tests had not found.
