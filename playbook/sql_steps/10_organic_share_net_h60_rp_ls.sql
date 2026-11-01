-- Step 10 — Net organic share at horizon 60, per goal population
-- RealPrize + LoneStar. Population / scope / bucket match Combined freeze v5.
-- One SELECT. Knobs are in the params CTE (no DECLARE / no script).
--
-- What this returns: one row per brand × goal population.
-- organic_share_used is the haircut that population's horizon-60 goal would store
-- if the dollars were net deposits instead of gross.
--
-- Share inside a scope:
--   organic net / (organic net + acquired net)
-- Cohorts: 35 cost_dates mature for day 60.
--   cost_date from as_of - 94 days through as_of - 60 days.
--   With as_of = 2026-10-02 that is 2026-06-30 through 2026-08-03.
-- Day 60 dollars: dsi 0 through 59 (deposit calendar_date - cost_date).
-- Dollars: `real-marketing-512110.marketing_analytics.fct_marketing_user_daily`.net_deposit.
--   = deposit_amount_ex_fee - paid withdraw - chargeback.
--   Negative days stay in. This is not gross deposit_amount, and not NGR.
-- Organic-stage winsor is 0%, so there is no cap.
--
-- Which population receives which scope (v5):
--   Web and Affiliate → non_app (same number)
--   RealPrize App → app
--   LoneStar App → forced 0 (organic haircut off)
--   Blended → forced 0
--
-- One row per user: classified like the v5 notebook, then the earliest
-- cost_date inside the window if an id still has two rows. This window has none.
-- TikTok dropped (RP 4313, LS 4866 / 7127). id > 0.
--
-- as_of is pinned to the v5 notebook (2026-10-02), not today minus 2.
-- Change the four values in params to move the window.

WITH params AS (
  SELECT
    DATE '2026-10-02' AS as_of,
    60 AS horizon,
    35 AS lookback,
    DATE '2026-08-05' AS app_floor
),

bounds AS (
  SELECT
    as_of,
    horizon,
    lookback,
    app_floor,
    DATE_SUB(as_of, INTERVAL horizon DAY) AS cohort_end,
    DATE_SUB(as_of, INTERVAL horizon + lookback - 1 DAY) AS cohort_start
  FROM params
),

rp_base AS (
  SELECT
    CAST(id AS STRING) AS user_id,
    affid,
    channel_type,
    marketing_population,
    DATE(MIN(cost_date)) AS cost_date
  FROM `real-marketing-512110.marketing_analytics.realprize_cost_per_user`
  CROSS JOIN bounds
  WHERE cost_date <= cohort_end
    AND affid != 4313
    AND id > 0
  GROUP BY id, affid, channel_type, marketing_population
),

rp_classified AS (
  SELECT
    'realprize' AS brand,
    'RP' AS fact_brand,
    user_id,
    CASE
      WHEN affid = 2290 THEN 'Organic'
      WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
      WHEN marketing_population = 'WEB' THEN 'Web'
      WHEN channel_type = 'app_affiliate' THEN 'Affiliate'
      WHEN marketing_population = 'APP' THEN 'App'
      WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
      ELSE 'Affiliate'
    END AS population,
    CASE
      WHEN channel_type = 'app_affiliate' THEN 'non_app'
      WHEN marketing_population = 'APP' THEN 'app'
      ELSE 'non_app'
    END AS scope,
    CASE
      WHEN channel_type = 'app_affiliate' THEN 'acquired'
      WHEN marketing_population = 'APP' AND channel_type = 'app_organic' THEN 'organic'
      WHEN marketing_population = 'APP' THEN 'acquired'
      WHEN affid = 2290 THEN 'organic'
      WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'organic'
      ELSE 'acquired'
    END AS bucket,
    cost_date
  FROM rp_base
  CROSS JOIN bounds
  WHERE cost_date BETWEEN cohort_start AND cohort_end
),

ls_base AS (
  SELECT
    CAST(id AS STRING) AS user_id,
    affid,
    channel_type,
    marketing_population,
    DATE(MIN(cost_date)) AS cost_date
  FROM `real-marketing-512110.marketing_analytics.lonestar_cost_per_user`
  CROSS JOIN bounds
  WHERE cost_date <= cohort_end
    AND affid NOT IN (4866, 7127)
    AND id > 0
  GROUP BY id, affid, channel_type, marketing_population
),

