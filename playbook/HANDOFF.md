*Lee Jerusalmy*

# Handoff — Marketing Goals

**Read this first in every new agent chat.**  
Goal of this file: a new agent can pick up **without** re-deriving the pipeline or re-asking Lee the same methodology questions.

| | |
|--|--|
| **Repo** | `lee_project/marketing_goals/` (git: `leejerusalmy-realplay/marketing_goals`) |
| **Owner** | Lee Jerusalmy |
| **Phase** | Learning + Excel-verify + unified Combined Colab (RP + LS). Not a fully locked production package yet. |

---

## Agent-to-agent: how to hand off

1. New agent **opens this file first**, then links below for depth.
2. Does **not** re-teach locked bullets in “Already understand.”
3. Does **not** edit `reference/` (frozen predecessor notebooks).
4. Continues from **“Status / next steps”** at the bottom — update that section when the conversation ends or after a big lock. Keep only the newest status block there; move older blocks to `playbook/handoffs/HISTORY.md`.
5. Workspace prefs: `lee_project/context/memory/preferences.md` § Marketing goals.

### Paste into a new agent chat (starter)

**Default (general continue):**
```
Continue marketing goals in lee_project/marketing_goals/.
Read playbook/HANDOFF.md first (agent handoff).
Pipeline is RP + LS: playbook/PIPELINE_FLOW.md + CONFIG_AND_KNOBS.md.
Lee’s current Combined freeze is v7 (v6 + LoneStar App organic pinned at horizon 60 + Florida Facebook/Snapchat out)
(notebooks/versions/v7_2026-12_ls_app_cap60_fl_social/), not generic Combined. Production still runs v6 until BI merges v7.
Deposits (live): real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing
and stg_lonestar_casino_deposits_marketing (USD, no /100).
Users: real-marketing-512110.marketing_analytics.realprize_cost_per_user
and lonestar_cost_per_user.
The Colab names those four tables in full under real-marketing-512110.marketing_analytics.
project_id stays oceanic-citadel-454608-d2 for billing. Do not read dev_analytics for these tables.
The 2026-10-02 export is still Astropay. Re-run before using v5 dollars.
Don’t re-teach locked methodology. Don’t edit reference/.
```

### Agent ↔ notebook loop (short)

| Thing | Agent can use? |
|--------|----------------|
| Notebook **code** in `notebooks/*.ipynb` | Yes (Drive) |
| CSVs in `runs/` | Yes after you export a run |
| Live Colab RAM | **No** — you run Colab; agent reads files |
| Live source of truth | Code on Drive + `runs/` + this handoff |

Detail (optional): `NOTEBOOK_INTEGRATION.md`.  
Topic-specific agent work goes under `playbook/handoffs/` — not a second main HANDOFF. Topic starter prompts: the top of each topic file. Older status blocks and the August topic starters: `playbook/handoffs/HISTORY.md`.

---

## How to work with Lee

1. Explain each calculation clearly (analyst, not developer).
2. Runnable SQL under `playbook/sql_steps/` → she checks in Excel before the next step.
3. Cheap/narrow BQ first; heavy Colab only when needed.
4. “Save a version” / “push to main” = commit + push when asked.
5. Every durable insight → playbook (and Google Doc when pipeline prose) + `DECISIONS.md` when locked.

---

## Where learning lives

