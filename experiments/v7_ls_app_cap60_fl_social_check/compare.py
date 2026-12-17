"""Compare v6 vs v7 local runs (same as_of): goals at day 1, 7, 30, and the horizon day."""
import sys
from pathlib import Path

import pandas as pd

AS_OF = sys.argv[1] if len(sys.argv) > 1 else "2026-12-08"
OUT = Path(__file__).resolve().parent / "out"
KEY = ["brand", "population", "goal_horizon", "day"]

a = pd.read_csv(OUT / f"v6_{AS_OF}_goals.csv")
b = pd.read_csv(OUT / f"v7_{AS_OF}_goals.csv")
m = a.merge(b, on=KEY, suffixes=("_v6", "_v7"), how="outer", indicator=True)
print("keys:", m["_merge"].value_counts().to_dict())

m = m.loc[m["day"].isin([1, 7, 30]) | (m["day"] == m["goal_horizon"])].copy()
for c in ("raw_goal_ratio", "adjusted_goal_ratio"):
    m[f"{c}_chg_pct"] = (m[f"{c}_v7"] / m[f"{c}_v6"] - 1) * 100
cols = KEY + [
    "organic_share_v6", "organic_share_v7",
    "raw_goal_ratio_v6", "raw_goal_ratio_v7", "raw_goal_ratio_chg_pct",
    "adjusted_goal_ratio_v6", "adjusted_goal_ratio_v7", "adjusted_goal_ratio_chg_pct",
]
m[cols].sort_values(KEY).to_csv(OUT / f"compare_{AS_OF}.csv", index=False)

d1 = m.loc[m["day"] == 1, cols].copy()
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)
print(d1.round(4).to_string(index=False))
