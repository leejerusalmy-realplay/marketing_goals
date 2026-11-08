
WITH windows AS (
  SELECT * FROM UNNEST([
    STRUCT('realprize' AS brand, 'Web' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'App' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'Affiliate' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'Blended' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Web' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'App' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Affiliate' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Blended' AS population, 'before' AS window_name, DATE '2026-07-09' AS cohort_start, DATE '2026-08-12' AS cohort_end),
    STRUCT('realprize' AS brand, 'Web' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'App' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'Affiliate' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('realprize' AS brand, 'Blended' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Web' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'App' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Affiliate' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end),
    STRUCT('lonestar' AS brand, 'Blended' AS population, 'after' AS window_name, DATE '2026-08-22' AS cohort_start, DATE '2026-09-25' AS cohort_end)
  ])
),
rp_cost_rows AS (
  SELECT 'realprize' AS brand, id, affid, cost_date, IFNULL(spend, 0) AS spend,
    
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
  SELECT 'lonestar' AS brand, id, affid, cost_date, IFNULL(spend, 0) AS spend,
    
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
cost_rows AS (SELECT * FROM rp_cost_rows UNION ALL SELECT * FROM ls_cost_rows)
SELECT r.brand, w.population, w.window_name, r.affid,
  SUM(r.spend) AS spend,
  COUNT(DISTINCT IF(r.id > 0, r.id, NULL)) AS users
FROM cost_rows r
JOIN windows w
  ON r.brand = w.brand AND r.population = w.population
 AND r.cost_date BETWEEN w.cohort_start AND w.cohort_end
GROUP BY 1, 2, 3, 4
