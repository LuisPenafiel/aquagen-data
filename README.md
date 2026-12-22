# aquagen-data

![tests](https://github.com/LuisPenafiel/aquagen-data/actions/workflows/tests.yml/badge.svg)

An end-to-end data project that mimics the daily work of a genetics data team in an aquaculture
breeding programme. Pedigree, phenotype and genotype files arrive from a hatchery, a farm and a
laboratory, full of mistakes. The project loads them, finds and handles every problem, builds clean
tables, estimates breeding values and produces reports in R and Excel.

> **All data is simulated** (gilthead sea bream, *Sparus aurata*). No real animals or company data are used.

## How it works

```mermaid
flowchart LR
    S[Simulation<br/>5,000 fish, 4 generations] --> F[/CSV files<br/>hatchery, farm, lab<br/>535 planted errors/]
    F --> L[Staging<br/>raw copy + load log]
    L --> V[Validation<br/>20 SQL checks]
    V --> P[Clean tables<br/>fix, empty, quarantine]
    P --> G[Genetic evaluation<br/>BLUP and GBLUP]
    P --> R[R report]
    P --> X[Excel workbook]
    P --> E[/Files for evaluation software/]
    C[/Corrections from the sources/] --> K[Checked and applied<br/>with audit trail]
    K --> P
    K --> W[Weekly report<br/>and open-issue lists]
```

## Results

| | |
|---|---|
| Planted errors found by the SQL checks | **535 of 535**, none invented |
| Rows loaded into the final tables | animals 5,000 of 5,000; weights 9,432 of 9,552; genotypes 99,000 of 100,000 (the rest belong to quarantined DNA samples, with the reason) |
| Genetic trend | average weight rises from 434 g to 514 g in three generations of selection |
| Heritability of weight | 0.27 to 0.28 from REML (simulated value: 0.30) |
| Accuracy of the breeding values | about 0.70 (correlation with the true values, which are known only because the data is simulated) |
| Young fish without their own weight | genomic prediction 0.84, pedigree alone 0.31 to 0.33 |
| A simulated working day | 134 corrections from hatchery and farm applied, 7 wrong ones refused with a reason, every change in an audit table |
| Automated tests | 126, run on every push |

<p>
<img src="reports/genetic_report_files/figure-gfm/trend-1.png" alt="Average body weight by generation rising under selection" width="48%">
<img src="reports/genetic_evaluation_files/accuracy.png" alt="Accuracy of three ways to predict breeding values for young fish" width="48%">
</p>

Reports: [genetic report (R)](reports/genetic_report.md) · [genetic evaluation](reports/genetic_evaluation.md) ·
[data quality](reports/data_quality_report.md) · [load summary](reports/load_summary.md) ·
[corrections](reports/corrections_report.md) · [weekly report](reports/weekly_report.md)

## Skills shown

| Skill | Where |
|---|---|
| SQL and relational modelling | `sql/`, [data model](docs/data_model.md) |
| Python pipelines (ETL) | `python/` |
| Data quality, validation and traceability | `sql/07_checks.sql`, `dq_issues` and `data_load_log` tables, [rules](docs/data_quality_rules.md) |
| Pedigree, phenotype and genotype data | Mendelian checks, sex and birth-date checks, parent links |
| Quantitative genetics | relationship matrices, REML, BLUP, genomic prediction: [explained in plain words](docs/genetic_evaluation.md) |
| R reporting and statistics | `reports/genetic_report.Rmd` (R Markdown with ggplot2) |
| Excel reporting | `python/export_excel.py`: live formulas and a chart |
| Daily operations | load log, corrections with an audit trail, issue status, requests answered with SQL, weekly report: [a day in the job](docs/a_day_in_the_job.md) |
| Testing and automation | `tests/` (pytest), GitHub Actions, `Makefile` |
| Cloud (notes only) | [Azure and Snowflake mapping](docs/cloud_notes.md) |

## Run it

Open the repository in **GitHub Codespaces**. If R or the Python packages are missing:

```bash
bash .devcontainer/post-create.sh
```

Then:

```bash
make all      # simulate, load, validate, clean, evaluate, export, R report (under a minute)
make workday  # Day 8: a simulated working day (corrections, requests, weekly report)
make test     # 126 tests
make help     # single steps
```

Without `make`, the same steps are plain commands, in this order:

```bash
python python/simulate_data.py          # clean data and the answer key (data/aquagen.duckdb)
python python/make_incoming_files.py    # CSV files with 535 planted errors (data/incoming/)
python python/load_staging.py           # raw copy into the working database, logged
python python/validate.py               # 20 SQL checks -> dq_issues, data_quality_report.md
python python/promote.py                # final tables -> load_summary.md
python python/export_for_r.py           # analysis datasets for R
python python/export_for_evaluation.py  # pedigree, phenotype and genotype text files
python python/genetic_evaluation.py     # breeding values -> genetic_evaluation.md
python python/export_excel.py           # reports/aquagen_indicators.xlsx
Rscript r/render_report.R               # reports/genetic_report.md
```

## A day in the job

`make workday` simulates a normal working day on the database: answers arrive from the hatchery and
the farm, you load them once, check the load, apply the good corrections with an audit trail and refuse
the wrong ones with a reason, answer five requests from colleagues with SQL, re-estimate the breeding
values, and send each source a list of what is still open. The routine and the rules of the job are in
[docs/a_day_in_the_job.md](docs/a_day_in_the_job.md).

## Practice days

For training, `python python/practice.py start day2` gives a list of tickets like a colleague would send
("which sires have at least 12 offspring in generation 2?"). You write the SQL, and `check` says PASS or FAIL
by comparing results with the reference. Five days (loads and corrections, pedigree, weights, laboratory,
reporting) plus a random mix. A new `--seed` changes the numbers, so a day can be repeated many times.
The guide, with an 8-hour day timeline, step-by-step procedures and an SQL cheat sheet, is in
[docs/practice_workbook.md](docs/practice_workbook.md).

The databases and exports are generated and not versioned. Reports are versioned so that GitHub shows
them directly. `reports/aquagen_indicators.xlsx` is generated but not versioned: run `make excel`.

## Project structure

```
.devcontainer/   Codespaces environment (Python + R)
.github/         GitHub Actions: tests and report build on every push
python/          simulation, ETL, validation, genetic evaluation, exports
r/               R helper scripts (the report is reports/genetic_report.Rmd)
sql/             schema, staging tables, quality checks, promotion rules, views, daily queries
tests/           pytest: unit tests and a full run of the project
practice/        your practice answers (practice days with an automatic checker)
docs/            data model, data flow, quality rules, genetic evaluation, a day in the job, practice workbook, testing, cloud notes
reports/         generated reports (Markdown, figures, Excel)
Makefile         one command for the whole project
```

## Design decisions

- **Two databases.** `aquagen.duckdb` holds the clean simulated data and is only an answer key.
  `warehouse.duckdb` is the working database that receives the messy files. Because the answer key
  exists, every claim ("all 535 errors found", "kg values fixed to within 1 g", "accuracy about 0.70") is measured.
- **Staging first.** Files are copied as raw text with file name and line number, so nothing is lost at
  load time and every problem can be traced to its source. See [data flow](docs/data_flow.md).
- **Every problem has an action.** Fix, set to empty, quarantine or drop a duplicate. Nothing is deleted
  silently; each decision is a row in `dq_issues`.
- **Checks are tested one by one**, on tables of a few hand-made rows, including what they must *not* flag.
- **Reports read a prepared dataset**, never the raw tables.
- **Corrections never edit raw data.** They arrive as files, get the same checks as any data, and every
  accepted or refused value is a row in `data_corrections`.

## Limits

- The data is simulated and tidier than real data in some ways (two traits, 100 SNPs, two sites,
  one hatchery format per file).
- In the simulation the 100 SNPs are the genes that control weight, so genomic prediction looks better
  than it would with real markers.
- The mixed-model code is written for this project to show the method. Real evaluations use dedicated
  software; `export_for_evaluation.py` writes the input files.
- Nothing has been deployed to a cloud. [docs/cloud_notes.md](docs/cloud_notes.md) describes how it would map.

## Plan

See [docs/ROADMAP.md](docs/ROADMAP.md).
