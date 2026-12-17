# Net ROAS goal — experiment

*Lee Jerusalmy*

Overlay on the gross goals from `runs/2026-10-02_rp_ls_rp_app_affiliate_to_aff_123941`. The Colab was not re-run. Gross `raw_goal_ratio` stays as exported. This folder adds a net goal beside it.

## How a day is built

1. Patch 1→7: one ratio, cumulative net / cumulative gross, on the 35 cost dates mature for day 7. Each day in the patch is `raw_goal_ratio × that ratio`.
2. Later patch, from day S to day E: only the new money on the 35 cost dates mature for day E. Ratio = (net at E − net at S) / (gross at E − gross at S). The day is the net goal already stored at day S, plus `(raw(day) − raw(S)) × ratio`.
3. One haircut at the end: `× (1 − organic share on net)`. Web and Affiliate use `non_app`. RealPrize App uses `app`. Blended is 0. LoneStar App uses `app` from the 2026-12-08 v7 rerun on (it was 0 before).
4. RealPrize horizons above 120 reuse the day-120 net share, same pin as the gross goals. LoneStar App horizons above 60 reuse the day-60 net share (`LS_APP_ORGANIC_CAP`, gross v7). LoneStar Web and Affiliate are not pinned.

The base is `raw_goal_ratio`. The gross organic haircut is not applied again.

The curve is not forced upward on `natural`. A patch whose new net is negative steps the goal down. On this run, RealPrize Web patch 60→90 has new net of −$1,767, so the horizon-120 goal moves from 22.4% on day 60 to 22.1% on day 90.

`static` uses ratio 0 on that patch, so the goal stays at the day-60 level until the next patch is positive. The next patch then applies only its own ratio, from that held level. The measured negative ratio stays in the detail file.

`combined` adds the negative patch's new gross and new net to the following patches until the sum of new net is positive. One ratio covers every day from the last good patch through the end of that span. RealPrize Affiliate horizon 120 joins 60→90 with 90→120 (ratio 0.153). RealPrize Web horizon 120 stays flat, because the loss is not covered inside that horizon. Horizon 180 joins through 150→180 (ratio 0.005). If a horizon ends while the sum is still negative, the goal stays flat.

LoneStar App is measured through day 30 (`is_extrapolated` false). From day 31 the gross curve is the RealPrize App tail. Those days keep the gross columns and leave `net_goal_ratio` empty (`ratio_status = extrapolated_tail`).

## Dollars

- as_of = 2026-10-02. Lookback = 35. Each patch and each horizon has its own window: `cohort_end = as_of − end`, `cohort_start = as_of − (end + 34)`.
- Life day D is `dsi` 0 through D−1.
- Gross side of a ratio: `deposit_amount > 0` on the fact. Net side: `net_deposit`, negatives kept.
- Users follow the v5 map, including RealPrize `channel_type = app_affiliate` → Affiliate. TikTok affids dropped. From v7 (2026-12-08 rerun), Florida Facebook and Snapchat rows are dropped too, same filter as the gross calc. One row per user, earliest `cost_date`. Queries are billed to `real-marketing-512110`.
- Blended is every loaded user, including App. That is the user set in notebook PART 2.

The gross curve in the 2 October export is still Astropay, after winsor and the CV date drop. The ratio does not replay either of those. Both sides of the ratio come from the fact, so the ratio itself is consistent. It will not equal winsorized ARPU.

`analytics.fct_marketing_user_daily` in `oceanic-citadel-454608-d2` was not queryable, and the citadel `cost_per_user` view now nulls `channel_type`. The pull uses `real-marketing-512110.marketing_analytics` for the fact and for cost per user. Day-60 net dollars match the earlier check to the cent (RealPrize non_app organic net $352,168.04, acquired $555,462.74).

## Files

SQL, pasteable in the BigQuery console (no DECLARE):

- `sql/patch_net_ratio.sql`
- `sql/organic_share_net.sql`

