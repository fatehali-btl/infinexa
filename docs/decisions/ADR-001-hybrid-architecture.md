# ADR-001 Hybrid: own engine for the computer, n8n for business services

Accepted, 2026-12-23. Evidence: working proof in `tests/test_n8n_live.py`, numbers in [N8N_INTEGRATION](../architecture/N8N_INTEGRATION.md).

| | A own engine | B n8n for all | **C hybrid** | D other engine |
|---|---|---|---|---|
| Experience of beginners | good | needs n8n first | **good, n8n only when needed** | varies |
| Effort | low | medium | medium | high |
| Maturity of workflows | limited | high | high where needed | high |
| Business integrations | none | 445 node types | same as B | few to many |
| AI makes workflows | easy, small model | large, versioned schema | easy, compiled | another schema |
| Offline | yes | yes, once installed | yes | mostly |
| Installation | 124 MB | + 2.4 GB, 24 min | 124 MB, n8n optional | server or Docker |
| Runtime needed | none | Node 24 or Docker | none | Java, Go service or Docker |
| Memory idle | 146 MB | + 530 MB | 146 MB, + 530 only if used | often > 500 MB |
| Start | 0.7 s | + 10.5 s | 0.7 s | seconds |
| Security | one local process | large surface | n8n can only name approved steps | varies |
| Licence, selling | free | **not allowed without agreement** | local part free, business part like B | Temporal MIT, Windmill AGPL, Node-RED Apache |
| Other systems | possible | yes | yes | yes |
| Upkeep, upgrades | all ours | follow n8n | small engine, one adapter | follow the other |
| Long-term control | full | depends on n8n | **engine can be exchanged** | depends |

Numbers for A to C were measured. Column D is from general knowledge and was not tried: it was not needed, because C works. Node-RED
(Apache 2.0) would be the first to look at if the n8n licence blocks the business part.

**Decision.** C, with n8n optional. The local engine stays small on purpose: order, branches, parallel steps, retries. No expressions, no loops.
