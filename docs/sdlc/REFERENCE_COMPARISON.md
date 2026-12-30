# Comparison with an enterprise reference

Read on 2026-12-30, in general terms. It belongs to the [engineering requirements](ENGINEERING_REQUIREMENTS.md) (REQ-407). A practice is not mature because a company uses it.

Checked in Infinexa: a step is taken exactly once and recovery repeats nothing after a crash (`runs.py`), a database changes in one transaction and keeps a copy first, secrets lie in the vault,
keys are compared safely, borders have tests, a rule or role whose path fits no file fails, and Python packages are locked with their hashes.

| Capability | Class | Decision |
|---|---|---|
| Durable background work, starts that do not repeat | Sufficient | Keep. Avoid: removing from a queue before the work is done, and success told for failed work |
| Versions of the schema | Sufficient | Keep |
| Versions of dependencies | Sufficient | Keep the lock |
| Rights refused by default and enforced on the server | Sufficient | Keep |
| Independent reviewers side by side | Sufficient | Keep |
| A gate bound to content | Sufficient, stronger than the reference | Keep |
| Choice of rules | Improve | Also by content of a change, no catch-all patterns, tests of what is left out, a risk only raises the review. TASK-398 |
| Fitness of the architecture | Improve | A ratchet that fails only on new violations, no arbitrary limit as the only measure (large today: `server/api.py`, `domain/apps.py`). TASK-399 |
| Contract of web and server | Missing and applicable | The types of the web are written by hand. TASK-400 |
| Audit of automatic actions | Needs evidence | Look first, repair only a gap that is found. TASK-401 |
| Lessons as candidates, a repeated correction counted as a miss, mistakes turned into checks | Reusable idea | Milestones B and C, TASK-393 and 394 |
| Reusable packages | Opportunity | As [ADR-017](../decisions/ADR-017-hub-and-platform.md) and TASK-352 say. No new package now |
| Service locator, global configuration, modules that do everything, many hosts of an API, a job server of its own, binaries in the repository | To avoid or not applicable | Not adopted |
| Very large process scripts and skills, approval codes typed by hand | To avoid | The process stays small and its size is watched |

Not judged, because too little was read: processing of documents, webhooks to outside, sending of email, the ways of deployment.
