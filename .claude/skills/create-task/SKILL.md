---
name: create-task
description: Turn a wish, change, fault or UI/UX idea into a clear task of the Infinexa backlog. Use whenever something new is to be built, changed or repaired, by the owner, by a role that found something, or by another skill.
---

# Create a task

One task has one purpose and one sentence that says when it is accepted. Do not begin the work here.

1. **Look first.** Does it serve the [aim](../../../AGENTS.md#the-aim)? If not, say so. Search the words in `docs/sdlc/BACKLOG.md`, in the code and in the [changelog](../../../docs/progress/CHANGELOG.md). Is it there already, say so. Is it in the backlog, make that line better.
2. **Kind**

| Kind | For | The acceptance names |
|---|---|---|
| `feature` | Something new | What a person can do then, one failure and one edge |
| `change` | Existing behaviour becomes another | Old and new behaviour, and what stays |
| `fault` | Something is wrong. Becomes a BUG | Input, wrong result, right result. A test that fails before |
| `ui` | Look, layout, words, flow | Page and state, widths, light and dark, what is seen. The reference if there is one |
| `upkeep` | Documents, tools, dependencies, tidying | What is smaller, faster or true afterwards |

3. **Priority**: P0 security, lost data, or something nobody approved. P1 a core function does not work. P2 hard to use or unreliable, or an important feature. P3 small. P4 nice to have.
4. **Cut** what needs more than one review or touches parts that do not belong together into several tasks, in the order in which they build on each other. Say “After TASK-…” in the text.
5. **Open questions** get a sensible answer in the text. Only what needs money, an account or a computer is marked: `Blocked: BLOCK-…`, with a line in [BLOCKERS](../../../docs/progress/BLOCKERS.md).
6. **Write it**, with the real name of the file or page where it is known:

   `python scripts/task.py add ui P2 "Chat: the message box grows up to eight lines" "Pictures at 375 and 1360 pixels in both themes; the ninth line scrolls"`

7. Answer with number, sentence and acceptance of each. For something that is to come first, its line can be moved up within its priority.
