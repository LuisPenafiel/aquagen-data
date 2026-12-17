"""Run every statement of a .sql file against the project database and print the results.

Usage:
    python python/run_sql.py sql/03_example_queries.sql
"""

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "aquagen.duckdb"


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python python/run_sql.py <file.sql>")
    if not DB_PATH.exists():
        sys.exit("Database not found. Run first: python python/simulate_data.py")

    sql_text = Path(sys.argv[1]).read_text()
    con = duckdb.connect(str(DB_PATH), read_only=True)
    for statement in sql_text.split(";"):
        if not statement.strip():
            continue
        print(statement.strip())
        print(con.execute(statement).fetchdf().to_string(index=False))
        print()


if __name__ == "__main__":
    main()
