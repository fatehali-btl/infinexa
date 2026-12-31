# When a task is done

- Each [criterion](ACCEPTANCE_CRITERIA.md) was tried in the running program by somebody who did not write it. Simulated and live are kept apart.
- `code-reviewer` read the change, and everybody else whom the [matrix](../team/REVIEW_MATRIX.md) names. No finding of P0 or P1 is open. The others are repaired or in the [backlog](BACKLOG.md).
- A repaired fault has a test that fails without the repair. No test became weaker.
- `check.py all` passed on the final state. A failure that remains is written down as it is.
- The pictures of changed screens are new and were looked at, before and after, against the [order of references](../engineering/10-design-system.md#whom-we-follow): our brand, Microsoft Teams, then others.
- Documents, [results](../testing/TEST_RESULTS.md), backlog and [handover](../progress/SESSION_HANDOVER.md) are true.
- For a larger task the report names the agents that ran, their models, why one was `opus`, and what `scripts/usage.py` measured.
- `python scripts/task.py done` allowed it. It is committed and pushed, and the first line of the commit names the task.
- Reuse and the common-versus-specific split were checked: nothing common names the product, a product uses a package only through its public contract, and a reusable part was named for the radar or extracted (reviewer; script after TASK-444 and 402). See [ADR-022](../decisions/ADR-022-ecosystem-foundation.md).
- What was learned is kept in the right scope, and a skill that failed or repeated was improved where it was justified (reviewer; script after TASK-393 and 446). For a risky change a way back exists: one revert, no data lost.
- Nothing was added that the aim does not need (reviewer).

Not enough: the code exists, it compiles, unit tests pass, a simulated model answered, or the author says so.
