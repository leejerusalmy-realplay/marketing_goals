*Lee Jerusalmy*

# v6 — LoneStar App organic haircut

**Current Combined freeze** (2026-12-03). Same engine as v5. LoneStar App no longer forces the organic haircut off.

| File | Purpose |
|------|---------|
| `Marketing_Goals_Combined_RP_LS_Colab_v6_ls_app_organic.ipynb` | Colab. The source of the calculation. |
| `marketing_goals_combined_calc.py` | The file that replaces `dags/marketing_goals_combined_calc.py` in `realplay-ltd/realplay-marketing-dbt`. |

Working copy (same calculation):  
`experiments/rp_app_affiliate_to_aff/Marketing_Goals_Combined_RP_LS_Colab_rp_app_affiliate_to_aff.ipynb`

What changed vs v5:

- Removed the two lines that set LoneStar App `organic_share = 0` and `adjusted_goal_ratio = raw_goal_ratio`.
- `build_goals` stands: `adjusted_goal_ratio = raw_goal_ratio * (1 - organic_share)`.
- The share is scope `app`: approved positive deposit dollars of `channel_type = app_organic`, over APP users with `cost_date >= 2026-08-05`, measured at the horizon endpoint.
- No day-120 pin. RealPrize App stays pinned at 120.
- Web, Affiliate, and Blended are unchanged. Blended stays at organic share 0.
- `run_meta.ls_app_organic` is `on (scope=app share, no day-120 pin)`.

A horizon whose 35-day window ends before 2026-08-05 has no App share, so `adjusted_goal_ratio` is empty on that horizon. On `as_of_date` 2026-12-08 that is horizon 150 and longer. Horizon 120's window ends 2026-08-10.

The notebook has not been re-run. `AS_OF_DATE` in the file is still pinned to 2026-10-02. Production passes the date into `run_combined`.

The four source names inside the copied block are fully qualified `real-marketing-512110.marketing_analytics` tables. The DAG sets those same four names at run time. `dev_analytics` has older copies of the same four tables. This calc does not name that dataset.

CI pin for this calc, from `ci/check_marketing_goals_calc.py`:

`815aba6583f0c79a33ed5a2e54a8f63c1c342151c48f299d6666d33192ef7067`

The 2026-10-07 pin no longer matches. Update `PINNED_SHA256` when this file is copied into the dbt repo. Both verbatim blocks match this notebook.

v5 stays archived. Generic `notebooks/` Combined stay the no-App baseline.

Do not edit files in this folder. Change the working Colab, then replace this freeze when Lee asks.
