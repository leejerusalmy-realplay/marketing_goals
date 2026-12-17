-- Net / gross patch ratios for the net ROAS goal overlay.
-- Florida Facebook and Snapchat users are excluded, as in goals calc v7.
-- as_of is pinned to the 2026-10-02 goals export. One SELECT. No DECLARE.
--
-- Source tables live in real-marketing-512110.marketing_analytics.
-- oceanic-citadel analytics.fct_marketing_user_daily is not queryable.
-- The citadel cost_per_user view nulls channel_type. The marketing project
-- still has channel_type, and its fact net_deposit matched the day-60
-- totals already checked (RP non_app organic net 352,168.04, and the
-- other scope buckets to the cent).
--
-- One row per brand x goal population x patch.
-- Populations: Web, Affiliate, App, Blended.
-- Blended is every loaded user, including App. That is the notebook PART 2
-- user set. LoneStar App is only marketing_population = APP with
-- cost_date >= 2026-08-05.
--
-- Patch window: 35 cost dates mature for the patch end day.
--   cohort_end   = as_of - patch_end
--   cohort_start = as_of - (patch_end + 34)
-- Dollars at life day D: dsi 0 through D-1.
--   gross = sum of fact deposit_amount where deposit_amount > 0
--   net   = sum of fact net_deposit, negatives kept
-- Patch (1, 7) has no start day. gross_at_start and net_at_start are 0.
-- Later patches store the cumulative dollars at the patch start day and
-- at the patch end day, on that patch's own 35 cohorts.

WITH params AS (
  SELECT
    DATE '2026-10-02' AS as_of,
    35 AS lookback,
    DATE '2026-08-05' AS app_floor
),

patches AS (
  SELECT 1 AS patch_start, 7 AS patch_end
  UNION ALL SELECT 7, 14
  UNION ALL SELECT 14, 30
  UNION ALL SELECT 30, 60
  UNION ALL SELECT 60, 90
  UNION ALL SELECT 90, 120
  UNION ALL SELECT 120, 150
  UNION ALL SELECT 150, 180
  UNION ALL SELECT 180, 270
  UNION ALL SELECT 270, 365
),

patch_bounds AS (
  SELECT
    p.patch_start,
    p.patch_end,
    DATE_SUB(params.as_of, INTERVAL p.patch_end DAY) AS cohort_end,
    DATE_SUB(
      params.as_of,
      INTERVAL p.patch_end + params.lookback - 1 DAY
    ) AS cohort_start
  FROM patches AS p
  CROSS JOIN params
),

limits AS (
  SELECT
    MIN(cohort_start) AS first_cohort,
    MAX(cohort_end) AS last_cohort,
    DATE_SUB(MAX(params.as_of), INTERVAL 1 DAY) AS last_fact_date,
    ANY_VALUE(params.app_floor) AS app_floor
  FROM patch_bounds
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

populations AS (
  SELECT brand, fact_brand, user_id, population, cost_date
  FROM users
  WHERE population IN ('Web', 'Affiliate', 'App')

  UNION ALL

  SELECT brand, fact_brand, user_id, 'Blended' AS population, cost_date
  FROM users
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
    u.population,
    b.patch_start,
    b.patch_end,
    b.cohort_start,
    b.cohort_end,
    u.user_id,
    IFNULL(SUM(
      IF(
        DATE_DIFF(f.calendar_date, u.cost_date, DAY) BETWEEN 0 AND b.patch_start - 1
        AND f.deposit_amount > 0,
        f.deposit_amount,
        0
      )
    ), 0) AS gross_at_start,
    IFNULL(SUM(
      IF(
        DATE_DIFF(f.calendar_date, u.cost_date, DAY) BETWEEN 0 AND b.patch_start - 1,
        f.net_deposit,
        0
      )
    ), 0) AS net_at_start,
    IFNULL(SUM(
      IF(
        DATE_DIFF(f.calendar_date, u.cost_date, DAY) BETWEEN 0 AND b.patch_end - 1
        AND f.deposit_amount > 0,
        f.deposit_amount,
        0
      )
    ), 0) AS gross_at_end,
    IFNULL(SUM(
      IF(
        DATE_DIFF(f.calendar_date, u.cost_date, DAY) BETWEEN 0 AND b.patch_end - 1,
        f.net_deposit,
        0
      )
    ), 0) AS net_at_end
  FROM populations AS u
  INNER JOIN patch_bounds AS b
    ON u.cost_date BETWEEN b.cohort_start AND b.cohort_end
  LEFT JOIN fact AS f
    ON f.brand = u.fact_brand
    AND f.user_id = u.user_id
    AND f.calendar_date BETWEEN u.cost_date AND DATE_ADD(u.cost_date, INTERVAL b.patch_end - 1 DAY)
  GROUP BY 1, 2, 3, 4, 5, 6, 7
)

SELECT
  brand,
  population,
  patch_start,
  patch_end,
  cohort_start,
  cohort_end,
  COUNT(*) AS n_users,
  ROUND(SUM(gross_at_start), 2) AS gross_at_start,
  ROUND(SUM(net_at_start), 2) AS net_at_start,
  ROUND(SUM(gross_at_end), 2) AS gross_at_end,
  ROUND(SUM(net_at_end), 2) AS net_at_end
FROM per_user
GROUP BY 1, 2, 3, 4, 5, 6
ORDER BY brand, population, patch_end;
