# Foundation traceability

Checked on the commit of TASK-453 (branch `feature/TASK-453`, from `607a1af`) by reading code and tests and running only `ls` and `grep`; no test was run for it. Source of the requirements: the owner's master directive of 2026-12-31 (authority), [ADR-022](../decisions/ADR-022-ecosystem-foundation.md), [ADR-023](../decisions/ADR-023-forge-intelligence-platform.md), [milestone G](ENGINEERING_REQUIREMENTS.md#milestone-g-ecosystem-foundation).
A row never claims more than its evidence. TASK-463 makes the shape of this file a check.

**States:** Implemented (works and is tested), Partial, Planned (a task exists, nothing runs), Blocked (needs the owner or another computer). **Evidence kinds:** live, deterministic (isolated temporary projects, no model), simulated (a stand-in is named), blocked. "Layer" is the layer of ADR-022 (1 common, 2 technology, 3 domain, 4 ecosystem, 5 product, 6 module or package, 7 customer).

## What is true of the code today

- `kit/` and `devkit.toml` do not exist. Layer 1 as a separate thing is a plan; the engine scripts are in `scripts/` and know the product (ADR-022 counted 15 of 20 files; `budget.py` is the 21st and does not name it, so 15 of 21).
- `tests/test_architecture.py` has 7 tests. The import boundary is `violations()` with `test_a_part_knows_only_what_it_may` (each package of `src/infinexa` imports nothing from the parts listed for it; it reports files, not lines) and `test_the_app_can_only_import_named_review_queries`; `test_every_top_level_package_has_a_policy` keeps the policy complete; the rest check quiet starts and a light window start. Nothing checks a name of the product, a public contract, a circle, or anything outside `src/infinexa`.
- The gate has tests with real Git in temporary repositories (`tests/test_task.py`, `test_team.py`, `test_parallel.py`): a weakened table entry, a widened `RECORDS`, tables from the merge base, text of a log or page as no yes, an agent cannot record the owner's yes, separate evidence per task. Removing or narrowing a branch of `modes()`, a mode of `check.py` or a pinning test needs the yes too (TASK-450); a weaker condition that keeps every counted word is not seen (TASK-464).
- Parallel work and a resource budget exist (`parallel.py`, `scripts/budget.py`, `test_budget.py`, `test_parallel.py`), for tasks of one product. `task.py next/ready` read only the words "After TASK-n" of a row; no declared list, no cycle report, no reason (TASK-454).
- No engineering memory store, no lessons, no scopes, no skill lifecycle, no improvement cycle, no stall detection (`grep -w stall scripts` finds nothing), no reuse radar, no profile, no adapter, no direction check. `ADR-021` is referenced but does not exist yet (TASK-439 is open).
- Skills are six files in `.claude/skills`; roles are 20 files in `.claude/agents`; both name the product.
- `scripts/check_install.py` does not check that `scripts/`, `kit/` or task tooling are absent from the installed program; `src/infinexa/extensions/kit.py` is the extension kit of the product, a different thing from the developer kit.

## Criteria G1 to G20

