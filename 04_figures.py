"""Manuscript figures. Reads public.mv_acessos, writes aggregates (CSV) and PNGs to paper/figures/."""
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sqlalchemy import create_engine

OUT = Path(__file__).resolve().parent.parent / "paper" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
engine = create_engine(os.environ["DATABASE_URL"])  # e.g. postgresql+psycopg2://user:pass@localhost:5432/db
q = lambda sql: pd.read_sql(sql, engine)

# Validated categorical palette (fixed order), text tokens, recessive grid.
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
INK, INK2, GRID = "#1f1f1e", "#5f5e58", "#e4e3df"
plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})

CHANNELS = {1: "SClínico", 3003: "RSE/PDS (national)", 3000: "HP-HCIS", 4: "Direct PCE", 3: "MCDT results", 340: "ObsCare"}
STRATA = """
with strata as (
  select user_id, case when bool_and(channel = 3003) then 'external' else 'internal' end as stratum
  from public.mv_acessos group by 1
), a as (select m.*, s.stratum from public.mv_acessos m join strata s using (user_id))
"""
MODULES = ["CON", "URL", "INT", "DOC", "URG", "HDI"]
MOD_LABEL = {"CON": "Outpatient", "URL": "Results (MCDT)", "INT": "Inpatient", "DOC": "Reports",
             "URG": "Emergency", "HDI": "Day hospital"}

# ---------- Figure 1: monthly accesses by entry channel ----------
m = q("""select date_trunc('month', accessed_at)::date as month, channel, count(*) as accesses
         from public.mv_acessos where accessed_at < '2023-01-01' group by 1, 2""")
m.assign(accesses=m.accesses.where(m.accesses >= 10)).to_csv(OUT / "fig1_monthly_channels.csv", index=False)  # suppress <10
p = m.pivot(index="month", columns="channel", values="accesses").fillna(0)
p.index = pd.to_datetime(p.index)
fig, ax = plt.subplots(figsize=(7.2, 3.6))
ends = {code: p[code].iloc[-1] / 1000 for code in CHANNELS}
label_y, last = {}, None
for code in sorted(ends, key=ends.get):  # spread end labels at least 14k apart, bottom-up
    y = ends[code] if last is None else max(ends[code], last + 14)
    label_y[code] = last = y
for color, (code, name) in zip(C, CHANNELS.items()):
    ax.plot(p.index, p[code] / 1000, color=color, lw=2, label=name)
    ax.annotate(name, (p.index[-1], label_y[code]), xytext=(6, 0), textcoords="offset points",
                va="center", color=INK, fontsize=8)
ax.set_ylabel("Accesses per month (thousands)")
ax.set_ylim(0, None)
ax.legend(loc="upper left", ncol=3, fontsize=8)
fig.savefig(OUT / "fig1_monthly_channels.png")
plt.close(fig)

# ---------- Figure 2: module transitions within user-level bouts ----------
tr = q(STRATA + """,
o as (select stratum, modulo, patient_id, accessed_at,
             lag(modulo) over w as prev_mod, lag(patient_id) over w as prev_pat, lag(accessed_at) over w as prev_at
      from a window w as (partition by user_id order by accessed_at))
select stratum, prev_mod, modulo, count(*) as n from o
where prev_at is not null and accessed_at - prev_at < interval '30 minutes' and patient_id = prev_pat
group by 1, 2, 3""")
tr.to_csv(OUT / "fig2_transitions.csv", index=False)
fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.6), constrained_layout=True)
for ax, st, title in zip(axes, ["internal", "external"], ["Internal users", "External users (RSE/PDS)"]):
    t = tr[tr.stratum == st].pivot(index="prev_mod", columns="modulo", values="n").reindex(index=MODULES, columns=MODULES).fillna(0)
    pr = t.div(t.sum(axis=1), axis=0).to_numpy()
    im = ax.imshow(pr, cmap="Blues", vmin=0, vmax=1)
    for i in range(len(MODULES)):
        for j in range(len(MODULES)):
            ax.text(j, i, f"{pr[i, j]:.2f}", ha="center", va="center", fontsize=7,
                    color="white" if pr[i, j] > 0.5 else INK)
    ax.set_xticks(range(len(MODULES)), [MOD_LABEL[x] for x in MODULES], rotation=45, ha="right")
    ax.set_yticks(range(len(MODULES)), [MOD_LABEL[x] for x in MODULES])
    ax.set_title(title, color=INK, fontsize=9)
    ax.set_xlabel("Next access")
    ax.grid(False)
