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
    C -->|Day 4: validate and clean| D[(warehouse.duckdb<br/>final tables)]
    D -->|Day 5-6| E[Reports and Excel files]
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

On Day 4 the validation code has to find them. The manifest tells us how well it did.