| What | Where |
|------|--------|
| **This handoff (main)** | `playbook/HANDOFF.md` — always first |
| **Topic handoffs** | `playbook/handoffs/` (e.g. CV optimization) — only for that workstream |
| **Full pipeline (RP + LS, every box)** | `playbook/PIPELINE_FLOW.md` |
| **Shared vs brand knobs** | `playbook/CONFIG_AND_KNOBS.md`, `playbook/METHODOLOGY.md` |
| **Readable Doc** | https://docs.google.com/document/d/1rTx9-CdjUaaOESO6D0kRY-xtJ5TkwwIbG1Ia3ObzMns/edit |
| **Trim by brand/pop** | `playbook/TRIM_BY_POPULATION.md` |
| **Toy numeric path (RP Web + LS knob compare)** | `playbook/WORKED_EXAMPLE_RP_WEB.md` |
| **Short methodology** | `playbook/METHODOLOGY.md` |
| **Dated locks** | `playbook/DECISIONS.md` |
| **Excel SQL** | `playbook/sql_steps/` |
| **Brand YAML** | `config/realprize.yaml`, `config/lonestar.yaml` |
| **Run notebooks** | **Current freeze:** `notebooks/versions/v7_2026-12_ls_app_cap60_fl_social/` (working copy in `experiments/rp_app_affiliate_to_aff/`). The production calc to replace is `dags/marketing_goals_combined_calc.py`, copied in that v7 folder. Generic `notebooks/Marketing_Goals_Combined_RP_LS*.ipynb` = no-App baseline |
| **Frozen predecessors** | `reference/Marketing_Goals_Combined_*.ipynb` |

Shared flow chart:  
**brand** → population → cum/DSI → ARPU per patch → winsor → growth → CV → day growth steps → ARPU D1 → curve → organic share → adjust → [LS: tail extrapolate?] → adjusted goal.

---

## Already understand (do not re-teach)

- Cohort clock = **cost_date**; day **D** uses **dsi ≤ D−1**.
- Patches = maturity + winsor end-day + **CV on cost_dates**; curve shape = **day-to-day** weighted steps inside each patch.
- CV = **σ/μ** (weighted); stop ≤ **0.10**; flag **0.15 on both brands in this Colab** (`config/lonestar.yaml` still says 0.175 and is not loaded); remove worst `|growth − unweighted mean|` first; max remove **15%**.
- Growth weight = **$ at patch start** (day-steps use prior-day $). Day-1 anchor = **pooled $ / pooled users**.
- Production trim = **winsor only**, then an escalation ladder (`0, 0.005, 0.01, 0.02, 0.03, 0.05`) until CV ≤ 0.15 or the next step would cut more than **15%** of patch-end revenue. Users stay in N. Day-steps use the escalated `pct_used`. LS App ladder is `[0]`.
- Trim floors: RP Web/Aff **1%**, RP App/Blended **0%**; LS Web/App/Blended **0%**, LS Aff **1%**.
- **min_cohort_dates** counts `n_cohort_dates_total` (dates that entered the window, before CV drops). RP **1**. LS Web/Aff/Blended **20**. LS App **1**.
- Population from `cost_per_user.marketing_population`. Exceptions: SEO + Shared Link → Organic; RP `2290` → Organic; RP `channel_type = app_affiliate` → Affiliate (`non_app` / `acquired`). LS App = APP and `cost_date >= 2026-08-05`. TikTok excluded (RP 4313; LS 4866, 7127). `id > 0`. No `sms_verified` filter.
- Organic: endpoint share for the whole horizon. Web and Affiliate share `non_app`. RealPrize App uses `app`, pinned at 120. LoneStar App uses `app`, with no pin. Blended organic = 0. Generic LS Combined (not this Colab) is `scope=all`.
- Goals: `raw = ARPU(d)/ARPU(H)`, `adjusted = raw × (1 − organic)` except Blended and LS App, where adjusted = raw. Columns: brand, population, goal_horizon, day, raw_goal_ratio, organic_share, adjusted_goal_ratio.
- LS App: native through the last measured day, then RP App day-growth. Do not use the LS geometric tail for App.
- LS Web/Aff/Blended can extrapolate the curve tail to 365. RP does not.
- Live tables: `real-marketing-512110.marketing_analytics`. The v6 Colab names those four tables in full. `project_id` stays the billing project. Schema: `METHODOLOGY.md`.
- PART 2 Blended relabels every `users_df` row, so LS App users sit in Blended even though export meta says `ls_blended_includes_app = False`. The App pass's Blended CV is dropped before export.

---

## Excel verification status

