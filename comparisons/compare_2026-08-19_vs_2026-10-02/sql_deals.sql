
WITH hist AS (
  SELECT 'realprize' AS brand, affId, cpa, cpl, revshare, cpa_base, unqual_days, date,
    purchase_url, reg_url, lead_url, ftd_url
  FROM `real-marketing-512110.marketing_analytics.stg_realprize_aff_deal_history_marketing`
  UNION ALL
  SELECT 'lonestar', affId, cpa, cpl, revshare, cpa_base, unqual_days, date,
    purchase_url, reg_url, lead_url, ftd_url
  FROM `real-marketing-512110.marketing_analytics.stg_lonestar_aff_deal_history_marketing`
),
picked AS (
  SELECT *,
    IF(date <= DATETIME '2026-08-19 23:59:59', 1, 0) AS in_before,
    IF(date <= DATETIME '2026-10-02 23:59:59', 1, 0) AS in_after
  FROM hist
),
before_deal AS (
  SELECT * EXCEPT(in_before, in_after)
  FROM picked
  WHERE in_before = 1
  QUALIFY ROW_NUMBER() OVER (PARTITION BY brand, affId ORDER BY date DESC) = 1
),
after_deal AS (
  SELECT * EXCEPT(in_before, in_after)
  FROM picked
  WHERE in_after = 1
  QUALIFY ROW_NUMBER() OVER (PARTITION BY brand, affId ORDER BY date DESC) = 1
)
SELECT
  b.brand,
  b.affId AS affid,
  b.cpa AS cpa_before, a.cpa AS cpa_after,
  b.cpa_base AS cpa_base_before, a.cpa_base AS cpa_base_after,
  b.revshare AS revshare_before, a.revshare AS revshare_after,
  b.unqual_days AS unqual_days_before, a.unqual_days AS unqual_days_after,
  b.date AS deal_date_before, a.date AS deal_date_after,
  a.ftd_url, a.lead_url, a.cpl AS cpl_after
FROM before_deal b
JOIN after_deal a USING (brand, affId)
WHERE b.cpa != a.cpa
   OR b.cpa_base != a.cpa_base
   OR b.revshare != a.revshare
   OR IFNULL(b.unqual_days, -1) != IFNULL(a.unqual_days, -1)
