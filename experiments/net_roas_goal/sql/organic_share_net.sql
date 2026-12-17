-- Net organic share at each goal horizon.
-- Florida Facebook and Snapchat users are excluded, as in goals calc v7.
-- as_of is pinned to 2026-10-02. One SELECT. No DECLARE.
--
-- Same user rules and same fact table as patch_net_ratio.sql.
-- One row per brand x scope x horizon x bucket.
-- Window: 35 cost dates mature for that horizon.
--   cohort_end   = as_of - horizon
--   cohort_start = as_of - (horizon + 34)
-- Dollars: dsi 0 through horizon-1.
--   net_deposit sums every day, including negatives.
--   gross_deposit sums deposit_amount > 0, so the file can be checked
--   against the gross organic share. The goal haircut uses the net share.
--
-- The RealPrize pin (horizons above 120 reuse day 120) is applied in
-- build_net_goals.py, not here. This file is the measured share.

WITH params AS (
  SELECT
    DATE '2026-10-02' AS as_of,
    35 AS lookback,
    DATE '2026-08-05' AS app_floor
),

horizons AS (
  SELECT horizon
  FROM UNNEST([7, 30, 60, 90, 120, 150, 180, 210, 240, 270, 365]) AS horizon
),

horizon_bounds AS (
  SELECT
    h.horizon AS goal_horizon,
    DATE_SUB(params.as_of, INTERVAL h.horizon DAY) AS cohort_end,
    DATE_SUB(
      params.as_of,
      INTERVAL h.horizon + params.lookback - 1 DAY
    ) AS cohort_start
  FROM horizons AS h
  CROSS JOIN params
),

limits AS (
  SELECT
    MIN(cohort_start) AS first_cohort,
    MAX(cohort_end) AS last_cohort,
    DATE_SUB(MAX(params.as_of), INTERVAL 1 DAY) AS last_fact_date,
    ANY_VALUE(params.app_floor) AS app_floor
  FROM horizon_bounds
  CROSS JOIN params
),

rp_base AS (
  SELECT
    CAST(id AS STRING) AS user_id,
    affid,
    channel_type,
    marketing_population,
    DATE(MIN(cost_date)) AS cost_date
  FROM `real-marketing-512110.marketing_analytics.realprize_cost_per_user`
  CROSS JOIN limits
  WHERE cost_date <= last_cohort
    AND affid != 4313
    AND id > 0
    AND NOT (IFNULL(state, '') = 'FL' AND IFNULL(LOWER(channel), '') IN ('facebook ads', 'facebook web', 'facebook s2s', 'snapchat web', 'snapchat web test', 'snapchat_int'))
  GROUP BY id, affid, channel_type, marketing_population
),

ls_base AS (
  SELECT
    CAST(id AS STRING) AS user_id,
    affid,
    channel_type,
    marketing_population,
    DATE(MIN(cost_date)) AS cost_date
  FROM `real-marketing-512110.marketing_analytics.lonestar_cost_per_user`
  CROSS JOIN limits
  WHERE cost_date <= last_cohort
    AND affid NOT IN (4866, 7127)
    AND id > 0
    AND NOT (IFNULL(state, '') = 'FL' AND IFNULL(LOWER(channel), '') IN ('facebook ads', 'facebook web', 'facebook s2s', 'snapchat web', 'snapchat web test', 'snapchat_int'))
  GROUP BY id, affid, channel_type, marketing_population
),

classified AS (
  SELECT * EXCEPT (rn)
  FROM (
    SELECT
      'realprize' AS brand,
      'RP' AS fact_brand,
      user_id,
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
      cost_date,
      ROW_NUMBER() OVER (
        PARTITION BY user_id
        ORDER BY cost_date, channel_type, marketing_population
      ) AS rn
    FROM rp_base
  )
  WHERE rn = 1

  UNION ALL

  SELECT * EXCEPT (rn)
  FROM (
    SELECT
      'lonestar' AS brand,
      'LS' AS fact_brand,
      user_id,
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
      cost_date,
      ROW_NUMBER() OVER (
        PARTITION BY user_id
        ORDER BY cost_date, channel_type, marketing_population
      ) AS rn
    FROM ls_base
    CROSS JOIN limits
  )
  WHERE rn = 1
),

users AS (
  SELECT *
  FROM classified
  CROSS JOIN limits
  WHERE cost_date BETWEEN first_cohort AND last_cohort
),

fact AS (
  SELECT
    brand,
    user_id,
    calendar_date,
    deposit_amount,
    net_deposit
  FROM `real-marketing-512110.marketing_analytics.fct_marketing_user_daily`
  CROSS JOIN limits
  WHERE brand IN ('RP', 'LS')
    AND calendar_date BETWEEN first_cohort AND last_fact_date
),

per_user AS (
  SELECT
    u.brand,
    u.scope,
    b.goal_horizon,
    b.cohort_start,
    b.cohort_end,
    u.bucket,
    u.user_id,
    SUM(IF(f.deposit_amount > 0, f.deposit_amount, 0)) AS gross_deposit,
    SUM(f.net_deposit) AS net_deposit
  FROM users AS u
  INNER JOIN horizon_bounds AS b
    ON u.cost_date BETWEEN b.cohort_start AND b.cohort_end
  LEFT JOIN fact AS f
    ON f.brand = u.fact_brand
    AND f.user_id = u.user_id
    AND DATE_DIFF(f.calendar_date, u.cost_date, DAY) BETWEEN 0 AND b.goal_horizon - 1
  GROUP BY 1, 2, 3, 4, 5, 6, 7
)

SELECT
  brand,
  scope,
  goal_horizon,
  cohort_start,
  cohort_end,
  bucket,
  COUNT(*) AS n_users,
  ROUND(SUM(gross_deposit), 2) AS gross_deposit,
  ROUND(SUM(IFNULL(net_deposit, 0)), 2) AS net_deposit
FROM per_user
GROUP BY 1, 2, 3, 4, 5, 6
ORDER BY brand, scope, goal_horizon, bucket;