axes[0].set_ylabel("Previous access")
fig.colorbar(im, ax=axes, shrink=0.8, label="Transition probability")
fig.savefig(OUT / "fig2_transitions.png")
plt.close(fig)

# ---------- Figure 3: look-back (age of the viewed episode) ----------
lb = q("""select case when channel = 3003 then 'RSE/PDS' else 'Internal channels' end as source, modulo,
  percentile_cont(array[0.25, 0.5, 0.75]) within group (order by extract(epoch from accessed_at - episode_date) / 86400) as q
from public.mv_acessos group by 1, 2""")
lb[["p25", "p50", "p75"]] = pd.DataFrame(lb.pop("q").tolist(), index=lb.index)
lb.to_csv(OUT / "fig3_lookback.csv", index=False)
fig, ax = plt.subplots(figsize=(6.4, 3.4))
y = np.arange(len(MODULES))
for k, (src, color) in enumerate([("Internal channels", C[0]), ("RSE/PDS", C[1])]):
    d = lb[lb.source == src].set_index("modulo").reindex(MODULES)
    yy = y + (k - 0.5) * 0.3
    ax.hlines(yy, d.p25, d.p75, color=color, lw=2)
    ax.plot(d.p50, yy, "o", ms=8, color=color, mec="white", mew=2, label=src)
ax.set_xscale("log")
ax.set_xlim(0.5, 1500)
ax.set_yticks(y, [MOD_LABEL[x] for x in MODULES])
ax.invert_yaxis()
ax.set_xlabel("Days between the viewed episode and the access (median, IQR; log scale)")
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=8)
fig.savefig(OUT / "fig3_lookback.png")
plt.close(fig)

# ---------- Figure 4: baseline stability (two measures, two panels, no dual axis) ----------
pud = q(STRATA + """,
d as (select stratum, user_id, accessed_at::date as day, count(distinct patient_id) as patients from a group by 1, 2, 3)
select stratum, extract(year from day)::int as year,
  percentile_cont(array[0.5, 0.9, 0.99]) within group (order by patients) as q
from d where day < '2023-01-01' group by 1, 2""")
pud[["p50", "p90", "p99"]] = pd.DataFrame(pud.pop("q").tolist(), index=pud.index)
ips = q(STRATA + """,
u as (select user_id, extract(year from accessed_at)::int as year, count(distinct ip) as ips
      from a where stratum = 'internal' and accessed_at < '2023-01-01' group by 1, 2)
select year, percentile_cont(0.5) within group (order by ips) as median_ips from u group by 1""")
pud.to_csv(OUT / "fig4a_patients_per_day.csv", index=False)
ips.to_csv(OUT / "fig4b_ips_per_user.csv", index=False)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.2), constrained_layout=True)
for st, color, name in [("internal", C[0], "Internal"), ("external", C[1], "External (RSE/PDS)")]:
    d = pud[pud.stratum == st].sort_values("year")
    a1.plot(d.year, d.p99, "-o", color=color, lw=2, ms=8, mec="white", mew=2, label=f"{name}, p99")
    a1.plot(d.year, d.p50, "--", color=color, lw=2, label=f"{name}, median")
a1.set_ylim(0, None)
a1.set_xticks(range(2018, 2023))
a1.set_ylabel("Patients per professional per active day")
a1.set_title("a) Workload baseline", color=INK, fontsize=9, loc="left")
a1.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
a2.plot(ips.year, ips.median_ips, "-o", color=C[0], lw=2, ms=8, mec="white", mew=2)
a2.set_ylim(0, None)
a2.set_xticks(range(2018, 2023))
a2.set_ylabel("Distinct IPs per internal user per year (median)")
a2.set_title("b) Network baseline", color=INK, fontsize=9, loc="left")
fig.savefig(OUT / "fig4_baselines.png")
plt.close(fig)
print("figures written to", OUT)
