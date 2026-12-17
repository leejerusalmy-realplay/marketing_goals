*Lee Jerusalmy*

# v7 — LoneStar App organic pinned at horizon 60, Florida Facebook and Snapchat out

**Current Combined freeze** (2026-12-15). Same engine as v6. Lee reruns the December run (as_of 2026-12-08) with v7 and uses it for later runs. Earlier runs stay as they are.

| File | Purpose |
|------|---------|
| `Marketing_Goals_Combined_RP_LS_Colab_v7_ls_app_cap60_fl_social.ipynb` | Colab. The source of the calculation. |
| `marketing_goals_combined_calc.py` | The file that replaces `dags/marketing_goals_combined_calc.py` in `realplay-ltd/realplay-marketing-dbt`. |

Working copy (same calculation):
`experiments/rp_app_affiliate_to_aff/Marketing_Goals_Combined_RP_LS_Colab_rp_app_affiliate_to_aff.ipynb`

Built from v6 by `experiments/v7_ls_app_cap60_fl_social_check/make_v7.py` (text edits only).

What changed vs v6:

- **LoneStar App organic share pinned at horizon 60.** `LS_APP_ORGANIC_SHARE_CAP_HORIZON = 60`, passed to the separate LS App `build_goals` call. Horizons 90 and longer use the horizon-60 share, re-measured each run. In the 2026-12-08 run the horizon-90 and 120 windows started at the App launch (2026-08-05), so the share was 25% and 56%; horizons 7–60 were 11–13%. Horizons 150 and longer now get a share and an adjusted goal instead of null. RealPrize App stays pinned at 120. Decision: `context/memory/decisions.md`, 2026-12-15.
- **Florida Facebook and Snapchat excluded, both brands.** `EXCLUDED_STATE_CHANNELS = {'FL': [...]}`. Rows with `state = 'FL'` and channel `facebook ads`, `facebook web`, `facebook s2s`, `snapchat web`, `snapchat web test`, or `snapchat_int` are dropped in `load_brand_tables`, next to the TikTok affid exclusion. Those users leave every population, curve, growth step, and organic share. `metareviews` (an affiliate) stays.
- `run_meta.ls_app_organic` is `on (scope=app share, pinned at horizon 60)`. No new `run_meta` columns, so the BigQuery tables need no schema change.
- The v6 notebook export cell still said `ls_app_organic = off (...)`; the v7 notebook now matches the calc file.

CI pin for this calc (`ci/check_marketing_goals_calc.py`, same method that gives v6 `815aba…`):

`3d1ec1225aaaa4342b37076946a082370d3b9b6d68050f1750c09a8575731d98`

Both verbatim blocks appear line for line in this notebook and in the working Colab. When BI copies the file into the dbt repo, `PINNED_SHA256` must change to this value.

Do not edit files in this folder. Change the working Colab, then replace this freeze when Lee asks.
