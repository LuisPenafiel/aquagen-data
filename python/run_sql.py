"""Run every statement of a .sql file against a project database and print the results.

Usage:
    python python/run_sql.py sql/03_example_queries.sql
    python python/run_sql.py sql/05_look_at_the_mess.sql --db warehouse
"""

import argparse
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASES = {
    "aquagen": ROOT / "data" / "aquagen.duckdb",      # Day 2: clean simulated data
    "warehouse": ROOT / "data" / "warehouse.duckdb",  # Day 3 onwards: working database
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("sql_file", help="path to a .sql file")
    parser.add_argument("--db", choices=DATABASES, default="aquagen", help="database to use")
    args = parser.parse_args()

    db_path = DATABASES[args.db]
    if not db_path.exists():
        raise SystemExit(f"Database {db_path.name} not found. Build it first (see README).")

    con = duckdb.connect(str(db_path), read_only=True)
    for statement in Path(args.sql_file).read_text().split(";"):
        if not statement.strip():
            continue
        print(statement.strip())
        print(con.execute(statement).fetchdf().to_string(index=False))
        print()


if __name__ == "__main__":
    main()
