# ADR-023: Three responsibilities: Forge, Intelligence and the technology platform

2026-12-31. Owner's master directive of the same day, reconciled with [ADR-022](ADR-022-ecosystem-foundation.md) and [ADR-019](ADR-019-developer-kit.md) before more foundation code is written (TASK-453). It **amends** both where it differs and keeps their history.
**This decision renames, creates, publishes, registers, transfers and buys nothing.** Names marked *provisional* are logical labels; real names are the owner's ([TASK-443](../sdlc/BACKLOG.md)).
Where a statement about code is made, it was read on this commit and is listed with its evidence in [FOUNDATION_TRACEABILITY](../sdlc/FOUNDATION_TRACEABILITY.md).

**Decision.**

1. **Three responsibilities**, each with its own contract, owner and direction of dependency (layers of ADR-022 stay):
   - **A. Forge** (provisional `ehta-forge`): an independent software factory over the life of a project, new or existing, any stack. Idea and requirements, discovery of an existing repository, analysis, technology and capability choice, architecture, reuse search, the profile, security and privacy assessment, UI and UX plan, backlog and milestones, dependency-aware planning, assignment of agents and reviewers, resource-aware parallel work, implementation, tests, independent review, functional and visual checks, packaging, release preparation, deployment only when authorised, monitoring and maintenance. Technology behaviour comes from profiles, adapters or extensions, never from the engine. It runs from a CLI, in CI and through an API first.
   - **B. Intelligence** (provisional `ehta-intelligence`): learning, knowledge and improvement that Forge and other authorised products consume through a public contract. Observations in; proposals and retrieved lessons out.
   - **C. The reusable technology platform** (provisional `ehta-core`, `-ui`, `-ai`, `-flow`, `-hub`, `-sdk`): libraries, components, adapters and SDKs. Infinexa is its first consumer and its migration reference.
2. **Forge is wider than the developer kit.** The kit of ADR-019 (gate, worktrees, rules loader, roles and guard, check runner) is **Forge's minimum core** and stays exactly what ADR-019 and TASK-397, 406, 403 build. Nothing there waits for the wider lifecycle. ADR-022 point 2 called Forge "the reusable engineering and improvement platform": the *improvement* part now belongs to Intelligence.
3. **Intelligence boundary.** Its contract: record an observation, receive a proposal, retrieve a lesson, promote, correct, expire, delete, roll back (TASK-457). It is open-ended and extensible: an observation kind is data, not a list. Cycle: observe, classify, investigate, find the cause, propose, scope, assess risk, validate, independent review, apply **through the gate**, measure, keep, revise or retire. It collects evidence; **no model is trained**. Knowledge has one scope each (common, technology, domain, ecosystem, product, module, private) with provenance; it is promoted only after a sanitised copy is authorised and reviewed by another role (TASK-445). A skill never grants itself a privilege (TASK-446). It never changes a gate, permission, review or its own limits without the owner's yes (ADR-021, to be written by TASK-439; until then ENGINEERING_REQUIREMENTS Governance holds). It lives in layer 1 as its own module with its own contract; it becomes a separate package or repository only by point 6.
4. **The factory improves itself with a trusted earlier version of its controls.** A change to the kit, the gate or Intelligence is judged by the gate, tables and checks of the merge base **and** by the new ones together, as the gate does today for its tables and reviewers (ADR-019, `task.py`): the merge base is the floor that a change cannot remove, a new check runs at once as well and never replaces it (TASK-458, after TASK-450 and before TASK-394 and 446, which it guards). A change cannot validate itself with the controls it changed.
5. **Product engineering profiles.** One versioned file per product: identity, requirements, stack, decisions, constraints, terms, standards, extra security, review rules, commands, integrations, skills, knowledge, limits (TASK-455). It inherits common rules and roles **by version**, may strengthen and never silently weaken the floor (ADR-019 point 4); precedence, conflicts, compatibility and migration are defined, and a failure is refused with one line. `devkit.toml` of TASK-397 is the settings part of profile format 1; the profile adds to it and does not replace it. Technology adapters: TASK-462.
6. **Extraction is not repository migration; the strategy is hybrid.**
   - *Package extraction* moves a capability behind a public contract in its own folder with build, tests, version and a second consumer. It can be done inside this repository (ADR-022 point 4, unchanged).
   - *Physical repository migration* is a separate decision for each candidate, taken only on the dossier below. Infinexa keeps its history. Forge first; Intelligence a separate repository only when its contract and lifecycle justify it; the other provisional names are not created.
   - **Dossier of 15 points**, one per candidate, filled from code (TASK-461): 1 responsibility, 2 existing implementation, 3 existing consumers, 4 expected consumers, 5 public contract, 6 ownership, 7 dependencies, 8 versioning, 9 distribution, 10 compatibility, 11 migration, 12 rollback, 13 independent test, 14 maintenance cost, 15 reason for separation.
   - New external repositories are private unless the owner approves otherwise. Nothing external is created, transferred, published, registered, renamed or made public by any task of this foundation.
