# 0003 — Store local Moroccan time, not UTC

**Status:** accepted · **Date:** 2026-12-20

## Context
Every business question is about local days: "parcels received on Monday", "today's runs", "claims older than 48 hours". The operation runs in a single time zone (`Africa/Casablanca`), and day boundaries in UTC would shift some evenings to the next day.

## Decision
Store timestamps as local `YYYY-MM-DD HH:MM:SS` text produced by one module (`clock.py`), and compare dates as text. Tests freeze the clock through the same module.

## Consequences
- Day-level grouping is exact and simple to read in SQL.
- A multi-country deployment would need UTC plus a time-zone column per agency; this is noted as a future change.
