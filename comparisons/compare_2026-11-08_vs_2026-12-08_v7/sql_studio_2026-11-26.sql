
WITH days AS (
  SELECT DATE '2026-11-26' AS activity_date, 'holiday' AS period
  UNION ALL
  SELECT DATE '2026-11-19', 'prior_week'
),
active AS (
  SELECT IF(brand = 'RP', 'realprize', 'lonestar') AS brand, calendar_date AS activity_date, user_id
  FROM `real-marketing-512110.marketing_analytics.fct_marketing_user_daily`
  WHERE brand IN ('RP', 'LS')
    AND is_active = 1
    AND calendar_date IN (DATE '2026-11-26', DATE '2026-11-19')
),
dau AS (
  SELECT l.brand, d.period, COUNT(DISTINCT l.user_id) AS dau
  FROM active l
  JOIN days d USING (activity_date)
  GROUP BY 1, 2
),
deps AS (
  SELECT 'realprize' AS brand, deposit_date, user_id AS player_id, deposit_amount AS revenue
  FROM `real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing`
  WHERE deposit_date IN (DATE '2026-11-26', DATE '2026-11-19')
  UNION ALL
  SELECT 'lonestar', deposit_date, user_id, deposit_amount
  FROM `real-marketing-512110.marketing_analytics.stg_lonestar_casino_deposits_marketing`
  WHERE deposit_date IN (DATE '2026-11-26', DATE '2026-11-19')
),
dep AS (
  SELECT deps.brand, w.period,
    COUNT(*) AS deposit_txns,
    COUNT(DISTINCT deps.player_id) AS depositors,
    SUM(deps.revenue) AS revenue,
    COUNTIF(deps.revenue <= 20) AS low_value_txns
  FROM deps
  JOIN days w ON deps.deposit_date = w.activity_date
  GROUP BY 1, 2
)
SELECT dep.brand, dep.period, dau.dau, dep.depositors, dep.deposit_txns, dep.revenue,
  SAFE_DIVIDE(dep.revenue, dep.depositors) AS arppu,
  SAFE_DIVIDE(dep.revenue, dep.deposit_txns) AS aov,
  SAFE_DIVIDE(dep.depositors, dau.dau) AS depositor_rate,
  SAFE_DIVIDE(dep.deposit_txns, dep.depositors) AS txns_per_depositor,
  SAFE_DIVIDE(dep.low_value_txns, dep.deposit_txns) AS low_value_txn_share
FROM dep
JOIN dau USING (brand, period)
