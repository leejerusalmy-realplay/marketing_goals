*Lee Jerusalmy*

# Methodology — RealPrize + LoneStar

**Brands:** both. Same pipeline math. Knobs differ by brand (tables below).  
**Knob master:** `CONFIG_AND_KNOBS.md` · **Step-by-step:** `PIPELINE_FLOW.md`

Status: coded in unified Combined notebooks; Excel-verify ongoing.

---

## Shared vs different (start here)

### Same for both brands

- Day **D** uses deposits with **dsi ≤ D−1**; cohort clock = **cost_date**
- Patches, lookback 35, horizons 7…365, goals formula shape
- Winsor method (not cohort_trim) in production; cap at patch end **e**; users stay in N
- CV: weighted σ/μ on patch growth; stop at 0.10; max remove 15% of cost_dates
- Organic share measured at **horizon end**; constant for every day inside that horizon
- Blended goals: no organic haircut (`organic_share = 0`)
- Deliverable columns: `brand`, `population`, `goal_horizon`, `day`, `raw_goal_ratio`, `organic_share`, `adjusted_goal_ratio`

### Different by brand (this Colab, v5)

| Area | RealPrize | LoneStar |
|------|-----------|----------|
| Users | `real-marketing-512110.marketing_analytics.realprize_cost_per_user` | `real-marketing-512110.marketing_analytics.lonestar_cost_per_user` |
| Deposits | `real-marketing-512110.marketing_analytics.stg_realprize_casino_deposits_marketing` | `real-marketing-512110.marketing_analytics.stg_lonestar_casino_deposits_marketing` |
| Drop affids | 4313 | 4866, 7127 |
| Curve pops | Web, App, Affiliate, then Blended | Web, Affiliate, then Blended. App is a second pass |
| Winsor floor Web / App / Aff / Blended | 1% / 0% / 1% / 0% | 0% / 0% (no escalation) / 1% / 0% |
| CV flag | **0.15** | **0.15** (`config/lonestar.yaml` still says 0.175 and is not loaded) |
| min_cohort_dates | **1** | Web / Affiliate / Blended **20**. App **1** |
| Organic | `non_app` for Web and Affiliate; `app` for App; pin above horizon 120 | same scopes; App haircut forced off; no pin |
| Curve tail | off | Web / Affiliate / Blended: last ~30 steps. App: RP App day-growth after the last measured day |
| App rule | `APP`, except `channel_type = app_affiliate` → Affiliate | `APP` and `cost_date >= 2026-08-05`. Earlier APP → Affiliate. No `app_affiliate` carve-out |

Config lives in the Colab `BRAND_CONFIGS`. YAML files are mirrors and are not read at runtime.  
**Current freeze:** `notebooks/versions/v5_2026-10_stg_deposits_marketing/`. Working copy: `experiments/rp_app_affiliate_to_aff/`.

---

## Tables and columns

Project `real-marketing-512110`, dataset `marketing_analytics`, location `europe-west3`.

The Colab still sets `project_id = 'oceanic-citadel-454608-d2'` and queries unqualified `analytics.<table>`. That is not where these models live. `oceanic-citadel-454608-d2.analytics.realprize_cost_per_user` and `lonestar_cost_per_user` are stubs. That project does not contain `stg_*_casino_deposits_marketing`. Playbook SQL uses the live project. The notebook has not been re-pointed.

### Users (`*_cost_per_user`)

Columns the SQL reads:

| Column | Type | Use |
|--------|------|-----|
| `id` | INT64 | player id. Keep `id > 0` |
| `affid` | INT64 | TikTok exclude. RealPrize `2290` → Organic |
| `channel_type` | STRING | `app_affiliate` (RP only) and `app_organic` |
| `marketing_population` | STRING | WEB, APP, Organic, SEO, Shared Link, Google PPC, Bing PPC, PPC, else Affiliate |
| `cost_date` | DATE | cohort clock. `DATE(MIN(cost_date))` per `id, affid, channel_type, marketing_population` |

Not used as filters: `sms_verified`, `fictive_users`, `dateReg`, `spend`. Denominator is these users, not verified registrations.

`sql_floor = as_of − (max horizon 365 + lookback 35 + 5)` days. This Colab pins `as_of` to **2026-10-02**. The design default elsewhere is today minus 2.

### Deposits (`stg_*_casino_deposits_marketing`)

Full columns on both brands: `brand` STRING, `deposit_id` INT64, `user_id` INT64, `event_ts` DATETIME, `deposit_date` DATE, `deposit_amount` FLOAT64, `deposit_amount_ex_fee` FLOAT64, `deposit_fee_amount` FLOAT64, `coins_given` INT64, `deposit_status` STRING.

The pipeline uses four of them:

| Column | Use |
|--------|-----|
| `user_id` | join to `id` (aliased `playerid` in Python) |
| `deposit_date` | `dsi = deposit_date − cost_date`. Keep `dsi` from 0 through 364 |
| `deposit_amount` | `SUM`, already USD. Gross. Not `deposit_amount_ex_fee` |
| `deposit_status` | `= 'APPROVED'` |

