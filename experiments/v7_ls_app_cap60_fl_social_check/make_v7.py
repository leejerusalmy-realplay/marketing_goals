"""Build v7 from v6: LS App organic cap at horizon 60 + Florida Facebook/Snapchat exclusion.

Applies the same text edits to the working Colab, the v7 notebook copy, and the v7 calc file.
"""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V6 = ROOT / "notebooks/versions/v6_2026-12_ls_app_organic"
V7 = ROOT / "notebooks/versions/v7_2026-12_ls_app_cap60_fl_social"
WORKING_NB = ROOT / "experiments/rp_app_affiliate_to_aff/Marketing_Goals_Combined_RP_LS_Colab_rp_app_affiliate_to_aff.ipynb"
V6_NB = V6 / "Marketing_Goals_Combined_RP_LS_Colab_v6_ls_app_organic.ipynb"
V7_NB = V7 / "Marketing_Goals_Combined_RP_LS_Colab_v7_ls_app_cap60_fl_social.ipynb"

EDITS = [
    (
        "LS_APP_START_DATE = pd.Timestamp('2026-08-05').normalize()\n",
        "LS_APP_START_DATE = pd.Timestamp('2026-08-05').normalize()\n"
        "# LS App organic share: horizons above this reuse this horizon's share.\n"
        "# The horizon-90 and 120 windows start at the App launch, when paid volume was small.\n"
        "LS_APP_ORGANIC_SHARE_CAP_HORIZON = 60\n"
        "# Florida Facebook and Snapchat stopped in Dec 2026. Users from these channels\n"
        "# in that state are left out of every population, both brands.\n"
        "EXCLUDED_STATE_CHANNELS = {\n"
        "    'FL': ['facebook ads', 'facebook web', 'facebook s2s',\n"
        "           'snapchat web', 'snapchat web test', 'snapchat_int'],\n"
        "}\n",
        1,
    ),
    (
        "    excl_sql = ', '.join(str(a) for a in excl)\n",
        "    excl_sql = ', '.join(str(a) for a in excl)\n"
        "    state_channel_sql = '\\n            '.join(\n"
        "        f\"AND NOT (IFNULL(state, '') = '{st}' AND IFNULL(LOWER(channel), '') IN \"\n"
        "        f\"({', '.join(repr(c) for c in chs)}))\"\n"
        "        for st, chs in EXCLUDED_STATE_CHANNELS.items()\n"
        "    )\n",
        1,
    ),
    (
        "            AND affid NOT IN ({excl_sql})\n            AND id > 0\n",
        "            AND affid NOT IN ({excl_sql})\n            AND id > 0\n            {state_channel_sql}\n",
        2,
    ),
    (
        "        goal_horizons=GOAL_HORIZONS,\n        organic_share_cap_horizon=None,\n    )\n",
        "        goal_horizons=GOAL_HORIZONS,\n        organic_share_cap_horizon=LS_APP_ORGANIC_SHARE_CAP_HORIZON,\n    )\n",
        1,
    ),
    (
        "    # adjusted_goal_ratio = raw_goal_ratio * (1 - organic_share). No day-120 pin.\n",
        "    # adjusted_goal_ratio = raw_goal_ratio * (1 - organic_share).\n"
        "    # Horizons above LS_APP_ORGANIC_SHARE_CAP_HORIZON reuse that horizon's share.\n",
        1,
    ),
    (
        "organic haircut on (scope=app)')\n",
        "organic haircut on (scope=app, cap horizon {LS_APP_ORGANIC_SHARE_CAP_HORIZON})')\n",
        1,
    ),
    (
        "'ls_app_organic': 'on (scope=app share, no day-120 pin)',",
        "'ls_app_organic': f'on (scope=app share, pinned at horizon {LS_APP_ORGANIC_SHARE_CAP_HORIZON})',",
        1,
    ),
]


RUN_CELL_EDITS = {3, 4}  # inside run_combined() in the calc, top level in the notebook
# The notebook export cell still carried the pre-v6 label.
NOTEBOOK_OLD = {6: "'ls_app_organic': 'off (organic_share=0, adjusted=raw)',"}


def _dedent4(s):
    return "".join(l[4:] if l.startswith("    ") else l for l in s.splitlines(keepends=True))


def apply(text, label, notebook=False):
    for k, (old, new, n) in enumerate(EDITS):
        if notebook and k in RUN_CELL_EDITS:
            old, new = _dedent4(old), _dedent4(new)
        if notebook and k in NOTEBOOK_OLD:
            old = NOTEBOOK_OLD[k]
        got = text.count(old)
        if got != n:
            raise SystemExit(f"{label}: expected {n} of {old[:60]!r}, found {got}")
        text = text.replace(old, new)
    return text


def patch_notebook(src, dst, clear_outputs):
    nb = json.loads(src.read_text())
    code_idx = [i for i, c in enumerate(nb["cells"]) if c["cell_type"] == "code"]
    joined = "\x00".join("".join(nb["cells"][i]["source"]) for i in code_idx)
    patched = apply(joined, src.name, notebook=True).split("\x00")
    for i, s in zip(code_idx, patched):
        nb["cells"][i]["source"] = s.splitlines(keepends=True)
        if clear_outputs:
            nb["cells"][i]["outputs"] = []
            nb["cells"][i]["execution_count"] = None
    dst.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")


V7.mkdir(exist_ok=True)
patch_notebook(WORKING_NB, WORKING_NB, clear_outputs=False)
patch_notebook(V6_NB, V7_NB, clear_outputs=True)

calc = (V6 / "marketing_goals_combined_calc.py").read_text()
calc = apply(calc, "calc")
(V7 / "marketing_goals_combined_calc.py").write_text(calc)
print("v7 written:", V7)
