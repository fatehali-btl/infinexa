# ADR-006 Python and Qt again

**Replaced for the interface by [ADR-007](ADR-007-web-first.md).** The rest still holds.

PySide6 6.11 (LGPL), Python 3.12, SQLite. The earlier design system, renderer and Git operations are good and could be reused after a review.

Electron or Tauri would allow the React libraries for diagrams, but need a second language, a rewrite of the tested operations, and
for Electron more memory. The diagram here needed about 250 lines.

Consequences: Qt objects need a clear owner (BUG-006). The start time is watched with `scripts/benchmark.py`, libraries for AI and network load late.
