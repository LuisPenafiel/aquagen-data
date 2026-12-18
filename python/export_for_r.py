"""Day 5 (part 1): prepare the analysis datasets and export them as CSV files for R.

Creates the analysis views of sql/09_analysis_dataset.sql in the working database and writes
four small files to data/export/. The R report reads those files.

Run python/promote.py first.

Usage:
    python python/export_for_r.py
"""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
SQL_FILE = ROOT / "sql" / "09_analysis_dataset.sql"
EXPORT_DIR = ROOT / "data" / "export"

# file name -> query
EXPORTS = {
    "animals_analysis.csv": "SELECT * FROM v_analysis_animals ORDER BY animal_id",
    "dq_issues_summary.csv": "SELECT * FROM v_dq_summary ORDER BY n_issues DESC, check_name",
    "row_counts.csv": "SELECT * FROM v_row_counts",
    "load_log.csv": "SELECT load_id, source_file, rows_loaded, status FROM data_load_log ORDER BY load_id",
}


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run first: python python/load_staging.py")
    con = duckdb.connect(str(WAREHOUSE))
    tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    if "dq_issues" not in tables or con.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 0:
        raise SystemExit("Run first: python python/validate.py and python python/promote.py")

    con.execute(SQL_FILE.read_text())
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Exporting to {EXPORT_DIR.relative_to(ROOT)}/\n")
    for file_name, query in EXPORTS.items():
        path = EXPORT_DIR / file_name
        con.execute(f"COPY ({query}) TO '{path}' (HEADER, DELIMITER ',')")
        n = con.execute(f"SELECT COUNT(*) FROM ({query})").fetchone()[0]
        print(f"  {file_name:<24}{n:>7,} rows")
    con.close()
    print("\nNext: Rscript r/render_report.R")


if __name__ == "__main__":
    main()
