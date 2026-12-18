# Testing

Run everything with:

```bash
python -m pytest
```

The tests take a few seconds. They also run automatically on GitHub for every push
(`.github/workflows/tests.yml`); the badge at the top of the README shows the result.

## Two kinds of tests

**1. Unit tests of the data quality checks** (`tests/test_checks.py`, `tests/test_functions.py`)

Each test builds a tiny table by hand (3 to 6 rows), runs the checks, and verifies what was reported.
They document what every check does, and also what it must *not* flag: a weight with a decimal comma
is not an error, a founder without parents is not an error, a parent with a wrong pedigree link must not
turn into hundreds of genetic errors.

**2. Full-run tests** (`tests/test_pipeline.py`)

The whole project runs once, in a temporary folder (your real data is never touched), and the tests
check every stage:

| Stage | What is checked |
|---|---|
| Simulation | 5,000 animals, consistent pedigree, genotypes follow Mendel's laws, weight rises with selection |
| Incoming files | the four files exist with each source's format; the list of planted errors is complete |
| Staging | each staged table has exactly the rows of its file; every column is text; every load is logged |
| Validation | every planted error is found and nothing extra is reported; every issue has a valid action and line |
| Final tables | all integrity checks pass; rows not loaded are exactly the quarantined and duplicate rows; values fixed from kg match the real ones within 1 g |
| Exports | the CSV files for R and the Excel workbook (sheets, live formulas, chart, one row per issue) |

## Why this matters

Data pipelines fail silently: a wrong filter or a changed unit still produces tables that look fine.
Tests turn "it seemed to work" into a repeatable check. When a rule is changed, the tests show at once
what else it affected.
