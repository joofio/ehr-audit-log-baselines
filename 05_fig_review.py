"""Figure 5: audit review volume. Patients per professional per active day (distribution) and how many
user-days a fixed threshold would flag for review per year. Thresholds = p99 / p99.9 of 2018-2022 excluding 2020."""
import importlib.util
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("figs", Path(__file__).with_name("04_figures.py"))
# Reuse style, palette and engine without re-running figures 1-4.
src = Path(spec.origin).read_text().split("# ---------- Figure 1")[0]
ns = {"__file__": spec.origin}
exec(src, ns)
q, OUT, C, INK, INK2, STRATA = ns["q"], ns["OUT"], ns["C"], ns["INK"], ns["INK2"], ns["STRATA"]
MIN_CELL = 10

DAYS = STRATA + """,
d as (select stratum, user_id, accessed_at::date as day, count(distinct patient_id) as patients
      from a where accessed_at < '2023-01-01' group by 1, 2, 3)"""
hist = q(DAYS + " select stratum, patients, count(*) as user_days from d group by 1, 2")
flags = q(DAYS + """,
t as (select stratum, percentile_cont(array[0.99, 0.999]) within group (order by patients) as q
      from d where extract(year from day) <> 2020 group by 1)
select d.stratum, extract(year from day)::int as year, count(*) as user_days, t.q[1] as p99, t.q[2] as p999,
  count(*) filter (where patients > t.q[1]) as days_gt_p99, count(distinct user_id) filter (where patients > t.q[1]) as users_gt_p99,
  count(*) filter (where patients > t.q[2]) as days_gt_p999, count(distinct user_id) filter (where patients > t.q[2]) as users_gt_p999
from d join t using (stratum) group by 1, 2, t.q order by 1, 2""")

# Small-cell suppression before anything is written.
h = hist.copy()
h.loc[h.user_days < MIN_CELL, "user_days"] = np.nan
TOP = 100  # top-code: values >= TOP are pooled
dep = hist.assign(patients=hist.patients.clip(upper=TOP)).groupby(["stratum", "patients"], as_index=False).user_days.sum()
dep = dep[dep.user_days >= MIN_CELL].astype({"patients": str})
dep.loc[dep.patients == str(TOP), "patients"] = f"{TOP}+"
dep.to_csv(OUT / "fig5a_patients_per_day_hist.csv", index=False)
for c in ["days_gt_p99", "users_gt_p99", "days_gt_p999", "users_gt_p999"]:
    flags.loc[flags[c] < MIN_CELL, c] = np.nan
flags.to_csv(OUT / "fig5b_review_volume.csv", index=False)

NAME = {"internal": "Internal", "external": "External (RSE/PDS)"}
COL = {"internal": C[0], "external": C[1]}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.4), constrained_layout=True)
for st in ["internal", "external"]:
    d = h[h.stratum == st].dropna().sort_values("patients")  # suppressed cells (<10 user-days) not drawn
    a1.plot(d.patients, d.user_days / hist[hist.stratum == st].user_days.sum(), color=COL[st], lw=2, label=NAME[st])
    f = flags[flags.stratum == st].iloc[0]
    for thr, ls, lab in [(f.p99, "-", "p99"), (f.p999, ":", "p99.9")]:
        a1.axvline(thr, color=COL[st], lw=1, ls=ls)
        a1.annotate(f"{lab} = {thr:.0f}", (thr, 0.5 if st == "internal" else 0.15), xytext=(3, 0),
                    textcoords="offset points", fontsize=7, color=INK2, rotation=90, va="top")
a1.set_xscale("log"); a1.set_yscale("log")
a1.set_xlabel("Patients per professional per active day (log)")
a1.set_ylabel("Share of user-days (log)")
a1.set_title("a) Distribution and review thresholds", color=INK, fontsize=9, loc="left")
a1.legend(fontsize=7, loc="lower left")

for st in ["internal", "external"]:
    d = flags[flags.stratum == st]
    a2.plot(d.year, d.days_gt_p99, "-o", color=COL[st], lw=2, ms=8, mec="white", mew=2, label=f"{NAME[st]}, > p99")
    a2.plot(d.year, d.days_gt_p999, "--o", color=COL[st], lw=2, ms=6, mec="white", mew=1.5, label=f"{NAME[st]}, > p99.9")
a2.set_ylim(0, None)
a2.set_xticks(range(2018, 2023))
a2.set_ylabel("User-days flagged for review per year")
a2.set_title("b) Review volume at fixed thresholds", color=INK, fontsize=9, loc="left")
a2.legend(fontsize=7, handlelength=3, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
fig.savefig(OUT / "fig5_review_volume.png")
plt.close(fig)
print(flags.to_string())
