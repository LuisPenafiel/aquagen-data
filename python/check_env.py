"""Day 1 smoke test: confirm the Python environment works end to end."""

import duckdb
import numpy
import pandas


def main() -> None:
    print(f"pandas {pandas.__version__}")
    print(f"numpy  {numpy.__version__}")
    print(f"duckdb {duckdb.__version__}")

    con = duckdb.connect()  # in-memory database
    result = con.execute("SELECT 'DuckDB is working' AS message").fetchone()
    print(result[0])


if __name__ == "__main__":
    main()
