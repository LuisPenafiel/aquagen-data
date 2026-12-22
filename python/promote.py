"""Day 4 (part 2): build the final tables from the staging tables.

Takes the rows from the stg_* tables, applies the decisions stored in dq_issues (fix, set to
empty, quarantine, drop duplicates) and fills the final tables: animals, phenotypes,
lab_samples and genotypes. Then it runs integrity checks on the result.

Run python/validate.py first.

Usage:
    python python/promote.py
"""

import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
SQL_DIR = ROOT / "sql"
REPORT = ROOT / "reports" / "load_summary.md"

STEP = re.compile(r"^--\s*step:\s*(\w+)", re.MULTILINE)

# final table -> (staging table, source file)
TABLES = {
    "animals": ("stg_animals", "animals_hatchery.csv"),
    "phenotypes": ("stg_phenotypes", "phenotypes_farm.csv"),
    "lab_samples": ("stg_lab_samples", "lab_samples.csv"),
    "genotypes": ("stg_genotypes", "genotypes_lab.csv"),
}

# Integrity checks on the FINAL tables. Every one of them must return 0.
FINAL_CHECKS = [
    ("sire is not male",
     "SELECT COUNT(*) FROM animals a JOIN animals p ON p.animal_id = a.sire_id WHERE p.sex <> 'M'"),
    ("dam is not female",
     "SELECT COUNT(*) FROM animals a JOIN animals p ON p.animal_id = a.dam_id WHERE p.sex <> 'F'"),
    ("parent not older than offspring",
     "SELECT COUNT(*) FROM animals a JOIN animals p ON p.animal_id IN (a.sire_id, a.dam_id) "
     "WHERE p.birth_date >= a.birth_date"),
    ("parent id not in animals",
     "SELECT COUNT(*) FROM animals a WHERE (a.sire_id IS NOT NULL AND a.sire_id NOT IN (SELECT animal_id FROM animals)) "
     "OR (a.dam_id IS NOT NULL AND a.dam_id NOT IN (SELECT animal_id FROM animals))"),
    ("weight outside 50-1500 g",
     "SELECT COUNT(*) FROM phenotypes WHERE trait = 'body_weight' AND value NOT BETWEEN 50 AND 1500"),
    ("length outside 10-60 cm",
     "SELECT COUNT(*) FROM phenotypes WHERE trait = 'body_length' AND value NOT BETWEEN 10 AND 60"),
    ("measured before birth",
     "SELECT COUNT(*) FROM phenotypes p JOIN animals a USING (animal_id) WHERE p.measured_on < a.birth_date"),
    ("genotype conflicts with a parent",
     """SELECT COUNT(*) FROM lab_samples c
        JOIN animals a ON a.animal_id = c.animal_id
        JOIN lab_samples p ON p.animal_id IN (a.sire_id, a.dam_id)
        JOIN genotypes gc ON gc.sample_id = c.sample_id
        JOIN genotypes gp ON gp.sample_id = p.sample_id AND gp.snp_id = gc.snp_id
        WHERE gc.genotype IN (0, 2) AND gp.genotype IN (0, 2) AND gc.genotype <> gp.genotype"""),
]


def run_steps(con):
    """Run each step of sql/08_promote.sql and return how many rows each table received."""
    loaded = {}
    for block in (SQL_DIR / "08_promote.sql").read_text().split(";"):
        match = STEP.search(block)
        if match:
            table = match.group(1)
            con.execute(block)
            loaded[table] = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return loaded


def summarise(con, loaded):
    """Staged rows versus loaded rows, with the number of fixes and removals per file."""
    rows = []
    for table, (stg_table, file_name) in TABLES.items():
        staged = con.execute(f"SELECT COUNT(*) FROM {stg_table}").fetchone()[0]
        actions = dict(
            con.execute(
                "SELECT action, COUNT(DISTINCT source_line) FROM dq_issues WHERE source_file = ? GROUP BY action",
                [file_name],
            ).fetchall()
        )
        rows.append(
            {
                "table": table,
                "staged": staged,
                "loaded": loaded[table],
                "not loaded": staged - loaded[table],
                "fixed": actions.get("fix", 0),
                "set empty": actions.get("set_null", 0),
                "quarantined": actions.get("quarantine", 0),
                "duplicates": actions.get("drop_duplicate", 0),
            }
        )
    return pd.DataFrame(rows)


def markdown_table(df):
    header = "| " + " | ".join(df.columns) + " |"
    divider = "|" + "|".join("---" for _ in df.columns) + "|"
    lines = ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([header, divider] + lines)


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run first: python python/load_staging.py")
    con = duckdb.connect(str(WAREHOUSE))
    if "dq_issues" not in [r[0] for r in con.execute("SHOW TABLES").fetchall()]:
        raise SystemExit("Run first: python python/validate.py")

    # Tables derived from the final tables (Day 7) become out of date when the data is reloaded,
    # and they point to animals, so they are removed first. Run genetic_evaluation.py again after.
    con.execute("DROP TABLE IF EXISTS breeding_values")
    if "data_corrections" in [r[0] for r in con.execute("SHOW TABLES").fetchall()]:
        # Day 8: the final tables are rebuilt from the raw data, so corrections must be applied
        # again (apply_corrections.py). The staged correction files are still there.
        con.execute("DELETE FROM data_corrections")
    for table in ["genotypes", "phenotypes", "lab_samples", "animals"]:  # children first
        con.execute(f"DELETE FROM {table}")
    loaded = run_steps(con)
    summary = summarise(con, loaded)

    print("Final tables built from the staging tables:\n")
    print(summary.to_string(index=False))

    print("\nIntegrity checks on the final tables (all must be 0):")
    results = []
    for label, sql in FINAL_CHECKS:
        n = con.execute(sql).fetchone()[0]
        results.append({"check": label, "problems": n, "result": "PASS" if n == 0 else "FAIL"})
        print(f"  {'PASS' if n == 0 else 'FAIL'}  {label:<36}{n:>4}")
    checks = pd.DataFrame(results)

    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(
        f"""# Load summary

Generated by `python/promote.py`.

## Staging to final tables

{markdown_table(summary)}

- `not loaded` = rows that stayed out: quarantined rows, duplicates, and rows that depend on a
  quarantined record (for example the genotypes of a sample with bad DNA quality).
- `fixed` / `set empty` rows are loaded, but with a correction or an empty value. Each one is
  listed in `dq_issues`, with its file and line, so it can be sent back to the source.

## Integrity checks on the final tables

{markdown_table(checks)}
"""
    )
    con.close()
    print(f"\nSummary written to {REPORT.relative_to(ROOT)}")
    if (checks["result"] == "FAIL").any():
        raise SystemExit("Some integrity checks failed.")


if __name__ == "__main__":
    main()
