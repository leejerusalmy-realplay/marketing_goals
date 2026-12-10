#!/usr/bin/env python3
"""Compare two marketing-goals runs and write an English brief plus an Excel audit.

The bridge sheet uses Excel formulas for adjusted goals and the organic/shape split.
Spend, CPA, sources, campaigns, and deals are query results (values) on later sheets.
"""

from __future__ import annotations

import argparse
import decimal
import json
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from google.cloud import bigquery
from google.oauth2 import service_account
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
CREDS = ROOT / "oceanic-citadel-454608-d2-e116e15558ce.json"
MARKETING = "real-marketing-512110.marketing_analytics"
HORIZON = 120
PAGE_DAYS = (7, 30, 60, 120)
PACE_DAYS = (7, 30, 60)
GOAL_PP = 0.02
EFFECT_PP = 0.01
ARPU_REL = 0.10
CPA_OPEN_REL = 0.15
SOURCE_SHARE = 0.10
SOURCE_SHARE_PP = 0.10
SOURCE_CPA_REL = 0.25
SOURCE_ARPU_REL = 0.20
NEW_SOURCE_BEFORE = 0.02
NEW_SOURCE_AFTER = 0.05
CAMPAIGN_STOP_SHARE = 0.05
CAMPAIGN_STOP_LEFT = 0.20
MATERIAL_CAMPAIGN = 0.10
APP_FLOOR = date(2026, 8, 5)
GOAL_POPS = ("Web", "App", "Affiliate", "Blended")
PATCHES = ((1, 7), (7, 14), (14, 30), (30, 60), (60, 90), (90, 120))
MIX_POPS = ("Web", "App", "Affiliate", "PPC", "Organic")
PURCHASE = {"pur", "purchase", "ftd", "value", "roas"}
INSTALL = {"mai", "install", "cpi"}
REGISTRATION = {"reg", "lead", "registration", "cpl"}

RP_POP = """
CASE
  WHEN affid = 2290 THEN 'Organic'
  WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
  WHEN marketing_population = 'WEB' THEN 'Web'
  WHEN channel_type = 'app_affiliate' THEN 'Affiliate'
  WHEN marketing_population = 'APP' THEN 'App'
  WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
  ELSE 'Affiliate'
END
"""

LS_POP = f"""
CASE
  WHEN marketing_population IN ('SEO', 'Shared Link', 'Organic') THEN 'Organic'
  WHEN marketing_population = 'WEB' THEN 'Web'
  WHEN marketing_population = 'APP' AND cost_date >= DATE '{APP_FLOOR.isoformat()}' THEN 'App'
  WHEN marketing_population IN ('Google PPC', 'Bing PPC', 'PPC') THEN 'PPC'
  ELSE 'Affiliate'
END
"""


def pct(x, digits=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x * 100:.{digits}f}%"


