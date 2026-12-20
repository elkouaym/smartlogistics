-- SmartLogistics — reference queries (SQLite). Each one runs on the demo database:
--   sqlite3 var/smartlogistics.db < database/queries.sql
-- Dates are local (Africa/Casablanca) 'YYYY-MM-DD HH:MM:SS' strings and money is in centimes.

-- 1. Delivery and return rates per agency over the last 30 days of data (cohort by intake date).
--    The view v_parcel_outcomes gives each parcel its current outcome: DELIVERED, RETURN or OPEN.
SELECT a.name                                                   AS agency,
       COUNT(*)                                                 AS parcels,
       ROUND(100.0 * SUM(o.outcome = 'DELIVERED') / COUNT(*), 1) AS delivery_rate_pct,
       ROUND(100.0 * SUM(o.outcome = 'RETURN') / COUNT(*), 1)    AS return_rate_pct,
       SUM(o.outcome = 'OPEN')                                  AS still_open
FROM v_parcel_outcomes o
JOIN agencies a ON a.id = o.agency_id
WHERE o.intake_date >= date((SELECT MAX(intake_date) FROM v_parcel_outcomes), '-29 days')
GROUP BY a.name
ORDER BY return_rate_pct DESC;

-- 2. Couriers ranked by return rate (at least 20 finalised parcels), with a RANK() window.
SELECT c.display_name AS courier,
       COUNT(*)       AS finalised,
       ROUND(100.0 * SUM(o.outcome = 'RETURN') / COUNT(*), 1) AS return_rate_pct,
       RANK() OVER (ORDER BY 1.0 * SUM(o.outcome = 'RETURN') / COUNT(*) DESC) AS rank
FROM v_parcel_outcomes o
JOIN couriers c ON c.id = o.courier_id
WHERE o.outcome <> 'OPEN'
GROUP BY c.id
HAVING COUNT(*) >= 20
ORDER BY rank
LIMIT 10;

-- 3. Seven-day rolling return rate of one courier (view v_courier_daily, window over days).
SELECT day, volume_7d, returns_7d, ROUND(100.0 * returns_7d / volume_7d, 1) AS return_rate_7d_pct
FROM v_courier_daily
WHERE courier_id = 1 AND volume_7d > 0
ORDER BY day DESC
LIMIT 7;

-- 4. Cash gaps: closed runs where the cash handed over differs from the cash expected.
SELECT r.run_date, c.display_name AS courier,
       r.expected_cash_cents / 100.0 AS expected_mad,
       r.declared_cash_cents / 100.0 AS declared_mad,
       r.cash_gap_cents / 100.0      AS gap_mad
FROM delivery_runs r
JOIN couriers c ON c.id = r.courier_id
WHERE r.status = 'CLOSED' AND r.cash_gap_cents <> 0
ORDER BY r.run_date DESC
LIMIT 10;

-- 5. Full status history of the most recent returned parcel.
SELECT p.tracking_code, h.changed_at, h.from_status, h.to_status, h.reason, h.note
FROM parcel_status_history h
JOIN parcels p ON p.id = h.parcel_id
WHERE p.id = (SELECT id FROM parcels WHERE status = 'RETURNED' ORDER BY returned_at DESC LIMIT 1)
ORDER BY h.changed_at, h.id;

-- 6. Claims without a first answer after the 48-hour commitment.
SELECT cl.id, p.tracking_code, cl.type, cl.opened_at, cl.response_due_at
FROM claims cl
JOIN parcels p ON p.id = cl.parcel_id
WHERE cl.first_response_at IS NULL
  AND cl.status IN ('OPEN', 'IN_PROGRESS')
  AND cl.response_due_at < (SELECT MAX(changed_at) FROM parcel_status_history)
ORDER BY cl.response_due_at;

-- 7. Return reasons by product category (share of each reason among returns).
SELECT cat.label AS category, p.return_reason, COUNT(*) AS returns,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY cat.code), 1) AS share_pct
FROM parcels p
JOIN categories cat ON cat.code = p.category_code
WHERE p.status IN ('RETURNING', 'RETURNED')
GROUP BY cat.code, p.return_reason
ORDER BY cat.label, returns DESC;
