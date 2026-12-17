"""Run one frozen calc locally for an as_of date. Reads real-marketing-512110. Writes no tables.

    python run_version.py v6|v7 [AS_OF]
"""
import os
os.environ.setdefault("GOOGLE_CLOUD_QUOTA_PROJECT", "real-marketing-512110")

import importlib.util
import sys
from pathlib import Path

VERSIONS = {
    "v6": "v6_2026-12_ls_app_organic",
    "v7": "v7_2026-12_ls_app_cap60_fl_social",
}
ver = sys.argv[1]
AS_OF = sys.argv[2] if len(sys.argv) > 2 else "2026-12-08"
ROOT = Path(__file__).resolve().parents[2]
CALC = ROOT / "notebooks/versions" / VERSIONS[ver] / "marketing_goals_combined_calc.py"
OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)

spec = importlib.util.spec_from_file_location(f"mgc_{ver}", CALC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.project_id = "real-marketing-512110"
m.MONITOR_STEPS = False

import pandas_gbq

# pandas_gbq's cached user login (~/.config/pandas_gbq); gcloud ADC may be expired.
pandas_gbq.context.credentials = None
_read = m.read_gbq


def read_gbq(sql, project_id=None, use_bqstorage_api=True, **kw):
    return _read(sql, project_id=project_id, use_bqstorage_api=False, **kw)


m.read_gbq = read_gbq

print(f"RUN START {ver} as_of={AS_OF}", flush=True)
res = m.run_combined(AS_OF)
for key in ("goals", "organic", "curve", "meta"):
    res[key].to_csv(OUT / f"{ver}_{AS_OF}_{key}.csv", index=False)
print(f"RUN DONE {ver}", flush=True)
