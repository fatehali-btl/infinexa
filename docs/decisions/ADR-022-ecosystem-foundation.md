# ADR-022: One ecosystem, common engineering and product apart

**Amended by [ADR-023](ADR-023-forge-intelligence-platform.md)** (2026-12-31): Forge and Intelligence are separate responsibilities (point 2 below), the repository strategy is hybrid with a dossier per extraction (point 4), and the move of `kit/` still waits until after TASK-449 but is preceded by local readiness proof and needs the owner's yes. The text below stays as decided.

2026-12-31. Decided by the owner on 2026-12-31 as the highest priority: Infinexa is the first product of a planned family of technology that the owner calls EHTA. Before ordinary feature work goes on, common engineering is separated from the product,
learning and memory become reusable, reusable capabilities are extracted, and the direction of dependencies is enforced ([milestone G](../sdlc/ENGINEERING_REQUIREMENTS.md#milestone-g-ecosystem-foundation)).
It builds on [ADR-017](ADR-017-hub-and-platform.md) (what is public), [ADR-019](ADR-019-developer-kit.md) (the developer kit) and [ADR-020](ADR-020-ai-understands-code-validates.md), and keeps [ADR-016](ADR-016-gates.md) as it is.
**This decision renames, creates, publishes, registers and buys nothing.**

**Decision.**

1. **Seven logical layers.** A layer may depend only on layers with a lower number (product on common, never the reverse); inside one layer, modules meet through their contract and without circles. Layer 6 is not a rank: every package or module belongs to one of layers 1 to 5, inherits its direction, and is used from above only through its contract. The layers are logical, not seven folders: a capability uses the simplest structure that separates it (a module, a folder, a package).

| # | Layer | Holds | Owner | May depend on | Reuse boundary |
|---|---|---|---|---|---|
| 1 | Common foundations | Gate, worktrees, memory, skills, redaction, outcomes: no product, domain or UI technology (the vault needs the operating system and sits in layer 2 until split) | solution-architect with devops-engineer | Standard library, plus named adapters to the operating system, Git and the agent runtime | Any product of any ecosystem |
| 2 | Technology-specific | Python, React, Qt, SQLite, n8n, MCP adapters | the role of the technology | 1 | Any product using that technology |
| 3 | Domain-specific | Workflows, automation, apps as data ([ADR-009](ADR-009-apps-as-data.md)) | product-manager with the role of the area | 1, 2 | Any product of that domain |
| 4 | Ecosystem configuration | What all products of EHTA share by choice: design tokens, licences, naming rules | owner | 1 to 3 | Products of the ecosystem only |
| 5 | Product | Infinexa: `brand.json`, prompts, permissions, schemas, pages | the product's roles | 1 to 4 | None: this is the product |
| 6 | Module or package (a unit inside layers 1 to 5) | The settings and public contract of one module or package | its owner role | What its own layer may | Through its contract only |
| 7 | Customer, workspace, user | The data folder, vault, settings, extensions, apps of a person | the person | The contracts of 5 and 6 | Never leaves the computer unasked |

   A product talks to a package only through its **public contract** (listed, versioned, tested). It never reaches into the package's files, and a package never reads a product file, name, prompt, permission or schema.
2. **Names.** EHTA is the owner's working name of the umbrella and the ecosystem. *Studio* (the Infinexa application), *Forge* (the reusable engineering and improvement platform: the developer kit of ADR-019 grown), *Core*, *UI*, *AI*, *Flow*, *Hub*, *SDK* and *Cloud* are **proposed logical capability families only**.
   Nothing is renamed, no empty package or application exists for them, and none is published, registered, bought or called legally available; that is owner work ([TASK-443](../sdlc/BACKLOG.md)). `src/infinexa/brand.json` stays the only place of the product name in code. The foundation does not wait for the brand.
3. **Forge never needs Studio, and the installed Studio never needs Forge.** Development tools are absent from the installed program; this is proved by TASK-449.
4. **Packaging policy.** Logical separation always. A package may be built as a candidate, and is final only after a second consumer (an unrelated sample project counts) has used it. A modular monorepo first (`kit/` as ADR-019 says), then its own repository after the outside proof.
   No microservice. No package for a trivial helper. Nothing is published without the owner.
5. **One authoritative source per responsibility.** A rule, a lesson, a skill, a contract or a setting lives once, in the lowest layer that fits, and higher layers refer to it. Duplication found by the reuse radar (TASK-402) is removed, or kept with a recorded reason.

**The checkpoint, honestly (measured on 2026-12-31 with `grep` and `wc` on this worktree).**

- `kit/` and `devkit.toml` do not exist. Layer 1 is today only a plan.
- `scripts/*.py`: 20 files, 5,037 lines; 15 files name the product on 101 lines; about 70 lines hold a fixed product path (grep of `src/infinexa`, `docs/`, `.claude`, `web/`, `tests/`: 71 by one count, 75 by another). The gate files carry most: `team.py` 8 mentions and 19 paths, `task.py` 2 and 14, `rules.py` 6 and 15. ADR-019 counted 47 mentions and 205 paths with a wider method; the direction is the same.
- 31 of 49 rule files name the product (ADR-019). `.claude/agents` has 20 role files and `.claude/skills` six, all written for this project.
- In flight and first: TASK-396 (tests for gate weakening, in the main checkout), TASK-386 and 387 (budget and check speed, worktree TASK-386, ready to be done). **The first dependent code task is TASK-397**: it follows TASK-408 in the backlog and, by this order, TASK-396 landing first.

**Areas the owner named.** "Common" lists what is reusable today; "coupled" lists measured ties to the product.

| Area | Layer today (owner: its engineer role; direction and boundary follow from the layer) | Already common | Coupled to the product | Task |
|---|---|---|---|---|
| Engineering infrastructure | 5, meant for 1 | `scripts/quiet.py` (1 mention), `usage.py` (0), `parallel.py` (1 mention, 4 paths), ADR-016 gate design | The 15 files and 71 paths above; 31 of 49 rules | TASK-408, 397, 406, 403, 444 |
| Frontend | 2 and 5 | `web/src/theme.ts`, `dark.ts`, `base.css`, `parts.tsx` are candidates, not judged (`parts.tsx` imports product types, so it is not neutral) | 69 files, 5,805 lines; 4 name the product; `types.ts` (142 lines) is written by hand and may drift from the server | TASK-400 contract test, 402 radar, 448 first extraction |
| Backend | 2, 3 and 5 | `kernel/` 18 files, 1,138 lines: `redaction.py`, `outcomes.py`, `vault.py`, `sealed.py`, `network.py`, forbidden by `tests/test_architecture.py` to import any upper part | 19 lines contain the package name `infinexa`, 5 of them `brand`; `app/` 14 files with 117 lines, `persistence/` 22 files with 90 lines (these count the package name in ordinary imports too, so they show size, not proven coupling) | TASK-399 ratchet, 402, 444, 448 |
| AI and automation | 2, 3 and 5 | `ai/providers.py` (2,197 lines in `ai/`), `engine/port.py` as a border to the engine | `ai/planner.py` 9 mentions, `ai/records_prompt.py` and the prompts of `ai/guide.py`; `agent/` 23 files with 114 mentions | ADR-020 tasks (433 to 438), 402 |
| Extensibility | 2, 3 and 5 | `extensions/manifest.py`, `registry.py`, `mcp.py` (955 lines in `extensions/`) | 22 mentions, the permission model of the product | TASK-352 (what is public), 402, 448 |
| Memory, learning, skills | none yet | Decisions, handover, `fix-fault` skill | All of it names the product | TASK-393 to 395, 439 to 441, 445, 446 |

**Alternatives.**

| Alternative | Why not now |
|---|---|
| Separate repositories now | Two histories and no mark or gate that spans both (ADR-019 point B); the border is not yet proved |
| One big rename to EHTA now | Names are the owner's (TASK-443); a rename touches installers, data folders and credentials of existing installations ([compatibility](../engineering/35-compatibility.md)) |
| A package per layer | Seven empty packages with nothing proved to reuse; layers are logical |
| A package per capability family (Core, UI, AI, Flow, Hub, SDK, Cloud) | Same: a package is final only after a second consumer needs it (TASK-448) |
| Do nothing and keep product and tools mixed | The second product would copy 15 files and 71 paths; every lesson would stay private to one repository |

**Consequences.**

- The move of `kit/` to its own repository (ADR-019, TASK-403) waits until after TASK-449; TASK-403 proves the outside project from the local folder, so phases 3 and 4 can still change the kit under one gate.
- Boundary tests (TASK-444) fail when common code imports the product or names it, and the product may import only a public contract. `tests/test_architecture.py` already checks forbidden imports inside `src/infinexa` (not names, contracts or circles); it is extended, not duplicated.
- The product roadmap resumes after TASK-449, except security, data-integrity and BUG repairs and tasks already in work.
- Definition of Done and of Ready gain a few lines in proportion to risk; most are checked by a reviewer until a script exists.
- Risk: the layers are drawn on the code of one product and may be wrong. Mitigated by the proof of a second consumer (TASK-403, 448) before any package is final, and by keeping everything inside one repository first.
- Risk: foundation work starves the product. Mitigated by TASK-431 (shared capacity) and by the stop of the foundation at TASK-449.
- Not decided here, and the owner's: names, publisher, licences, trademarks, domains, registries, any paid service.
