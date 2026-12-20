-- Analytics views. KPIs follow the cohort definition documented in docs/kpi.md:
-- a parcel belongs to the day it was received by an agency (intake date), and its
-- outcome is its current status.

CREATE VIEW v_parcel_outcomes AS
SELECT
  p.id                AS parcel_id,
  p.agency_id,
  p.sector_id,
  p.seller_id,
  p.courier_id,
  p.category_code,
  date(p.received_at) AS intake_date,
  p.status,
  CASE
    WHEN p.status = 'DELIVERED' THEN 'DELIVERED'
    WHEN p.status IN ('RETURNING', 'RETURNED') THEN 'RETURN'
    ELSE 'OPEN'
  END                 AS outcome,
  p.attempts,
  p.cod_amount_cents,
  p.delivery_fee_cents,
  p.return_fee_cents,
  CASE WHEN p.status = 'DELIVERED'
       THEN (julianday(p.delivered_at) - julianday(p.received_at)) * 24.0
  END                 AS delivery_hours
FROM parcels p
WHERE p.received_at IS NOT NULL
  AND p.status <> 'CANCELLED';

-- Daily outcomes per courier with a 7-calendar-day rolling window (RANGE over julianday),
-- used by the alert engine to flag couriers whose recent return rate crosses the red threshold.
CREATE VIEW v_courier_daily AS
WITH daily AS (
  SELECT courier_id,
         intake_date              AS day,
         COUNT(*)                 AS volume,
         SUM(outcome = 'DELIVERED') AS delivered,
         SUM(outcome = 'RETURN')    AS returns
  FROM v_parcel_outcomes
  WHERE courier_id IS NOT NULL
  GROUP BY courier_id, intake_date
)
SELECT courier_id,
       day,
       volume,
       delivered,
       returns,
       SUM(volume)    OVER w7 AS volume_7d,
       SUM(delivered) OVER w7 AS delivered_7d,
       SUM(returns)   OVER w7 AS returns_7d
FROM daily
WINDOW w7 AS (PARTITION BY courier_id ORDER BY julianday(day) RANGE BETWEEN 6 PRECEDING AND CURRENT ROW);
