# Goals run summary

Compare two monthly goals runs. The key file is not in this repo. On the analyst machine the script finds it. On the automation it uses the Google Cloud login attached to that run.

From the repository root:

```bash
pip install -r goals_run_summary/requirements.txt
python3 goals_run_summary/build_brief.py \
  --before 2026-11-08 \
  --after 2026-12-08 \
  --out comparisons/compare_2026-11-08_vs_2026-12-08/
```

The brief is `canvas_brief.md` in `--out`. Email that comparison only when this load has not already been emailed. Do not post to Slack from this script.
