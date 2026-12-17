# aquagen-data

A small, end-to-end data project that mimics the daily work of a genetics data team
in an aquaculture breeding programme: managing, cleaning and validating phenotype,
pedigree and genotype data, and turning it into reports.

> **Note:** all data is **simulated** (gilthead sea bream, *Sparus aurata*). No real
> animals or company data are used.

## What this project demonstrates

| Skill | Where |
|---|---|
| SQL and relational modelling | `sql/`, `docs/data_model.md` |
| Python data pipelines (ETL) | `python/` |
| Data quality and validation | `python/` (pedigree, outliers, Mendelian errors) |
| R reporting and statistics | `r/` |
| Excel reporting | `reports/` |
| Traceability and testing | `data_load_log` table, `tests/` |

## Project structure

```
.devcontainer/   Codespaces environment (Python + R)
python/          Simulation, ETL and validation code
r/               R scripts and Quarto reports
sql/             Database schema, views and queries
data/            Generated data (not versioned)
reports/         Generated reports
tests/           Automated tests
docs/            Data model and roadmap
```

## Quick start

Open the repository in **GitHub Codespaces**. If R or the Python packages are missing, run:

```bash
bash .devcontainer/post-create.sh
```

Then check that everything works:

```bash
python python/check_env.py
Rscript r/check_env.R
```

## Status

Work in progress. See [docs/ROADMAP.md](docs/ROADMAP.md) for the plan.