7. **Installation is proved from built artifacts** in a clean environment: no editable install, no Infinexa checkout, no absolute path, no private import (TASK-403, 459). Amends ADR-019 point 7, which said "from the local folder": the folder builds the artifact, the proof installs the artifact. ADR-019 point 6 stays for the kit: Infinexa uses `kit/` from the folder (wrappers load only `<root>/kit`) until a move, so "Infinexa consumes the artifact" is proved for the kit in a temporary copy, or after the move; for other packages such as TASK-448 it applies directly.
8. **Migration pattern of Infinexa** (ten steps, TASK-444, 397, 406, 403, 448, 461): inventory, contract, border test, settings, move behind the contract, second consumer, built artifact, Infinexa consumes the artifact (for the kit as point 7 says), rollback proved, then the repository decision of point 6. A step is closed only by its test.
9. **Enforcement includes logic.** A table of checks is not enough: a test must show that removing a branch, a mode or a check is refused (TASK-450, 396), that a matrix row cannot claim more than its evidence (TASK-463), and that boundaries are tested for the logic of imports and names (TASK-444, 399).

**Sequencing resolved (directive point 6).** ADR-022 said the move of `kit/` waits until after TASK-449. The directive puts repository readiness as phase 5 before acceptance in phase 6. Both hold if they are two things:
*readiness* (dossier, licence and dependency inventory, dry run of a history copy in a temporary folder, rollback; TASK-461) is **local proof and comes first, in phase 5**, so that acceptance (phase 6, TASK-449) tests the kit as it will be shipped, from a built artifact; the *creation of any external repository* stays **after TASK-449 and needs the owner's recorded yes** (a BLOCK line). Reason: moving history before acceptance moves the border while it is still being proved; and nothing external may happen without the owner. TASK-403 keeps "the move itself waits until after TASK-449".
Order of phases is in [ENGINEERING_REQUIREMENTS](../sdlc/ENGINEERING_REQUIREMENTS.md#order-of-delivery). **The product roadmap resumes** when TASK-449 has passed: G1 to G20 and all scenarios run and passed, each marked with its evidence kind, except rows named Blocked because they need the owner or another computer; a Planned row does not qualify (directive 23); security, data-integrity and BUG repairs go on meanwhile. Not every task is P1: order is by risk and dependency (TASK-454), not by label.

**Conflicts of the directive with existing decisions.**

| # | Existing | Directive | Resolution |
|---|---|---|---|
| 1 | ADR-022 point 2: Forge is the engineering **and improvement** platform | Intelligence is independently consumable | Point 1 and 3: improvement moves to Intelligence; ADR-022 amended |
| 2 | ADR-022 layer 1 puts memory and skills inside common foundations | Own boundary and lifecycle | Stays in layer 1 as a module with its own contract (TASK-457); no folder or package is forced |
| 3 | ADR-022 point 4: own repository after the outside proof | Hybrid, per-candidate dossier, separate decision | Point 6; ADR-022 amended |
| 4 | ADR-022 consequence: move waits for TASK-449 | Readiness phase 5 before acceptance | Resolved above |
| 5 | ADR-019: the kit is the whole development process | Forge covers the whole lifecycle, any stack | Kit = minimum core (point 2) |
| 6 | ADR-019 point 7: outside proof installs from the local folder | Built artifact, no editable install | Point 7 |
| 7 | ADR-019: one settings file per project | Versioned profile with inheritance | `devkit.toml` is part of profile format 1 (point 5) |
| 8 | ENGINEERING_REQUIREMENTS: acceptance is phase 5, roadmap phase 6 | Readiness 5, acceptance 6 | Phase table amended |
| 9 | Criteria G1 to G20 were reconstructed from backlog rows | The directive text is the source | Mismatches listed in FOUNDATION_TRACEABILITY |
| 10 | ADR-019 kit is Python (`tomllib`, import `devkit`) | Any stack | The engine is Python; any stack is a *consumer* through adapters (TASK-462) |
| 11 | ADR-019 point 6: the wrappers never use an installed kit | Infinexa consumes the artifact | Point 7: for the kit only in a temporary copy or after the move |


**Ownership and direction.** Layer 1 forbids circles, so:

| Part | Owner role | Public contract | May depend on | Must not depend on |
|---|---|---|---|---|
| A Forge | solution-architect with devops-engineer | Gate, lifecycle, profile and adapter formats | Intelligence's contract, the standard library | Any product; Intelligence internals |
| B Intelligence | solution-architect with ai-engineer | Observations in, proposals and lessons out, scoped store | Standard library only | Forge, any product. It returns proposals; Forge or another host applies them through the gate by a port |
| C Platform | the role of each package | Decided by TASK-352 (ADR-017) | Layers 1 to 4 | Forge and Intelligence at runtime |

If Intelligence starts inside `kit/` it must still build and install alone, with a test.

| Alternative | Why not |
|---|---|
| Intelligence inside Forge | Other products could not consume learning without the factory; scenario 15 (an Infinexa user without the factory) and a second consumer would fail |
| Three repositories now | Border unproved, no gate spans them (ADR-019, alternative B of the layout), names are the owner's |
| One repository for everything forever | The platform packages need their own versions for consumers on different versions (scenario 12) |

**Decided here:** points 1 to 9, the sequencing, the roadmap-resume condition, the amendments. **Not decided here (owner's):** real names, publisher, licences, trademarks, domains, registries, any external repository, any paid service, whether Intelligence ever becomes a repository. **Not done here:** no code and no gate file changes; AGENTS.md is not changed.

**Consequences.** TASK-454 to 463 carry the new work; each G or scenario row names its task. Risk: more layers on paper than the code shows; mitigated by the traceability matrix, which states what exists on this commit, and by TASK-463 which makes that executable.
