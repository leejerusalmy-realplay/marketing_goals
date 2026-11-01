# Net ROAS goal — experiment

*Lee Jerusalmy*

Overlay on the gross goals from `runs/2026-10-02_rp_ls_rp_app_affiliate_to_aff_123941`. The Colab was not re-run. Gross `raw_goal_ratio` stays as exported. This folder adds a net goal beside it.

## How a day is built

1. Patch 1→7: one ratio, cumulative net / cumulative gross, on the 35 cost dates mature for day 7. Each day in the patch is `raw_goal_ratio × that ratio`.
2. Later patch, from day S to day E: only the new money on the 35 cost dates mature for day E. Ratio = (net at E − net at S) / (gross at E − gross at S). The day is the net goal already stored at day S, plus `(raw(day) − raw(S)) × ratio`.
3. One haircut at the end: `× (1 − organic share on net)`. Web and Affiliate use `non_app`. RealPrize App uses `app`. Blended is 0. LoneStar App is 0.
4. RealPrize horizons above 120 reuse the day-120 net share, same pin as the gross goals. LoneStar is not pinned.

The base is `raw_goal_ratio`. The gross organic haircut is not applied again.

The curve is not forced upward. A patch whose new net is negative steps the goal down. On this run, RealPrize Web patch 60→90 has new net of −$1,767, so the horizon-120 goal moves from 22.4% on day 60 to 22.1% on day 90.

LoneStar App is measured through day 30 (`is_extrapolated` false). From day 31 the gross curve is the RealPrize App tail. Those days keep the gross columns and leave `net_goal_ratio` empty (`ratio_status = extrapolated_tail`).

## Dollars

- as_of = 2026-10-02. Lookback = 35. Each patch and each horizon has its own window: `cohort_end = as_of − end`, `cohort_start = as_of − (end + 34)`.
- Life day D is `dsi` 0 through D−1.
- Gross side of a ratio: `deposit_amount > 0` on the fact. Net side: `net_deposit`, negatives kept.
- Users follow the v5 map, including RealPrize `channel_type = app_affiliate` → Affiliate. TikTok affids dropped. One row per user, earliest `cost_date`.
- Blended is every loaded user, including App. That is the user set in notebook PART 2.

The gross curve in the 2 October export is still Astropay, after winsor and the CV date drop. The ratio does not replay either of those. Both sides of the ratio come from the fact, so the ratio itself is consistent. It will not equal winsorized ARPU.

`analytics.fct_marketing_user_daily` in `oceanic-citadel-454608-d2` was not queryable, and the citadel `cost_per_user` view now nulls `channel_type`. The pull uses `real-marketing-512110.marketing_analytics` for the fact and for cost per user. Day-60 net dollars match the earlier check to the cent (RealPrize non_app organic net $352,168.04, acquired $555,462.74).

## Files

SQL, pasteable in the BigQuery console (no DECLARE):

- `sql/patch_net_ratio.sql`
- `sql/organic_share_net.sql`

Build: `python3 build_net_goals.py`

The Python and the SQL stay in this folder. Each run writes a new folder under `marketing_goals/runs/`, named `2026-10-02_rp_ls_net_roas_<HHMMSS>/`. The export from this build is `runs/2026-10-02_rp_ls_net_roas_160446/`.

| File | What it is |
|---|---|
| `patch_net_ratio.csv` | One row per brand × population × patch. Window, dollars at the start and end, new money, ratio. |
| `organic_share_net.csv` | Measured net share by scope and horizon, and `organic_share_used` after the RealPrize pin. |
| `net_goal_by_day.csv` | Full trail. Anchor day, raw step, patch ratio, net before the haircut, share, final net goal. |
| `combined_goals_net.csv` | Gross goal columns plus the net goal, one row per brand × population × horizon × day. |
| `run_meta.csv` | Source paths and knobs. |

Check a day in Excel: `net_goal_before_organic = anchor_net_before_organic + raw_step × patch_ratio`, then `net_goal_ratio = net_goal_before_organic × (1 − organic_share_net)`.
