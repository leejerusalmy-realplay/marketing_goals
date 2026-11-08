
WITH windows AS (
  SELECT * FROM UNNEST([
    STRUCT('realprize' AS brand, 'Web' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'App' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'Affiliate' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'PPC' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'Organic' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Web' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'App' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Affiliate' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'PPC' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Organic' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'Web' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'App' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'Affiliate' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'PPC' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'Organic' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Web' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'App' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Affiliate' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'PPC' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Organic' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end)
  ])
),
rp_cost_rows AS (
  SELECT
    'realprize' AS brand, id, cost_date, IFNULL(spend, 0) AS spend,
    
CASE
  WHEN affid = 2290 THEN 'Organic'
  WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
  WHEN marketing_population = 'WEB' THEN 'Web'
  WHEN channel_type = 'app_affiliate' THEN 'Affiliate'
  WHEN marketing_population = 'APP' THEN 'App'
  WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
  ELSE 'Affiliate'
END
 AS population
  FROM `real-marketing-512110.marketing_analytics.realprize_cost_per_user`
  WHERE affid != 4313
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'realprize')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'realprize')
),
ls_cost_rows AS (
  SELECT
    'lonestar' AS brand, id, cost_date, IFNULL(spend, 0) AS spend,
    
CASE
  WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
  WHEN marketing_population = 'WEB' THEN 'Web'
  WHEN marketing_population = 'APP' AND cost_date >= DATE '2026-08-05' THEN 'App'
  WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
  ELSE 'Affiliate'
END
 AS population
  FROM `real-marketing-512110.marketing_analytics.lonestar_cost_per_user`
  WHERE affid NOT IN (4866, 7127)
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'lonestar')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'lonestar')
),
cost_rows AS (SELECT * FROM rp_cost_rows UNION ALL SELECT * FROM ls_cost_rows),
tagged AS (
  SELECT r.*, w.window_name
  FROM cost_rows r
  JOIN windows w
    ON r.brand = w.brand AND r.population = w.population
   AND r.cost_date BETWEEN w.cohort_start AND w.cohort_end
),
spend AS (
  SELECT brand, population, window_name,
    SUM(spend) AS spend,
    COUNT(DISTINCT IF(id > 0, id, NULL)) AS users
  FROM tagged
  GROUP BY 1, 2, 3
),
clocks AS (
  SELECT brand, population, window_name, id, MIN(cost_date) AS cost_date
  FROM tagged
  WHERE id > 0
  GROUP BY 1, 2, 3, 4
),
deposits AS (
  SELECT 'realprize' AS brand, user_id, deposit_date, deposit_amount
  FROM `real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED' AND deposit_amount > 0
  UNION ALL
  SELECT 'lonestar', user_id, deposit_date, deposit_amount
  FROM `real-marketing-512110.marketing_analytics.stg_lonestar_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED' AND deposit_amount > 0
),
d7 AS (
  SELECT c.brand, c.population, c.window_name,
    SUM(d.deposit_amount) AS d7_revenue,
    COUNT(DISTINCT d.user_id) AS d7_payers
  FROM clocks c
  LEFT JOIN deposits d
    ON d.brand = c.brand
   AND d.user_id = c.id
   AND d.deposit_date BETWEEN c.cost_date AND DATE_ADD(c.cost_date, INTERVAL 6 DAY)
  GROUP BY 1, 2, 3
)
SELECT
  s.brand, s.population, s.window_name, s.spend, s.users,
  SAFE_DIVIDE(s.spend, s.users) AS cpa,
  d.d7_revenue, d.d7_payers,
  SAFE_DIVIDE(d.d7_revenue, s.users) AS d7_arpu,
  SAFE_DIVIDE(d.d7_payers, s.users) AS d7_payer_rate,
  SAFE_DIVIDE(d.d7_revenue, d.d7_payers) AS d7_ticket
FROM spend s
LEFT JOIN d7 d USING (brand, population, window_name)
