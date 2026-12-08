"""Local check of the v6 calc. Reads real-marketing-512110. Writes no tables."""
import os
os.environ.setdefault("GOOGLE_CLOUD_QUOTA_PROJECT", "real-marketing-512110")

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

AS_OF = "2026-12-03"
ROOT = Path(__file__).resolve().parents[2]
CALC = ROOT / "notebooks/versions/v6_2026-12_ls_app_organic/marketing_goals_combined_calc.py"
SRC = "real-marketing-512110.marketing_analytics"

spec = importlib.util.spec_from_file_location("mgc_v6", CALC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

m.project_id = "real-marketing-512110"
m.MONITOR_STEPS = False
m.BRAND_CONFIGS["realprize"]["cost_table"] = f"{SRC}.realprize_cost_per_user"
m.BRAND_CONFIGS["realprize"]["deposits_table"] = f"{SRC}.stg_realprize_casino_deposits_marketing"
m.BRAND_CONFIGS["lonestar"]["cost_table"] = f"{SRC}.lonestar_cost_per_user"
m.BRAND_CONFIGS["lonestar"]["deposits_table"] = f"{SRC}.stg_lonestar_casino_deposits_marketing"

_read = m.read_gbq

def read_gbq(sql, project_id=None, use_bqstorage_api=True, **kw):
    return _read(sql, project_id=project_id, use_bqstorage_api=False, **kw)

m.read_gbq = read_gbq

print(f"RUN START as_of={AS_OF} project={m.project_id}", flush=True)
res = m.run_combined(AS_OF)
goals = res["goals"]
out_dir = Path(__file__).resolve().parent
goals.to_csv(out_dir / f"goals_{AS_OF}.csv", index=False)

problems = []
horizons = list(m.GOAL_HORIZONS)
expected = {
    ("realprize", p, h, d)
    for p in ("Web", "App", "Affiliate", "Blended")
    for h in horizons
    for d in range(1, h + 1)
} | {
    ("lonestar", p, h, d)
    for p in ("Web", "Affiliate", "App", "Blended")
    for h in horizons
    for d in range(1, h + 1)
}
got = set(map(tuple, goals[["brand", "population", "goal_horizon", "day"]].itertuples(index=False)))
if expected - got:
    problems.append(f"missing rows {len(expected - got)}")
if got - expected:
    problems.append(f"extra rows {len(got - expected)}")
raw = goals["raw_goal_ratio"].astype(float)
if not np.isfinite(raw).all():
    problems.append(f"non-finite raw {int((~np.isfinite(raw)).sum())}")

app = goals.loc[(goals.brand == "lonestar") & (goals.population == "App")].copy()
lines = ["horizon,day,raw,organic_share,adjusted,check"]
for h in horizons:
    sub = app.loc[app.goal_horizon == h]
    for day in (1, h):
        row = sub.loc[sub.day == day]
        if row.empty:
            problems.append(f"LS App missing h{h} d{day}")
            continue
        r = row.iloc[0]
        share, adj = r.organic_share, r.adjusted_goal_ratio
        if pd.isna(share):
            ok = pd.isna(adj)
            flag = "null" if ok else "NULL_SHARE_BUT_ADJUSTED"
        else:
            expect = float(r.raw_goal_ratio) * (1 - float(share))
            ok = pd.notna(adj) and abs(float(adj) - expect) < 1e-9
            flag = "haircut" if ok else "HAIRCUT_MISMATCH"
        if not ok:
            problems.append(f"LS App h{h} d{day} {flag}")
        lines.append(f"{h},{day},{r.raw_goal_ratio},{share},{adj},{flag}")

# RealPrize App: horizons above 120 reuse the day-120 share.
rp = goals.loc[(goals.brand == "realprize") & (goals.population == "App") & (goals.day == 1)]
s120 = rp.loc[rp.goal_horizon == 120, "organic_share"]
s150 = rp.loc[rp.goal_horizon == 150, "organic_share"]
if s120.empty or s150.empty or float(s120.iloc[0]) != float(s150.iloc[0]):
    problems.append("RP App horizon 150 share is not the day-120 share")

blend = goals.loc[(goals.brand == "lonestar") & (goals.population == "Blended"), "organic_share"]
if not (blend.fillna(0) == 0).all():
    problems.append("LS Blended organic share is not 0")

summary = out_dir / f"ls_app_spot_{AS_OF}.csv"
summary.write_text("\n".join(lines) + "\n")
print("\n".join(lines), flush=True)
print("PROBLEMS:" if problems else "CHECK PASSED", flush=True)
for p in problems:
    print(" -", p, flush=True)
print("CHECK DONE", flush=True)
