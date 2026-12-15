# EHR audit-log baselines: internal and national-platform access

Analysis code for the manuscript "Two readerships, two baselines: internal and national-platform access in five years of hospital electronic health record audit logs".

The access logs contain pseudonymised patient and professional identifiers and cannot be shared. This repository contains only code; no data, outputs or aggregates.

## Files

| File | Purpose |
| --- | --- |
| `00_clean_union.sql` | Builds the cleaned dataset from the 51 exported tables (cleaning rules R1–R4); materialise it as `public.mv_acessos` |
| `01_rq1_channels.ipynb` | RQ1: entry channels by year, module, specialty and patient age |
| `02_rq2_navigation.ipynb` | RQ2: sessions, user-level bouts and look-back |
| `03_rq3_audit_baselines.ipynb` | RQ3: audit indicators, stability and out-of-sample thresholds |
| `04_figures.py` | Figures 1–4 and their aggregates (cells below 10 suppressed) |
| `05_fig_review.py` | Review-volume figure |
| `06_persistence.sql` | Persistence of flagged users across years |

## Running

Requires PostgreSQL (16 or later) with the exported log tables, and Python with the packages in `requirements.txt`.

1. Create the cleaned dataset: `create materialized view public.mv_acessos as <contents of 00_clean_union.sql>`.
2. Install the packages: `pip install -r requirements.txt`.
3. Set the connection: `export DATABASE_URL=postgresql+psycopg2://USER:PASSWORD@HOST:5432/DBNAME`.
4. Run the notebooks in order, then `python 04_figures.py` and `python 05_fig_review.py` (figures are written to `../paper/figures/`).
