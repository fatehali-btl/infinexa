# When a task is done

- Each [criterion](ACCEPTANCE_CRITERIA.md) was tried in the running program by somebody who did not write it. Simulated and live are kept apart.
- `code-reviewer` read the change, and everybody else whom the [matrix](../team/REVIEW_MATRIX.md) names. No finding of P0 or P1 is open. The others are repaired or in the [backlog](BACKLOG.md).
- A repaired fault has a test that fails without the repair. No test became weaker.
- `check.py all` passed on the final state. A failure that remains is written down as it is.
- The pictures of changed screens are new and were looked at, before and after, against the [order of references](../engineering/10-design-system.md#whom-we-follow): our brand, Microsoft Teams, then others.
- Documents, [results](../testing/TEST_RESULTS.md), backlog and [handover](../progress/SESSION_HANDOVER.md) are true.
- For a larger task the report names the agents that ran, their models, why one was `opus`, and what `scripts/usage.py` measured.
- `python scripts/task.py done` allowed it. It is committed and pushed, and the first line of the commit names the task.

Not enough: the code exists, it compiles, unit tests pass, a simulated model answered, or the author says so.
