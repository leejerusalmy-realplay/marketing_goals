
WITH app_cost_rows AS (
  SELECT id, cost_date
  FROM `real-marketing-512110.marketing_analytics.realprize_cost_per_user`
  WHERE id > 0
    AND affid != 4313
    AND ((cost_date BETWEEN DATE '2026-07-09' AND DATE '2026-08-12') OR (cost_date BETWEEN DATE '2026-08-22' AND DATE '2026-09-25'))
    AND channel_type != 'app_affiliate'
    AND marketing_population = 'APP'
)
SELECT COUNT(*) AS duplicate_id_days
FROM (
  SELECT id, cost_date
  FROM app_cost_rows
  GROUP BY id, cost_date
  HAVING COUNT(*) > 1
)
