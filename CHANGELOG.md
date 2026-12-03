# Changelog

Plain-English list of meaningful saves. Newest first.

## 2026-12-03 — v6: LoneStar App keeps its organic haircut

- Current Combined freeze is `notebooks/versions/v6_2026-12_ls_app_organic/`.
- Removed the two lines that set LoneStar App `organic_share` to 0 and copied raw onto adjusted.
- The file that replaces `dags/marketing_goals_combined_calc.py` is in that folder. CI pin moves to `667c529ce6e539d6c39bc8783d1620d99f203971a28f03ff84d81b09489beeb0`.
- Not re-run. The dbt models in `models/marts/marketing_goals` do not need an edit. They copy the goal columns.

## 2026-07-30 — Time & cost discipline in methodology

- Added rule: prefer cheap, step-sized queries for Excel checks; flag expensive jobs; treat heavy multi-variant Colab runs as occasional calibration.

## 2026-07-30 — Folder scaffold

- Added `playbook/`, `config/`, `src/`, `notebooks/`, `runs/`.
- Starter README, methodology notes, brand config YAML from predecessor Combined notebooks.
- `reference/` unchanged (still the frozen predecessor notebooks).

## 2026-07-30 — First recoverable version

- Saved all 8 predecessor notebooks under `reference/`.

## 2026-08-03 — Learning playbook + handoff

- Documented full LS pipeline (chart boxes + Q&A): `LS_PIPELINE_FLOW.md`, `HANDOFF.md` for new chats.
- Added Excel-check SQL steps 01–06, trim cheat sheet, RP Web worked example, sample CSVs.
- Time/cost methodology notes; README points new agents at HANDOFF.
