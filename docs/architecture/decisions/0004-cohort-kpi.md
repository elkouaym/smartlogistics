# 0004 — KPIs by intake cohort

**Status:** accepted · **Date:** 2026-12-20

## Context
"Delivery rate for November" can be computed by delivery date or by intake date. By delivery date the numerator and the denominator come from different parcels, and a parcel returned on 2 December after being received on 28 November moves between months.

## Decision
A period is the set of parcels **received** in it. Each parcel counts once with its current outcome: delivered, return (returning or returned) or still open. Rates use the whole cohort as the denominator, so delivered + returns + open = 100 %. Recent days are flagged as "not final" in charts.

## Consequences
- Figures for a past period stabilise once its parcels are finalised and never double-count.
- The last days look worse until parcels are delivered: the dashboard shows the open share and greys out unsettled days. Formulas, denominators and edge cases are in [`docs/kpi.md`](../../kpi.md).
