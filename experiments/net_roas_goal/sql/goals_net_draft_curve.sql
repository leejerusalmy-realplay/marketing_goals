-- Monthly net-goal curves.
-- Live table, from 2026-11-11: real-marketing-512110.analysts_sandbox.goals_net_draft_curve
-- October (2026-10-02) and November (2026-11-08) are loaded.
-- marketing_analytics.goals_net_draft_curve is a view over the sandbox table.
-- Dashboard 666 reads that view. Do not drop it, and do not create the table
-- again in marketing_analytics.
-- One row per run_date x curve x brand x population x horizon x day.
-- A later load of the same run_date is kept beside the earlier one.
-- Looker keeps the later loaded_at.
-- Do not replace the table. A new month is an append.
--
-- The cost-date window matches Goals Simulation:
--   a run stays in force through the next run_date
--   the new run starts the next day
--   the first run covers every earlier cost date

CREATE TABLE `real-marketing-512110.marketing_analytics.goals_net_draft_curve` (
  run_date DATE NOT NULL,
  created_at TIMESTAMP NOT NULL,
  loaded_at TIMESTAMP NOT NULL,
  curve STRING NOT NULL,
  brand STRING NOT NULL,
  population STRING NOT NULL,
  goal_horizon INT64 NOT NULL,
  day INT64 NOT NULL,
  net_goal_ratio FLOAT64,
  is_extrapolated INT64 NOT NULL
)
PARTITION BY run_date;
