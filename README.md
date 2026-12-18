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
```

## Results

| | |
|---|---|
| Planted errors found by the SQL checks | **535 of 535**, none invented |
| Rows loaded into the final tables | animals 5,000 of 5,000; weights 9,432 of 9,552; genotypes 99,000 of 100,000 (the rest belong to quarantined DNA samples, with the reason) |
| Genetic trend | average weight rises from 434 g to 514 g in three generations of selection |
| Heritability of weight | 0.27 from REML (simulated value: 0.30) |
| Accuracy of the breeding values | 0.70 (correlation with the true values, which are known only because the data is simulated) |
| Young fish without their own weight | genomic prediction 0.84, pedigree alone 0.31 |
| Automated tests | 68, run on every push |

<p>
<img src="reports/genetic_report_files/figure-gfm/trend-1.png" alt="Average body weight by generation rising under selection" width="48%">
<img src="reports/genetic_evaluation_files/accuracy.png" alt="Accuracy of three ways to predict breeding values for young fish" width="48%">
</p>

Reports: [genetic report (R)](reports/genetic_report.md) · [genetic evaluation](reports/genetic_evaluation.md) ·
[data quality](reports/data_quality_report.md) · [load summary](reports/load_summary.md)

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
make test     # 68 tests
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

The databases and exports are generated and not versioned. Reports are versioned so that GitHub shows
them directly. `reports/aquagen_indicators.xlsx` is generated but not versioned: run `make excel`.

## Project structure

```
.devcontainer/   Codespaces environment (Python + R)
.github/         GitHub Actions: tests and report build on every push
python/          simulation, ETL, validation, genetic evaluation, exports
r/               R helper scripts (the report is reports/genetic_report.Rmd)
sql/             schema, staging tables, quality checks, promotion rules, views
tests/           pytest: unit tests and a full run of the project
docs/            data model, data flow, quality rules, genetic evaluation, testing, cloud notes
reports/         generated reports (Markdown, figures, Excel)
Makefile         one command for the whole project
```

## Design decisions

- **Two databases.** `aquagen.duckdb` holds the clean simulated data and is only an answer key.
  `warehouse.duckdb` is the working database that receives the messy files. Because the answer key
  exists, every claim ("all 535 errors found", "kg values fixed to within 1 g", "accuracy 0.70") is measured.
- **Staging first.** Files are copied as raw text with file name and line number, so nothing is lost at
  load time and every problem can be traced to its source. See [data flow](docs/data_flow.md).
- **Every problem has an action.** Fix, set to empty, quarantine or drop a duplicate. Nothing is deleted
  silently; each decision is a row in `dq_issues`.
- **Checks are tested one by one**, on tables of a few hand-made rows, including what they must *not* flag.
- **Reports read a prepared dataset**, never the raw tables.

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
