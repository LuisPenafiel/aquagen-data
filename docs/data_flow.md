# Data flow

Two databases are used:

- `data/aquagen.duckdb` – the clean simulated data from Day 2. It is the **answer key**, used
  only to generate test files and to check our results.
- `data/warehouse.duckdb` – the **working database**, where incoming data is loaded, checked
  and cleaned.

```mermaid
flowchart LR
    A[(aquagen.duckdb<br/>clean answer key)] -->|make_incoming_files.py<br/>plants errors| B[/data/incoming/*.csv<br/>hatchery, farm, lab/]
    B -->|load_staging.py| C[(warehouse.duckdb<br/>stg_* tables, all text)]
    C -->|validate.py<br/>20 SQL checks| Q[(dq_issues<br/>every problem found)]
    C -->|promote.py<br/>fix, empty, quarantine| D[(warehouse.duckdb<br/>final tables)]
    Q -->|decides what happens<br/>to each row| D
    Q -->|compared with planted errors| R[reports/data_quality_report.md]
    D -->|export_for_r.py<br/>SQL views| X[/data/export/*.csv/]
    X -->|render_report.R| E[reports/genetic_report.md<br/>charts, indicators, heritability]
    D -->|export_excel.py| W[reports/aquagen_indicators.xlsx<br/>formulas, chart, issues list]
    D -->|genetic_evaluation.py<br/>BLUP, GBLUP| V[reports/genetic_evaluation.md<br/>breeding values, accuracy]
    A -->|true breeding values<br/>to check the estimates| V
    D -->|export_for_evaluation.py| T[/data/export/evaluation/*.txt<br/>pedigree, phenotypes, genotypes/]
```

## Why staging first

Files are first copied **as they are** into `stg_*` tables with every column as text. This way:

1. Nothing is lost or rejected at load time, even when a value is wrong.
2. Each row keeps its file and line number (`_load_id`, `_row_number`), so any problem can be
   traced back to the source.
3. `data_load_log` records which file was loaded, when, how many rows, and whether it worked.

## Source files

| File | Source | Format |
|---|---|---|
| `animals_hatchery.csv` | Hatchery | comma separated, ISO dates (2024-05-31) |
| `phenotypes_farm.csv` | Farm | semicolon separated, decimal comma (452,5), dates dd/mm/yyyy |
| `lab_samples.csv` | Laboratory | comma separated |
| `genotypes_lab.csv` | Laboratory | comma separated, long format |

## Planted errors

`make_incoming_files.py` plants 535 errors and lists them in `data/incoming/_injected_errors.csv`.

| File | Error type | Count |
|---|---|---|
| animals | unknown_parent, parent_not_older, wrong_sex_parent | 25, 20, 20 |
| animals | self_parent, missing_birth_date, sex_coding | 5, 15, 40 |
| phenotypes | unit_error, outlier_value, missing_value | 30, 15, 25 |
| phenotypes | date_before_birth, unknown_animal, duplicate_row | 20, 20, 40 |
| lab samples | dna_quality_out_of_range | 10 |
| genotypes | invalid_genotype_code, mendelian_error | 200, 50 |

`validate.py` (Day 4) compares what it finds with this list and reports how many were found,
missed or invented.

## Day 4: what happens to a problem

Every problem found is stored in `dq_issues` with its file, line, record and an **action**:

| Action | What happens | Example |
|---|---|---|
| `fix` | corrected automatically while loading | "Male" becomes M, kg becomes g |
| `set_null` | the wrong value is left empty, the row is loaded | a sire that does not exist |
| `quarantine` | the row is not loaded; the source must correct it | a weight 10 times too high |
| `drop_duplicate` | only the first copy is kept | a row sent twice |

Rule of thumb: correct only what can be corrected with certainty, never invent data, and keep a
record of every decision. The full list of checks is in [data_quality_rules.md](data_quality_rules.md).

## Day 5: from clean tables to a report

1. `sql/09_analysis_dataset.sql` defines tidy views for analysis (one row per animal with weight,
   length, condition factor and genotyping status; row counts; summary of data quality issues).
2. `python/export_for_r.py` writes those views as four CSV files in `data/export/`.
3. `reports/genetic_report.Rmd` reads the CSV files in R and builds the report
   `reports/genetic_report.md`, with charts as PNG files next to it, so GitHub shows it directly.

Reports never read the raw tables: they read a prepared, documented dataset.

## Day 6: Excel and tests

`python/export_excel.py` writes `reports/aquagen_indicators.xlsx` with five sheets: Summary,
By generation (with a chart), Top sire families, Data quality and Issues detail. Numbers that can be
calculated from other cells are Excel formulas, so the workbook recalculates when a value changes.
The sheet *Issues detail* has every problem with its file and line, ready to send back to the source.

The tests are described in [testing.md](testing.md).

## Day 7: genetic evaluation

`python/genetic_evaluation.py` reads the clean tables and estimates a breeding value for every animal
(see [genetic_evaluation.md](genetic_evaluation.md) for the method in plain words). It writes the table
`breeding_values` into the working database and the report `reports/genetic_evaluation.md`.
It also reads the answer key (`true_breeding_values` in `aquagen.duckdb`) to measure how good the
estimates are. In a real project that last step does not exist.

`python/export_for_evaluation.py` writes the same data as plain text files in the layout that
genetic evaluation programs read (`data/export/evaluation/`).

If you run `promote.py` again, the `breeding_values` table is dropped (it would be out of date).
Run `genetic_evaluation.py` again afterwards. `make pipeline` does everything in the right order.

## Day 8: corrections and the working day

```mermaid
flowchart LR
    I[/data/inbox/<br/>corrections from hatchery and farm/] -->|load_inbox.py<br/>once per file, logged| S[(stg_corrections_*)]
    S -->|apply_corrections.py<br/>same rules as normal data| F[(final tables)]
    S --> A[(data_corrections<br/>old value, new value, reason)]
    A --> V[v_issue_status<br/>automatic, resolved, open]
    V -->|weekly_report.py| W[reports/weekly_report.md<br/>data/outbox/ lists and messages]
```

Corrections never touch the raw staging tables. They are loaded as files, checked with the same rules
as any other data, and the accepted values are written to the final tables with a row in `data_corrections`
(old value, new value, source file and line). A refused correction keeps its reason, so it can be sent back.
If `promote.py` rebuilds the final tables, the corrections are applied again with `apply_corrections.py`.
The whole day is explained in [a_day_in_the_job.md](a_day_in_the_job.md).
