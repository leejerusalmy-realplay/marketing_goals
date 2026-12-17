#!/usr/bin/env python3
"""Append one net-goal run to goals_net_draft_curve.

Does not create the table. Does not delete other run dates.
A run date that is already loaded is refused.
`--replace-run` deletes only that run_date, then appends.

  python load_net_curve.py runs/2026-10-02_rp_ls_net_curves_163612
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[2]
RUNS_ROOT = HERE.parents[1]
CREDS = PROJECT_ROOT / "oceanic-citadel-454608-d2-e116e15558ce.json"
PROJECT = "real-marketing-512110"
# Rows live in the sandbox table. The marketing_analytics name is a view over it.
DATASET = "analysts_sandbox"
TABLE = "goals_net_draft_curve"
LOCATION = "europe-west3"
CURVES = ("natural", "static", "combined")
CLEAN = [
    "brand",
    "population",
    "goal_horizon",
    "day",
    "net_goal_ratio",
    "is_extrapolated",
]


def meta_value(folder: Path, field: str) -> str:
    meta = pd.read_csv(folder / "run_meta.csv")
    match = meta.loc[meta["field"] == field, "value"]
    if match.empty:
        raise SystemExit(f"{folder} has no {field} in run_meta.csv")
    return str(match.iloc[0])


def curve_frame(
    folder: Path,
    curve: str,
    run_date: str,
    created_at: datetime,
    loaded_at: datetime,
) -> pd.DataFrame:
    path = folder / f"{curve}_goal.csv"
    df = pd.read_csv(path)
    missing = [col for col in CLEAN if col not in df.columns]
    if missing:
        raise SystemExit(f"{path.name} is missing {missing}")
    out = df[CLEAN].copy()
    out["goal_horizon"] = out["goal_horizon"].astype("int64")
    out["day"] = out["day"].astype("int64")
    out["net_goal_ratio"] = pd.to_numeric(out["net_goal_ratio"], errors="coerce")
    out["is_extrapolated"] = (
        out["is_extrapolated"].astype(str).str.lower().eq("true").astype("int64")
    )
    out.insert(0, "run_date", pd.to_datetime(run_date).date())
    out.insert(1, "created_at", created_at)
    out.insert(2, "loaded_at", loaded_at)
    out.insert(3, "curve", curve)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_folder")
    parser.add_argument("--replace-run", action="store_true")
    args = parser.parse_args()

    folder = Path(args.run_folder)
    if not folder.is_absolute():
        folder = RUNS_ROOT / folder
    if not folder.is_dir():
        raise SystemExit(f"no such run folder: {folder}")

    client = bigquery.Client.from_service_account_json(
        str(CREDS),
        project=PROJECT,
        location=LOCATION,
    )
    dest = f"{PROJECT}.{DATASET}.{TABLE}"
    try:
        client.get_table(dest)
    except Exception as exc:
        raise SystemExit(
            f"{dest} does not exist yet. The CREATE is in sql/goals_net_draft_curve.sql. "
            "It has not been run."
        ) from exc

    run_date = meta_value(folder, "as_of")
    created_at = pd.Timestamp(meta_value(folder, "built_at_utc"), tz="UTC").to_pydatetime()
    already = client.query(
        f"""
        SELECT COUNT(*) AS n
        FROM `{dest}`
        WHERE run_date = DATE '{run_date}'
        """
    ).result().to_dataframe(create_bqstorage_client=False)
    if int(already["n"].iloc[0]) and not args.replace_run:
        raise SystemExit(
            f"run_date {run_date} is already loaded. Pass --replace-run to reload that date only."
        )
    if args.replace_run:
        client.query(
            f"DELETE FROM `{dest}` WHERE run_date = DATE '{run_date}'"
        ).result()

    loaded_at = datetime.now(timezone.utc)
    frames = [
        curve_frame(folder, curve, run_date, created_at, loaded_at) for curve in CURVES
    ]
    out = pd.concat(frames, ignore_index=True)
    keys = ["brand", "population", "goal_horizon", "day"]
    counts = out.groupby(["curve", *keys], dropna=False).size()
    if int((counts > 1).sum()):
        raise SystemExit("a curve has a duplicate brand, population, horizon, and day")

    job = client.load_table_from_dataframe(
        out,
        dest,
        job_config=bigquery.LoadJobConfig(write_disposition="WRITE_APPEND"),
    )
    job.result()
    print(f"appended {len(out):,} rows for run_date {run_date} → {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
