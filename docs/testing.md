# Testing

Run everything with:

```bash
python -m pytest
```

The tests take about half a minute (they run the whole project once). They also run automatically on GitHub for every push
(`.github/workflows/tests.yml`); the badge at the top of the README shows the result.

## Two kinds of tests

**1. Unit tests** (`tests/test_checks.py`, `tests/test_functions.py`, `tests/test_relationships.py`, `tests/test_workday.py`, `tests/test_practice.py`)

Each test builds a tiny table by hand (3 to 6 rows), runs the checks, and verifies what was reported.
They document what every check does, and also what it must *not* flag: a weight with a decimal comma
is not an error, a founder without parents is not an error, a parent with a wrong pedigree link must not
turn into hundreds of genetic errors.

`test_workday.py` tests the rules for corrections the same way: a sire that is female, a parent younger than the animal, an impossible date, a weight of 3,850 g, a measurement before birth.

`test_relationships.py` does the same for the genetic evaluation (Day 7), on pedigrees small enough to
solve by hand: full sibs have a relationship of 0.5, the child of two full sibs has inbreeding 0.25, the
sparse inverse of the relationship matrix equals the ordinary inverse, and the mixed model equations give
the same breeding values and the same likelihood as the long formula with the full covariance matrix.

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
| Genetic evaluation | every animal has an EBV; EBVs agree with the true breeding values (r > 0.6); heritability close to the simulated 0.30; markers beat the pedigree for young animals; pedigree and marker relationships agree |
| Files for evaluation software | pedigree lists parents first, genotype lines all have 100 characters, ids translate back to the database |
| Re-running | `promote.py` still works after the evaluation has created its table |
| Practice days | every ticket of every day passes with its reference SQL, for several seeds; a wrong answer fails with a clear message; an SQL error is reported, not a crash; the same seed gives the same day; answers are never overwritten; the Monday procedure works end to end |
| A working day (Day 8) | files are loaded once and logged; every correction gets a decision; the seven wrong answers are refused with a reason; accepted parents equal the clean data; integrity checks still pass; corrections can be re-applied after a rebuild; weekly report and lists match the open issues |

## Why this matters

Data pipelines fail silently: a wrong filter or a changed unit still produces tables that look fine.
Tests turn "it seemed to work" into a repeatable check. When a rule is changed, the tests show at once
what else it affected.
