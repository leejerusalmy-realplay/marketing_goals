
WITH days AS (
  SELECT DATE '2026-09-07' AS activity_date, 'holiday' AS period
  UNION ALL
  SELECT DATE '2026-08-31', 'prior_week'
),
rp_logins AS (
  SELECT 'realprize' AS brand, DATE(l.date) AS activity_date, l.userId AS user_id
  FROM `oceanic-citadel-454608-d2.realprize.casino_logins` l
  JOIN `oceanic-citadel-454608-d2.realprize.casino_users` u ON l.userId = u.id
  WHERE l.action = 'login'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(l.date) IN (DATE '2026-09-07', DATE '2026-08-31')
),
ls_logins AS (
  SELECT 'lonestar' AS brand, DATE(l.date) AS activity_date, l.userId AS user_id
  FROM `oceanic-citadel-454608-d2.lonestar.casino_logins` l
  JOIN `oceanic-citadel-454608-d2.lonestar.casino_users` u ON l.userId = u.id
  WHERE l.action = 'login'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(l.date) IN (DATE '2026-09-07', DATE '2026-08-31')
),
logins AS (SELECT * FROM rp_logins UNION ALL SELECT * FROM ls_logins),
dau AS (
  SELECT l.brand, d.period, COUNT(DISTINCT l.user_id) AS dau
  FROM logins l
  JOIN days d USING (activity_date)
  GROUP BY 1, 2
),
rp_dep AS (
  SELECT 'realprize' AS brand, DATE(dl.date) AS deposit_date, dl.playerId AS player_id, dl.amount / 100 AS revenue
  FROM `oceanic-citadel-454608-d2.realprize.casino_astropay_dmn` dl
  JOIN `oceanic-citadel-454608-d2.realprize.casino_users` u ON dl.playerId = u.id
  WHERE dl.Status = 'APPROVED'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(dl.date) IN (DATE '2026-09-07', DATE '2026-08-31')
),
ls_dep AS (
  SELECT 'lonestar' AS brand, DATE(dl.date) AS deposit_date, dl.playerId AS player_id, dl.amount / 100 AS revenue
  FROM `oceanic-citadel-454608-d2.lonestar.casino_astropay_dmn` dl
  JOIN `oceanic-citadel-454608-d2.lonestar.casino_users` u ON dl.playerId = u.id
  WHERE dl.Status = 'APPROVED'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(dl.date) IN (DATE '2026-09-07', DATE '2026-08-31')
),
deps AS (SELECT * FROM rp_dep UNION ALL SELECT * FROM ls_dep),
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