def pp(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    sign = "+" if x > 0 else ""
    return f"{sign}{x * 100:.1f} pp"


def rel_pct(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    sign = "+" if x > 0 else ""
    return f"{sign}{x * 100:.0f}%"


def money(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    ax = abs(x)
    if ax >= 1_000_000:
        return f"${x / 1_000_000:.1f}m"
    if ax >= 1_000:
        return f"${x / 1_000:.0f}k"
    return f"${x:.0f}"


def num(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:,.0f}"


def nz(value):
    if value is None or pd.isna(value):
        return 0.0
    return float(value)


def rel_change(before, after):
    if before is None or after is None or pd.isna(before) or pd.isna(after):
        return None
    before = float(before)
    after = float(after)
    if before == 0:
        return None
    return (after - before) / abs(before)


def as_date(value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value)[:10]
    return datetime.strptime(text, "%Y-%m-%d").date()


def nth_weekday(year, month, weekday, n):
    """weekday: Monday=0. n is 1-based."""
    first = date(year, month, 1)
    shift = (weekday - first.weekday()) % 7
    return first + timedelta(days=shift + 7 * (n - 1))


def holiday_spans(year):
    thanksgiving = nth_weekday(year, 11, 3, 4)
    spans = {
        "New Year": [date(year, 1, 1)],
        "Super Bowl": [nth_weekday(year, 2, 6, 2)],
        "July 4": [date(year, 7, 4)],
        "Labor Day": [nth_weekday(year, 9, 0, 1)],
        "Halloween": [date(year, 10, 31)],
        "Thanksgiving": [thanksgiving],
        "Black Friday": [thanksgiving + timedelta(days=1)],
        "Cyber Monday": [thanksgiving + timedelta(days=4)],
        "Christmas week": [date(year, 12, d) for d in (24, 25, 26)],
    }
    return spans


def holidays_in_window(start, end):
    if start is None or end is None:
        return []
    found = []
    for year in range(start.year, end.year + 1):
        for name, days in holiday_spans(year).items():
            if any(start <= day <= end for day in days):
                found.append((name, min(d for d in days if start <= d <= end)))
    return found


def _stamp_dates(cv, organic, meta):
    for frame in (cv, organic):
        frame["cohort_start"] = frame["cohort_start"].map(as_date)
        frame["cohort_end"] = frame["cohort_end"].map(as_date)
    meta["as_of_date"] = as_date(meta["as_of_date"])
    return {"goals": None, "cv": cv, "organic": organic, "meta": meta}


def load_run_folder(folder: Path):
    goals = pd.read_csv(folder / "combined_goals_detail.csv")
    goals = goals[goals["goal_horizon"] == HORIZON].copy()
    cv = pd.read_csv(folder / "combined_cv_summary_adaptive_test.csv")
    organic = pd.read_csv(folder / "combined_organic_share.csv")
    meta = pd.read_csv(folder / "run_meta.csv").iloc[0].to_dict()
    packed = _stamp_dates(cv, organic, meta)
    packed["goals"] = goals
    packed["meta"]["source"] = str(folder)
    return packed


def load_run_tables(client, as_of: date):
    meta_table = f"{MARKETING}.marketing_goals_combined_run_meta"
    meta_frame = run_sql(
        client,
        f"""
        SELECT * FROM `{meta_table}`
        WHERE as_of_date = DATE '{as_of.isoformat()}'
        QUALIFY ROW_NUMBER() OVER (PARTITION BY as_of_date ORDER BY loaded_at DESC) = 1
        """,
        "europe-west3",
    )
    if meta_frame.empty:
        raise SystemExit(f"No row in {meta_table} for as_of_date {as_of.isoformat()}")
    meta = meta_frame.iloc[0].to_dict()
    loaded = meta["loaded_at"]
    if isinstance(loaded, datetime):
        loaded_lit = loaded.strftime("%Y-%m-%d %H:%M:%S.%f")
    else:
        loaded_lit = str(loaded)
    where = (
        f"as_of_date = DATE '{as_of.isoformat()}' "
        f"AND run_tag = '{meta['run_tag']}' "
        f"AND loaded_at = DATETIME '{loaded_lit}'"
    )
    goals = run_sql(
        client,
        f"""
        SELECT * FROM `{MARKETING}.marketing_goals_combined_detail`
        WHERE {where} AND goal_horizon = {HORIZON}
        """,
        "europe-west3",
    )
    cv = run_sql(
        client,
        f"SELECT * FROM `{MARKETING}.marketing_goals_combined_cv_summary` WHERE {where}",
        "europe-west3",
    )
    organic = run_sql(
        client,
        f"SELECT * FROM `{MARKETING}.marketing_goals_combined_organic_share` WHERE {where}",
        "europe-west3",
    )
    packed = _stamp_dates(cv, organic, meta)
    packed["goals"] = goals
    packed["meta"]["source"] = meta_table
    return packed


def load_run(spec: str, client):
    path = Path(spec)
    if path.is_dir():
        return load_run_folder(path)
    return load_run_tables(client, date.fromisoformat(spec))


def early_window(cv, brand, population):
    rows = cv[(cv["brand"] == brand) & (cv["population"] == population) & (cv["patch"] == "1->7")]
    if rows.empty:
        return None, None
    row = rows.iloc[0]
    return row["cohort_start"], row["cohort_end"]


def h120_window(organic, brand, population):
    scope = "app" if population == "App" else "non_app"
    if population == "Blended":
        return None, None
    rows = organic[
        (organic["brand"] == brand)
        & (organic["scope"] == scope)
        & (organic["goal_horizon"] == HORIZON)
        & (organic["checkpoint_day"] == HORIZON)
    ]
    if rows.empty:
        return None, None
    row = rows.iloc[0]
    return row["cohort_start"], row["cohort_end"]


def objective_of(name):
    if name is None or (isinstance(name, float) and math.isnan(name)):
        return "unknown"
    text = str(name).strip()
    if text == "" or text.lower() in {"none", "(unnamed)", "nan"}:
        return "unknown"
    tokens = re.split(r"[^a-z0-9]+", text.lower())
    found = []
    for token in tokens:
        if token in {"cw", "cwd"} or re.fullmatch(r"cw\d+", token) or re.fullmatch(r"cwd\d+", token):
            continue
        if token in PURCHASE or token in INSTALL or token in REGISTRATION:
            found.append(token)
    if not found:
        return "unknown"
    last = found[-1]
    if last in PURCHASE:
        return "purchase"
    if last in INSTALL:
        return "install"
    return "registration"


def bq_clients():
    if CREDS.is_file():
        creds = service_account.Credentials.from_service_account_file(str(CREDS))
        marketing = bigquery.Client(credentials=creds, project="real-marketing-512110")
        studio = bigquery.Client(credentials=creds, project="oceanic-citadel-454608-d2")
        return marketing, studio
    # The key file stays off git. A cloud run uses the Google login attached to that run.
    marketing = bigquery.Client(project="real-marketing-512110")
    studio = bigquery.Client(project="oceanic-citadel-454608-d2")
    return marketing, studio


def run_sql(client, sql, location):
    job = client.query(sql, location=location)
    frame = job.result().to_dataframe(create_bqstorage_client=False)
    for col in frame.columns:
        if frame[col].map(lambda value: isinstance(value, decimal.Decimal)).any():
            frame[col] = frame[col].astype(float)
    return frame


def window_structs(rows):
    parts = []
    for row in rows:
        parts.append(
            "STRUCT('{brand}' AS brand, '{population}' AS population, "
            "'{window}' AS window_name, DATE '{start}' AS cohort_start, DATE '{end}' AS cohort_end)".format(
                brand=row["brand"],
                population=row["population"],
                window=row["window"],
                start=row["start"].isoformat(),
                end=row["end"].isoformat(),
            )
        )
    return ",\n    ".join(parts)


def users_sql(windows_sql, want_campaign=False, want_source=False):
    extra_user = ""
    extra_group = ""
    if want_source:
        extra_user += ",\n    source_key, affid, media_source, agency, channel"
        extra_group += ", source_key, affid, media_source, agency, channel"
    if want_campaign:
        extra_user += ",\n    campaign_name"
        extra_group += ", campaign_name"
    return f"""
WITH windows AS (
  SELECT * FROM UNNEST([
    {windows_sql}
  ])
),
rp_cost_rows AS (
  SELECT
    'realprize' AS brand,
    id,
    affid,
    channel_type,
    media_source,
    agency,
    channel,
    IFNULL(NULLIF(campaign_name, ''), '(unnamed)') AS campaign_name,
    cost_date,
    IFNULL(spend, 0) AS spend,
    {RP_POP} AS population
  FROM `{MARKETING}.realprize_cost_per_user`
  WHERE cost_date BETWEEN (
      SELECT MIN(cohort_start) FROM windows WHERE brand = 'realprize'
    ) AND (
      SELECT MAX(cohort_end) FROM windows WHERE brand = 'realprize'
    )
    AND affid != 4313
),
ls_cost_rows AS (
  SELECT
    'lonestar' AS brand,
    id,
    affid,
    channel_type,
    media_source,
    agency,
    channel,
    IFNULL(NULLIF(campaign_name, ''), '(unnamed)') AS campaign_name,
    cost_date,
    IFNULL(spend, 0) AS spend,
    {LS_POP} AS population
  FROM `{MARKETING}.lonestar_cost_per_user`
  WHERE cost_date BETWEEN (
      SELECT MIN(cohort_start) FROM windows WHERE brand = 'lonestar'
    ) AND (
      SELECT MAX(cohort_end) FROM windows WHERE brand = 'lonestar'
    )
    AND affid NOT IN (4866, 7127)
),
cost_rows AS (
  SELECT * FROM rp_cost_rows
  UNION ALL
  SELECT * FROM ls_cost_rows
),
tagged AS (
  SELECT
    r.brand,
    w.population,
    w.window_name,
    r.id,
    r.affid,
    r.media_source,
    r.agency,
    r.channel,
    r.campaign_name,
    r.cost_date,
    r.spend,
    CASE
      WHEN w.population = 'App' THEN CONCAT(IFNULL(NULLIF(r.media_source, ''), '(blank media)'), ' | ', IFNULL(NULLIF(r.agency, ''), '(blank agency)'))
      WHEN r.media_source IS NOT NULL AND r.media_source != '' THEN r.media_source
      ELSE CONCAT('affid ', CAST(r.affid AS STRING))
    END AS source_key
  FROM cost_rows r
  JOIN windows w
    ON r.brand = w.brand
   AND r.population = w.population
   AND r.cost_date BETWEEN w.cohort_start AND w.cohort_end
),
clocks AS (
  SELECT
    brand,
    population,
    window_name,
    id,
    MIN(cost_date) AS cost_date
    {extra_user.replace("source_key, affid, media_source, agency, channel", "ANY_VALUE(source_key) AS source_key, ANY_VALUE(affid) AS affid, ANY_VALUE(media_source) AS media_source, ANY_VALUE(agency) AS agency, ANY_VALUE(channel) AS channel").replace("campaign_name", "ANY_VALUE(campaign_name) AS campaign_name") if False else ""}
  FROM tagged
  WHERE id > 0
  GROUP BY brand, population, window_name, id {extra_group}
)
SELECT 1
"""


def scale_sql(windows_sql):
    return f"""
WITH windows AS (
  SELECT * FROM UNNEST([
    {windows_sql}
  ])
),
rp_cost_rows AS (
  SELECT
    'realprize' AS brand, id, cost_date, IFNULL(spend, 0) AS spend,
    {RP_POP} AS population
  FROM `{MARKETING}.realprize_cost_per_user`
  WHERE affid != 4313
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'realprize')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'realprize')
),
ls_cost_rows AS (
  SELECT
    'lonestar' AS brand, id, cost_date, IFNULL(spend, 0) AS spend,
    {LS_POP} AS population
  FROM `{MARKETING}.lonestar_cost_per_user`
  WHERE affid NOT IN (4866, 7127)
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'lonestar')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'lonestar')
),
cost_rows AS (SELECT * FROM rp_cost_rows UNION ALL SELECT * FROM ls_cost_rows),
tagged AS (
  SELECT r.*, w.window_name
  FROM cost_rows r
  JOIN windows w
    ON r.brand = w.brand AND r.population = w.population
   AND r.cost_date BETWEEN w.cohort_start AND w.cohort_end
),
spend AS (
  SELECT brand, population, window_name,
    SUM(spend) AS spend,
    COUNT(DISTINCT IF(id > 0, id, NULL)) AS users
  FROM tagged
  GROUP BY 1, 2, 3
),
clocks AS (
  SELECT brand, population, window_name, id, MIN(cost_date) AS cost_date
  FROM tagged
  WHERE id > 0
  GROUP BY 1, 2, 3, 4
),
deposits AS (
  SELECT 'realprize' AS brand, user_id, deposit_date, deposit_amount
  FROM `{MARKETING}.stg_realprize_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED' AND deposit_amount > 0
  UNION ALL
  SELECT 'lonestar', user_id, deposit_date, deposit_amount
  FROM `{MARKETING}.stg_lonestar_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED' AND deposit_amount > 0
),
d7 AS (
  SELECT c.brand, c.population, c.window_name,
    SUM(d.deposit_amount) AS d7_revenue,
    COUNT(DISTINCT d.user_id) AS d7_payers
  FROM clocks c
  LEFT JOIN deposits d
    ON d.brand = c.brand
   AND d.user_id = c.id
   AND d.deposit_date BETWEEN c.cost_date AND DATE_ADD(c.cost_date, INTERVAL 6 DAY)
  GROUP BY 1, 2, 3
)
SELECT
  s.brand, s.population, s.window_name, s.spend, s.users,
  SAFE_DIVIDE(s.spend, s.users) AS cpa,
  d.d7_revenue, d.d7_payers,
  SAFE_DIVIDE(d.d7_revenue, s.users) AS d7_arpu,
  SAFE_DIVIDE(d.d7_payers, s.users) AS d7_payer_rate,
  SAFE_DIVIDE(d.d7_revenue, d.d7_payers) AS d7_ticket
FROM spend s
LEFT JOIN d7 d USING (brand, population, window_name)
"""


def source_sql(windows_sql):
    return f"""
WITH windows AS (
  SELECT * FROM UNNEST([
    {windows_sql}
  ])
),
rp_cost_rows AS (
  SELECT 'realprize' AS brand, id, affid, media_source, agency, channel, cost_date, IFNULL(spend, 0) AS spend,
    {RP_POP} AS population
  FROM `{MARKETING}.realprize_cost_per_user`
  WHERE affid != 4313
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'realprize')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'realprize')
),
ls_cost_rows AS (
  SELECT 'lonestar' AS brand, id, affid, media_source, agency, channel, cost_date, IFNULL(spend, 0) AS spend,
    {LS_POP} AS population
  FROM `{MARKETING}.lonestar_cost_per_user`
  WHERE affid NOT IN (4866, 7127)
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'lonestar')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'lonestar')
),
cost_rows AS (SELECT * FROM rp_cost_rows UNION ALL SELECT * FROM ls_cost_rows),
tagged AS (
  SELECT
    r.brand, w.population, w.window_name, r.id, r.affid, r.media_source, r.agency, r.channel,
    r.cost_date, r.spend,
    CASE
      WHEN w.population = 'App' THEN CONCAT(IFNULL(NULLIF(r.media_source, ''), '(blank media)'), ' | ', IFNULL(NULLIF(r.agency, ''), '(blank agency)'))
      WHEN r.media_source IS NOT NULL AND r.media_source != '' THEN r.media_source
      ELSE CONCAT('affid ', CAST(r.affid AS STRING))
    END AS source_key
  FROM cost_rows r
  JOIN windows w
    ON r.brand = w.brand AND r.population = w.population
   AND r.cost_date BETWEEN w.cohort_start AND w.cohort_end
),
spend AS (
  SELECT brand, population, window_name, source_key,
    ANY_VALUE(affid) AS affid,
    ANY_VALUE(media_source) AS media_source,
    ANY_VALUE(agency) AS agency,
    ANY_VALUE(channel) AS channel,
    SUM(spend) AS spend,
    COUNT(DISTINCT IF(id > 0, id, NULL)) AS users
  FROM tagged
  GROUP BY 1, 2, 3, 4
),
clocks AS (
  SELECT brand, population, window_name, source_key, id, MIN(cost_date) AS cost_date
  FROM tagged
  WHERE id > 0
  GROUP BY 1, 2, 3, 4, 5
),
deposits AS (
  SELECT 'realprize' AS brand, user_id, deposit_date, deposit_amount
  FROM `{MARKETING}.stg_realprize_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED' AND deposit_amount > 0
  UNION ALL
  SELECT 'lonestar', user_id, deposit_date, deposit_amount
  FROM `{MARKETING}.stg_lonestar_casino_deposits_marketing`
  WHERE deposit_status = 'APPROVED' AND deposit_amount > 0
),
d7 AS (
  SELECT c.brand, c.population, c.window_name, c.source_key,
    SUM(d.deposit_amount) AS d7_revenue
  FROM clocks c
  LEFT JOIN deposits d
    ON d.brand = c.brand AND d.user_id = c.id
   AND d.deposit_date BETWEEN c.cost_date AND DATE_ADD(c.cost_date, INTERVAL 6 DAY)
  GROUP BY 1, 2, 3, 4
)
SELECT s.*, SAFE_DIVIDE(s.spend, s.users) AS cpa,
  d.d7_revenue, SAFE_DIVIDE(d.d7_revenue, s.users) AS d7_arpu
FROM spend s
LEFT JOIN d7 d USING (brand, population, window_name, source_key)
"""


def campaign_sql(windows_sql):
    return source_sql(windows_sql).replace(
        "SELECT\n    r.brand, w.population, w.window_name, r.id, r.affid, r.media_source, r.agency, r.channel,\n    r.cost_date, r.spend,",
        "SELECT\n    r.brand, w.population, w.window_name, r.id, r.affid, r.media_source, r.agency, r.channel,\n    IFNULL(NULLIF(r.campaign_name, ''), '(unnamed)') AS campaign_name,\n    r.cost_date, r.spend,",
    ).replace(
        "rp_cost_rows AS (\n  SELECT 'realprize' AS brand, id, affid, media_source, agency, channel, cost_date, IFNULL(spend, 0) AS spend,",
        "rp_cost_rows AS (\n  SELECT 'realprize' AS brand, id, affid, media_source, agency, channel, campaign_name, cost_date, IFNULL(spend, 0) AS spend,",
    ).replace(
        "ls_cost_rows AS (\n  SELECT 'lonestar' AS brand, id, affid, media_source, agency, channel, cost_date, IFNULL(spend, 0) AS spend,",
        "ls_cost_rows AS (\n  SELECT 'lonestar' AS brand, id, affid, media_source, agency, channel, campaign_name, cost_date, IFNULL(spend, 0) AS spend,",
    ).replace(
        "SELECT brand, population, window_name, source_key,\n    ANY_VALUE(affid) AS affid,",
        "SELECT brand, population, window_name, source_key, campaign_name,\n    ANY_VALUE(affid) AS affid,",
    ).replace(
        "GROUP BY 1, 2, 3, 4\n),\nclocks AS (",
        "GROUP BY 1, 2, 3, 4, 5\n),\nclocks AS (",
    ).replace(
        "SELECT brand, population, window_name, source_key, id, MIN(cost_date) AS cost_date\n  FROM tagged\n  WHERE id > 0\n  GROUP BY 1, 2, 3, 4, 5",
        "SELECT brand, population, window_name, source_key, campaign_name, id, MIN(cost_date) AS cost_date\n  FROM tagged\n  WHERE id > 0\n  GROUP BY 1, 2, 3, 4, 5, 6",
    ).replace(
        "SELECT c.brand, c.population, c.window_name, c.source_key,\n    SUM(d.deposit_amount) AS d7_revenue",
        "SELECT c.brand, c.population, c.window_name, c.source_key, c.campaign_name,\n    SUM(d.deposit_amount) AS d7_revenue",
    ).replace(
        "GROUP BY 1, 2, 3, 4\n)\nSELECT s.*, SAFE_DIVIDE(s.spend, s.users) AS cpa,\n  d.d7_revenue, SAFE_DIVIDE(d.d7_revenue, s.users) AS d7_arpu\nFROM spend s\nLEFT JOIN d7 d USING (brand, population, window_name, source_key)",
        "GROUP BY 1, 2, 3, 4, 5\n)\nSELECT s.*, SAFE_DIVIDE(s.spend, s.users) AS cpa,\n  d.d7_revenue, SAFE_DIVIDE(d.d7_revenue, s.users) AS d7_arpu\nFROM spend s\nLEFT JOIN d7 d USING (brand, population, window_name, source_key, campaign_name)",
    )


def dup_sql(brand_windows):
    """brand_windows: list of (start, end) for realprize App."""
    clauses = " OR ".join(
        f"(cost_date BETWEEN DATE '{s.isoformat()}' AND DATE '{e.isoformat()}')"
        for s, e in brand_windows
    )
    return f"""
WITH app_cost_rows AS (
  SELECT id, cost_date
  FROM `{MARKETING}.realprize_cost_per_user`
  WHERE id > 0
    AND affid != 4313
    AND ({clauses})
    AND channel_type != 'app_affiliate'
    AND marketing_population = 'APP'
)
SELECT COUNT(*) AS duplicate_id_days
FROM (
  SELECT id, cost_date
  FROM app_cost_rows
  GROUP BY id, cost_date
  HAVING COUNT(*) > 1
)
"""


def deals_sql(as_of_before, as_of_after):
    return f"""
WITH hist AS (
  SELECT 'realprize' AS brand, affId, cpa, cpl, revshare, cpa_base, unqual_days, date,
    purchase_url, reg_url, lead_url, ftd_url
  FROM `{MARKETING}.stg_realprize_aff_deal_history_marketing`
  UNION ALL
  SELECT 'lonestar', affId, cpa, cpl, revshare, cpa_base, unqual_days, date,
    purchase_url, reg_url, lead_url, ftd_url
  FROM `{MARKETING}.stg_lonestar_aff_deal_history_marketing`
),
picked AS (
  SELECT *,
    IF(date <= DATETIME '{as_of_before.isoformat()} 23:59:59', 1, 0) AS in_before,
    IF(date <= DATETIME '{as_of_after.isoformat()} 23:59:59', 1, 0) AS in_after
  FROM hist
),
before_deal AS (
  SELECT * EXCEPT(in_before, in_after)
  FROM picked
  WHERE in_before = 1
  QUALIFY ROW_NUMBER() OVER (PARTITION BY brand, affId ORDER BY date DESC) = 1
),
after_deal AS (
  SELECT * EXCEPT(in_before, in_after)
  FROM picked
  WHERE in_after = 1
  QUALIFY ROW_NUMBER() OVER (PARTITION BY brand, affId ORDER BY date DESC) = 1
)
SELECT
  b.brand,
  b.affId AS affid,
  b.cpa AS cpa_before, a.cpa AS cpa_after,
  b.cpa_base AS cpa_base_before, a.cpa_base AS cpa_base_after,
  b.revshare AS revshare_before, a.revshare AS revshare_after,
  b.unqual_days AS unqual_days_before, a.unqual_days AS unqual_days_after,
  b.date AS deal_date_before, a.date AS deal_date_after,
  a.ftd_url, a.lead_url, a.cpl AS cpl_after
FROM before_deal b
JOIN after_deal a USING (brand, affId)
WHERE b.cpa != a.cpa
   OR b.cpa_base != a.cpa_base
   OR b.revshare != a.revshare
   OR IFNULL(b.unqual_days, -1) != IFNULL(a.unqual_days, -1)
"""


def affid_sql(windows_sql):
    return f"""
WITH windows AS (
  SELECT * FROM UNNEST([
    {windows_sql}
  ])
),
rp_cost_rows AS (
  SELECT 'realprize' AS brand, id, affid, cost_date, IFNULL(spend, 0) AS spend,
    {RP_POP} AS population
  FROM `{MARKETING}.realprize_cost_per_user`
  WHERE affid != 4313
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'realprize')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'realprize')
),
ls_cost_rows AS (
  SELECT 'lonestar' AS brand, id, affid, cost_date, IFNULL(spend, 0) AS spend,
    {LS_POP} AS population
  FROM `{MARKETING}.lonestar_cost_per_user`
  WHERE affid NOT IN (4866, 7127)
    AND cost_date BETWEEN (SELECT MIN(cohort_start) FROM windows WHERE brand = 'lonestar')
                      AND (SELECT MAX(cohort_end) FROM windows WHERE brand = 'lonestar')
),
cost_rows AS (SELECT * FROM rp_cost_rows UNION ALL SELECT * FROM ls_cost_rows)
SELECT r.brand, w.population, w.window_name, r.affid,
  SUM(r.spend) AS spend,
  COUNT(DISTINCT IF(r.id > 0, r.id, NULL)) AS users
FROM cost_rows r
JOIN windows w
  ON r.brand = w.brand AND r.population = w.population
 AND r.cost_date BETWEEN w.cohort_start AND w.cohort_end
GROUP BY 1, 2, 3, 4
"""


def studio_sql(day, prior):
    return f"""
WITH days AS (
  SELECT DATE '{day.isoformat()}' AS activity_date, 'holiday' AS period
  UNION ALL
  SELECT DATE '{prior.isoformat()}', 'prior_week'
),
rp_logins AS (
  SELECT 'realprize' AS brand, DATE(l.date) AS activity_date, l.userId AS user_id
  FROM `oceanic-citadel-454608-d2.realprize.casino_logins` l
  JOIN `oceanic-citadel-454608-d2.realprize.casino_users` u ON l.userId = u.id
  WHERE l.action = 'login'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(l.date) IN (DATE '{day.isoformat()}', DATE '{prior.isoformat()}')
),
ls_logins AS (
  SELECT 'lonestar' AS brand, DATE(l.date) AS activity_date, l.userId AS user_id
  FROM `oceanic-citadel-454608-d2.lonestar.casino_logins` l
  JOIN `oceanic-citadel-454608-d2.lonestar.casino_users` u ON l.userId = u.id
  WHERE l.action = 'login'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(l.date) IN (DATE '{day.isoformat()}', DATE '{prior.isoformat()}')
),
logins AS (SELECT * FROM rp_logins UNION ALL SELECT * FROM ls_logins),
dau AS (
  SELECT l.brand, d.period, COUNT(DISTINCT l.user_id) AS dau
  FROM logins l
  JOIN days d USING (activity_date)
  GROUP BY 1, 2
),
rp_dep AS (
  SELECT 'realprize' AS brand, DATE(dl.date) AS deposit_date, dl.playerId AS player_id, dl.amount / 100 AS revenue
  FROM `oceanic-citadel-454608-d2.realprize.casino_astropay_dmn` dl
  JOIN `oceanic-citadel-454608-d2.realprize.casino_users` u ON dl.playerId = u.id
  WHERE dl.Status = 'APPROVED'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(dl.date) IN (DATE '{day.isoformat()}', DATE '{prior.isoformat()}')
),
ls_dep AS (
  SELECT 'lonestar' AS brand, DATE(dl.date) AS deposit_date, dl.playerId AS player_id, dl.amount / 100 AS revenue
  FROM `oceanic-citadel-454608-d2.lonestar.casino_astropay_dmn` dl
  JOIN `oceanic-citadel-454608-d2.lonestar.casino_users` u ON dl.playerId = u.id
  WHERE dl.Status = 'APPROVED'
    AND COALESCE(u.marketing_account, 0) = 0 AND COALESCE(u.test_account, 0) = 0 AND COALESCE(u.gconly, 0) = 0
    AND DATE(dl.date) IN (DATE '{day.isoformat()}', DATE '{prior.isoformat()}')
),
deps AS (SELECT * FROM rp_dep UNION ALL SELECT * FROM ls_dep),
dep AS (
  SELECT deps.brand, w.period,
    COUNT(*) AS deposit_txns,
    COUNT(DISTINCT deps.player_id) AS depositors,
    SUM(deps.revenue) AS revenue,
    COUNTIF(deps.revenue <= 20) AS low_value_txns
  FROM deps
  JOIN days w ON deps.deposit_date = w.activity_date
  GROUP BY 1, 2
)
SELECT dep.brand, dep.period, dau.dau, dep.depositors, dep.deposit_txns, dep.revenue,
  SAFE_DIVIDE(dep.revenue, dep.depositors) AS arppu,
  SAFE_DIVIDE(dep.revenue, dep.deposit_txns) AS aov,
  SAFE_DIVIDE(dep.depositors, dau.dau) AS depositor_rate,
  SAFE_DIVIDE(dep.deposit_txns, dep.depositors) AS txns_per_depositor,
  SAFE_DIVIDE(dep.low_value_txns, dep.deposit_txns) AS low_value_txn_share
FROM dep
JOIN dau USING (brand, period)
"""


def bonus_sql(day, prior):
    return f"""
SELECT brand,
  IF(date = DATE '{day.isoformat()}', 'holiday', 'prior_week') AS period,
  department,
  SUM(bonus_amount) AS bonus_usd,
  SUM(bonus_count) AS bonus_events
FROM `oceanic-citadel-454608-d2.analytics.bonus_economy_daily`
WHERE brand IN ('realprize', 'lonestar')
  AND date IN (DATE '{day.isoformat()}', DATE '{prior.isoformat()}')
GROUP BY 1, 2, 3
"""


def build_bridge(before, after):
    left = before["goals"][
        ["brand", "population", "day", "raw_goal_ratio", "organic_share", "ARPU_nominal", "ARPU_at_horizon", "effective_patch", "is_extrapolated"]
    ].rename(columns=lambda c: c if c in {"brand", "population", "day"} else f"{c}_before")
    right = after["goals"][
        ["brand", "population", "day", "raw_goal_ratio", "organic_share", "ARPU_nominal", "ARPU_at_horizon", "effective_patch", "is_extrapolated"]
    ].rename(columns=lambda c: c if c in {"brand", "population", "day"} else f"{c}_after")
    # rename carefully
    left = before["goals"][["brand", "population", "day", "raw_goal_ratio", "organic_share", "ARPU_nominal", "ARPU_at_horizon", "effective_patch", "is_extrapolated"]].copy()
    right = after["goals"][["brand", "population", "day", "raw_goal_ratio", "organic_share", "ARPU_nominal", "ARPU_at_horizon", "effective_patch", "is_extrapolated"]].copy()
    left.columns = ["brand", "population", "day", "raw_before", "organic_before", "arpu_day_before", "arpu_h_before", "patch_before", "extrapolated_before"]
    right.columns = ["brand", "population", "day", "raw_after", "organic_after", "arpu_day_after", "arpu_h_after", "patch_after", "extrapolated_after"]
    out = left.merge(right, on=["brand", "population", "day"], how="outer")
    return out.sort_values(["brand", "population", "day"])


def cv_compare(before, after):
    cols = ["brand", "population", "patch", "cohort_start", "cohort_end", "n_cohort_dates_total", "n_cohort_dates_kept", "n_users_pre_trim", "cv_before", "cv_after", "flagged", "trim_pct", "floor_pct", "pct_used", "escalated", "revenue_cut_fraction"]
    left = before["cv"][cols].copy()
    right = after["cv"][cols].copy()
    left = left.rename(columns={c: f"{c}_before" for c in cols if c not in {"brand", "population", "patch"}})
    right = right.rename(columns={c: f"{c}_after" for c in cols if c not in {"brand", "population", "patch"}})
    # cv_before column collides with the metric name. Prefix metrics fully.
    return left.merge(right, on=["brand", "population", "patch"], how="outer")


def _cohort_day(value):
    if pd.isna(value) or value == "":
        return ""
    day = pd.Timestamp(value)
    return f"{day.day} {day.strftime('%b')}"


def cohort_lines(cv, before, after):
    patches = (
        ("1->7", "Days 1–7, including day 1"),
        ("7->14", "Days 7–14"),
        ("14->30", "Days 14–30"),
        ("30->60", "Days 30–60"),
        ("60->90", "Days 60–90"),
        ("90->120", "Days 90–120, including day 120"),
    )
    as_of_before = _cohort_day(before["meta"]["as_of_date"]) + f" {pd.Timestamp(before['meta']['as_of_date']).year}"
    as_of_after = _cohort_day(after["meta"]["as_of_date"]) + f" {pd.Timestamp(after['meta']['as_of_date']).year}"
    lines = [
        "",
        "## Cohorts",
        "",
        "A cohort is the users acquired on one cost date. "
        "Each patch uses the cost dates that were old enough for that patch when the run was built. "
        "Day 1 and day 120 are different users. "
        f"The first run is as of {as_of_before}. The second is as of {as_of_after}.",
        "",
        f"| Patch | {as_of_before} run | {as_of_after} run |",
        "|---|---|---|",
    ]
    for patch, label in patches:
        sub = cv[cv["patch"] == patch]
        if sub.empty:
            continue
        start_b = sub["cohort_start_before"].dropna()
        end_b = sub["cohort_end_before"].dropna()
        start_a = sub["cohort_start_after"].dropna()
        end_a = sub["cohort_end_after"].dropna()
        if start_b.empty or start_a.empty:
            continue
        lines.append(
            f"| {label} | {_cohort_day(start_b.min())} – {_cohort_day(end_b.max())} "
            f"| {_cohort_day(start_a.min())} – {_cohort_day(end_a.max())} |"
        )
    lines.append("")
    app = cv[(cv["brand"] == "lonestar") & (cv["population"] == "App") & (cv["patch"] == "1->7")]
    app_note = "Later LoneStar App days are borrowed from RealPrize App."
    if not app.empty and pd.notna(app.iloc[0].get("n_cohort_dates_kept_before")):
        kept = int(app.iloc[0]["n_cohort_dates_kept_before"])
        app_note = (
            f"LoneStar App counts only from 5 Aug. In the {as_of_before} run, days 1–7 keep {kept} cost dates. "
            + app_note
        )
    lines.append("About 30 cost dates are kept in each window. " + app_note)
    lines.append("")
    return lines


def meta_diff(before, after):
    rows = []
    keys = sorted(set(before["meta"]) | set(after["meta"]))
    for key in keys:
        if key == "folder":
            continue
        b = before["meta"].get(key)
        a = after["meta"].get(key)
        if str(b) != str(a):
            rows.append({"field": key, "before": b, "after": a})
    return pd.DataFrame(rows)


def load_approved_bugs():
    path = ROOT / "context" / "memory" / "data_bugs.md"
    if not path.exists():
        return []
    approved = []
    current = []
    status = None
    for line in path.read_text().splitlines():
        if line.startswith("### "):
            if status == "approved" and current:
                approved.append("\n".join(current))
            current = [line]
            status = None
        else:
            current.append(line)
            if line.strip().lower().startswith("- status:"):
                status = line.split(":", 1)[1].strip().lower()
    if status == "approved" and current:
        approved.append("\n".join(current))
    return approved


def write_excel(path, bridge, growth, cv, scale, sources, campaigns, deals, holidays, studio, bonuses, meta, notes):
    wb = Workbook()
    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True)

    def add_sheet(name, frame, formula_cols=None):
        ws = wb.create_sheet(name)
        formula_cols = formula_cols or {}
        headers = list(frame.columns)
        for col, header in enumerate(headers, 1):
            cell = ws.cell(1, col, header)
            cell.fill = header_fill
            cell.font = header_font
        for r_idx, row in enumerate(frame.itertuples(index=False), 2):
            for c_idx, value in enumerate(row, 1):
                header = headers[c_idx - 1]
                cell = ws.cell(r_idx, c_idx)
                if header in formula_cols:
                    cell.value = formula_cols[header].format(r=r_idx)
                else:
                    if pd.isna(value):
                        cell.value = None
                    elif isinstance(value, (date, datetime)):
                        cell.value = value.isoformat() if isinstance(value, date) and not isinstance(value, datetime) else str(value)[:19]
                    else:
                        cell.value = value if not hasattr(value, "item") else value.item()
        for col in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 18
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(2, len(frame) + 1)}"
        ws.freeze_panes = "A2"
        return ws

    cover = wb.active
    cover.title = "how_to_check"
    cover["A1"] = "Lee Jerusalmy"
    cover["A1"].font = Font(italic=True, color="666666")
    lines = [
        "Goals run audit. Adjusted goals and the organic/shape split are Excel formulas on bridge_h120.",
        "adj_before = raw_before * (1 - organic_before)",
        "adj_after = raw_after * (1 - organic_after)",
        "organic_effect = raw_before * (organic_before - organic_after)",
        "shape_effect = (raw_after - raw_before) * (1 - organic_after)",
        "effect_sum should equal adj_change. bridge_gap should be 0 (floating point aside).",
        "Day 1 dollar ARPU is the anchor: pooled dollars divided by pooled users. Later days compound that anchor by the growth steps.",
        "On patch_growth, growth_before = end ARPU / start ARPU. growth_change = growth_after / growth_before - 1. A blank row means an endpoint was extrapolated.",
        "Day 120 raw is 1 for a measured horizon, so the day-120 adjusted goal is 1 - organic, except Blended and LoneStar App where organic is forced to 0.",
        "Spend and CPA include fictive rows in spend and id > 0 in the user count. D7 ARPU below population level uses staging marketing deposits (USD, APPROVED). The goal curve in bridge_h120 is the row in marketing_goals_combined_detail.",
        "Each as_of_date is the latest loaded_at in marketing_goals_combined_run_meta. Do not expect D7 ARPU on the scale sheet to match ARPU_nominal exactly.",
        "A population opens a source drill when day 7, 30, or 60 adjusted goal moves by 2pp or more, dollar ARPU moves by 10% or more, or CPA moves by 15% or more.",
        "Campaign objective is the last name token among pur/purchase/ftd/value/roas, mai/install/cpi, reg/lead/registration/cpl. CW and CWD are day windows, not the objective.",
        "Deal cpl is unused because it is zero on both history tables. The deal in force is the latest row with date on or before the run as_of.",
        "Studio revenue is calendar revenue for every playable player that day, not the new-user cohort. gconly is today's flag.",
    ]
    for i, line in enumerate(lines, 3):
        cover.cell(i, 1, line)
    cover.column_dimensions["A"].width = 140
    if notes:
        cover.cell(len(lines) + 5, 1, "Run notes")
        for i, note in enumerate(notes, len(lines) + 6):
            cover.cell(i, 1, note)

    formula_cols = {
        "adj_before": "=D{r}*(1-F{r})",
        "adj_after": "=E{r}*(1-G{r})",
        "organic_effect": "=D{r}*(F{r}-G{r})",
        "shape_effect": "=(E{r}-D{r})*(1-G{r})",
        "effect_sum": "=J{r}+K{r}",
        "adj_change": "=I{r}-H{r}",
        "bridge_gap": "=L{r}-M{r}",
    }
    bridge_out = bridge.copy()
    for col in formula_cols:
        bridge_out[col] = None
    ordered = [
        "brand", "population", "day",
        "raw_before", "raw_after", "organic_before", "organic_after",
        "adj_before", "adj_after", "organic_effect", "shape_effect", "effect_sum", "adj_change", "bridge_gap",
        "arpu_day_before", "arpu_day_after", "arpu_h_before", "arpu_h_after",
        "extrapolated_before", "extrapolated_after", "patch_before", "patch_after",
    ]
    growth_formulas = {
        "growth_before": "=IF(OR(F{r}=\"\",G{r}=\"\",F{r}=0),\"\",G{r}/F{r})",
        "growth_after": "=IF(OR(H{r}=\"\",I{r}=\"\",H{r}=0),\"\",I{r}/H{r})",
        "growth_change": "=IF(OR(J{r}=\"\",K{r}=\"\",J{r}=0),\"\",K{r}/J{r}-1)",
    }
    growth_out = growth.copy()
    for col in growth_formulas:
        growth_out[col] = None
    growth_ordered = [
        "brand", "population", "patch", "start_day", "end_day",
        "arpu_start_before", "arpu_end_before", "arpu_start_after", "arpu_end_after",
        "growth_before", "growth_after", "growth_change",
        "extrapolated",
    ]
    gws = add_sheet("patch_growth", growth_out[growth_ordered], growth_formulas)
    for col in ("F", "G", "H", "I", "J", "K"):
        for cell in gws[col][1:]:
            cell.number_format = "0.00"
    for cell in gws["L"][1:]:
        cell.number_format = "0.0%"

    ws = add_sheet("bridge_h120", bridge_out[ordered], formula_cols)
    for col in ("D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N"):
        for cell in ws[col][1:]:
            cell.number_format = "0.0%"
    for col in ("O", "P", "Q", "R"):
        for cell in ws[col][1:]:
            cell.number_format = "0.00"

    def dump(name, frame):
        if frame is None or frame.empty:
            add_sheet(name, pd.DataFrame({"note": ["none"]}))
        else:
            add_sheet(name, frame)

    dump("cv_winsor", cv)
    dump("scale_cpa", scale)
    dump("sources", sources)
    dump("campaigns", campaigns)
    dump("deals_changed", deals)
    dump("holidays", holidays)
    dump("studio_holiday", studio)
    dump("bonuses", bonuses)
    dump("run_meta_diff", meta)
    # drop default if we renamed active
    if "Sheet" in wb.sheetnames:
        del wb["Sheet"]
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def pair_metric(frame, keys, value_cols):
    before = frame[frame["window_name"] == "before"]
    after = frame[frame["window_name"] == "after"]
    keep_b = keys + value_cols
    left = before[keep_b].rename(columns={c: f"{c}_before" for c in value_cols})
    right = after[keys + value_cols].rename(columns={c: f"{c}_after" for c in value_cols})
    return left.merge(right, on=keys, how="outer")


def main():
    parser = argparse.ArgumentParser(description="Build a goals-run brief and Excel audit.")
    parser.add_argument("--before", required=True, help="as_of_date YYYY-MM-DD, or a local run folder")
    parser.add_argument("--after", required=True, help="as_of_date YYYY-MM-DD, or a local run folder")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--liveops", type=Path, default=None, help="JSON of holiday date to brand notes")
    args = parser.parse_args()

    marketing, studio_client = bq_clients()
    before = load_run(args.before, marketing)
    after = load_run(args.after, marketing)
    bridge = build_bridge(before, after)
    cv = cv_compare(before, after)
    meta = meta_diff(before, after)
    bugs = load_approved_bugs()
    notes = []
    if not bugs:
        notes.append("No approved data bugs in context/memory/data_bugs.md.")
    else:
        notes.append(f"{len(bugs)} approved data bug(s) loaded.")

    liveops = {}
    if args.liveops and args.liveops.exists():
        liveops = json.loads(args.liveops.read_text())

    # Windows for queries.
    scale_windows = []
    mix_windows = []
    for run_name, run in (("before", before), ("after", after)):
        for brand in ("realprize", "lonestar"):
            b_start, b_end = early_window(run["cv"], brand, "Blended")
            if b_start:
                for pop in MIX_POPS:
                    mix_windows.append({
                        "brand": brand, "population": pop, "window": run_name,
                        "start": b_start, "end": b_end,
                    })
            for pop in GOAL_POPS:
                start, end = early_window(run["cv"], brand, pop)
                if start:
                    scale_windows.append({
                        "brand": brand, "population": pop, "window": run_name,
                        "start": start, "end": end,
                    })

    args.out.mkdir(parents=True, exist_ok=True)
    scale_sql_text = scale_sql(window_structs(scale_windows))
    mix_sql_text = scale_sql(window_structs(mix_windows))
    (args.out / "sql_scale.sql").write_text(scale_sql_text)
    (args.out / "sql_mix.sql").write_text(mix_sql_text)
    print("Querying population scale...")
    scale = run_sql(marketing, scale_sql_text, "europe-west3")
    print("Querying blended mix...")
    mix = run_sql(marketing, mix_sql_text, "europe-west3")

    # Duplicate ids on RealPrize App.
    dup_windows = []
    for run in (before, after):
        start, end = early_window(run["cv"], "realprize", "App")
        if start:
            dup_windows.append((start, end))
    dup_count = 0
    if dup_windows:
        dup_text = dup_sql(dup_windows)
        (args.out / "sql_app_duplicates.sql").write_text(dup_text)
        dup_df = run_sql(marketing, dup_text, "europe-west3")
        dup_count = int(dup_df.iloc[0]["duplicate_id_days"])
    if dup_count:
        notes.append(
            f"RealPrize App has {dup_count} id-day rows with more than one cost row. App spend is not treated as a clean CPA."
        )

    # Local movement, using values (the Excel file recomputes them).
    bridge["adj_before_v"] = bridge["raw_before"] * (1 - bridge["organic_before"])
    bridge["adj_after_v"] = bridge["raw_after"] * (1 - bridge["organic_after"])
    bridge["delta_v"] = bridge["adj_after_v"] - bridge["adj_before_v"]
    bridge["organic_effect_v"] = bridge["raw_before"] * (bridge["organic_before"] - bridge["organic_after"])
    bridge["shape_effect_v"] = (bridge["raw_after"] - bridge["raw_before"]) * (1 - bridge["organic_after"])

    def row_at(brand, pop, day):
        hit = bridge[(bridge["brand"] == brand) & (bridge["population"] == pop) & (bridge["day"] == day)]
        if hit.empty:
            return None
        return hit.iloc[0]

    def endpoint_arpu(brand, pop, day, side):
        rec = row_at(brand, pop, day)
        if rec is None:
            return None, True
        extrapolated = rec[f"extrapolated_{side}"]
        if pd.isna(extrapolated):
            extrapolated = False
        arpu = rec[f"arpu_day_{side}"]
        if bool(extrapolated) or pd.isna(arpu) or float(arpu) == 0:
            return None, True
        return float(arpu), False

    growth_rows = []
    for brand in ("realprize", "lonestar"):
        for pop in GOAL_POPS:
            for start_day, end_day in PATCHES:
                start_b, bad_b = endpoint_arpu(brand, pop, start_day, "before")
                end_b, bad_end_b = endpoint_arpu(brand, pop, end_day, "before")
                start_a, bad_a = endpoint_arpu(brand, pop, start_day, "after")
                end_a, bad_end_a = endpoint_arpu(brand, pop, end_day, "after")
                blocked = bad_b or bad_end_b or bad_a or bad_end_a
                growth_rows.append({
                    "brand": brand,
                    "population": pop,
                    "patch": f"{start_day}->{end_day}",
                    "start_day": start_day,
                    "end_day": end_day,
                    "arpu_start_before": None if blocked else start_b,
                    "arpu_end_before": None if blocked else end_b,
                    "arpu_start_after": None if blocked else start_a,
                    "arpu_end_after": None if blocked else end_a,
                    "extrapolated": "yes" if blocked else "no",
                })
    growth = pd.DataFrame(growth_rows)

    scale_pair = pair_metric(scale, ["brand", "population"], ["spend", "users", "cpa", "d7_revenue", "d7_payers", "d7_arpu", "d7_payer_rate", "d7_ticket"])
    mix_pair = pair_metric(mix, ["brand", "population"], ["spend", "users"])
    blended_rows = []
    for brand in ("realprize", "lonestar"):
        sub = mix_pair[mix_pair["brand"] == brand]
        if sub.empty:
            continue
        spend_b = float(sub["spend_before"].fillna(0).sum())
        spend_a = float(sub["spend_after"].fillna(0).sum())
        users_b = float(sub["users_before"].fillna(0).sum())
        users_a = float(sub["users_after"].fillna(0).sum())
        blended_rows.append({
            "brand": brand,
            "population": "Blended",
            "spend_before": spend_b,
            "spend_after": spend_a,
            "users_before": users_b,
            "users_after": users_a,
            "cpa_before": spend_b / users_b if users_b else None,
            "cpa_after": spend_a / users_a if users_a else None,
        })
    if blended_rows:
        scale_pair = pd.concat([scale_pair, pd.DataFrame(blended_rows)], ignore_index=True)

    opened = []
    stories = []
    for brand in ("realprize", "lonestar"):
        for pop in GOAL_POPS:
            pace = []
            for day in PACE_DAYS:
                rec = row_at(brand, pop, day)
                if rec is None or pd.isna(rec["delta_v"]):
                    continue
                extrapolated = bool(rec["extrapolated_before"]) or bool(rec["extrapolated_after"])
                pace.append((day, rec, extrapolated))
            measured = [item for item in pace if not item[2]]
            goal_move = any(abs(item[1]["delta_v"]) >= GOAL_PP for item in measured)
            arpu_move = False
            for day in (7, 120):
                rec = row_at(brand, pop, day)
                if rec is None or bool(rec["extrapolated_before"]) or bool(rec["extrapolated_after"]):
                    continue
                change = rel_change(rec["arpu_day_before"], rec["arpu_day_after"])
                if change is not None and abs(change) >= ARPU_REL:
                    arpu_move = True
            scale_row = scale_pair[(scale_pair["brand"] == brand) & (scale_pair["population"] == pop)]
            cpa_move = False
            cpa_rel = None
            if not scale_row.empty and not (brand == "realprize" and pop == "App" and dup_count):
                cpa_rel = rel_change(scale_row.iloc[0]["cpa_before"], scale_row.iloc[0]["cpa_after"])
                cpa_move = cpa_rel is not None and abs(cpa_rel) >= CPA_OPEN_REL
            mix_shift = False
            if pop == "Blended":
                brand_mix = mix_pair[mix_pair["brand"] == brand]
                spend_before = brand_mix["spend_before"].sum()
                spend_after = brand_mix["spend_after"].sum()
                for _, mix_row in brand_mix.iterrows():
                    share_b = nz(mix_row["spend_before"]) / spend_before if spend_before else 0
                    share_a = nz(mix_row["spend_after"]) / spend_after if spend_after else 0
                    if abs(share_a - share_b) >= SOURCE_SHARE_PP:
                        mix_shift = True
            is_open = goal_move or arpu_move or cpa_move or mix_shift
            stories.append({
                "brand": brand,
                "population": pop,
                "open": is_open,
                "pace": pace,
                "goal_move": goal_move,
                "arpu_move": arpu_move,
                "cpa_move": cpa_move,
                "cpa_rel": cpa_rel,
                "mix_shift": mix_shift,
                "scale": None if scale_row.empty else scale_row.iloc[0],
            })
            if is_open:
                opened.append({"brand": brand, "population": pop})

    source_windows = []
    campaign_windows = []
    affid_windows = []
    for run_name, run in (("before", before), ("after", after)):
        for item in opened:
            start, end = early_window(run["cv"], item["brand"], item["population"])
            if not start:
                continue
            payload = {
                "brand": item["brand"], "population": item["population"],
                "window": run_name, "start": start, "end": end,
            }
            source_windows.append(payload)
            campaign_windows.append(payload)
            affid_windows.append(payload)

    sources = pd.DataFrame()
    campaigns = pd.DataFrame()
    deals = pd.DataFrame()
    affid_spend = pd.DataFrame()
    if source_windows:
        print(f"Querying sources for {len(opened)} opened populations...")
        source_sql_text = source_sql(window_structs(source_windows))
        (args.out / "sql_sources.sql").write_text(source_sql_text)
        sources = run_sql(marketing, source_sql_text, "europe-west3")
        print("Querying campaigns...")
        campaign_sql_text = campaign_sql(window_structs(campaign_windows))
        (args.out / "sql_campaigns.sql").write_text(campaign_sql_text)
        campaigns = run_sql(marketing, campaign_sql_text, "europe-west3")
        print("Querying affid spend and deals...")
        affid_sql_text = affid_sql(window_structs(affid_windows))
        (args.out / "sql_affids.sql").write_text(affid_sql_text)
        affid_spend = run_sql(marketing, affid_sql_text, "europe-west3")
        deal_sql_text = deals_sql(before["meta"]["as_of_date"], after["meta"]["as_of_date"])
        (args.out / "sql_deals.sql").write_text(deal_sql_text)
        deals = run_sql(marketing, deal_sql_text, "europe-west3")

    # Holidays per opened population, early window asymmetric.
    holiday_rows = []
    holiday_dates = {}
    for item in opened:
        b_start, b_end = early_window(before["cv"], item["brand"], item["population"])
        a_start, a_end = early_window(after["cv"], item["brand"], item["population"])
        before_h = {name: day for name, day in holidays_in_window(b_start, b_end)}
        after_h = {name: day for name, day in holidays_in_window(a_start, a_end)}
        for name in sorted(set(before_h) ^ set(after_h)):
            day = after_h.get(name) or before_h.get(name)
            side = "after" if name in after_h else "before"
            holiday_rows.append({
                "brand": item["brand"], "population": item["population"],
                "holiday": name, "date": day.isoformat(), "in_run": side,
                "before_window": f"{b_start} to {b_end}",
                "after_window": f"{a_start} to {a_end}",
            })
            holiday_dates[day] = name
    holidays = pd.DataFrame(holiday_rows)

    studio = pd.DataFrame()
    bonuses = pd.DataFrame()
    studio_summary = []
    for day, name in holiday_dates.items():
        prior = day - timedelta(days=7)
        print(f"Studio revenue for {name} {day} vs {prior}...")
        sql = studio_sql(day, prior)
        (args.out / f"sql_studio_{day.isoformat()}.sql").write_text(sql)
        part = run_sql(studio_client, sql, None)
        part.insert(0, "holiday", name)
        part.insert(1, "holiday_date", day.isoformat())
        studio = pd.concat([studio, part], ignore_index=True)
        # Driver, then bonuses if ticket size leads.
        for brand in ("realprize", "lonestar"):
            cur = part[(part["brand"] == brand) & (part["period"] == "holiday")]
            prev = part[(part["brand"] == brand) & (part["period"] == "prior_week")]
            if cur.empty or prev.empty:
                continue
            cur = cur.iloc[0]
            prev = prev.iloc[0]
            drivers = {
                "DAU": rel_change(prev["dau"], cur["dau"]),
                "depositor rate": rel_change(prev["depositor_rate"], cur["depositor_rate"]),
                "deposits per payer": rel_change(prev["txns_per_depositor"], cur["txns_per_depositor"]),
                "ticket size": rel_change(prev["aov"], cur["aov"]),
            }
            lead = max(drivers, key=lambda k: abs(drivers[k] or 0))
            studio_summary.append({
                "brand": brand, "holiday": name, "date": day, "prior": prior,
                "revenue_before": prev["revenue"], "revenue_after": cur["revenue"],
                "lead": lead, "lead_rel": drivers[lead],
                "drivers": drivers,
            })
            if lead == "ticket size":
                print(f"Bonus departments for {brand} {day}...")
                bonus_part = run_sql(studio_client, bonus_sql(day, prior), None)
                bonus_part.insert(0, "holiday", name)
                bonuses = pd.concat([bonuses, bonus_part], ignore_index=True)

    # Source / campaign / deal lines for the page.
    source_lines = {}
    campaign_lines = {}
    if not sources.empty:
        source_pair = pair_metric(
            sources, ["brand", "population", "source_key"],
            ["spend", "users", "cpa", "d7_arpu", "affid", "media_source", "agency", "channel"],
        )
        # pair_metric will duplicate non-numeric identity cols if they are in value_cols. Keep spend metrics only.
        source_pair = pair_metric(
            sources, ["brand", "population", "source_key"],
            ["spend", "users", "cpa", "d7_arpu"],
        )
        for (brand, pop), group in source_pair.groupby(["brand", "population"]):
            total_b = group["spend_before"].fillna(0).sum()
            total_a = group["spend_after"].fillna(0).sum()
            anomalies = []
            for _, rec in group.iterrows():
                share_b = nz(rec["spend_before"]) / total_b if total_b else 0
                share_a = nz(rec["spend_after"]) / total_a if total_a else 0
                material = max(share_b, share_a) >= SOURCE_SHARE
                new_source = share_b < NEW_SOURCE_BEFORE and share_a >= NEW_SOURCE_AFTER and material
                share_jump = abs(share_a - share_b) >= SOURCE_SHARE_PP
                cpa_rel = rel_change(rec["cpa_before"], rec["cpa_after"])
                arpu_rel = rel_change(rec["d7_arpu_before"], rec["d7_arpu_after"])
                anomalous = material and (new_source or share_jump or (cpa_rel is not None and abs(cpa_rel) >= SOURCE_CPA_REL) or (arpu_rel is not None and abs(arpu_rel) >= SOURCE_ARPU_REL))
                if not anomalous:
                    continue
                why = []
                if new_source:
                    why.append("new")
                if share_jump:
                    why.append(f"spend share {pct(share_b)} → {pct(share_a)}")
                if cpa_rel is not None and abs(cpa_rel) >= SOURCE_CPA_REL:
                    why.append(f"CPA {rel_pct(cpa_rel)}")
                if arpu_rel is not None and abs(arpu_rel) >= SOURCE_ARPU_REL:
                    why.append(f"D7 ARPU {rel_pct(arpu_rel)}")
                anomalies.append((abs(share_a - share_b), rec["source_key"], "; ".join(why)))
            anomalies.sort(reverse=True)
            source_lines[(brand, pop)] = anomalies[:3]

    single_source = {}
    for key, anomalies in source_lines.items():
        if len(anomalies) == 1:
            single_source[key] = anomalies[0][1]

    if not campaigns.empty:
        camp = campaigns.copy()
        camp["objective"] = camp["campaign_name"].map(objective_of)
        # Roll up to population x campaign. If a single source explains, filter first.
        kept = []
        for (brand, pop), group in camp.groupby(["brand", "population"]):
            use = group
            if (brand, pop) in single_source:
                use = group[group["source_key"] == single_source[(brand, pop)]]
            rolled = use.groupby(["brand", "population", "window_name", "campaign_name", "objective"], dropna=False)[
                ["spend", "users", "d7_revenue"]
            ].sum().reset_index()
            kept.append(rolled)
        if kept:
            rolled = pd.concat(kept, ignore_index=True)
            rolled["cpa"] = rolled["spend"] / rolled["users"].replace(0, pd.NA)
            rolled["d7_arpu"] = rolled["d7_revenue"] / rolled["users"].replace(0, pd.NA)
            camp_pair = pair_metric(
                rolled, ["brand", "population", "campaign_name", "objective"],
                ["spend", "users", "cpa", "d7_arpu"],
            )
            for (brand, pop), group in camp_pair.groupby(["brand", "population"]):
                total_b = group["spend_before"].fillna(0).sum()
                total_a = group["spend_after"].fillna(0).sum()
                lines = []
                for _, rec in group.iterrows():
                    share_b = nz(rec["spend_before"]) / total_b if total_b else 0
                    share_a = nz(rec["spend_after"]) / total_a if total_a else 0
                    if max(share_b, share_a) < MATERIAL_CAMPAIGN:
                        continue
                    spend_b = nz(rec["spend_before"])
                    spend_a = nz(rec["spend_after"])
                    if share_b >= CAMPAIGN_STOP_SHARE and spend_b > 0 and spend_a <= CAMPAIGN_STOP_LEFT * spend_b:
                        status = "stopped"
                    elif share_a >= CAMPAIGN_STOP_SHARE and spend_a > 0 and spend_b <= CAMPAIGN_STOP_LEFT * spend_a:
                        status = "started"
                    else:
                        status = "ongoing"
                    obj = rec["objective"]
                    cpa_rel = rel_change(rec["cpa_before"], rec["cpa_after"])
                    arpu_rel = rel_change(rec["d7_arpu_before"], rec["d7_arpu_after"])
                    users_rel = rel_change(rec["users_before"], rec["users_after"])
                    perf = False
                    perf_bits = []
                    if obj == "purchase":
                        if cpa_rel is not None and abs(cpa_rel) >= SOURCE_CPA_REL:
                            perf = True
                            perf_bits.append(f"CPA {rel_pct(cpa_rel)}")
                        if arpu_rel is not None and abs(arpu_rel) >= SOURCE_ARPU_REL:
                            perf = True
                            perf_bits.append(f"D7 ARPU {rel_pct(arpu_rel)}")
                    elif obj in {"registration", "install"}:
                        if cpa_rel is not None and abs(cpa_rel) >= SOURCE_CPA_REL:
                            perf = True
                            perf_bits.append(f"CPA {rel_pct(cpa_rel)}")
                        if users_rel is not None and abs(users_rel) >= SOURCE_CPA_REL:
                            perf = True
                            perf_bits.append(f"users {rel_pct(users_rel)}")
                    elif cpa_rel is not None and abs(cpa_rel) >= SOURCE_CPA_REL:
                        perf = True
                        perf_bits.append(f"CPA {rel_pct(cpa_rel)}; objective unknown")
                    if status == "ongoing" and not perf:
                        continue
                    label = rec["campaign_name"]
                    bits = [status, obj]
                    bits.extend(perf_bits)
                    lines.append((abs(spend_a - spend_b), f"{label}: {', '.join(bits)}"))
                lines.sort(reverse=True)
                campaign_lines[(brand, pop)] = [text for _, text in lines[:3]]

    deal_lines = {}
    deal_sheet = deals.copy() if not deals.empty else pd.DataFrame()
    if not deals.empty and not affid_spend.empty:
        early = affid_spend[affid_spend["window_name"].isin(["before", "after"])]
        totals = early.groupby(["brand", "population", "window_name"])["spend"].sum().rename("pop_spend")
        joined = early.merge(totals.reset_index(), on=["brand", "population", "window_name"], how="left")
        joined["share"] = joined["spend"] / joined["pop_spend"].replace(0, pd.NA)
        share_max = joined.groupby(["brand", "population", "affid"])["share"].max().reset_index()
        deal_sheet = deals.merge(share_max, on=["brand", "affid"], how="left")
        deal_sheet["material"] = deal_sheet["share"].fillna(0) >= SOURCE_SHARE
        for _, rec in deal_sheet[deal_sheet["material"]].iterrows():
            key = (rec["brand"], rec["population"])
            pay = "CPA"
            ftd = rec.get("ftd_url")
            lead = rec.get("lead_url")
            if isinstance(ftd, str) and ftd.strip():
                pay = "FTD postback"
            elif isinstance(lead, str) and lead.strip():
                pay = "lead postback"
            elif nz(rec["revshare_after"]) > 0 and nz(rec["cpa_after"]) == 0:
                pay = "revshare"
            changed = []
            if nz(rec["cpa_before"]) != nz(rec["cpa_after"]):
                changed.append(f"CPA {rec['cpa_before']} → {rec['cpa_after']}")
            if nz(rec["cpa_base_before"]) != nz(rec["cpa_base_after"]):
                changed.append(f"CPA base {rec['cpa_base_before']} → {rec['cpa_base_after']}")
            if nz(rec["revshare_before"]) != nz(rec["revshare_after"]):
                changed.append(f"revshare {rec['revshare_before']} → {rec['revshare_after']}")
            if nz(rec["unqual_days_before"]) != nz(rec["unqual_days_after"]):
                changed.append(f"unqual days {rec['unqual_days_before']} → {rec['unqual_days_after']}")
            if not changed:
                continue
            text = f"affid {int(rec['affid'])} deal changed ({pay}): " + ", ".join(changed)
            deal_lines.setdefault(key, [])
            if len(deal_lines[key]) < 3:
                deal_lines[key].append(text)

    # Winsor notes.
    winsor_lines = {}
    for item in opened:
        bits = []
        sub = cv[(cv["brand"] == item["brand"]) & (cv["population"] == item["population"])]
        for _, rec in sub.iterrows():
            if rec["patch"] not in {"1->7", "7->14", "14->30", "30->60", "60->90", "90->120"}:
                continue
            b = rec.get("pct_used_before")
            a = rec.get("pct_used_after")
            if pd.notna(b) and pd.notna(a) and abs(float(a) - float(b)) >= 0.005:
                bits.append(f"{rec['patch']} winsor {float(b):.1%} → {float(a):.1%}")
        if bits:
            winsor_lines[(item["brand"], item["population"])] = bits

    splice_before = before["meta"].get("ls_app_splice_day")
    splice_after = after["meta"].get("ls_app_splice_day")

    def pace_sentence(story):
        measured = [item for item in story["pace"] if not item[2] and item[0] in (7, 30, 60)]
        if not measured:
            return "Pace days are extrapolated, so they are not read as performance."
        day, rec, _ = max(measured, key=lambda item: abs(item[1]["delta_v"]))
        parts = []
        if abs(rec["organic_effect_v"]) >= EFFECT_PP:
            if rec["organic_effect_v"] > 0:
                parts.append(f"organic share fell, lifting the goal by {abs(rec['organic_effect_v']) * 100:.1f}pp")
            else:
                parts.append(f"organic share rose, cutting the goal by {abs(rec['organic_effect_v']) * 100:.1f}pp")
        if abs(rec["shape_effect_v"]) >= EFFECT_PP:
            if rec["shape_effect_v"] > 0:
                parts.append(f"the curve got faster by {abs(rec['shape_effect_v']) * 100:.1f}pp")
            else:
                parts.append(f"the curve got slower by {abs(rec['shape_effect_v']) * 100:.1f}pp")
        cause = "; ".join(parts) if parts else "organic and shape each moved by less than 1pp"
        if abs(rec["delta_v"]) < GOAL_PP:
            lead = f"Pace stayed inside 2pp (largest move is D{day}, {pp(rec['delta_v'])})."
        else:
            direction = "up" if rec["delta_v"] > 0 else "down"
            lead = (
                f"D{day} adjusted {pct(rec['adj_before_v'])} → {pct(rec['adj_after_v'])} "
                f"({pp(rec['delta_v'])}, {direction})."
            )
        extra = ""
        earlier_splice = None
        try:
            earlier_splice = min(int(splice_before), int(splice_after))
        except (TypeError, ValueError):
            earlier_splice = None
        if (
            story["brand"] == "lonestar"
            and story["population"] == "App"
            and earlier_splice is not None
            and day > earlier_splice
            and str(splice_before) != str(splice_after)
        ):
            extra = (
                f" August splice day is {splice_before}; October splice day is {splice_after}, "
                "so days between them are a method change."
            )
        return f"{lead} {cause}.{extra}"

    def d120_sentence(story):
        rec = row_at(story["brand"], story["population"], 120)
        if rec is None:
            return ""
        if story["population"] == "Blended" or (story["brand"] == "lonestar" and story["population"] == "App"):
            return "Day 120 stays 100% because this population has no organic haircut."
        if bool(rec["extrapolated_before"]) or bool(rec["extrapolated_after"]):
            return "Day 120 is extrapolated."
        return f"Day 120 goal {pct(rec['adj_before_v'])} → {pct(rec['adj_after_v'])} ({pp(rec['delta_v'])}), which is the organic haircut."

    def scale_sentence(story):
        rec = story["scale"]
        if rec is None:
            return "No spend window for this population."
        if story["brand"] == "realprize" and story["population"] == "App" and dup_count:
            return "RealPrize App CPA is withheld: duplicate id-day cost rows."
        cpa_b, cpa_a = rec["cpa_before"], rec["cpa_after"]
        sentence = (
            f"Early-window spend {money(rec['spend_before'])} → {money(rec['spend_after'])}, "
            f"users {num(rec['users_before'])} → {num(rec['users_after'])}, "
            f"CPA {money(cpa_b)} → {money(cpa_a)} ({rel_pct(rel_change(cpa_b, cpa_a))})."
        )
        if story["population"] == "Blended":
            sentence += " Blended users are the sum of the population counts."
        return sentence

    def anchor_sentence(story):
        rec = row_at(story["brand"], story["population"], 1)
        if rec is None or bool(rec["extrapolated_before"]) or bool(rec["extrapolated_after"]):
            return "Day 1 average is extrapolated, so it is not the anchor."
        change = rel_change(rec["arpu_day_before"], rec["arpu_day_after"])
        if change is None or abs(change) < ARPU_REL:
            return (
                f"Day 1 average held ({money(rec['arpu_day_before'])} → {money(rec['arpu_day_after'])}). "
                "That average is the anchor. Later days are growth on top of it."
            )
        word = "up" if change > 0 else "down"
        return (
            f"Day 1 average is {word} {pct(abs(change), 0)} "
            f"({money(rec['arpu_day_before'])} → {money(rec['arpu_day_after'])}). "
            "That average is the anchor. Later days are growth on top of it."
        )

    def growth_sentence(story):
        rows = growth[(growth["brand"] == story["brand"]) & (growth["population"] == story["population"])]
        moved = []
        for _, rec in rows.iterrows():
            if rec["extrapolated"] == "yes":
                continue
            g_before = rec["arpu_end_before"] / rec["arpu_start_before"]
            g_after = rec["arpu_end_after"] / rec["arpu_start_after"]
            change = rel_change(g_before, g_after)
            if change is None:
                continue
            moved.append((abs(change), rec["patch"], g_before, g_after, change))
        moved.sort(reverse=True)
        notable = [item for item in moved if item[0] >= ARPU_REL]
        if not notable and moved:
            notable = [moved[0]]
        if not notable:
            return "Patch growth is extrapolated, so the growth path is not compared."
        bits = []
        for _, patch, g_before, g_after, change in notable[:3]:
            bits.append(f"{patch.replace('->', '–')} {g_before:.2f}x → {g_after:.2f}x ({rel_pct(change)})")
        held = len(moved) - len([item for item in moved if item[0] >= ARPU_REL])
        tail = f" {held} other measured patches stayed inside 10%." if held and len(notable) < len(moved) else ""
        return "Growth path: " + "; ".join(bits) + "." + tail

    def cell(text):
        return " ".join(str(text).replace("|", "/").split())

    def pace_cells(story):
        measured = [item for item in story["pace"] if not item[2] and item[0] in (7, 30, 60)]
        if not measured:
            return "n/a", ["Those days are extrapolated, so this row is not a performance read."], "n/a"
        day, rec, _ = max(measured, key=lambda item: abs(item[1]["delta_v"]))
        move = abs(rec["delta_v"])
        if move < GOAL_PP:
            change = "Barely changed"
        else:
            if move < 0.05:
                size = "Slightly"
            elif move < 0.10:
                size = ""
            else:
                size = "Much"
            direction = "decreased" if rec["delta_v"] < 0 else "increased"
            label = f"{size} {direction}".strip()
            label = label[0].upper() + label[1:]
            change = label
        parts = []
        if abs(rec["organic_effect_v"]) >= EFFECT_PP:
            if rec["organic_effect_v"] > 0:
                parts.append((abs(rec["organic_effect_v"]), "Fewer organic users, which raises the goal"))
            else:
                parts.append((abs(rec["organic_effect_v"]), "More organic users, which lowers the goal"))
        if abs(rec["shape_effect_v"]) >= EFFECT_PP:
            if rec["shape_effect_v"] > 0:
                parts.append((abs(rec["shape_effect_v"]), "Users grew their deposits faster"))
            else:
                parts.append((abs(rec["shape_effect_v"]), "Users grew their deposits more slowly"))
        parts.sort(reverse=True)
        if abs(rec["delta_v"]) >= GOAL_PP and parts:
            bullets = [item[1] for item in parts]
        elif abs(rec["delta_v"]) < GOAL_PP:
            rec1 = row_at(story["brand"], story["population"], 1)
            moved = (
                rec1 is not None
                and not bool(rec1["extrapolated_before"])
                and not bool(rec1["extrapolated_after"])
                and rel_change(rec1["arpu_day_before"], rec1["arpu_day_after"]) is not None
                and abs(rel_change(rec1["arpu_day_before"], rec1["arpu_day_after"])) >= ARPU_REL
            )
            horizon = row_at(story["brand"], story["population"], 120)
            horizon_ok = (
                horizon is not None
                and not bool(horizon["extrapolated_before"])
                and not bool(horizon["extrapolated_after"])
            )
            if moved and horizon_ok:
                org_before = rec1["organic_before"] or 0
                org_after = rec1["organic_after"] or 0
                if abs(org_after - org_before) < 0.01:
                    organic_bit = f"Organic still about {pct(org_before, 0)}"
                else:
                    organic_bit = f"Organic {pct(org_before, 0)} → {pct(org_after, 0)}"
                day_rel = rel_change(rec1["arpu_day_before"], rec1["arpu_day_after"])
                horizon_rel = rel_change(horizon["arpu_day_before"], horizon["arpu_day_after"])
                if day_rel is not None and horizon_rel is not None and day_rel < -0.4 and horizon_rel < -0.4:
                    together = "Both fell by about half, so the percent barely moved"
                elif day_rel is not None and horizon_rel is not None and day_rel > 0 and horizon_rel > 0:
                    together = "Both rose, so the percent barely moved"
                elif day_rel is not None and horizon_rel is not None and day_rel < 0 and horizon_rel < 0:
                    together = "Both fell, so the percent barely moved"
                else:
                    together = "The percent is the ratio of those two levels"
                bullets = [
                    f"Day-1 goal: {pct(rec1['adj_before_v'])} → {pct(rec1['adj_after_v'])}",
                    f"Day 1: {money(rec1['arpu_day_before'])} → {money(rec1['arpu_day_after'])}",
                    f"Day 120: {money(horizon['arpu_day_before'])} → {money(horizon['arpu_day_after'])}",
                    organic_bit,
                    together,
                ]
            else:
                bullets = ["The goal percent held"]
        else:
            bullets = ["The percent moved, and neither organic share nor deposit growth explains a full point of it"]
        moved_patches = []
        patch_rows = growth[
            (growth["brand"] == story["brand"]) & (growth["population"] == story["population"])
        ]
        for _, patch in patch_rows.iterrows():
            if patch["extrapolated"] == "yes":
                continue
            g_before = patch["arpu_end_before"] / patch["arpu_start_before"]
            g_after = patch["arpu_end_after"] / patch["arpu_start_after"]
            g_change = rel_change(g_before, g_after)
            if g_change is None or abs(g_change) < ARPU_REL:
                continue
            word = "faster" if g_change > 0 else "slower"
            moved_patches.append((
                abs(g_change),
                f"Day {int(patch['start_day'])} to day {int(patch['end_day'])} grew {word}: "
                f"{g_before:.2f}x → {g_after:.2f}x",
            ))
        moved_patches.sort(reverse=True)
        bullets.extend(text for _, text in moved_patches[:3])
        before_goal = rec.get("adj_before_v")
        after_goal = rec.get("adj_after_v")
        if before_goal in (None, 0) or after_goal in (None, 0):
            spend_room = "n/a"
        else:
            lift = float(before_goal) / float(after_goal) - 1
            spend_room = "Spend about the same" if abs(lift) < 0.005 else f"Spend {lift:+.1%}"
        return change, bullets, spend_room

    def day1_cell(story):
        rec = row_at(story["brand"], story["population"], 1)
        if rec is None or bool(rec["extrapolated_before"]) or bool(rec["extrapolated_after"]):
            return "Extrapolated"
        return f"{money(rec['arpu_day_before'])} → {money(rec['arpu_day_after'])}"

    def growth_cell(story):
        text = growth_sentence(story)
        text = text.replace("Growth path: ", "").replace("Patch growth is extrapolated, so the growth path is not compared.", "Extrapolated")
        text = text.split(". ")[0].rstrip(".")
        return text

    def cpa_cell(story):
        rec = story["scale"]
        if rec is None:
            return "n/a"
        if story["brand"] == "realprize" and story["population"] == "App" and dup_count:
            return "Withheld"
        return f"{money(rec['cpa_before'])} → {money(rec['cpa_after'])}"

    lines = []
    lines.append("*Lee Jerusalmy*")
    lines.append("")
    lines.append(f"# Goals update: {before['meta']['as_of_date']} vs {after['meta']['as_of_date']}")
    lines.append("")
    lines.append(
        "Goal changed runs from Barely changed to Much decreased or Much increased. "
        "The reading section below says where each step sits. "
        "Formulas are in `audit.xlsx`."
    )
    lines.extend(cohort_lines(cv, before, after))
    if bugs:
        lines.append("Approved data bugs to read before calling a move performance:")
        for bug in bugs:
            lines.append(bug.splitlines()[0])
    lines.append("")

    detail_rows = []
    for brand, title in (("realprize", "RealPrize"), ("lonestar", "LoneStar")):
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Population | Goal changed | Spend room | Reason |")
        lines.append("|---|---|---|---|")
        brand_stories = [s for s in stories if s["brand"] == brand]
        for story in brand_stories:
            change, bullets, spend_room = pace_cells(story)
            reason = "<br>".join(f"• {bullet}" for bullet in bullets)
            lines.append("| " + " | ".join(cell(part) for part in (
                story["population"], change, spend_room, reason,
            )) + " |")
            key = (brand, story["population"])
            if not story["open"]:
                continue
            if key in winsor_lines:
                detail_rows.append((title, story["population"], "Winsor", "; ".join(winsor_lines[key])))
            if story["population"] == "Blended" and story["mix_shift"]:
                brand_mix = mix_pair[mix_pair["brand"] == brand]
                spend_before = brand_mix["spend_before"].sum()
                spend_after = brand_mix["spend_after"].sum()
                bits = []
                for _, mix_row in brand_mix.iterrows():
                    share_b = nz(mix_row["spend_before"]) / spend_before if spend_before else 0
                    share_a = nz(mix_row["spend_after"]) / spend_after if spend_after else 0
                    if abs(share_a - share_b) >= SOURCE_SHARE_PP:
                        bits.append(f"{mix_row['population']} {pct(share_b)} → {pct(share_a)}")
                if bits:
                    detail_rows.append((title, "Blended", "Mix", "; ".join(bits)))
            for _, source, why_source in source_lines.get(key, []):
                detail_rows.append((title, story["population"], "Source", f"{source}: {why_source}"))
            for text in campaign_lines.get(key, []):
                detail_rows.append((title, story["population"], "Campaign", text))
            for text in deal_lines.get(key, []):
                detail_rows.append((title, story["population"], "Deal", text))
        web = row_at(brand, "Web", 120)
        aff = row_at(brand, "Affiliate", 120)
        if web is not None and aff is not None:
            same = abs((web["organic_before"] or 0) - (aff["organic_before"] or 0)) < 1e-9
            if same and (abs(web["delta_v"]) >= GOAL_PP or abs(aff["delta_v"]) >= GOAL_PP):
                detail_rows.append((
                    title, "Web + Affiliate", "Organic",
                    f"Shared rate {pct(web['organic_before'])} → {pct(web['organic_after'])}",
                ))
        if not holidays.empty:
            brand_holidays = holidays[holidays["brand"] == brand]
            seen = set()
            for _, hrow in brand_holidays.iterrows():
                hkey = (hrow["holiday"], hrow["date"], hrow["in_run"])
                if hkey in seen:
                    continue
                seen.add(hkey)
                note = liveops.get(str(hrow["date"]), liveops.get(hrow["date"], {}))
                brand_note = note.get(brand, "") if isinstance(note, dict) else ""
                detail_rows.append((
                    title, "Holiday", hrow["holiday"],
                    f"{hrow['date']}, {hrow['in_run']} window only. {brand_note}".strip(),
                ))
        if brand == "lonestar" and str(splice_before) != str(splice_after):
            lines.append("")
            lines.append(
                f"LoneStar App's early goal is measured. Later days borrow RealPrize App growth after day {splice_before} in the August run and after day {splice_after} in the October run."
            )
        lines.append("")

    if detail_rows:
        lines.append("## What else moved")
        lines.append("")
        lines.append("| Brand | Population | Kind | What |")
        lines.append("|---|---|---|---|")
        for brand_name, pop, kind, what in detail_rows:
            lines.append("| " + " | ".join(cell(part) for part in (brand_name, pop, kind, what)) + " |")
        lines.append("")

    if studio_summary:
        lines.append("## Studio on the holiday")
        lines.append("")
        lines.append("All players that day, versus the same weekday a week earlier. This is not the new-user cohort.")
        lines.append("")
        lines.append("| Brand | Revenue | Largest move | Read |")
        lines.append("|---|---|---|---|")
        for item in studio_summary:
            rev_rel = rel_change(item["revenue_before"], item["revenue_after"])
            if rev_rel is not None and abs(rev_rel) < 0.10:
                verdict = "Too small to explain the goals"
            else:
                verdict = "Moved, and still is not the new-user goal"
            lines.append("| " + " | ".join(cell(part) for part in (
                item["brand"].title(),
                f"{money(item['revenue_before'])} → {money(item['revenue_after'])} ({rel_pct(rev_rel)})",
                f"{item['lead']} {rel_pct(item['lead_rel'])}",
                verdict,
            )) + " |")
        lines.append("")
    text = "\n".join(lines) + "\n"
    (args.out / "canvas_brief.md").write_text(text)

    # Audit frames. Sources and campaigns saved wide.
    source_out = sources if sources.empty else pair_metric(
        sources, ["brand", "population", "source_key"], ["spend", "users", "cpa", "d7_arpu"]
    )
    write_excel(
        args.out / "audit.xlsx",
        bridge,
        growth,
        cv,
        scale_pair,
        source_out,
        campaigns if not campaigns.empty else pd.DataFrame({"note": ["no opened population"]}),
        deal_sheet if not deal_sheet.empty else pd.DataFrame({"note": ["no deal changes joined"]}),
        holidays if not holidays.empty else pd.DataFrame({"note": ["no asymmetric holiday"]}),
        studio if not studio.empty else pd.DataFrame({"note": ["no studio day"]}),
        bonuses if not bonuses.empty else pd.DataFrame({"note": ["ticket size was not the lead driver"]}),
        meta,
        notes,
    )
    print(f"Wrote {args.out / 'canvas_brief.md'}")
    print(f"Wrote {args.out / 'audit.xlsx'}")
    print("Opened:", ", ".join(f"{i['brand']} {i['population']}" for i in opened) or "none")


if __name__ == "__main__":
    main()
