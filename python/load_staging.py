"""Day 3: load the incoming files into staging tables of the working database.

Creates data/warehouse.duckdb (the working database), then copies each CSV file as it is
(all columns as text) into a staging table. Every load is recorded in data_load_log.

Note: data/aquagen.duckdb (Day 2) is the clean "answer key" used only to generate test files.
The working database is data/warehouse.duckdb.

Usage:
    python python/load_staging.py
"""

from datetime import datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
INCOMING = ROOT / "data" / "incoming"
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
SQL_DIR = ROOT / "sql"

# (file name, staging table, delimiter used by that source)
SOURCES = [
    ("animals_hatchery.csv", "stg_animals", ","),
    ("phenotypes_farm.csv", "stg_phenotypes", ";"),
    ("lab_samples.csv", "stg_lab_samples", ","),
    ("genotypes_lab.csv", "stg_genotypes", ","),
]


def load_file(con, file_name, table, delimiter, folder=INCOMING):
    """Copy one file into its staging table and write a line in data_load_log."""
    load_id = con.execute("SELECT COALESCE(MAX(load_id), 0) + 1 FROM data_load_log").fetchone()[0]
    path = Path(folder) / file_name
    try:
        columns = [r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()]
        data_columns = ", ".join(c for c in columns if not c.startswith("_"))
        con.execute(
            f"""
            INSERT INTO {table} ({data_columns}, _load_id, _row_number)
            SELECT {data_columns}, {load_id}, ROW_NUMBER() OVER () + 1
            FROM read_csv('{path}', delim='{delimiter}', header=true, all_varchar=true)
            """
        )
        rows = con.execute(f"SELECT COUNT(*) FROM {table} WHERE _load_id = {load_id}").fetchone()[0]
        status, message = "OK", None
    except Exception as error:  # a broken file must not stop the other loads
        rows, status, message = 0, "ERROR", str(error).splitlines()[0][:200]
    con.execute(
        "INSERT INTO data_load_log (load_id, source_file, loaded_at, rows_loaded, status, message) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [load_id, file_name, datetime.now(), rows, status, message],
    )
    return status, rows, message


def main():
    if not INCOMING.exists():
        raise SystemExit("No incoming files. Run first: python python/make_incoming_files.py")

    WAREHOUSE.unlink(missing_ok=True)  # start from a clean working database
    con = duckdb.connect(str(WAREHOUSE))
    for sql_file in ["01_schema.sql", "02_views.sql", "04_staging.sql"]:
        con.execute((SQL_DIR / sql_file).read_text())

    print(f"Loading files from {INCOMING.relative_to(ROOT)}/ into {WAREHOUSE.relative_to(ROOT)}\n")
    for file_name, table, delimiter in SOURCES:
        status, rows, message = load_file(con, file_name, table, delimiter)
        extra = f"  ({message})" if message else ""
        print(f"  {status:<6}{file_name:<24}-> {table:<16}{rows:>8,} rows{extra}")
    con.close()
    print("\nDone. Look at the raw data with:")
    print("  python python/run_sql.py sql/05_look_at_the_mess.sql --db warehouse")


if __name__ == "__main__":
    main()
