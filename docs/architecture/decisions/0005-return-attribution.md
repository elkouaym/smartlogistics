# 0005 — Indirect standardisation for return attribution

**Status:** accepted · **Date:** 2026-12-20

## Context
Comparing a courier's return rate with the fleet average blames couriers who serve difficult districts or return-heavy sellers. The question asked was whether a courier's high return rate is associated with sellers, districts or product categories, while keeping correlation and causation apart.

## Decision
For each finalised parcel of the courier, take the return rate of the other couriers of the same agency on the same district and seller (falling back to district, then seller, then agency when fewer than 30 reference parcels exist). The sum gives the expected returns for the same portfolio; observed / expected is the standardised ratio, tested with a z-test whose variance includes the uncertainty of the reference rates. Chi-square tests (with Cramér's V) show whether the courier's returns vary across sellers, districts or categories. Verdicts are worded as associations, with a fixed caveat suggesting a rotation experiment to establish a cause.

## Consequences
- In the demo data the method separates a courier with a genuine excess (ratio 1.86) from one whose high raw rate is explained by his districts (ratio about 0.9).
- The adjusted test is evaluated before the raw comparison, so an easy portfolio cannot hide an excess; an unexplained gap that is not yet significant is reported as "to confirm" rather than attributed to the portfolio.
- Below 30 finalised parcels no verdict is given. Details and planted test patterns: [`docs/return-attribution.md`](../../return-attribution.md).
