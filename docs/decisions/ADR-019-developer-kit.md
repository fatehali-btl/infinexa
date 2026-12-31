# ADR-019: The development process is the first separate package, the developer kit

**Amended by [ADR-023](ADR-023-forge-intelligence-platform.md)** (2026-12-31): the kit is the minimum core of Forge, not all of it; `devkit.toml` is the settings part of a versioned product profile; the outside proof (point 7) installs a built artifact, not the local folder. The text below stays as decided.

2026-12-30. Asked for by the owner: the whole development process, not only quiet runs, parallel work and the task gate, becomes the first package that is apart from Infinexa
([requirement](../sdlc/ENGINEERING_REQUIREMENTS.md#developer-kit), REQ-406 and REQ-409). This decision draws the border and the inventory. **Nothing is extracted, moved or published by it.**
TASK-408 (the protections of the gate that the move needs), TASK-397 (settings), TASK-406 (rule format, roles, skills apart) and TASK-403 (package and outside proof) do that.

**Decision.**

1. **Three parts, and every file, or part of a file, is in exactly one.** Mixed files are listed once for each part. *Engine* is code, formats and generic skills that know no project; it goes into the kit. *Setting* is what one project tells the engine (paths, names, commands, which areas
   need which check); it stays in the project in one file. *Content* is what the project itself holds (its rules, roles, backlog, documents, product scripts); it never goes into the kit. The inventory below says which is which.
2. **Layout: the kit is a folder `kit/` inside this repository first** (own `pyproject.toml`, import name `devkit`, own tests), and becomes its own repository only after the outside proof of TASK-403 and the foundation acceptance (TASK-449, [ADR-022](ADR-022-ecosystem-foundation.md)).
   Working name only: a real name and publisher are the owner's, and nothing is published.
3. **One settings file, `devkit.toml`, in the root of the project**, read with `tomllib` of the standard library (no dependency). Infinexa keeps `scripts/task.py` and the other entry points as three-line wrappers, so
   every document, skill, hook and habit that names them stays true.
4. **The floor cannot be set away.** The gate of [ADR-016](ADR-016-gates.md) (reviews by another role from agent records, the mark, `pushed` asked of GitHub again, the guard) is engine. A setting may add checks, roles, protected paths and
   stricter limits; it can never remove a review, a check the engine requires, or a protected boundary. A lower value than the engine's floor is refused at load, not ignored.
5. **Versions.** The kit has a semantic version. `devkit.toml` says `format = 1` and `kit = ">=0.1,<0.2"`; the engine refuses a project outside its range or format with the one line that says what to change. The rule
   file format and the role file format carry their own `format:` line. A change of any of the three formats ships with a tool that reads the older one for one minor version.
6. **Use by Infinexa.** The kit is used from the folder, not installed from a registry, so a change of kit and of a project's tests is one commit with one gate. The mark already covers every file that is not pushed ([ADR-016](ADR-016-gates.md)), so `kit/**` and `devkit.toml` are in it without a change. The wrappers load only `<root>/kit` and check the origin of the module, so an installed package of the same name is never used. For an outside project, and for Infinexa itself once `kit/` has been moved to its own repository after TASK-449, the version and a hash of the kit are pinned and go into the mark, and a change of the pin needs the same three reviewers. The install for the proof uses no package index. The kit also keeps to [ADR-017](ADR-017-hub-and-platform.md) (the platform packages of TASK-352 are another thing and take no name that this one uses) and builds on [ADR-018](ADR-018-parallel-work.md) (its worktrees and claims are engine).
7. **Proof (TASK-403).** In a new folder outside this repository: `git init`, install the kit from the local folder into a temporary environment, `devkit init`, one rule, one role, one task. Then: `task start` and
   `done` refuse without reviews; `parallel new A` and `new B` give two worktrees with their own gate state and ports; the heavy lock makes the second full check wait; and a search of the kit for the name or paths of Infinexa finds
   nothing. The same checks run in Infinexa's tests with temporary folders and `INFINEXA_HOME`, never real data.

| Alternative for the layout | For | Against |
|---|---|---|
| **A. Folder `kit/` in this repository, own package inside, own repository later** (chosen) | One commit changes engine and its tests and Infinexa together, so the gate and the reviews see the whole change; no release between TASK-397, 406 and 403; nothing can be published by mistake; the history of `kit/` stays in this repository, and the move later is a copy and a tag | Until the move, a border is only kept by a check: it needs a test that `kit/` imports nothing of `src/infinexa` and contains no product name |
| B. Own repository from the start, Infinexa depends on a pinned version | The border cannot be crossed by accident; clean history | Every step of TASK-397 and 406 would be two changes in two repositories and a release in between, with no gate over both; the worktrees and the gate that exist for one checkout do not span two; a name is needed first, which is the owner's. A git submodule or subtree is the same as B for the gate: two histories, and no mark that covers both |

A wins because the border is not yet known to be right: TASK-397 and 406 will move lines many times, and the proof of the border is the outside project, which comes last. A stays reversible; B is expensive to undo.

| Alternative for the settings file | Why not |
|---|---|
| JSON | No comments; a setting without its reason is the first one that is later changed without thought |
| YAML | Needs a dependency, and the kit must run from the standard library to be proven in an empty project |
| Python module | Code that the gate would have to trust; settings are data, and an agent must not be able to hide behaviour in them |
| **TOML** | Comments, typed values, standard library since 3.11 (the project runs 3.12) |

## Rules that the kit must keep (found by the security review)

These are acceptance criteria of the later tasks; they are written here because the decision is what puts the gate into a file that can be changed.

- **Two floors.** The engine's fixed minimum, and the project's last pushed `devkit.toml`: what is removed, narrowed or replaced there (an area, a protected glob, a check, a command, a guard table) is refused without the owner's recorded yes. A generic engine cannot know that
  `src/infinexa/server/**` needs a security review, so the project's own tables are the second floor. These tables are **S**. Protecting ones may only grow; exempting ones (`RECORDS`, and any later list of exceptions) may only shrink, because a wider `RECORDS` takes files out of the mark and out of `pushed`. The other direction needs the owner's recorded yes. The tables: `SECURITY`, `VISIBLE`, `SPEED`, `CODE` (`team.py`), `RECORDS` and `GOVERNED` (`task.py`; a wider `RECORDS` takes files out of the mark),
  and the guard's own lists: the ban on the earlier product in `shell()`, `_NEEDS_QUIET`, `_PROGRAMS`. Their refusal tests stay in Infinexa, with one for a widened `RECORDS`. TASK-397.
- **The owner's yes is recorded before it counts.** What a yes is and how it is kept is the part of TASK-396 that refuses a weakened gate; it is the work of TASK-408, and TASK-397 does not start before it.
- **The kit is reviewed by more than the reviewers of a script.** Before any file moves, `kit/**`, `devkit.toml`, the wrappers, `scripts/hooks/**` and `.claude/settings.json` need code-reviewer, functional-qa and security-engineer, with a test (today `team.py for` names nobody for them, and the gate falls back to one reviewer).
- **A change of the gate is judged by the gate before it.** For a protected change the reviewers, floor and required checks come from the merge base, and the new ones run too. "Commands run only from the committed file" means: the file as the mark covers it, never an environment variable, record, log or task text.
- **The guard fails closed.** The wrapper catches everything, imports and loading of settings included, and exits 2 (the only exit that blocks a hook of Claude Code). Tests: a missing kit, a broken TOML, a wrong version, and no `tomllib`. The hook uses the Python of `.venv`.
- **Settings are checked as input.** Paths: relative, inside the project, never the root, `.git`, the kit, a source or protected path, and never through a link (`work` decides where agents may write and what `clean.py --delete` removes). State folder: one plain name under the common Git folder, no rename while claims or locks exist.
  `[env]`: a closed list (`JOBS`, `QUIET`) and only their old names. Commands: lists of arguments, never a shell string, always through `quiet.py`; an empty list, an unknown key or an unknown mode is refused.

## How it was measured

2026-12-30, in this worktree, by a small script that reads files and counts, so it can be run again (TASK-397 turns it into a check that only goes down). *Product* counts the case-insensitive words `infinexa` and `autopilot`, once for each
occurrence. *Fixed paths* counts occurrences of a folder of this project at the start of a path (`docs`, `src`, `web`, `tests`, `scripts`, `packaging`, `requirements`, `.work`, `.claude`, `.venv`, `.runtime`, `dist`, `.git/infinexa`), and for the
engine scripts also the distinct path literals and the lines that name the product. The pattern for a path is a project folder after a quote, bracket, space or `/`, followed by `/`, `\`, a quote, a dot or the end. A stricter pattern (the folder followed by a slash) gave the review 187 instead of 205 for the engine scripts and 172 of them in the same five files, so **read the path figures as about**; lines and product mentions were reproduced exactly. TASK-397 commits the script as a check with one fixed pattern. The figures in the requirement ("about 2,600 lines, 36 mentions, 50 paths") were estimates before; these replace them.

| Group | Files | Lines | Product | Fixed paths (about) |
|---|---|---|---|---|
| All of `scripts/` and `dev.ps1` | 23 | 4,897 | 140 | 308 |
| Engine candidates in `scripts/` (below) | 10 | 2,759 | 47 | 205 |
| Product scripts in `scripts/` | 12 | 2,090 | 92 | 89 |
| Skills (6) | 6 | 146 | 6 | 27 |
| Roles, made files in `.claude/agents` | 20 | 1,402 | 40 | 260 |
| Rules in `docs/engineering` (and their copies in `.claude/rules`: 48 files, 569 lines, 68, 363) | 50 | 2,402 | 151 | 632 |
| Tests of the process (`test_task`, `test_parallel`, `test_team`, `test_clean`) | 4 | 1,145 | 35 | 178 |

Of the 10 engine candidates: 105 distinct path literals and 24 lines that name the product. Concentration: `team.py` (67 paths, 28 mentions), `task.py` (47), `check.py` (26), `rules.py` (25) and `parallel.py` (20) hold 185 of the 205 path
occurrences, and `team.py` alone 28 of the 47 mentions. So the work of TASK-397 and 406 is five files, not twenty. Of 49 numbered rule files 31 name the product; the six process rules
(31, 34, 39, 42, 47, 48; 279 lines) name it three times in total.

## Inventory

**E** engine, **S** setting of the project, **C** content of the project. Numbers: lines / product mentions / fixed paths.

### Scripts

| File | Is | Lines / prod / paths | What ties it, and where it goes |
|---|---|---|---|
| `scripts/task.py` | **E** | 495 / 6 / 47 | Gate, backlog table, next, ready, start, done, adopt, state, merge driver. Ties: `LIVE` and `PACKAGE` path tuples (`src/infinexa/...`), `docs/sdlc/BACKLOG.md`, `.work/team/gate.json`. The two tuples become settings: *areas that need a live or a package check* |
| `scripts/parallel.py` | **E** | 557 / 1 / 20 | Worktrees, claims, board, integrate, remove, release, heavy lock, git config. Ties: `.git/infinexa`, links to `.venv`, `.runtime`, `web/node_modules`, `dist`, the backlog path. Links to shared dependencies become a list in settings |
| `scripts/metrics.py` | **E** | 203 / 0 / 2 | Board and report numbers; already generic |
| `scripts/team.py` | **E** and **C** mixed | 673 / 28 / 67 | Engine: reading role files, `for`, `claim`, `guard`, `check`, making agent files. Content in the same file: the path groups per role (`src/infinexa/...`), the prompt `COMMON` that names the product, owner and reviewer tables. TASK-406 splits it: the engine reads the groups from the roles of the project |
| `scripts/rules.py` | **E** and **C** mixed | 176 / 6 / 25 | Loader, `for`, `check`, `write` (index, `.claude/rules`, `.cursor/rules`). Content: the six hints "A table → `src/infinexa/persistence/database.py`" go to the rule files or settings |
| `scripts/check.py` | **E** and **S** | 156 / 2 / 26 | The runner (modes, jobs, parts, timing). The list of parts (style, types, `tests/…`, `web`) is settings: each part with a command, a mode and whether it is heavy |
| `scripts/quiet.py` | **E** | 205 / 1 / 3 | Window station, low priority, bounded processes. Name only in the environment variable |
| `scripts/clean.py` | **E** | 122 / 3 / 7 | Removes old results. Ties: `.work/infinexa`, `.work/builds`, `dist`: folders to keep clean go to settings |
| `scripts/usage.py` | **E** | 169 / 0 / 5 | Reads Claude Code records; generic |
| `scripts/hooks/pre-push` | **E** | 3 / 0 / 3 | Asks the gate; path of the interpreter from settings |
| `dev.ps1` | **S** | 48 / 1 / 14 | Entry for Windows people: install, start, test. Stays; the kit offers `devkit` as the same entry |
| `.claude/settings.json` | **S** | 15 / 0 / 1 | The hook of the guard; path of the script from settings |
| `.gitattributes` | **S** | 4 lines | Names of merge drivers (`backlog`, `union`) are engine; which files use them is the project's. The driver line in the git config is written by `parallel.py` (engine) |
| `.github/workflows/checks.yml` | **S** | The GitHub side of the gate (ADR-016): it asks the same mark; its commands come from settings, its place is the project's |
| `scripts/gallery.html` | **C** | Page of the pictures of Infinexa |
| `.cursor/rules` and `.claude/rules` | **C**, made by the engine | Entry points made from the rules of the project by `rules.py write` |
| `scripts/benchmark.py`, `check_install.py`, `check_lifecycle.py`, `check_window.py`, `package.py`, `gallery.py`, `screenshots.py`, `catalogue.py`, `dev_n8n.py`, `service_desk.py`, `program_log.py`, `move_project.ps1` | **C** | 2,090 / 92 / 89 | Build, install, window, pictures, n8n and examples of Infinexa. Stay. They are called by settings of the project as checks |

### Skills, roles, formats and documents

| Item | Is | Note |
|---|---|---|
| Skills `work`, `create-task`, `fix-fault`, `tidy`, `discuss-idea` | **E** | 117 lines, 5 mentions, 22 paths. Generic in method; the words "Infinexa" and the folders `docs/...` become names from settings. They ship as the kit's skills and are copied by `devkit init` |
| Skill `ui-review` | **C** | Pictures of screens of Infinexa, `.\dev.ps1 screenshots`. A kit extra for projects with an interface may come later |
| Rule format (front matter `covers`, `paths`, `checks`; sections Purpose, Mandatory, Recommended, Prohibited, Shared components, Definition of done, Related rules) | **E** | Format and its checker; add `format: 1` |
| The 49 numbered rules and `RULE_INDEX.md` | **C** | Six process rules (31, 34, 39, 42, 47, 48) are the kit's default rules, copied once by `init` and owned by the project afterwards. The other 43 are written for Infinexa and are never copied |
| Role format (`docs/team/roles/NN-name.md`) and the generated `.claude/agents` | **E** format and generator | The 20 roles and their areas are **C**. The kit's default roles are the generic ones (code reviewer, security, solution architect, documentation); they carry no product path |
| Backlog table format (ID, kind, priority, what, accepted when, state) and `merge=backlog` | **E** | `docs/sdlc/BACKLOG.md` and everything in it is **C** |
| `docs/sdlc/*`, `docs/progress/*`, `docs/team/*`, `docs/decisions/*`, `AGENTS.md`, `CLAUDE.md` | **C** | `DEFINITION_OF_DONE` and an `AGENTS.md` skeleton become templates of `init` |
| Event file `.git/infinexa/events.jsonl`, claims, locks, `.work/team/gate.json` | **E** format, **S** place | Folder name is a setting (default `.git/devkit`, Infinexa keeps `.git/infinexa`) |
| `INFINEXA_JOBS`, `INFINEXA_QUIET` | **S** | The kit reads `DEVKIT_JOBS` and `DEVKIT_QUIET`; the Infinexa wrappers pass the old names on |
| Tests `test_task`, `test_parallel`, `test_team`, `test_clean` | **E** | Move to `kit/tests` with their product mentions (35) taken out by TASK-397 and 406; `test_guard`, `test_metrics`, `test_rules`, `test_usage` and `test_quiet`, where they exist, are read one by one in TASK-397; the ones that test the process are engine, the ones that test a product guard stay |

## What `devkit.toml` holds

`format`, `kit` (version range), `[project] name`, `[paths]` (backlog, rules, roles, agents out, work, state folder, shared links), `[areas]` (globs that need a live or package check), `[checks]` (parts of the runner: command, mode, heavy),
`[heavy] lock` (names of the parts that take it), `[protect]` (protected boundary globs, added to the engine's own), `[hints]` (the "where to start" texts of the rule loader), `[env]` (names of the old variables to pass on).
Commands in it run only as written and only from the committed file: never from an environment variable, a record of an agent, a log or a task text, and a change of the file moves the mark of the gate.

## Consequences

- [ADR-022](ADR-022-ecosystem-foundation.md) places the kit as layer 1 and calls it *Forge* (logical name only); nothing in this decision changes except the time of the move to its own repository, which waits until after TASK-449.
- TASK-408 first builds the protections above, then TASK-397 removes the five heavy files' ties by moving them into `devkit.toml` while the scripts stay where they are, so every test and gate must behave as before; then the counts above must be zero for the engine.
- The border is held by a test in Infinexa that fails when `kit/` imports `infinexa`, names it, or opens a fixed path; its numbers only go down.
- Risk: a settings file is a new place where a gate can be weakened. Mitigated by the floor in point 4, the protected boundary, and the mark including the file; a test proves that a setting below the floor is refused.
- Risk: the border drawn here may be wrong. Mitigated by choosing layout A, so it can still move.
- Not decided here, and the owner's: the name, the publisher, the licence, any registry. TASK-403 ends with nothing published.
