# Net goal curves

*Lee Jerusalmy*

as_of 2026-11-08. Three curves on the gross goal from `marketing_goals/runs/2026-11-08_rp_ls_rp_app_affiliate_to_aff_082527`.
Patch dollars and the net organic share were queried for this as_of.

Each curve has a clean file (`brand`, `population`, `goal_horizon`, `day`, `net_goal_ratio`, `is_extrapolated`) and a detail file.

- `natural`: a negative patch steps the goal down.
- `static`: a negative patch holds the goal until a later patch is positive.
- `combined`: a negative patch is joined to following patches until the new net is positive. One ratio covers that span. If the horizon ends while the sum is still negative, the goal stays flat.

Method is in `marketing_goals/experiments/net_roas_goal/NOTES.md`.
