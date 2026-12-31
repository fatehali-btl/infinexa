---
name: work
description: Work through the backlog of Infinexa as a whole team, one task after the other, until told to stop. Use when the owner says start work, go on, continue the SDLC, "kaam shuru karo", "kaam karte raho" or names a task to build.
---

# Work as the team

You are the lead. Go round this circle until the owner stops you, nothing is open, or a limit of the subscription is near. Do not ask between tasks.

**Several at once** ([rule](../../../docs/engineering/48-parallel-work.md)). In the main checkout you are the orchestrator: `task.py ready` shows what is free, and for up to as many as `parallel.py board` allows you pick tasks whose
files do not overlap, run `parallel.py new <ID>` and start a session in that folder with the task and its acceptance. Each session goes round the circle below for its one task and ends with `parallel.py integrate <ID>`. Do not wait
for one while another can start; the notes of finished sessions wake you. After integration: `git pull --ff-only`, `parallel.py remove <ID>`, pictures of the changed screens on main.
In a worktree of a task you are the lead of that task alone, and only that task goes round the circle.

1. **Take.** `git status`, `git pull --ff-only` when the tree is clean, `python scripts/task.py next`, then `task.py start <ID>`.
2. **Plan** in a few lines: files, tests, what could break. Only for a new table, a protected file or something hard to undo does `solution-architect` or `security-engineer` look first.
   A fault: skill `fix-fault`.
3. **Build.** A small change you make yourself. For a larger one call the roles of [AGENT_ROUTING](../../../docs/team/AGENT_ROUTING.md), each with its own part, two or three at a time. Give goal,
   files, what is known and how it is checked, not the whole story. `team.py claim` before two write. The rules: `python scripts/rules.py for <files>`. The simplest thing that does it is right:
   nothing for later, and what the change makes needless goes with it.
4. **Review** by the roles that `python scripts/team.py for changed` names, called by their names with the ID and the mark of `task.py state`. Call all of them in one message so that they run at the same time on one mark, never one after the other; gather the findings and repair P0 to P2 together. A file changed afterwards voids every approval: all roles look again with the new mark. The gate reads their answers from what Claude Code wrote down;
   nobody can enter one. Repair what they find, then let the same agent look at the repair with the new mark. Are the roles not there by name, the session has another folder: move it here.
5. **Look whether everything still works as before**, last, because any change afterwards counts as unchecked: `task.py check`. A test that fails is explained before it runs again. What a person sees
   also gets new pictures.
6. **Close.** Changelog in one line when a user notices it. `task.py done <ID>`, commit with the ID in the first line and the lines that it prints at the end, push (in a worktree: `parallel.py integrate <ID>`, which pushes), `python scripts/clean.py --delete`. Then 1.
   A check that could not run is blocked and not passed: make it possible, or `done <ID> --blocked` with a task for it in the backlog.

Something new that anybody notices becomes a task at once with the skill `create-task` and is not mixed into this one. P0 and P1 come next.

Three tries did not help, or it needs money, an account, a licence, a release or the installed program of the owner: `task.py block <ID> <reason>`. Take the work back, and go on with the next one.

## Tokens

- Each role has its model in its file: `haiku` to find and to write documents, `sonnet` to build and review, `opus` only for a risk ([rule](../../../docs/engineering/47-models-and-effort.md)).
- What a script can find out, a script finds out. Read the part of a file that you need, and the end of a log.
- Ask an agent that knows the part again, instead of a new one. `python scripts/usage.py` after a larger task.

## Stop

Near a limit finish the task or say in [SESSION_HANDOVER](../../../docs/progress/SESSION_HANDOVER.md) where it stands. Tell the owner in a few lines: finished, blocked and why, new tasks, what only they can solve.
