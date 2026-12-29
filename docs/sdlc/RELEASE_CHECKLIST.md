# Before a build is given to somebody

`release-manager` fills it in with evidence. A line without evidence is not met. Publishing, tags and the installation of the owner need the owner.

| Line | Evidence |
|---|---|
| `check.py all` passed on this commit | Output, commit |
| `check.py package` passed: build, installation, window, lifecycle | Output, build number, hashes |
| Update from the last build with data in it, and the way back | `scripts/check_install.py` |
| Migrations that were given out before are unchanged | Difference of `database.py` against the last build |
| Apps, approvals, chats, records and preferences are the same after the update | `scripts/check_install.py`, `tests/test_older.py` |
| No open P0 or P1 | [BACKLOG](BACKLOG.md) |
| Security was looked at since the last build | Report of `security-engineer` |
| Start, memory and speed within the limits | `scripts/benchmark.py`, [baseline](../testing/PERFORMANCE_BASELINE.md) |
| What needs a person is named and not called passed | [INTERACTIVE](../testing/INTERACTIVE.md) |
| Known limits and changes are written for users | [CHANGELOG](../progress/CHANGELOG.md) |
| The last working build is kept | Its place and hash |
