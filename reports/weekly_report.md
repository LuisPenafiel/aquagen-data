# Weekly data report, week 51 of 2026

Generated on 2026-12-18 by `python/weekly_report.py`. All numbers come from the working database.

## 1. Files loaded

| load_id | file | rows | status |
|---|---|---|---|
| 1 | animals_hatchery.csv | 5000 | OK |
| 2 | phenotypes_farm.csv | 9552 | OK |
| 3 | lab_samples.csv | 1000 | OK |
| 4 | genotypes_lab.csv | 100000 | OK |
| 5 | farm_remeasure.csv | 60 | OK |
| 6 | hatchery_corrections.csv | 81 | OK |

## 2. Data quality issues by source

| source | issues | automatic | resolved | open |
|---|---|---|---|---|
| farm | 150 | 70 | 56 | 24 |
| hatchery | 125 | 40 | 78 | 7 |
| lab | 260 | 0 | 0 | 260 |

`automatic` = fixed by the pipeline, `resolved` = corrected by the source, `open` = waiting for the source.

## 3. Corrections received

| file | applied | rejected |
|---|---|---|
| farm_remeasure.csv | 56 | 4 |
| hatchery_corrections.csv | 78 | 3 |

Rejected corrections and the reason for each are in [corrections_report.md](corrections_report.md).

## 4. Coverage by generation

| generation | animals | weighed % | genotyped % | missing a parent |
|---|---|---|---|---|
| 0 | 200 | 93.0 | 0.0 | 200 |
| 1 | 1000 | 95.4 | 21.1 | 2 |
| 2 | 1800 | 95.0 | 20.6 | 3 |
| 3 | 2000 | 94.7 | 20.4 | 2 |

## 5. Genetic level

| generation | animals | mean EBV (g) | mean inbreeding |
|---|---|---|---|
| 0 | 200 | 0.0 | 0.0 |
| 1 | 1000 | 17.6 | 0.0 |
| 2 | 1800 | 34.1 | 0.0053 |
| 3 | 2000 | 51.1 | 0.0069 |

Method and accuracy: [genetic_evaluation.md](genetic_evaluation.md).

## 6. Open items and next steps

**291 issues are open.** Lists and draft messages were written to `data/outbox/` (7 for the hatchery, 24 for the farm, 260 for the laboratory).

- Send each source its list and ask for the corrected values.
- Load the answers when they arrive (`load_inbox.py`, `apply_corrections.py`).
- Re-estimate the breeding values after every change in the pedigree (`genetic_evaluation.py`).
