---
covers: 08 migrations
paths:
  - "src/infinexa/persistence/**"
checks:
  - python scripts/quiet.py python -m pytest tests/test_product.py tests/test_apps.py -n 6 -q
---
# Migrations

## Purpose

An update keeps everything that was stored.

## Mandatory

- A released migration is never edited. A change adds one, and it runs with the data of the version before in a test.
- Stored definitions have a `schema` number. A field gets a default, so that earlier definitions stay readable and keep their fingerprint.
- A migration runs in one transaction and leaves the old state when it fails.
- Before it, the data are copied to `backups`, so that a person can go back to the build before. Nothing is converted without that copy.

## Recommended

- Add a column with a default instead of rewriting rows.

## Prohibited

- Opening a database of a newer version

## Shared components and services

- `persistence/database.py`: the numbered list of migrations
- `persistence/copies.py`: the way back

## Definition of done

- Data of the version before is read after the migration in a test

## Related rules

[07-database](07-database.md), [35-compatibility](35-compatibility.md)