Build: open `build_net_goals.ipynb` in this folder. The calculation is in the second code cell. Running it writes a new folder under `marketing_goals/runs/`.

The build reads the frozen patch and organic files in `runs/2026-10-02_rp_ls_net_roas_160446/`. It does not query BigQuery again, so `natural` stays on the curve already checked. The Python and the SQL stay in this folder. Each run writes a new folder under `marketing_goals/runs/`, named `2026-10-02_rp_ls_net_curves_<HHMMSS>/`. The three-curve export is `runs/2026-10-02_rp_ls_net_curves_163612/`. The earlier natural-only export stays `runs/2026-10-02_rp_ls_net_roas_160446/`.

Draft views in `real-marketing-512110.marketing_analytics`, loaded 2026-11-05 from `runs/2026-10-02_rp_ls_net_curves_163612/`. A view can hold 256KB, and each clean file is about 646KB, so the file is compressed inside the view. `goals_net_draft_ungzip` unpacks it. That routine is not a table.

| View | Rows |
|---|---|
| `goals_net_draft_natural` | 13,776 |
| `goals_net_draft_static` | 13,776 |
| `goals_net_draft_combined` | 13,776 |

Detail, patch, and organic views were removed. The daily curve is what the dashboard reads. Actual net ROAS is a query, not one of these views. This draft does not replace `marketing_goals_combined`.

| File | What it is |
|---|---|
| `patch_net_ratio.csv` | One row per brand × population × patch. Copied from the frozen run. |
| `organic_share_net.csv` | Net organic share. Copied from the frozen run. |
| `natural_goal.csv` | Clean natural curve. |
| `natural_goal_detail.csv` | Trail for natural. A negative patch steps the goal down. |
| `static_goal.csv` | Clean static curve. |
| `static_goal_detail.csv` | Trail for static. `held` is true and `ratio_used` is 0 while the measured ratio is negative. |
| `combined_goal.csv` | Clean combined curve. |
| `combined_goal_detail.csv` | Trail for combined. `span_start` and `span_end` name the joined patches. |
| `run_meta.csv` | Source paths and knobs. |

Clean columns: `brand`, `population`, `goal_horizon`, `day`, `net_goal_ratio`, `is_extrapolated`.

Check a day in Excel: `net_goal_before_organic = anchor_net_before_organic + raw_step × ratio_used`, then `net_goal_ratio = net_goal_before_organic × (1 − organic_share_net)`. On natural, `ratio_used` is the patch ratio. On static, a held day uses 0. On combined, a joined span uses one ratio and the anchor is the day the span started.

## Monthly runs

Same window as the gross goals on Goals Simulation. Each run keeps its `run_date`. That run stays in force through the next `run_date`. The new run starts the next day. The first run covers every earlier cost date. Every `run_date` carries natural, static, and combined. The loader writes all three from the one run folder.

2026-10-02 is that first net run. It stays on every cost date through the next run's date. A run dated 2026-11-12 starts on 2026-11-13. Cost dates through 2026-11-12 keep the October curve. Each row stores `created_at` from `built_at_utc` in `run_meta.csv`, and `loaded_at` for the moment it was appended. The dashboard window uses `run_date`.

The notebook still rebuilds October from the frozen files while `USE_FROZEN` is true. Next month: set `AS_OF`, point `GROSS_RUN` at that month's gross export, and set `USE_FROZEN = False`. The two SQL files are queried with that date. The October check runs only when `AS_OF` is 2026-10-02.

The curves for every month belong in `real-marketing-512110.marketing_analytics.goals_net_draft_curve`. The `CREATE` is in `sql/goals_net_draft_curve.sql` and has not been run. `load_net_curve.py` appends one run folder. It does not create the table and it does not delete other run dates.

The local Looker view reads that table and applies the window. It is not uploaded. Dashboard 666 still reads the three October views.
