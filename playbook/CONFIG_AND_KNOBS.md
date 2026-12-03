*Lee Jerusalmy*

# Config cell & knobs — RealPrize + LoneStar

**Brands:** both run from one Combined config cell (`RUN_BRANDS`). Shared calendar; per-brand dict under `BRAND_CONFIGS`.

| Notebook | Role |
|----------|------|
| `notebooks/versions/v6_2026-12_ls_app_organic/` | **Current Combined freeze** (v5 + LoneStar App organic haircut, 2026-12-03) |
| `notebooks/versions/v5_2026-10_stg_deposits_marketing/` | Previous freeze (v4 mapping + staging deposit tables, 2026-10-07). LoneStar App organic forced off. |
| `notebooks/versions/v4_2026-08_rp_app_affiliate_to_aff/` | Previous freeze (v3 + RP `app_affiliate` → Affiliate, 2026-08-24). Deposits still Astropay. |
| `experiments/rp_app_affiliate_to_aff/Marketing_Goals_Combined_RP_LS_Colab_rp_app_affiliate_to_aff.ipynb` | Working Colab (same engine as the v6 freeze). A cell outside the copied block points the four tables at `real-marketing-512110.marketing_analytics` |
| `notebooks/versions/v3_2026-08_winsor_esc_ls_app/` | Previous freeze (winsor_esc + LS App, 2026-08-19) |
| `notebooks/Marketing_Goals_Combined_RP_LS_Colab.ipynb` | Generic Colab (no LS App) |
| `notebooks/Marketing_Goals_Combined_RP_LS.ipynb` | Cursor / local twin of generic |

YAML mirrors (not loaded at runtime — keep in sync by hand):

| Brand | File |
|-------|------|
| RealPrize | `config/realprize.yaml` |
| LoneStar | `config/lonestar.yaml` |

Plain-language Doc: https://docs.google.com/document/d/1rTx9-CdjUaaOESO6D0kRY-xtJ5TkwwIbG1Ia3ObzMns/edit

---

## How dual-brand works

1. Config defines shared constants + full knobs for **each** brand.
2. Globals seed from RP first (so helpers define).
3. Pipeline loop: for each brand in `RUN_BRANDS` → `apply_brand_globals(cfg)` **overwrites** `TRIM_CONFIG`, `CV_*`, `MIN_COHORT_DATES`, etc. → load tables → Parts 1–4.
4. Outputs stamped with `brand` column and often combined in one pack.

If LS runs without `apply_brand_globals`, it wrongly keeps RP knobs.
---

## What the config cell is

Pure **control panel** — no data pull. Defines:

1. Shared calendar (`AS_OF_DATE`, patches, horizons, lookback)
2. Which brands run (`RUN_BRANDS`)
3. Per-brand knobs (`BRAND_CONFIGS`)
4. Monitoring previews
5. Seed globals used by helper functions until `apply_brand_globals` overwrites them

---

## Shared calendar

| Knob | Value | Meaning |
|------|--------|---------|
| `AS_OF_DATE` | today − 2 in the design. This Colab pins **2026-10-02** | Cohort maturity anchor |
| `PATCHES` | (1,7), (7,14), … (270,365) | Frames for maturity, winsor end-day, patch-level CV |
| `GOAL_HORIZONS` | 7, 30, 60, … 365 | Goal rows: day / horizon ratios |
| `CHECKPOINTS` | same list as horizons | Organic-share measurement days |
| `LOOKBACK_COHORTS` | **35** | Target # of mature `cost_date`s per patch window |
| `ORGANIC_LABEL` | `'Organic'` | Population name treated as organic when no `bucket` column |

---

## Per-brand knobs (side by side)