| ID | Requirement (as milestone G states it) | Existing coverage | Evidence on this commit | Missing behaviour | Task | Acceptance test | After | Layer | State · evidence |
|---|---|---|---|---|---|---|---|---|---|
| G1 | Common engineering apart from the product, names none of it | ADR-019 inventory | 15 of 21 scripts name the product; no `kit/` | The split | 397, 406 | Kit imports and names nothing of Infinexa | 450, 408 (landed) | 1 | Planned · deterministic |
| G2 | Seven layers with owner, direction, reuse boundary | ADR-022 table | The document exists; no check that the layers hold | Tests per layer | 442 (landed), 444 | Boundary test per layer | 442 | 1 to 7 | Partial · deterministic (the charter is a document; no test of the layers) |
| G3 | A wrong dependency direction fails with file and line | `test_architecture.py` | Forbidden imports inside `src/infinexa`, file only | Line, names, circles, `kit/`, packages | 444, 399 | Fixture package with a product import fails with file and line | 397 | 6 | Partial · deterministic |
| G4 | The product reaches a package only through its public contract | None | No list of public contracts; no package | Contract list, check | 444, 352 | Product import of a private module of a package fails | 397, 448 | 6 | Planned · deterministic |
| G5 | An outside project uses Forge; its gate refuses without reviews | Gate (ADR-016) tests in Infinexa only | `kit/` absent | Outside project of other stacks, from a built artifact | 403 | Python, React and .NET sample projects each install the built kit and are refused without reviews | 406 | 1 | Planned · deterministic |
| G6 | A new session finds lessons and unfinished work without chat history | STATUS, SESSION_HANDOVER, `task.py next` | Documents and `next`; no lessons | Lesson store and retrieval, start-of-session check | 393, 447 | Fresh session in a fixture finds lessons for its files | 388 | 1 | Partial · deterministic (unfinished work only) |
| G7 | A lesson lives in one scope | None | No store | Scopes | 445 | A lesson with two scopes is refused | 393 | 1 | Planned · deterministic |
| G8 | Promotion needs a generalised copy reviewed by another role | None | None | Promotion with sanitising, authorisation, review | 445 | Promotion without review refused; copy holds no product text | 393 | 1 | Planned · deterministic |
| G9 | A new product inherits no private or product knowledge | None | None | Isolation | 445, 460 | Second product finds none of the first's lessons | 393 | 1, 7 | Planned · deterministic |
| G10 | A recurring failure becomes a check, rule or skill with a regression test | `fix-fault` skill by hand | No cycle | The cycle | 394 | A repeated mistake is stopped by a new check | 393, 458 | 1 | Planned · deterministic |
| G11 | An improvement without effect is rolled back | Git only | No measure | Measure and rollback | 394 | Failed improvement rolled back | 393, 458 | 1 | Planned · deterministic |
| G12 | A repeated procedure improves an existing skill before a new one | None | Six skills by hand | Skill lifecycle | 446, 394 | Fixture leads to an improved skill | 393, 458 | 1 | Planned · simulated (no model) |
| G13 | A skill has conditions, inputs, outputs, permissions, failure path, measure; can be retired | None | No format | Lifecycle, grant refused | 446 | A skill that grants a permission is refused | 393, 458 | 1 | Planned · deterministic |
| G14 | Learning is open-ended and cannot change a gate, permission or review without the owner | Gate refusals, owner's yes only by the lead | Tests of weakening and of agents' yes exist; no learning to test; ADR-021 absent | ADR-021; the learning side | 439, 396 (landed), 450 | A learning change of a gate is refused | 396 | 1 | Partial · deterministic (gate side) |
| G15 | Something that exists is named before it is built | Rules say so; reviewers | No radar, no check at start | Radar, direction check | 402, 441 | Made-up phrase-table task is stopped with the name of the decision | 393, 352 | 1 | Planned · deterministic |
| G16 | One capability extracted behind a contract, used by two consumers | None | No package | First extraction | 448 | Both consumers pass against the built package | 402, 444 | 6 | Planned · deterministic |
| G17 | Rules and roles chosen also by the content of a change | `rules.py for`, `team.py for` by path | Path only | Content selection | 398 | Catch-all refused; a selection leaves out as well as takes in | 393 | 1 | Partial · deterministic (path) |
| G18 | The checks run by themselves in the lifecycle; a skipped stage is named | Guard hook, pre-push, gate in `done` | Hooks exist for some stages | Creation, start, release, handover | 447 | Made-up task shows each stage calling its check | 393, 398, 402, 441 | 1 | Partial · deterministic |
| G19 | Stalled work is noticed; recovery loses nothing | Claims, board | No stall detection | Detection and bounded recovery | 395 | Stalled task named, healthy one left | 385 (landed), 386 (landed) | 1 | Planned · simulated |
| G20 | All as one check; dev tools absent from the installed program; nothing renamed or published | None | `check_install.py` does not test absence; `kit/` absent | The check and report | 449 | Passes from a clean checkout; built program holds no kit or task tooling | Phase 1 to 5 | 1 to 7 | Planned · live and deterministic |

