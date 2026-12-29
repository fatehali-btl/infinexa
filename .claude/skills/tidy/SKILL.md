---
name: tidy
description: Remove what is old from the Infinexa project so that only the newest stays, and keep it small. Use after finished tasks, when the project is large, or when somebody asks to clean up.
---

# Keep only what is newest

1. `python scripts/clean.py` shows what would go, `--delete` removes it. It takes only what a command makes again, and leaves what a program still uses. Not while checks run.
2. What it lists as **ask** may be the only copy. Name size and reason to the owner once, and remove it only after their yes. A no is written beside its name in `ASK` or `KEPT` in the script.
3. Documents: only what is true now. Replace an old number, state or plan instead of adding a new one below it. History is in Git. A decision that no longer holds is marked as replaced.
4. Code that nothing uses, old names, settings without effect: a task of the kind `upkeep`, with the skill `create-task`, so that it goes through the checks.
5. A folder that grows again and again is a fault of what fills it. Repair that instead of cleaning more often.

Never: `.runtime/n8n`, `.venv`, `web/node_modules` (they are needed and slow to get), anything outside of this folder, data of the installed program, and history in Git.
