# aquagen-data

![tests](https://github.com/LuisPenafiel/aquagen-data/actions/workflows/tests.yml/badge.svg)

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
r/               R scripts (the report itself is reports/genetic_report.Rmd)
sql/             Database schema, staging tables, views and queries
data/            Generated data (not versioned)
reports/         Generated reports
tests/           Automated tests (pytest)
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

## Build the database

```bash
python python/simulate_data.py                       # simulate 5,000 fish and load them into DuckDB
python python/run_sql.py sql/03_example_queries.sql  # run example queries
```

This creates `data/aquagen.duckdb` with about 5,000 animals over 4 generations, 9,500 phenotype
records (body weight and length), 1,000 DNA samples and 100,000 SNP genotype calls. The fish are
selected on weight each generation, so the average weight rises generation after generation,
as in a real breeding programme.

## Load incoming files (staging)

```bash
python python/make_incoming_files.py   # create CSV files from hatchery, farm and lab, with errors
python python/load_staging.py          # copy them as raw text into the working database
python python/run_sql.py sql/05_look_at_the_mess.sql --db warehouse   # explore the raw data
```

The files contain 535 planted errors (wrong units, duplicates, impossible parents, genotype
errors...). They are listed in `data/incoming/_injected_errors.csv`, so the validation step can
be measured against them. See [docs/data_flow.md](docs/data_flow.md).

## Validate and clean (Day 4)

```bash
python python/validate.py   # run the 20 SQL checks; writes reports/data_quality_report.md
python python/promote.py    # build the final tables; writes reports/load_summary.md
```

Problems are stored in the table `dq_issues` and each one is fixed, emptied, quarantined or
dropped according to the rules in [docs/data_quality_rules.md](docs/data_quality_rules.md).
The report shows how many of the planted errors were found.

## Report in R (Day 5)

```bash
bash r/install_packages.sh          # once: R packages (ggplot2, dplyr, knitr, rmarkdown)
python python/export_for_r.py       # analysis datasets from the clean tables to data/export/
Rscript r/render_report.R           # builds reports/genetic_report.md
```

The report covers: key indicators, genetic trend over generations, environment (site), growth by
sire family, two heritability estimates (parent-offspring regression and sire family variance) and
data quality indicators. See [reports/genetic_report.md](reports/genetic_report.md).

## Excel and tests (Day 6)

```bash
python python/export_excel.py   # writes reports/aquagen_indicators.xlsx
python -m pytest                # 38 tests, a few seconds
```

The workbook has five sheets (summary, by generation with a chart, top sire families, data quality,
and a filterable list of every issue with its file and line). Numbers that can be calculated from
other cells are Excel formulas. The tests are explained in [docs/testing.md](docs/testing.md) and
run on every push with GitHub Actions.

## Status

Work in progress. See [docs/ROADMAP.md](docs/ROADMAP.md) for the plan.
