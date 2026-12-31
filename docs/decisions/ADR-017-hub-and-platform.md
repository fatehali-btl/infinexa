# ADR-017 One Hub, one package, one engine for others too

2026-12-29. Asked for by the owner. The direction is accepted. Format 2 of the package, the public interface and the packages for other languages get their own decisions in TASK-332 and TASK-352.

**Decision.** Everything that extends Infinexa is found and managed in one Hub and can come in one package, which describes and does not contain programs
([ADR-010](ADR-010-extensions.md) stays). Other software uses the engine, the rules and the interface of Infinexa through a public contract. No second engine and no second list of abilities is made.
A skill is how something is done, in words; a template is an app to start from. Until now the documents used both words for the same thing.

| Alternative | Why not |
|---|---|
| A menu for each kind of thing | Thirteen more entries, and nobody knows where to look |
| A second, smaller engine for embedding | Two behaviours for one workflow, and every fault repaired twice |
| Giving others the interface that our pages use | It changes with the pages, and would then have to stand still |

**Consequence.** The layers that decide what may depend on what are in [ADR-022](ADR-022-ecosystem-foundation.md). What is public is decided before the Hub grows, because borders get harder to draw later. Embedded use runs without n8n until its licence allows it ([ADR-002](ADR-002-n8n-licence.md)).