| Knob | RealPrize | LoneStar (this Colab) |
|------|-----------|----------|
| Cost table | `real-marketing-512110.marketing_analytics.realprize_cost_per_user` | `real-marketing-512110.marketing_analytics.lonestar_cost_per_user` |
| Deposits | `real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing` | `real-marketing-512110.marketing_analytics.stg_lonestar_casino_deposits_marketing` |
| Exclude affids | `4313` | `4866`, `7127` |
| Curve populations | Web, App, Affiliate, then Blended | Web, Affiliate, then Blended. App is a second pass |
| Web winsor floor | **1%** | **0%** |
| App winsor floor | **0%** | **0%**, escalation locked off |
| Affiliate winsor floor | **1%** | **1%** |
| Blended winsor floor | **0%** | **0%** |
| Organic-share trim | winsor **0%** | winsor **0%** |
| Organic share cap horizon | **120** | **None**. App haircut uses the scope=`app` share |
| `cv_threshold` | **0.15** | **0.15** (YAML still says 0.175; not loaded) |
| `cv_good_enough` | **0.10** | **0.10** |
| `max_remove_fraction` | **0.15** | **0.15** |
| `min_cohort_dates` | **1** | **20**. App override **1** |
| `extrapolate_tail` | **False** | **True** for Web / Affiliate / Blended. App uses `native_early_rp_tail` instead of that fill |
| `has_scope_bucket` | **True** | **True** |

---

## `min_cohort_dates` (nuance learned 2026-08)

The gate uses `stats['n_cohort_dates_total']`, the number of cost_dates that **entered** the patch window, before CV drops any. It is not the count remaining after removal.

| Brand | Value | Practical meaning |
|-------|--------|-------------------|
| RP | **1** | One cost_date in the window is enough. |
| LS Web / Affiliate / Blended | **20** | Fewer than 20 dates in the window → skip the whole patch. |
| LS App (this Colab, temporary) | **1** | Set on the App run only. The core run stays at 20. |

This is a count of **acquisition days** (`cost_date`), not users.

---

## User structure: `scope` / `bucket` (not “DB schema”)

This is only about **which columns the users SQL returns**, so **organic share** can be computed correctly.

### This Colab — both brands return `scope` and `bucket`

| Column | How set |
|--------|---------|
| `population` | See the CASE in `METHODOLOGY.md`. RealPrize `app_affiliate` is Affiliate. LoneStar App requires APP and `cost_date >= 2026-08-05` |
| `scope` | `app` if Goals App, else `non_app` |
| `bucket` | `organic` if Goals Organic, or App and `channel_type = app_organic`; else `acquired` |

Web and Affiliate goals use the `non_app` share. RealPrize App uses `app`, pinned at horizon 120. LoneStar App goals overwrite that share to 0.

Generic LoneStar Combined (not this Colab) has no scope/bucket columns. The helper then sets `scope = all` and `bucket` from `population == 'Organic'`.

Column types: `METHODOLOGY.md`.

Full flow: `PIPELINE_FLOW.md` Box 2 + organic boxes; Google Doc STEP 2 / 12.

---

## Trim methods — production vs lab

See full cheat sheet: `TRIM_BY_POPULATION.md`.

| Method | Effect on users | Effect on $ | Combined production |
|--------|-----------------|-------------|---------------------|
| **winsor** | Keep all users in N | Cap cum: `min(cum, cap_e)` | **Yes** (all pops) |
| **cohort_trim** | Drop top % of depositors | Their $ entirely gone | **No** (labs only) |
| winsor **pct = 0** | Keep all | Cap = ∞ (no effect) | Yes (RP App/Blended, LS Web/Blended, organic stage) |

### Where the method is chosen (config)

In each brand under `BRAND_CONFIGS[…]['trim_config'][population]`:

```text
'Web': {'method': 'winsor', 'pct': 0.01}   # or 0
```

Also mirrored in `config/realprize.yaml` / `config/lonestar.yaml`.

### Where the method is applied (code)

`get_trimmed_cohort_and_caps` (helpers cell — “trimming & cohort revenue summation”):

```text
cfg = TRIM_CONFIG.get(population, default cohort_trim 10%)
if method == 'winsor'       → compute_winsor_caps; trimmed = full cohort
if method == 'cohort_trim'  → apply_cohort_trim; caps = None
```

**Default if population missing from TRIM_CONFIG:** `cohort_trim` 10% (user drop). Named populations today all set explicitly to winsor.

