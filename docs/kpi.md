# KPI definitions

All indicators are computed server-side from the database; nothing is typed in by hand.

## Cohort rule

A parcel belongs to the **day it was received by an agency** (`received_at`, the intake check-in). Its outcome is its **current status**:

| Outcome | Statuses |
|---|---|
| Delivered | `DELIVERED` |
| Return | `RETURNING`, `RETURNED` (the return decision is final) |
| Open | `RECEIVED`, `ASSIGNED`, `OUT_FOR_DELIVERY`, `FAILED_ATTEMPT` |
| Excluded | `CREATED` (not received yet), `CANCELLED` (cancelled before reception) |

Why a cohort and not events of the period: the delivery and return rates then share the same denominator, and a parcel is never counted twice.

## Volume and rates

| KPI | Formula | Denominator | Edge cases |
|---|---|---|---|
| Volume (parcels handled) | `N` = parcels received in the period, excluding cancelled ones | — | — |
| Delivery rate | `delivered / N` | `N` | `N = 0` → "—" |
| Return rate | `returns / N` | `N` | `N = 0` → "—" |
| Open share | `(N − delivered − returns) / N` | `N` | Large on recent periods: rates are not final yet |
| Average delivery time | mean of `delivered_at − received_at` in hours | delivered parcels | none delivered → "—" |
| First-attempt success | delivered with `attempts = 1` / delivered | delivered parcels | none delivered → "—" |
| Claims per 100 parcels | claims opened in the period × 100 / `N` | `N` | `N = 0` → "—" |

Delivery rate + return rate + open share = 100 %. On a recent period the open share explains why the two rates are lower than their final value.

## Thresholds (traffic lights)

Comparisons use exact integer arithmetic (`100 × delivered > 75 × N`), so 75 % is never misread as 74.999…

| KPI | Green | Yellow | Red |
|---|---|---|---|
| Delivery rate | > 75 % | 65 % – 75 % (both included) | < 65 % |
| Return rate | < 10 % | 10 % – 20 % (both included) | > 20 % |

Below **20 parcels** no colour is given: the label is "insufficient sample". Colours always come with an icon and a text label (never colour alone).

## Money

Amounts are stored in centimes (integers) and shown in dirhams (DH).

| KPI | Formula |
|---|---|
| Revenue | delivery fee of delivered parcels + return fee of returned parcels (fees snapshotted at creation) |
| Expenses of the period | each month's expenses × (days of the period in that month / days in the month) — monthly costs are pro-rated |
| Cost per delivered parcel | expenses / delivered parcels |
| Unit handling cost of an agency | expenses of the agency / (delivered + returns) of the agency |
| Seller cost | Σ over agencies of (seller's delivered + returns in the agency) × unit handling cost of the agency |
| Profit | revenue − cost |
| Margin | profit / revenue (revenue = 0 → "—") |

A returned parcel costs the same handling as a delivered one but earns only the return fee: this is how return-heavy sellers erode the margin (user story US-01).

## Alert rules

| Alert | Rule |
|---|---|
| Courier returns | Last 7 intake days, finalised parcels only: the lower bound of the 95 % Wilson interval of the return rate is above 20 % (avoids alerts caused by sampling noise) |
| Cash gap | A run closed in the last 7 days with declared cash ≠ expected cash (critical from 100 DH) |
| Overdue claims | Claims still open 48 hours after they were opened |
| Stuck parcels | Received more than 5 days ago and still neither delivered nor returned |
| Seller returns | At least 30 parcels in the period and a red return rate (top 3) |

## Return attribution

See [return-attribution.md](return-attribution.md) for the method, the tests and their limits.
