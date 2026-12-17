-- BI load for one new goals morning.
-- Schedule this immediately after marketing_goals_combined_cv_summary
-- and marketing_goals_combined_arpu_curve, in the same chain.
--
-- It inserts only the latest as_of_date, and only when that date is
-- missing from mart_marketing_goal_arpu_drill. A date already loaded is
-- left unchanged, so a later run cannot pick up retroactive deposits.
-- 2026-08-19, 2026-10-02, and 2026-11-08 are already loaded. The first
-- run of this script leaves them alone. The next goals as_of_date is
-- the first one it will insert.
--
-- Drills: population, channel_type, channel, media_source.
-- Days 1 and 7 of drill = 'population' must match the curve within
-- two cents, for both brands and Web, App, Affiliate, and Blended.
-- A miss rolls the insert back.
-- Do not run curve.sql. Do not CREATE OR REPLACE this table.
-- LoneStar App stops at the last measured patch.
-- Florida Facebook and Snapchat users are excluded, as in goals calc v7.
-- 2026-12-08 was loaded on the v6 run. After the v7 rerun of 2026-12-08,
-- delete that date from the drill first, or this script leaves it unchanged.

DECLARE target_as_of DATE DEFAULT (
  SELECT as_of_date
  FROM `real-marketing-512110.marketing_analytics.marketing_goals_combined_cv_summary`
  QUALIFY ROW_NUMBER() OVER (ORDER BY loaded_at DESC) = 1
);

IF (
  SELECT COUNT(*)
  FROM `real-marketing-512110.marketing_analytics.mart_marketing_goal_arpu_drill`
  WHERE as_of_date = target_as_of
) > 0 THEN
  SELECT
    target_as_of AS as_of_date,
    'already loaded; left unchanged' AS result;
