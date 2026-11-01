"""Overlay a net ROAS goal on the 2026-10-02 gross goals export.

Reads combined_goals_detail.csv from that run. Pulls patch dollars and the
net organic share from BigQuery, then writes the trail and the final curve.
Does not create a warehouse table and does not re-run the Colab.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from google.cloud import bigquery

ROOT = Path(
    "/Users/leejerusalmy/Library/CloudStorage/GoogleDrive-lee@realplayltd.com/My Drive/lee_project"
)
EXPERIMENT = ROOT / "marketing_goals/experiments/net_roas_goal"
RUNS = ROOT / "marketing_goals/runs"
GROSS_RUN = RUNS / "2026-10-02_rp_ls_rp_app_affiliate_to_aff_123941"
CREDENTIALS = ROOT / "oceanic-citadel-454608-d2-e116e15558ce.json"

AS_OF = "2026-10-02"
PATCHES = [
    (1, 7),
    (7, 14),
    (14, 30),
    (30, 60),
    (60, 90),
    (90, 120),
    (120, 150),
    (150, 180),
    (180, 270),
    (270, 365),
]
RP_ORGANIC_CAP = 120
POP_ORDER = ["Web", "Affiliate", "App", "Blended"]


def read_sql(name: str) -> str:
    return (EXPERIMENT / "sql" / name).read_text()


def query(sql: str) -> pd.DataFrame:
    client = bigquery.Client.from_service_account_json(
        str(CREDENTIALS),
        project="oceanic-citadel-454608-d2",
        location="europe-west3",
    )
    return client.query(sql).result().to_dataframe(create_bqstorage_client=False)


def patch_label(start: int, end: int) -> str:
    return f"{start}->{end}"


def add_patch_ratio(patches: pd.DataFrame) -> pd.DataFrame:
    """Fill a patch that had no users, then attach the incremental ratio."""
    as_of = pd.Timestamp(AS_OF)
    grid = []
    brands = sorted(patches["brand"].unique())
    for brand in brands:
        for population in POP_ORDER:
            for start, end in PATCHES:
                grid.append(
                    {
                        "brand": brand,
                        "population": population,
                        "patch_start": start,
                        "patch_end": end,
                        "cohort_start": as_of - pd.Timedelta(days=end + 34),
                        "cohort_end": as_of - pd.Timedelta(days=end),
                    }
                )
    full = pd.DataFrame(grid)
    out = full.merge(
        patches.drop(columns=["cohort_start", "cohort_end"]),
        on=["brand", "population", "patch_start", "patch_end"],
        how="left",
    )
    for col in ("n_users", "gross_at_start", "net_at_start", "gross_at_end", "net_at_end"):
        out[col] = out[col].fillna(0)
    out["new_gross"] = out["gross_at_end"] - out["gross_at_start"]
    out["new_net"] = out["net_at_end"] - out["net_at_start"]
    out["ratio_kind"] = "incremental"
    out.loc[out["patch_start"] == 1, "ratio_kind"] = "cumulative"
    out.loc[out["patch_start"] == 1, "new_gross"] = out["gross_at_end"]
    out.loc[out["patch_start"] == 1, "new_net"] = out["net_at_end"]

    status = []
    ratio = []
    for row in out.itertuples(index=False):
        if row.n_users == 0:
            status.append("no_users")
            ratio.append(pd.NA)
            continue
        if row.new_gross <= 0:
            status.append("nonpositive_new_gross")
            ratio.append(pd.NA)
            continue
        status.append("ok")
        ratio.append(row.new_net / row.new_gross)
    out["ratio_status"] = status
    out["patch_ratio"] = ratio
    out["effective_patch"] = [
        patch_label(s, e) for s, e in zip(out["patch_start"], out["patch_end"])
    ]
    out["n_users"] = out["n_users"].astype(int)
    out["cohort_start"] = pd.to_datetime(out["cohort_start"]).dt.date
    out["cohort_end"] = pd.to_datetime(out["cohort_end"]).dt.date
    return out


def organic_used(organic_long: pd.DataFrame) -> pd.DataFrame:
    """One row per brand x scope x horizon, plus the share the goal uses."""
    rows = []
    for keys, part in organic_long.groupby(
        ["brand", "scope", "goal_horizon", "cohort_start", "cohort_end"],
        dropna=False,
    ):
        brand, scope, horizon, cohort_start, cohort_end = keys
        by_bucket = part.set_index("bucket")
        def val(bucket, col):
            if bucket not in by_bucket.index:
                return 0.0
            return float(by_bucket.loc[bucket, col])

        organic_net = val("organic", "net_deposit")
        acquired_net = val("acquired", "net_deposit")
        total_net = organic_net + acquired_net
        organic_gross = val("organic", "gross_deposit")
        acquired_gross = val("acquired", "gross_deposit")
        total_gross = organic_gross + acquired_gross
        rows.append(
            {
                "brand": brand,
                "scope": scope,
                "goal_horizon": int(horizon),
                "cohort_start": cohort_start,
                "cohort_end": cohort_end,
                "organic_users": int(val("organic", "n_users")),
                "acquired_users": int(val("acquired", "n_users")),
                "organic_net": round(organic_net, 2),
                "acquired_net": round(acquired_net, 2),
                "total_net": round(total_net, 2),
                "organic_share_net": (
                    organic_net / total_net if total_net != 0 else pd.NA
                ),
                "organic_gross": round(organic_gross, 2),
                "acquired_gross": round(acquired_gross, 2),
                "organic_share_gross": (
                    organic_gross / total_gross if total_gross != 0 else pd.NA
                ),
            }
        )
    measured = pd.DataFrame(rows)
    used_rows = []
    for row in measured.itertuples(index=False):
        lookup = row.goal_horizon
        pinned = False
        if row.brand == "realprize" and row.goal_horizon > RP_ORGANIC_CAP:
            lookup = RP_ORGANIC_CAP
            pinned = True
        source = measured[
            (measured["brand"] == row.brand)
            & (measured["scope"] == row.scope)
            & (measured["goal_horizon"] == lookup)
        ]
        share = source["organic_share_net"].iloc[0] if len(source) else pd.NA
        used_rows.append(
            {
                **row._asdict(),
                "share_lookup_horizon": lookup,
                "organic_share_used": share,
                "share_pinned": pinned,
            }
        )
    return pd.DataFrame(used_rows)


def scope_for(brand: str, population: str) -> str | None:
    if population == "Blended":
        return None
    if brand == "lonestar" and population == "App":
        return None
    if population == "App":
        return "app"
    return "non_app"


def build_curve(
    goals: pd.DataFrame, patches: pd.DataFrame, organic: pd.DataFrame
) -> pd.DataFrame:
    patch_ix = patches.set_index(["brand", "population", "patch_start", "patch_end"])
    organic_ix = organic.set_index(["brand", "scope", "goal_horizon"])
    pieces = []

    for (brand, population, horizon), part in goals.groupby(
        ["brand", "population", "goal_horizon"]
    ):
        part = part.sort_values("day")
        raw = {0: 0.0}
        extrapolated = {0: False}
        for row in part.itertuples(index=False):
            raw[int(row.day)] = float(row.raw_goal_ratio)
            extrapolated[int(row.day)] = bool(row.is_extrapolated)

        net_before = {0: 0.0}
        day_rows = []
        for start, end in PATCHES:
            try:
                patch = patch_ix.loc[(brand, population, start, end)]
            except KeyError:
                patch = None
            day_span = range(1, end + 1) if start == 1 else range(start + 1, end + 1)
            days = [day for day in day_span if day in raw]
            anchor_day = 0 if start == 1 else start
            anchor_raw = raw.get(anchor_day, 0.0)
            anchor_net = net_before.get(anchor_day)
            ratio = None if patch is None else patch.patch_ratio
            status = "missing_patch" if patch is None else patch.ratio_status
            if pd.isna(ratio):
                ratio = None

            for day in days:
                reason = status
                value = None
                if extrapolated.get(day, False):
                    reason = "extrapolated_tail"
                elif ratio is None:
                    value = None
                elif anchor_net is None:
                    value = None
                    reason = "missing_anchor"
                else:
                    value = anchor_net + (raw[day] - anchor_raw) * float(ratio)
                    reason = "ok"
                net_before[day] = value
                day_rows.append(
                    {
                        "day": day,
                        "patch_start": start,
                        "patch_end": end,
                        "effective_patch": patch_label(start, end),
                        "patch_ratio": ratio,
                        "ratio_kind": None if patch is None else patch.ratio_kind,
                        "ratio_status": reason,
                        "anchor_day": anchor_day,
                        "anchor_raw_goal_ratio": anchor_raw,
                        "anchor_net_before_organic": anchor_net,
                        "raw_step": raw[day] - anchor_raw,
                        "net_goal_before_organic": value,
                    }
                )

        trail = pd.DataFrame(day_rows)
        merged = part.merge(trail, on="day", how="left", suffixes=("", "_trail"))
        scope = scope_for(brand, population)
        if scope is None:
            share = 0.0
            lookup_h = pd.NA
            pinned = False
        else:
            try:
                org = organic_ix.loc[(brand, scope, int(horizon))]
                share = org.organic_share_used
                lookup_h = int(org.share_lookup_horizon)
                pinned = bool(org.share_pinned)
            except KeyError:
                share = pd.NA
                lookup_h = pd.NA
                pinned = False
        merged["organic_scope"] = scope if scope is not None else "forced_zero"
        merged["organic_share_net"] = share
        merged["organic_share_lookup_horizon"] = lookup_h
        merged["organic_share_pinned"] = pinned
        if pd.isna(share):
            merged["net_goal_ratio"] = pd.NA
        else:
            merged["net_goal_ratio"] = merged["net_goal_before_organic"] * (1 - share)
        pieces.append(merged)

    out = pd.concat(pieces, ignore_index=True)
    out["population"] = pd.Categorical(out["population"], POP_ORDER, ordered=True)
    return out.sort_values(
        ["brand", "population", "goal_horizon", "day"]
    ).reset_index(drop=True)


def main() -> None:
    stamp = datetime.now().strftime("%H%M%S")
    output = RUNS / f"2026-10-02_rp_ls_net_roas_{stamp}"
    output.mkdir(parents=True, exist_ok=True)
    print("querying patch dollars")
    patch_dollars = query(read_sql("patch_net_ratio.sql"))
    print("querying organic share")
    organic_long = query(read_sql("organic_share_net.sql"))
    patches = add_patch_ratio(patch_dollars)
    organic = organic_used(organic_long)

    goals = pd.read_csv(GROSS_RUN / "combined_goals_detail.csv")
    goals["is_extrapolated"] = (
        goals["is_extrapolated"].astype(str).str.lower().eq("true")
    )
    curve = build_curve(goals, patches, organic)

    trail_cols = [
        "brand",
        "population",
        "goal_horizon",
        "day",
        "raw_goal_ratio",
        "organic_share",
        "adjusted_goal_ratio",
        "is_extrapolated",
        "effective_patch",
        "patch_start",
        "patch_end",
        "ratio_kind",
        "patch_ratio",
        "ratio_status",
        "anchor_day",
        "anchor_raw_goal_ratio",
        "anchor_net_before_organic",
        "raw_step",
        "net_goal_before_organic",
        "organic_scope",
        "organic_share_net",
        "organic_share_lookup_horizon",
        "organic_share_pinned",
        "net_goal_ratio",
    ]
    final_cols = [
        "brand",
        "population",
        "goal_horizon",
        "day",
        "raw_goal_ratio",
        "organic_share",
        "adjusted_goal_ratio",
        "net_goal_before_organic",
        "organic_share_net",
        "net_goal_ratio",
        "is_extrapolated",
        "effective_patch",
        "ratio_status",
    ]
    curve[trail_cols].to_csv(output / "net_goal_by_day.csv", index=False)
    curve[final_cols].to_csv(output / "combined_goals_net.csv", index=False)
    patches.sort_values(["brand", "population", "patch_end"]).to_csv(
        output / "patch_net_ratio.csv", index=False
    )
    organic.sort_values(["brand", "scope", "goal_horizon"]).to_csv(
        output / "organic_share_net.csv", index=False
    )

    meta = pd.DataFrame(
        [
            ("as_of", AS_OF),
            ("gross_run", str(GROSS_RUN.relative_to(ROOT))),
            ("gross_curve", "raw_goal_ratio from combined_goals_detail.csv"),
            (
                "net_and_patch_gross",
                "real-marketing-512110.marketing_analytics.fct_marketing_user_daily",
            ),
            (
                "users",
                "real-marketing-512110.marketing_analytics.realprize_cost_per_user and lonestar_cost_per_user",
            ),
            ("lookback_days", "35"),
            ("ls_app_floor", "2026-08-05"),
            ("rp_organic_cap_horizon", str(RP_ORGANIC_CAP)),
            ("ls_app_organic_share", "0"),
            ("blended_organic_share", "0"),
            ("blended_users", "all loaded users, including App"),
            ("cv_replayed", "no"),
            ("winsor_replayed", "no"),
            ("built_at_utc", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")),
        ],
        columns=["field", "value"],
    )
    meta.to_csv(output / "run_meta.csv", index=False)
    (output / "LABEL.md").write_text(
        "\n".join(
            [
                "# Net ROAS goal overlay",
                "",
                "*Lee Jerusalmy*",
                "",
                "as_of 2026-10-02. Gross curve from "
                "`runs/2026-10-02_rp_ls_rp_app_affiliate_to_aff_123941`. "
                "Net ratio and net organic share from "
                "`real-marketing-512110.marketing_analytics.fct_marketing_user_daily`. "
                "Method is in `marketing_goals/experiments/net_roas_goal/NOTES.md`.",
                "",
            ]
        )
    )
    print(f"wrote {output}")
    web = curve[
        (curve.brand == "realprize")
        & (curve.population == "Web")
        & (curve.goal_horizon == 120)
        & (curve.day.isin([7, 14, 30, 60, 120]))
    ]
    print(
        web[
            [
                "day",
                "raw_goal_ratio",
                "patch_ratio",
                "net_goal_before_organic",
                "organic_share_net",
                "net_goal_ratio",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
