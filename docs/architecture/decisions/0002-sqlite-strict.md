# 0002 — SQLite in STRICT mode with plain SQL migrations

**Status:** accepted · **Date:** 2026-12-20

## Context
The target is an agency-scale back office (tens of thousands of parcels a month) that a reviewer can start in one command. PostgreSQL was not available in the development environment.

## Decision
Use SQLite with `STRICT` tables, foreign keys, `CHECK` constraints for every rule the database can enforce, WAL journal and `BEGIN IMMEDIATE` transactions for writes. Migrations are numbered SQL files recorded in `schema_migrations`. Analytics use views and window functions.

## Consequences
- Zero-setup demo; the schema is portable SQL (no SQLite-only types) and would move to PostgreSQL with small changes (`STRICT` keyword, date functions).
- One writer at a time: fine for one agency network, not for a national carrier. The limitation is documented in the README.