ELSE
  BEGIN
    BEGIN TRANSACTION;

    INSERT INTO `real-marketing-512110.marketing_analytics.mart_marketing_goal_arpu_drill` (
      as_of_date,
      brand,
      population,
      drill,
      drill_value,
      day,
      effective_patch,
      arpu_nominal,
      growth_step,
      n_users,
      sum_cum,
      is_extrapolated,
      cv_summary_loaded_at
    )
    WITH as_of_list AS (
      SELECT target_as_of AS as_of_date
    ),

    patch_window AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        CAST(SPLIT(patch, '->')[OFFSET(0)] AS INT64) AS start_day,
        CAST(SPLIT(patch, '->')[OFFSET(1)] AS INT64) AS end_day,
        cohort_start,
        cohort_end,
        IFNULL(pct_used, 0) AS pct_used,
        removed_dates
      FROM `real-marketing-512110.marketing_analytics.marketing_goals_combined_cv_summary`
      WHERE as_of_date IN (SELECT as_of_date FROM as_of_list)
      QUALIFY ROW_NUMBER() OVER (
        PARTITION BY as_of_date, brand, population, patch
        ORDER BY loaded_at DESC
      ) = 1
    ),

    removed AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        DATE(TRIM(day_text)) AS cost_date
      FROM patch_window,
      UNNEST(SPLIT(IFNULL(removed_dates, ''), ',')) AS day_text
      WHERE TRIM(day_text) != ''
    ),

    users_raw AS (
      SELECT
        'realprize' AS brand,
        id,
        affid,
        channel_type,
        channel,
        media_source,
        marketing_population,
        cost_date
      FROM `real-marketing-512110.marketing_analytics.realprize_cost_per_user`
      WHERE id > 0
        AND affid NOT IN (4313)
        AND NOT (IFNULL(state, '') = 'FL' AND IFNULL(LOWER(channel), '') IN ('facebook ads', 'facebook web', 'facebook s2s', 'snapchat web', 'snapchat web test', 'snapchat_int'))
        AND cost_date >= DATE '2025-07-10'

      UNION ALL

      SELECT
        'lonestar' AS brand,
        id,
        affid,
        channel_type,
        channel,
        media_source,
        marketing_population,
        cost_date
      FROM `real-marketing-512110.marketing_analytics.lonestar_cost_per_user`
      WHERE id > 0
        AND affid NOT IN (4866, 7127)
        AND NOT (IFNULL(state, '') = 'FL' AND IFNULL(LOWER(channel), '') IN ('facebook ads', 'facebook web', 'facebook s2s', 'snapchat web', 'snapchat web test', 'snapchat_int'))
        AND cost_date >= DATE '2025-07-10'
    ),

    users_base AS (
      SELECT
        as_of_date,
        brand,
        id,
        affid,
        channel_type,
        channel,
        media_source,
        marketing_population,
        cost_date
      FROM (
        SELECT
          a.as_of_date,
          u.brand,
          u.id,
          u.affid,
          u.channel_type,
          u.channel,
          u.media_source,
          u.marketing_population,
          u.cost_date,
          ROW_NUMBER() OVER (
            PARTITION BY a.as_of_date, u.brand, u.id, u.affid, u.channel_type, u.marketing_population
            ORDER BY u.cost_date, IFNULL(u.channel, ''), IFNULL(u.media_source, '')
          ) AS rn
        FROM users_raw u
        JOIN as_of_list a
          ON u.cost_date >= DATE_SUB(a.as_of_date, INTERVAL 405 DAY)
      )
      WHERE rn = 1
    ),

    mapped AS (
      SELECT
        as_of_date,
        brand,
        id,
        cost_date,
        IFNULL(NULLIF(channel_type, ''), '(blank)') AS channel_type,
        IFNULL(NULLIF(channel, ''), '(blank)') AS channel,
        IFNULL(NULLIF(media_source, ''), '(blank)') AS media_source,
        CASE
          WHEN brand = 'realprize' AND affid = 2290 THEN 'Organic'
          WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
          WHEN marketing_population = 'WEB' THEN 'Web'
          WHEN brand = 'realprize' AND channel_type = 'app_affiliate' THEN 'Affiliate'
          WHEN marketing_population = 'APP'
            AND (brand = 'realprize' OR cost_date >= DATE '2026-08-05') THEN 'App'
          WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
          ELSE 'Affiliate'
        END AS population
      FROM users_base
    ),

    user_population AS (
      SELECT
        as_of_date,
        brand,
        population,
        id,
        cost_date,
        channel_type,
        channel,
        media_source
      FROM (
        SELECT
          as_of_date,
          brand,
          population,
          id,
          cost_date,
          channel_type,
          channel,
          media_source,
          ROW_NUMBER() OVER (
            PARTITION BY as_of_date, brand, population, id
            ORDER BY cost_date, channel_type, channel, media_source
          ) AS rn
        FROM mapped
        WHERE population IN ('Web', 'App', 'Affiliate')
      )
      WHERE rn = 1

      UNION ALL

      SELECT
        as_of_date,
        brand,
        'Blended' AS population,
        id,
        cost_date,
        channel_type,
        channel,
        media_source
      FROM (
        SELECT
          as_of_date,
          brand,
          id,
          cost_date,
          channel_type,
          channel,
          media_source,
          ROW_NUMBER() OVER (
            PARTITION BY as_of_date, brand, id
            ORDER BY cost_date, channel_type, channel, media_source
          ) AS rn
        FROM mapped
      )
      WHERE rn = 1
    ),

    cohort AS (
      SELECT
        p.as_of_date,
        p.brand,
        p.population,
        p.patch,
        p.start_day,
        p.end_day,
        p.pct_used,
        u.id,
        u.cost_date,
        u.channel_type,
        u.channel,
        u.media_source
      FROM patch_window p
      JOIN user_population u
        ON u.as_of_date = p.as_of_date
       AND u.brand = p.brand
       AND u.population = p.population
       AND u.cost_date BETWEEN p.cohort_start AND p.cohort_end
      LEFT JOIN removed r
        ON r.as_of_date = p.as_of_date
       AND r.brand = p.brand
       AND r.population = p.population
       AND r.patch = p.patch
       AND r.cost_date = u.cost_date
      WHERE r.cost_date IS NULL
    ),

    deposits AS (
      SELECT 'realprize' AS brand, user_id, deposit_date, SUM(deposit_amount) AS amount
      FROM `real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing`
      WHERE deposit_date >= DATE '2025-07-10'
      GROUP BY 1, 2, 3

      UNION ALL

      SELECT 'lonestar' AS brand, user_id, deposit_date, SUM(deposit_amount) AS amount
      FROM `real-marketing-512110.marketing_analytics.stg_lonestar_casino_deposits_marketing`
      WHERE deposit_date >= DATE '2025-07-10'
      GROUP BY 1, 2, 3
    ),

    user_dsi AS (
      SELECT
        c.as_of_date,
        c.brand,
        c.population,
        c.patch,
        c.id,
        c.cost_date,
        DATE_DIFF(d.deposit_date, c.cost_date, DAY) AS dsi,
        d.amount
      FROM cohort c
      JOIN deposits d
        ON d.brand = c.brand
       AND d.user_id = c.id
       AND d.deposit_date BETWEEN c.cost_date AND DATE_ADD(c.cost_date, INTERVAL c.end_day - 1 DAY)
    ),

    cum_end AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        id,
        cost_date,
        SUM(amount) AS cum_e
      FROM user_dsi
      GROUP BY 1, 2, 3, 4, 5, 6
    ),

    -- PERCENTILE_CONT needs a literal. These are the percents the runs actually saved.
    caps AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        cost_date,
        ANY_VALUE(
          CASE pct_used
            WHEN 0.005 THEN p_005
            WHEN 0.01 THEN p_01
            WHEN 0.02 THEN p_02
            WHEN 0.03 THEN p_03
          END
        ) AS cap_e
      FROM (
        SELECT
          c.as_of_date,
          c.brand,
          c.population,
          c.patch,
          c.cost_date,
          c.pct_used,
          PERCENTILE_CONT(e.cum_e, 0.995) OVER w AS p_005,
          PERCENTILE_CONT(e.cum_e, 0.99) OVER w AS p_01,
          PERCENTILE_CONT(e.cum_e, 0.98) OVER w AS p_02,
          PERCENTILE_CONT(e.cum_e, 0.97) OVER w AS p_03
        FROM cohort c
        JOIN cum_end e
          ON e.as_of_date = c.as_of_date
         AND e.brand = c.brand
         AND e.population = c.population
         AND e.patch = c.patch
         AND e.id = c.id
         AND e.cost_date = c.cost_date
        WHERE c.pct_used > 0
          AND e.cum_e > 0
        WINDOW w AS (
          PARTITION BY c.as_of_date, c.brand, c.population, c.patch, c.cost_date
        )
      )
      GROUP BY 1, 2, 3, 4, 5
    ),

    patch_day AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        start_day,
        end_day,
        pct_used,
        id,
        cost_date,
        channel_type,
        channel,
        media_source,
        day
      FROM cohort,
      UNNEST(GENERATE_ARRAY(IF(start_day = 1, 1, start_day), end_day)) AS day
    ),

    user_day AS (
      SELECT
        p.as_of_date,
        p.brand,
        p.population,
        p.patch,
        p.start_day,
        p.day,
        p.id,
        p.channel_type,
        p.channel,
        p.media_source,
        LEAST(
          IFNULL(SUM(u.amount), 0),
          IF(p.pct_used > 0, IFNULL(cap.cap_e, 1e18), 1e18)
        ) AS cum
      FROM patch_day p
      LEFT JOIN user_dsi u
        ON u.as_of_date = p.as_of_date
       AND u.brand = p.brand
       AND u.population = p.population
       AND u.patch = p.patch
       AND u.id = p.id
       AND u.cost_date = p.cost_date
       AND u.dsi <= p.day - 1
      LEFT JOIN caps cap
        ON cap.as_of_date = p.as_of_date
       AND cap.brand = p.brand
       AND cap.population = p.population
       AND cap.patch = p.patch
       AND cap.cost_date = p.cost_date
      GROUP BY
        p.as_of_date, p.brand, p.population, p.patch, p.start_day, p.day,
        p.id, p.channel_type, p.channel, p.media_source, p.pct_used, cap.cap_e
    ),

    drill_user AS (
      SELECT as_of_date, brand, population, patch, start_day, day, 'population' AS drill, population AS drill_value, id, cum
      FROM user_day

      UNION ALL

      SELECT as_of_date, brand, population, patch, start_day, day, 'channel_type', channel_type, id, cum
      FROM user_day

      UNION ALL

      SELECT as_of_date, brand, population, patch, start_day, day, 'channel', channel, id, cum
      FROM user_day

      UNION ALL

      SELECT as_of_date, brand, population, patch, start_day, day, 'media_source', media_source, id, cum
      FROM user_day
    ),

    day_sums AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        start_day,
        day,
        drill,
        drill_value,
        SUM(cum) AS sum_cum,
        COUNT(*) AS n_users
      FROM drill_user
      GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
    ),

    steps AS (
      SELECT
        as_of_date,
        brand,
        population,
        patch,
        start_day,
        day,
        drill,
        drill_value,
        sum_cum,
        n_users,
        SAFE_DIVIDE(
          sum_cum,
          LAG(sum_cum) OVER (
            PARTITION BY as_of_date, brand, population, patch, drill, drill_value
            ORDER BY day
          )
        ) AS growth_step
      FROM day_sums
    ),

    curve_days AS (
      SELECT *
      FROM steps
      WHERE day = 1
         OR day > IF(start_day = 1, 1, start_day)
    ),

    stitched AS (
      SELECT
        as_of_date,
        brand,
        population,
        drill,
        drill_value,
        day,
        patch AS effective_patch,
        sum_cum,
        n_users,
        IF(day = 1, NULL, growth_step) AS growth_step,
        MAX(IF(day = 1, SAFE_DIVIDE(sum_cum, n_users), NULL)) OVER (
          PARTITION BY as_of_date, brand, population, drill, drill_value
        ) AS arpu_day_1,
        EXP(SUM(IF(day = 1 OR growth_step <= 0, NULL, LN(growth_step))) OVER (
          PARTITION BY as_of_date, brand, population, drill, drill_value
          ORDER BY day
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        )) AS growth_from_day_1
      FROM curve_days
    ),

    run_stamp AS (
      SELECT as_of_date, brand, loaded_at
      FROM `real-marketing-512110.marketing_analytics.marketing_goals_combined_cv_summary`
      QUALIFY ROW_NUMBER() OVER (
        PARTITION BY as_of_date, brand
        ORDER BY loaded_at DESC
      ) = 1
    )

    SELECT
      s.as_of_date,
      s.brand,
      s.population,
      s.drill,
      s.drill_value,
      s.day,
      s.effective_patch,
      IF(s.day = 1, s.arpu_day_1, s.arpu_day_1 * s.growth_from_day_1) AS arpu_nominal,
      s.growth_step,
      s.n_users,
      s.sum_cum,
      FALSE AS is_extrapolated,
      r.loaded_at AS cv_summary_loaded_at
    FROM stitched s
    JOIN run_stamp r
      ON r.as_of_date = s.as_of_date
     AND r.brand = s.brand
    WHERE s.day = 1 OR s.growth_step > 0

    ;

    ASSERT ((
      WITH latest_curve AS (
        SELECT as_of_date, brand, population, day, ARPU_nominal
        FROM `real-marketing-512110.marketing_analytics.marketing_goals_combined_arpu_curve`
        WHERE as_of_date = target_as_of
          AND day IN (1, 7)
          AND population IN ('Web', 'App', 'Affiliate', 'Blended')
        QUALIFY ROW_NUMBER() OVER (
          PARTITION BY as_of_date, brand, population, day
          ORDER BY loaded_at DESC
        ) = 1
      ),
      paired AS (
        SELECT
          c.ARPU_nominal AS curve_arpu,
          d.arpu_nominal AS drill_arpu
        FROM latest_curve c
        LEFT JOIN `real-marketing-512110.marketing_analytics.mart_marketing_goal_arpu_drill` d
          ON d.as_of_date = c.as_of_date
         AND d.brand = c.brand
         AND d.population = c.population
         AND d.day = c.day
         AND d.drill = 'population'
         AND d.drill_value = c.population
      )
      SELECT
        COUNT(*) = 16
        AND COUNTIF(
          drill_arpu IS NULL
          OR ABS(curve_arpu - drill_arpu) > 0.02
        ) = 0
      FROM paired
    )) AS 'Population days 1 and 7 do not match the curve. This load was rolled back.';

    COMMIT TRANSACTION;
  EXCEPTION WHEN ERROR THEN
    ROLLBACK TRANSACTION;
    RAISE USING MESSAGE = @@error.message;
  END;
END IF;
