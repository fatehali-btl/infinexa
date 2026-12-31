---
covers: 48 parallel work
paths:
  - "scripts/parallel.py"
  - ".gitattributes"
  - ".claude/skills/work/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_parallel.py tests/test_team.py -q
---
# Several tasks at the same time

## Purpose

Independent tasks are built side by side, so that nothing waits without need, and no task can pass on the files, reviews or checks of another one.

## Mandatory

- One lead is the orchestrator. It works in the main checkout, chooses tasks, starts a session for each, and watches `python scripts/parallel.py board`; `report` tells how long finished tasks took. It writes no code of a task that another session holds.
- A task is built in a worktree of its own, made by `python scripts/parallel.py new <ID>`, on a branch of its own, by a session that began in that folder. Then `task.py start <ID> <paths it will change>`.
- Two tasks never work on the same files, the same schema, the same public contract, the same design tokens or the same build settings. The paths given at `start` keep them apart; `task.py ready` lists what is free, and what waits (“After TASK-…”) is not taken.
- Each worktree has its own gate, review marks, test data, ports, profiles, pictures and logs (`.work`, `dist`). The dependencies (`.venv`, `web/node_modules`, `.runtime`) are shared by links, and a task never installs or changes them. A task that needs another dependency runs alone.
- Full checks, n8n and pictures take turns (the lock `heavy`). Targeted tests run at any time.
- Only the lead of a task integrates it: commit after `task.py done`, then `parallel.py integrate <ID>`. It takes one task at a time, rebases onto `origin/main`, and pushes. When main moved since the last passed check, it checks again, except when the files that differ between the commit checked and the new `origin/main` are all records (`docs/sdlc`, `docs/progress`, `docs/testing`, not `ENGINEERING_REQUIREMENTS.md`): then it pushes at once. Only the files decide, never a message. A file of the task itself changed on main still needs its checks. It never forces. When main also changed a file of the task, the commit becomes changes again and the task is in work: it is reviewed and checked in that state, then committed and integrated.
- The reviews of one task run at the same time on one mark. When the files need three roles (for example code, security and functional, with visual or architecture where the files ask for them), the lead calls them in one message, each with the ID and the mark of `task.py state`, and never one after the other. Findings of all of them are gathered, P0 to P2 are repaired in one round, and a task that the repair changed goes back to the same roles with the new mark. A changed file gives another mark, so every approval of the old mark is void and `done` refuses until each role passed the new one: no review is carried over; the lead never treats a change after the reviews as too small to look at again.
- Pictures of a worktree stay in it. After integration the lead of the main checkout takes the pictures of the changed screens again, so the shared gallery shows only what is on main.
- A task blocked in a worktree reaches main with `integrate`: only its line of the backlog goes.
- `remove` takes every link away before the folder, never what it leads to. It refuses while a program uses the folder, or while an ignored file is there that nothing makes again.
- A session that the orchestrator started is archived when its work is committed and pushed, no task, review or background process depends on it, its decisions are in the documents or backlog, and no uncommitted work or evidence is lost. Archiving can be undone; a session is never deleted. Never the owner's own sessions, unrelated ones, the orchestrator or one still in work. Ask the owner unless they agreed to it for these sessions. Measured on 2026-12-29, archiving one idle session released about 0.3 GB.
- A session that ends in the middle keeps its worktree. A new session in that folder goes on with `task.py state`. `parallel.py release` frees a task only when its work is given up, and `remove` only when it is on main.
- The number of tasks at once follows `parallel.py board` (memory and processors), three at most. Fewer when the computer is slow.

- The scripts note events and durations in `.git/infinexa/events.jsonl`: numbers and names from a fixed list only, never a text, path or secret. No AI is asked to watch ([engineering requirements](../sdlc/ENGINEERING_REQUIREMENTS.md)).

## Bundle of related tasks

Check and review waiting is most of a task's time (a full check takes 10 to 15 minutes, the lock `heavy` makes tasks wait, and each task goes through three or four review rounds). Related tasks of one area therefore run as a bundle in one worktree and session.

- Read from `task.py`, `parallel.py` and `team.py`: the gate keeps one mark per task (`mark_of(ID, files)`), reviews say `REVIEW <ID> <mark> pass`, the commit says `Gate: <ID> <mark>`, and `pushed` only recomputes that mark over all files that are not on main. A claim is one task and its paths in one worktree. So a bundle needs no new gate: its key is `ID+ID` (sorted), and the mark is taken over the files of the whole bundle with that key.
- Start the lead as usual with its paths. `task.py bundle <ID> <paths>` takes another open, free task into it, up to three in all. It is refused for a fourth task, for a task that is not open, held elsewhere or waits (“After”), without paths, and when no path of the task shares an area with the bundle (area: the folder two levels in `docs`, three in `src` and `web`, else the first folder). The member gets its claim in the same worktree and its line goes to “In work”.
- Form the bundle before the reviews: a task that joins later changes the key and with it the mark, so reviews and check come again. Reviewers say `REVIEW <ID>+<ID> <mark> pass`. One check runs for the whole bundle (`task.py check`), one review round of the three or more roles that the files need.
- `task.py done <ID>` is called for each task. Each leaves the backlog on its own and prints its own commit lines, all with the key of the bundle. Each task keeps its ID, its line of the backlog and its own commit (the commit holds the files of that task). The owner's yes, where `state` asks for it, is recorded with `task.py yes <lead>` and kept under the key of the bundle: a yes given before another task joined does not cover it. A task that is blocked while in a bundle keeps the bundle from integrating: finish or release it (`start` of a new task ends a bundle that has nothing in work) first.
- A task outside the bundle cannot ride on its mark: the mark covers the key and every file not on main, so a commit with another ID or one more file of another task gives another mark and `pushed` refuses it.
- `parallel.py integrate <ID>` (any member) takes the whole bundle with one rebase, one check where main moved and one push, and refuses while a member is still in the backlog. When it fails, all members are in work again.
- The bundle counts once for the number of tasks at the same time, because it holds one worktree. The check events note its size, and `parallel.py report` sets the check time of bundles against the median of separate tasks.
- A bundle is for related work, not for independent tasks that merely wait: those run in worktrees of their own.

## Recommended

- Choose tasks whose files lie in different parts: one in `domain` and `app`, one in `web`, one in `scripts` or documents.
- Give a session the task ID, its acceptance, the decisions and the files, not the whole story.

## Prohibited

- `git stash` across worktrees: its stack is shared. A commit on the branch of the task keeps work.
- Removing a worktree folder by hand. It holds links to the shared dependencies, and removing it with them removes those.
- A new task ID to get around a gate. A file that lay there before is counted with `task.py adopt`, which only adds to what is reviewed.

## Shared components and services

- `scripts/parallel.py`, `scripts/task.py`, `.gitattributes`

## Definition of done

- The task is on main with its gate lines, its claim and worktree are gone, and the board does not name it

## Related rules

[31-git-changes](31-git-changes.md), [39-code-review](39-code-review.md), [42-non-intrusive-development](42-non-intrusive-development.md), [47-models-and-effort](47-models-and-effort.md)