ls_classified AS (
  SELECT
    'lonestar' AS brand,
    'LS' AS fact_brand,
    user_id,
    CASE
      WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
      WHEN marketing_population = 'WEB' THEN 'Web'
      WHEN marketing_population = 'APP' AND cost_date >= app_floor THEN 'App'
      WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
      ELSE 'Affiliate'
    END AS population,
    CASE
      WHEN marketing_population = 'APP' AND cost_date >= app_floor THEN 'app'
      ELSE 'non_app'
    END AS scope,
    CASE
      WHEN marketing_population = 'APP'
        AND cost_date >= app_floor
        AND channel_type = 'app_organic' THEN 'organic'
      WHEN marketing_population = 'APP' AND cost_date >= app_floor THEN 'acquired'
      WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'organic'
      ELSE 'acquired'
    END AS bucket,
    cost_date
  FROM ls_base
  CROSS JOIN bounds
  WHERE cost_date BETWEEN cohort_start AND cohort_end
),

classified AS (
  SELECT * FROM rp_classified
  UNION ALL
  SELECT * FROM ls_classified
),

users AS (
  SELECT * EXCEPT (rn)
  FROM (
    SELECT
      *,
      ROW_NUMBER() OVER (
        PARTITION BY brand, user_id
        ORDER BY cost_date, population, scope, bucket
      ) AS rn
    FROM classified
  )
  WHERE rn = 1
),

fact AS (
  SELECT
    f.brand,
    f.user_id,
    f.calendar_date,
    f.net_deposit
  FROM `real-marketing-512110.marketing_analytics.fct_marketing_user_daily` AS f
  CROSS JOIN bounds
  WHERE f.brand IN ('RP', 'LS')
    AND f.calendar_date BETWEEN cohort_start AND DATE_ADD(cohort_end, INTERVAL horizon - 1 DAY)
),

per_user AS (
  SELECT
    u.brand,
    u.scope,
    u.bucket,
    u.user_id,
    SUM(f.net_deposit) AS net_dep
  FROM users u
  CROSS JOIN bounds
  LEFT JOIN fact f
    ON f.brand = u.fact_brand
    AND f.user_id = u.user_id
    AND DATE_DIFF(f.calendar_date, u.cost_date, DAY) BETWEEN 0 AND horizon - 1
  GROUP BY 1, 2, 3, 4
),

by_bucket AS (
  SELECT
    brand,
    scope,
    bucket,
    COUNT(*) AS users,
    SUM(IFNULL(net_dep, 0)) AS net_dep
  FROM per_user
  GROUP BY 1, 2, 3
),

scope_pool AS (
  SELECT
    brand,
    scope,
    SUM(IF(bucket = 'organic', users, 0)) AS organic_users,
    SUM(IF(bucket = 'acquired', users, 0)) AS acquired_users,
    SUM(IF(bucket = 'organic', net_dep, 0)) AS organic_net,
    SUM(IF(bucket = 'acquired', net_dep, 0)) AS acquired_net
  FROM by_bucket
  GROUP BY 1, 2
),

-- The row each goal population stores. force_zero is the v5 haircut rule.
goal_population AS (
  SELECT 'realprize' AS brand, 'Web' AS population, 'non_app' AS scope_used, FALSE AS force_zero, 1 AS sort_pop
  UNION ALL SELECT 'realprize', 'Affiliate', 'non_app', FALSE, 2
  UNION ALL SELECT 'realprize', 'App', 'app', FALSE, 3
  UNION ALL SELECT 'realprize', 'Blended', CAST(NULL AS STRING), TRUE, 4
  UNION ALL SELECT 'lonestar', 'Web', 'non_app', FALSE, 1
  UNION ALL SELECT 'lonestar', 'Affiliate', 'non_app', FALSE, 2
  UNION ALL SELECT 'lonestar', 'App', 'app', TRUE, 3
  UNION ALL SELECT 'lonestar', 'Blended', CAST(NULL AS STRING), TRUE, 4
)

SELECT
  b.cohort_start,
  b.cohort_end,
  g.brand,
  g.population,
  g.scope_used,
  p.organic_users,
  p.acquired_users,
  ROUND(p.organic_net, 2) AS organic_net,
  ROUND(p.acquired_net, 2) AS acquired_net,
  ROUND(p.organic_net + p.acquired_net, 2) AS total_net,
  ROUND(SAFE_DIVIDE(p.organic_net, p.organic_net + p.acquired_net), 4) AS pool_share,
  IF(
    g.force_zero,
    0.0,
    ROUND(SAFE_DIVIDE(p.organic_net, p.organic_net + p.acquired_net), 4)
  ) AS organic_share_used
FROM goal_population g
CROSS JOIN bounds b
LEFT JOIN scope_pool p
  ON p.brand = g.brand
  AND p.scope = g.scope_used
ORDER BY g.brand DESC, g.sort_pop;