Organic share then drops non-positive amounts. The ARPU curve does not.

### Population CASE (RealPrize)

1. `affid = 2290` → Organic
2. `marketing_population` in SEO, Shared Link, Organic → Organic
3. WEB → Web
4. `channel_type = app_affiliate` → Affiliate, `scope = non_app`, `bucket = acquired`
5. APP → App. `scope = app`. `bucket = organic` only if `channel_type = app_organic`, else acquired
6. Google PPC, Bing PPC, PPC → PPC
7. else Affiliate

### Population CASE (LoneStar)

1. SEO, Shared Link, Organic → Organic
2. WEB → Web
3. APP and `cost_date >= 2026-08-05` → App (same scope/bucket idea as RP App)
4. Google PPC, Bing PPC, PPC → PPC
5. else Affiliate, including APP before 2026-08-05

`scope` is `app` only for that App row, else `non_app`. There is no LoneStar `app_affiliate` branch.

### Run order in this Colab

1. RealPrize: Web, App, Affiliate, then Blended of every RP user row.
2. LoneStar core: Web, Affiliate, then Blended of every LS user row (App included).
3. LoneStar App alone, `min_cohort_dates = 1`, winsor escalation off.
4. Splice RP App growth onto the LS App curve after the last measured day.
5. Build App goals from the spliced curve and the core organic table, then set `organic_share = 0` and `adjusted_goal_ratio = raw_goal_ratio`.
6. Drop the App pass's Blended CV rows so Blended is exported once.

Winsor escalation ladder: `0, 0.005, 0.01, 0.02, 0.03, 0.05`, from the population floor, until CV ≤ 0.15 or the next step would cut more than 15% of uncapped patch-end revenue. Day-steps and the day-1 anchor use the percent that pass kept (`pct_used`), via the wiring cell.

`min_cohort_dates` compares to `n_cohort_dates_total`: cost_dates that entered the patch window, before CV removes any.

---

## Time & cost discipline

- Prefer **small, step-sized SQL** for learning checks — not full-history mega-pulls.
- Tight date window and/or sample when verifying in Excel.
- Don’t re-scan huge tables; reuse extracts when useful.
- Flag expensive BQ jobs; offer a cheaper check first.

---

## What the deliverable is

For each brand, population, and goal horizon (7…365), day-by-day **goal ratio**: share of horizon ARPU reached by day *d*.

### Core formula

**Per population (Web / Affiliate / RealPrize App):**

`adjusted_goal = (ARPU_day / ARPU_horizon) × (1 − organic_share_at_horizon)`

**Blended and LoneStar App:**

`adjusted_goal = ARPU_day / ARPU_horizon`  
(organic share forced to 0)

Organic share = value at horizon **endpoint** (not per mid-horizon day). RealPrize horizons above 120 use the day-120 share.

---

## Pipeline steps (high level)

1. Assign population, scope, bucket, and first `cost_date`.
2. Attach approved `deposit_amount` → dsi → cumulative revenue. Day D = dsi ≤ D−1.
3. For each patch s→e: 35 mature cost_dates, window ending at `as_of − e`.
4. Winsor at patch end, then escalate the cap until CV ≤ 0.15 or the 15% revenue-cut stop. LS App stays at 0%.
5. Adaptive CV on cost_dates (stop removing at 0.10; flag if still > 0.15).
6. If `n_cohort_dates_total` &lt; min_cohort_dates → skip the patch (RP 1; LS Web/Aff/Blended 20; LS App 1).
7. Day-steps on kept dates, using the escalated cap. Stitch from pooled day-1 of the first kept patch.
8. LoneStar Web/Aff/Blended may fill the tail. LoneStar App splices RP App growth after the last measured day.
9. Organic share by scope at the horizon endpoint. LS App and Blended forced to 0.
10. Goals: raw ratio, then the haircut.

### Layers (don’t mix)

| Layer | What it changes | Same for both? |
|-------|-----------------|----------------|
| Winsor + escalation | $ over the cap | Ladder same; floor pct and LS App lock differ |
| Cohort_trim | Users | Labs only |
| CV | Noisy cost_dates | Stop 0.10, flag 0.15, max remove 15% |
| min_cohort_dates | Whole patch | 1 vs 20, LS App 1 |

---

## Open Excel items

| Topic | Notes |
|-------|--------|
| Population / id>0 | RP locked (DECISIONS); LS same rule |
| dsi / day D | Shared |
| Patch / winsor | SQL 04–05 + 08 (RP Web fixture); extend LS later |
| CV | Shared. Both brands flag at 0.15 in this Colab |
| Organic | SQL 06 is RP non_app gross. SQL 10 is net, not the Colab dollars |
| Goals formula | Step 07 toy; brand-independent math |

SQL: `playbook/sql_steps/`.