**Where G1 to G20 do not match the directive** (their wording was reconstructed from backlog rows; the directive is the source):
G1 and G2 say "apart" and "seven layers" but not the three responsibilities, nor any stack (ADR-023 points 1 and 2; REQ-421, 427). G5 omits the built artifact and unrelated stacks (TASK-403 row has them). G7 to G9 omit provenance, correction, expiry, deletion and authorisation before promotion (TASK-445 row has them). G10 to G14 omit the trusted baseline and that a change cannot validate itself with controls it changed (TASK-458; REQ-423). G16 omits extraction versus repository migration, the dossier, and upgrade and rollback with a consumer on the previous version (TASK-461, 459). G20 omits the readiness phase and that Partial, Blocked and Planned stay marked. No G line covers profiles, two products in parallel, technology adapters or executable traceability; they are requirements REQ-421 to 428, not a renumbering of G (TASK-449 counts 20).

## Scenarios A to J (ENGINEERING_REQUIREMENTS)

| ID | Requirement | Existing coverage | Evidence on this commit | Missing behaviour | Task | Acceptance test | After | Layer | State · evidence |
|---|---|---|---|---|---|---|---|---|---|
| A | A second, unrelated product uses Forge | None | No `kit/` | Everything | 403, 449 | As G5 | 406 | 1 | Planned · deterministic |
| B | A mistake is learned and stopped by a new check | `fix-fault` by hand | No cycle | Cycle | 394, 449 | As G10 | 393, 458 | 1 | Planned · deterministic |
| C | A capability is extracted and used by two consumers | None | None | Extraction | 448, 449 | As G16 | 402, 444 | 6 | Planned · deterministic |
| D | A repeated procedure improves a skill, validated by another role | None | None | Lifecycle | 446, 449 | As G12 | 393, 458 | 1 | Planned · simulated |
| E | Two products keep knowledge apart; a generic lesson is promoted | None | None | Scopes, promotion | 445, 449 | As G8, G9 | 393 | 1 | Planned · deterministic |
| F | A weakened gate is refused | Tests listed above | Table entries and removed or narrowed checks refused; not a weaker condition that keeps all words | TASK-464 | 396 (landed), 450, 449 | Three removals are refused until the yes | 396 | 1 | Partial · deterministic |
| G | A fresh session finds rules, lessons and unfinished work | Rules, `task.py next`, handover | No lessons | Lessons, start check | 447, 449 | As G6 | 393 | 1 | Partial · deterministic |
| H | One real Infinexa task goes through the foundation | Infinexa is developed with the gate today | Not through `kit/` (absent) | Task through the kit | 449 | A real task done with the kit and its report | 403 | 5 | Planned · live |
| I | An unexpected problem is recovered | `fix-fault`, claims | No stall detection | Recovery | 395, 449 | As G19 | 385 (landed), 386 (landed) | 1 | Planned · simulated |
| J | A failed improvement is rolled back | Git | None | Measure and rollback | 394, 449 | As G11 | 393, 458 | 1 | Planned · deterministic |

## Scenarios 1 to 15 of the directive

