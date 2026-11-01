-- Step 02b — RealPrize: sanity summary of dsi / deposits (cheap)
-- What this proves: deposits join, dsi >= 0 filter, and /100 conversion look sane at aggregate level.
-- Window: cost_date last 45 days; dsi 0–29 only.

WITH users AS (
  SELECT
    id AS user_id,
    DATE(MIN(cost_date)) AS cost_date,
    CASE
      WHEN ANY_VALUE(affid) = 2290 THEN 'Organic'
      WHEN ANY_VALUE(marketing_population) IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
      WHEN ANY_VALUE(marketing_population) = 'WEB' THEN 'Web'
      WHEN ANY_VALUE(channel_type) = 'app_affiliate' THEN 'Affiliate'
      WHEN ANY_VALUE(marketing_population) = 'APP' THEN 'App'
      WHEN ANY_VALUE(marketing_population) IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
      ELSE 'Affiliate'
    END AS population
  FROM `real-marketing-512110.marketing_analytics.realprize_cost_per_user`
  WHERE cost_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 45 DAY)
    AND affid != 4313
    AND id > 0
  GROUP BY id
),

deposits AS (
  SELECT
    user_id,
    deposit_date,
    SUM(deposit_amount) AS amount
  FROM `real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED'
    AND deposit_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 45 DAY)
  GROUP BY 1, 2
),

joined AS (
  SELECT
    u.population,
    u.user_id,
    DATE_DIFF(d.deposit_date, u.cost_date, DAY) AS dsi,
    d.amount
  FROM users u
  INNER JOIN deposits d
    ON d.user_id = u.user_id
)

SELECT
  population,
  COUNT(DISTINCT user_id) AS users_with_any_deposit_row,
  COUNT(DISTINCT IF(dsi BETWEEN 0 AND 29, user_id, NULL)) AS users_with_deposit_dsi_0_29,
  COUNTIF(dsi < 0) AS deposit_rows_before_cost_date,  -- excluded later; should be small
  ROUND(SUM(IF(dsi BETWEEN 0 AND 29, amount, 0)), 2) AS revenue_dsi_0_29_usd,
  ROUND(AVG(IF(dsi BETWEEN 0 AND 29, amount, NULL)), 2) AS avg_daily_deposit_usd
FROM joined
GROUP BY population
ORDER BY population;