### Where $ exclusion shows up for winsor (not user drop)

In `sum_cum_at_idx`:

```text
if caps is not None:
    per_user['cum'] = min(cum, cap_e)
```

User stays in `cohort_users` / `N_users`. Only dollars above the cap leave the numerator.

### Where user exclusion would show up (cohort_trim only)

1. `apply_cohort_trim` returns `keep` list without top depositors.
2. `patch_cv_adaptive` uses `trimmed_users` for `N_users` and for `sum_cum_at_idx`.
3. `newly_excluded = set(cohort) − set(trimmed_users)` — **empty under winsor**.
4. Debug fields: `n_users_pre_trim` vs `n_users_post_trim` equal ⇒ no user drop.

### Cap day vs day of sum (nuance)

- Winsor **cap** is computed at patch **end day e** (depositors’ cum through dsi ≤ e−1).
- Same cap is applied when summing **day s and day e and every day-step** inside that patch.
- Cap is **not** recomputed per life-day.

Quantile uses **depositors only** (`cum_e > 0`); zeros don’t pull p99 down.

### “Persistent trim” print line

Notebook prints: `Mode: PERSISTENT TRIM (excluded users carry forward)`.

- Under **cohort_trim**: dropped uids enter `excluded_uids` and stay out of later patches.
- Under production **winsor**: almost no user exclusions; “persistent” is historical / lab language. CV still drops **cost_dates** (different layer).

---

## Seed globals & brand switch

At bottom of config cell, globals are seeded from **RP** so helper defs resolve names.

Before each brand run, `apply_brand_globals(cfg)` overwrites:

`POPULATIONS`, `TRIM_CONFIG`, organic trim knobs, `CV_*`, `MIN_COHORT_DATES`, `EXTRAPOLATE_TAIL`, etc.

If you forget this for LS, helpers would incorrectly use **RP** knobs.

---

## Colab / Combined cell map (reading order)

| Cell / block | Contents |
|--------------|----------|
| Auth / BQ / Drive | Colab only |
| **Config** | This file’s knobs |
| apply_brand + load_brand_tables | Brand SQL users + deposits |
| Helpers — math & cums | weighted CV; per-user cum by dsi |
| Helpers — trim & sum | winsor / cohort_trim / `sum_cum_at_idx` |
| Adaptive CV | `patch_cv_adaptive`, escalation ladder, 15% revenue-cut stop |
| LS App wiring | stores `pct_used`; App ladder forced to `[0]`; `native_early_rp_tail` |
| Curve builder | two-pass; day-steps pick up `pct_used` through the wrapper |
| Organic share | scope × horizon; endpoint share; drops `amount <= 0` |
| Part 4 + pipeline | goals; Parts 1–4 |
| RUN | RP, then LS core, then LS App splice. `AS_OF_DATE` pinned 2026-10-02 |

Pipeline Parts 1–4 (per brand): pop curves → Blended → organic → goals.

Locked goals columns:  
`brand`, `population`, `goal_horizon`, `day`, `raw_goal_ratio`, `organic_share`, `adjusted_goal_ratio`

---

## Monitoring knobs

| Knob | Meaning |
|------|---------|
| `MONITOR_STEPS` | Print intermediate tables after each Part |
| `MONITOR_PREVIEW_DAYS` | ARPU milestone days shown in previews |
| `MONITOR_PREVIEW_HORIZONS` | Goal sample horizons only |

---

## Related playbook files

| File | What |
|------|------|
| `TRIM_BY_POPULATION.md` | Per-pop method table + winsor vs trim |
| `METHODOLOGY.md` | End-to-end formula summary |
| `PIPELINE_FLOW.md` | Every chart box (RP + LS technical) |
| `WORKED_EXAMPLE_RP_WEB.md` | Numeric RP Web path |
| `sql_steps/08_*` | Full patch 1→7 pre/post winsor SQL parity |
| `DECISIONS.md` | Dated locks |
| Google Doc | Plain-language LS guide + appended nuances |
