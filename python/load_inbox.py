"""Day 8, 09:00: load the new files of the day into staging and check that the load worked.

Every file in data/inbox/ is copied as raw text into its staging table and recorded in
data_load_log. A file that was already loaded is NOT loaded again: loading the same file twice
would count every correction twice.

Usage:
    python python/load_inbox.py
"""

import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_staging  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
INBOX = ROOT / "data" / "inbox"
SQL_FILE = ROOT / "sql" / "10_corrections.sql"

# file name -> (staging table, delimiter used by that source)
INBOX_SOURCES = {
    "hatchery_corrections.csv": ("stg_corrections_animals", ","),
    "farm_remeasure.csv": ("stg_corrections_phenotypes", ";"),
}


def already_loaded(con, file_name):
    n = con.execute(
        "SELECT COUNT(*) FROM data_load_log WHERE source_file = ? AND status = 'OK'", [file_name]
    ).fetchone()[0]
    return n > 0


def load_inbox(con, inbox=INBOX):
    """Load every known file of the inbox once. Returns a list of (file, status, rows, message)."""
    con.execute(SQL_FILE.read_text())
    results = []
    for path in sorted(Path(inbox).glob("*.csv")):
        if path.name not in INBOX_SOURCES:
            results.append((path.name, "SKIPPED", 0, "unknown file, not loaded"))
        elif already_loaded(con, path.name):
            results.append((path.name, "SKIPPED", 0, "already loaded, not loaded again"))
        else:
            table, delimiter = INBOX_SOURCES[path.name]
            status, rows, message = load_staging.load_file(con, path.name, table, delimiter, folder=inbox)
            results.append((path.name, status, rows, message))
    return results


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run the pipeline first: make pipeline")
    if not INBOX.exists() or not list(INBOX.glob("*.csv")):
        raise SystemExit("The inbox is empty. Run first: python python/workday_deliveries.py")

    con = duckdb.connect(str(WAREHOUSE))
    print(f"09:00  Loading the inbox ({INBOX.relative_to(ROOT)}/)\n")
    for name, status, rows, message in load_inbox(con):
        extra = f"  ({message})" if message else ""
        print(f"  {status:<8}{name:<28}{rows:>6,} rows{extra}")
    print("\nThe load log now ends with:")
    log = con.execute(
        "SELECT load_id, source_file, rows_loaded, status FROM data_load_log ORDER BY load_id DESC LIMIT 4"
    ).fetchdf()
    print(log.to_string(index=False))
    con.close()
    print("\nNext: python python/apply_corrections.py")


if __name__ == "__main__":
    main()