| Topic | Status |
|-------|--------|
| Population / id>0 (RP) | Locked — `DECISIONS.md` |
| dsi / cum / day indexing | SQL exists; largely understood |
| Patch growth, winsor, CV, stitch, organic | Explained; SQL through **06** + **08** full patch parity; not all Excel-locked |
| Goal ratio | Step **07** toy SQL ready; Excel-lock pending |
| Curve tail (LS) | Documented in `PIPELINE_FLOW.md` Box 11 + Google Doc |

---

## Rebuild: unified Colab (RP + LS)

- **Current freeze (Lee, 2026-12-15):** `notebooks/versions/v7_2026-12_ls_app_cap60_fl_social/`
- **Previous freeze (2026-12-03, production from the 10 Dec run):** `notebooks/versions/v6_2026-12_ls_app_organic/`
- **Previous freeze (2026-10-07):** `notebooks/versions/v5_2026-10_stg_deposits_marketing/`
- **Previous freeze (2026-08-24):** `notebooks/versions/v4_2026-08_rp_app_affiliate_to_aff/`
- **Working Colab:** `experiments/rp_app_affiliate_to_aff/Marketing_Goals_Combined_RP_LS_Colab_rp_app_affiliate_to_aff.ipynb`
- **Previous freeze (v3):** `notebooks/versions/v3_2026-08_winsor_esc_ls_app/`
- **Generic baseline (no LS App):** `notebooks/Marketing_Goals_Combined_RP_LS_Colab.ipynb` + local twin
- **Sample generic run CSVs:** `runs/2026-08-03_rp_ls_baseline/`
- **Current freeze export:** `runs/2026-08-19_rp_ls_rp_app_affiliate_to_aff_112133/`

Still open vs generic Combined: parity vs `reference/` spot-checks; Excel-lock 07; pure `src/` later.

---

## Status / next steps (update when session ends)

**As of 2026-12-15 — v7 built, not in production**

