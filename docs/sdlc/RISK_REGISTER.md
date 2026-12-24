# Risks

| ID | Risk | Chance | Effect | Answer |
|---|---|---|---|---|
| RISK-01 | The n8n licence forbids that customers build workflows through this product | High when sold | Business features cannot be sold | [ADR-002](../decisions/ADR-002-n8n-licence.md). Local part works without n8n. **Needs a decision and a talk with n8n** |
| RISK-02 | n8n will support only Docker in future | Announced in its log | Harder installation for users | Only the public API is used, so a container works as well. Not tried |
| RISK-03 | A model answers differently than the simulated ones | Medium | Poor drafts, never unsafe ones | Checks do not trust the model. TASK-101 |
| RISK-04 | Program is not signed | Certain | Windows warns at the first start | TASK-102 |
| RISK-05 | Exactly-once cannot be promised for outside services | Certain | A message could be sent twice or not at all after an outage | Unknown results are shown and never repeated by themselves |
| RISK-06 | One computer tested | Certain | Faults on others | Try on a clean Windows 11 before release |
| RISK-07 | LGPL duties for Qt | Low | Legal | Separate files, licences included. Check before selling |
| RISK-08 | A script that was approved can do all that the user can | Certain | Damage by a bad script | Never from an AI, full text in the review, new approval after a change |
| RISK-09 | The built-in guide understands only simple sentences | Certain | People are disappointed without an AI | It says what it did not understand and shows what it can do. TASK-101, TASK-209 |
| RISK-10 | People trust the name of a publisher | Medium | A harmful address gets data | Permissions are computed and shown. The name is marked as not verified |
| RISK-11 | A malicious page finds the local server | Low | Foreign starts | Checks of origin, host and header, tested with misuse |