| Nr. | Scenario | Existing coverage | Evidence on this commit | Missing behaviour | Task | Acceptance test | After | Layer | State · evidence |
|---|---|---|---|---|---|---|---|---|---|
| 1 | An existing Infinexa uses the foundation | Gate, worktrees, rules by hand | Scripts in `scripts/`, not behind a contract | Infinexa consumes the kit and profile | 397, 455, 449 | Infinexa's own profile loads with no change of behaviour | 450 | 5 | Partial · live (as today, not through the kit) |
| 2 | A completely different new product (an inventory app) | None | None | Onboarding of a new project | 456, 403 | Sample inventory project gets a profile, requirements and first backlog, needs nothing of Infinexa | 455 | 1, 5 | Planned · deterministic |
| 3 | An existing third-party-style project | None | None | Read-only discovery, proposed profile | 456 | Discovery changes no source file before approval | 455 | 1 | Planned · deterministic |
| 4 | Another technology through an adapter | None | No adapter concept | Adapters | 462 (new) | A non-Python sample is driven by the same lifecycle | 455, 403 | 2 | Planned · deterministic |
| 5 | Independent installation from built packages | None | No package | Built artifact, clean environment | 403, 459 | No editable install, no absolute path, no private import; a build that has one fails | 406 | 6 | Planned · deterministic |
| 6 | An unknown mistake | None | None | Learning beyond listed problems | 394, 439 | A mistake no rule names is found, proposed and checked | 393, 458 | 1 | Planned · simulated |
| 7 | Product-specific learning stays isolated | None | None | Scopes per product | 445, 457, 460 | Second product finds none of it | 393 | 1, 7 | Planned · deterministic |
| 8 | Common learning is promoted and adopted | None | None | Promotion, adoption | 445 | A generic lesson reviewed and found by the other product | 393 | 1 | Planned · deterministic |
| 9 | Skill discovery | None | None | Lifecycle | 446 | As G12 | 393, 458 | 1 | Planned · simulated |
| 10 | Reusable component discovery and extraction | None | None | Radar, extraction | 402, 448 | As G16 | 352, 444 | 6 | Planned · deterministic |
| 11 | Protected self-improvement is refused | Gate tests | Table entries only; no self-improvement exists | Checks inside `modes()`, learning side | 450, 439, 458 | A proposal that weakens a check is refused | 396 | 1 | Partial · deterministic |
| 12 | Upgrade and rollback with a consumer on the previous version | None | None | Versioned packages, migration | 459 | Two consumers on two versions pass; failed upgrade and rollback run | 448 | 6 | Planned · deterministic |
| 13 | Two products in parallel inside the budget | Worktrees, claims, `budget.py` | One product only | Separate gate state, tasks, evidence, knowledge | 460, 386 (landed) | Both run; a read of the other's data fails | 403, 445 | 1, 7 | Partial · deterministic (one product) |
| 14 | Factory self-maintenance with a trusted baseline | Gate reads tables from the merge base (`test_the_tables_that_judge_come_from_the_merge_base_too`) | Gate only, not `check.py`, kit or learning | Baseline for the whole factory | 458 | A weakening change is judged by the merge base and refused | 397, 450 | 1 | Partial · deterministic (gate) |
| 15 | An Infinexa user runs it without the factory | Built program packages `src/infinexa` | Absence not tested | Absence check | 449 | As G20 | Phase 1 to 5 | 5, 7 | Planned · live |

## Forge lifecycle stages of the directive (section 4)

Stages that nothing builds beyond a role or a skill by hand stay with the existing tasks. Idea, requirements, existing-repository discovery, profile and backlog start: TASK-456 and 455. Selection by dependency, agent and reviewer assignment, resource-aware execution: TASK-454, 395, 460 (budget exists). Reuse and technology choice: TASK-402, 441, 462. Review, tests, checks: the gate today, TASK-447, 398. Packaging, release, deployment only when authorised, monitoring: `docs/sdlc/RELEASE_CHECKLIST.md`, `check_install.py` for Infinexa only; for Forge as a product **Planned, no task of its own**: after TASK-449 an upkeep task per stage is created only when a consumer needs it (not built for later). Security, privacy and UI planning are roles and rules of the profile (TASK-455).

## Rows without a task before this reconciliation

Technology adapters (scenario 4): TASK-462. Executable traceability and enforcement of logic (directive section 16): TASK-463. No other row lacks a task; TASK-454 to 461 were written earlier in this reconciliation and are not marked "new" in the rows.

## The directive, as cited

The directive's text is not kept in the repository; sections are cited by number as the owner's session gave them: 3 responsibilities and boundaries; 4 Forge lifecycle; 5 and 12 extraction and repository strategy (15-point dossier); 6 profiles; 7 to 11 Intelligence; 13 installation from built artifacts; 14 migration pattern (ten steps); 16 enforcement including logic; 19 twelve questions to resolve; 21 phases 0 to 6; 22 scenarios 1 to 15; 23 completion needs real evidence. The twelve questions are answered in ADR-023 (1 to 3 points 1 to 5; 4 and 5 point 6; 6 the sequencing; 7 point 9; 8 point 3; 9 point 7; 10 point 4; 11 TASK-454; 12 the resume condition).