- `notebooks/versions/v7_2026-12_ls_app_cap60_fl_social/` (from v6 by `experiments/v7_ls_app_cap60_fl_social_check/make_v7.py`): LoneStar App organic share pinned at horizon 60 (`LS_APP_ORGANIC_SHARE_CAP_HORIZON`), and Florida Facebook + Snapchat rows dropped for both brands (`EXCLUDED_STATE_CHANNELS`). The working Colab has the same edits.
- CI pin `3d1ec1225aaaa4342b37076946a082370d3b9b6d68050f1750c09a8575731d98` (computed with the dbt repo's `ci/check_marketing_goals_calc.py`; the same code gives v6 `815aba…`).
- Lee's plan: BI reruns as_of 2026-12-08 with v7 and uses v7 from the next run. Earlier runs stay as they are.
- After BI's v7 rerun of 2026-12-08, four outputs follow (Lee approved 2026-12-15):
  1. `marketing_goals_combined_arpu_curve`: updates by itself (new `loaded_at`; `_latest` views).
  2. ARPU drill `mart_marketing_goal_arpu_drill`: `experiments/goals_arpu_curve_drill/bi_load_new_as_of.sql` now has the Florida filter. 2026-12-08 is loaded from the v6 run, so BI deletes that date first, then runs the script (its day 1/7 two-cent check needs the Florida filter to pass).
  3. ARPU Net: `experiments/net_roas_goal/` SQL has the Florida filter; `build_net_goals.ipynb` pins LoneStar App net organic at horizon 60 (`LS_APP_ORGANIC_CAP`; was 0) and bills queries to `real-marketing-512110` through `pandas_gbq` (was the citadel key). Export the new gross detail to a new run folder, point `GROSS_RUN` at it, run, then `load_net_curve.py <run> --replace-run` (needs Lee's yes). Net LS App share at h60 on 2026-12-08: 9.0% (h90 25%, h120 69% unpinned).
  4. Goals comparison 2026-11-08 vs 2026-12-08: rerun with the goals-run-summary skill after the rerun lands; separate the v7 method change from the data change.
- Data check 2026-12-15 (FL, data through 14 Dec): Snapchat stopped (LS 4 Dec, RP ~5 Dec); LS Facebook app stopped 13 Dec; LS Facebook web and RP Facebook still spent on 14 Dec. Lee confirmed all of them stop; exclude both brands.

**As of 2026-12-13 — v6 is in production**

- BI merged v6 into `realplay-ltd/realplay-marketing-dbt` on 2026-12-06 09:01 UTC: commit `a1f1df0e`, "Marketing goals: Lee's calc v6 (LoneStar App organic haircut on) (#136)". The 10 Dec run used v6. Lee confirmed on 2026-12-13.
- Production `dags/marketing_goals_combined_calc.py` is the 2026-12-03 v6 text: CI `PINNED_SHA256` is `667c529c…` in `ci/check_marketing_goals_calc.py`. It still names the sources `analytics.*`. The only difference from the Drive v6 file is those four names plus the docstring note (16 lines). Same calculation.
- The `815aba…` version with fully qualified names (2026-12-06, below) is not in production.

**As of 2026-12-06** (work log 2026-12-06)

- The four `BRAND_CONFIGS` sources in v6 are fully qualified `real-marketing-512110.marketing_analytics.*` (same names in the v6 notebook and the working Colab). The production DAG already read these four tables. `dev_analytics` holds stale copies and is not named.
- New verbatim pin for `notebooks/versions/v6_2026-12_ls_app_organic/marketing_goals_combined_calc.py`: `815aba6583f0c79a33ed5a2e54a8f63c1c342151c48f299d6666d33192ef7067`. Drive only; production keeps `667c…` (see 2026-12-13).
- Ido is Lee's BI; Gil is not on her team.
- v6 vs the 2026-11-08 run (`experiments/v6_ls_app_organic_check/goals_2026-12-03.csv` vs `runs/2026-11-08_rp_ls_rp_app_affiliate_to_aff_082527/combined_goals_detail.csv`): same 13,776 keys. The horizon-30 RealPrize share move is in the deposit window, not in the App haircut lines.
- Not committed in `marketing_goals` as of that day.

**As of 2026-12-03**

- **Current Combined freeze is v6:** `notebooks/versions/v6_2026-12_ls_app_organic/`
  - LoneStar App keeps the scope=`app` organic haircut. The two zeroing lines are gone.
  - `adjusted_goal_ratio = raw_goal_ratio * (1 - organic_share)`. No day-120 pin.
  - Horizons whose window ends before 2026-08-05 have an empty adjusted goal. On as_of 2026-12-08 that is horizon 150 and longer.
  - Production file to replace: `dags/marketing_goals_combined_calc.py`. The replacement is in the v6 folder. CI pin `667c529ce6e539d6c39bc8783d1620d99f203971a28f03ff84d81b09489beeb0` (this is the production pin; the Drive file moved to `815aba…` on 2026-12-06).
  - Not copied into the dbt repo yet. Not re-run. `models/marts/marketing_goals` reads the columns and does not need an edit.
  - Working copy: `experiments/rp_app_affiliate_to_aff/`

**Sensible next (priority order)**

1. Lee sends v7 to BI (see 2026-12-15 above): replace `dags/marketing_goals_combined_calc.py`, set `PINNED_SHA256` to `3d1ec122…`, rerun as_of 2026-12-08.
2. A horizon with no App cohort window keeps an empty adjusted goal. Horizon 150 and longer do that on as_of 2026-12-08.
3. Python twin `build_winsor_esc_plus_ls_app.py` still lags the Colab floor — do not run it for this freeze.
4. July `first_day` winsor_esc improvement and CV OOS stay parked. Do not copy into generic `notebooks/` until Lee asks.
5. Paste Goals 120 LookML into the Looker project when Lee is ready (`connection` must match the live UA model).

---

*When ending a long session: revise “Status / next steps” here so the next agent starts warm.*
