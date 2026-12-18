"""Shared fixtures for the tests.

Two kinds of fixtures:
  * `pipeline` runs the whole project once, in a temporary copy, so the tests never touch your
    real data folder.
  * `mini` is a tiny empty database with the real schema, for testing one check at a time.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

REPO = Path(__file__).resolve().parents[1]

PIPELINE_STEPS = [
    "simulate_data.py",
    "make_incoming_files.py",
    "load_staging.py",
    "validate.py",
    "promote.py",
    "export_for_r.py",
    "export_excel.py",
    "genetic_evaluation.py",
    "export_for_evaluation.py",
]


@pytest.fixture(scope="session")
def pipeline(tmp_path_factory):
    """Run every step of the project in a temporary folder and return that folder."""
    work = tmp_path_factory.mktemp("project")
    for folder in ["python", "sql"]:
        shutil.copytree(REPO / folder, work / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for script in PIPELINE_STEPS:
        result = subprocess.run(
            [sys.executable, f"python/{script}"], cwd=work, capture_output=True, text=True
        )
        assert result.returncode == 0, f"{script} failed:\n{result.stdout}\n{result.stderr}"
    return work


@pytest.fixture(scope="session")
def truth(pipeline):
    """The clean database (the answer key)."""
    con = duckdb.connect(str(pipeline / "data" / "aquagen.duckdb"), read_only=True)
    yield con
    con.close()


@pytest.fixture(scope="session")
def warehouse(pipeline):
    """The working database after the whole pipeline has run."""
    con = duckdb.connect(str(pipeline / "data" / "warehouse.duckdb"), read_only=True)
    yield con
    con.close()


@pytest.fixture
def mini():
    """An empty in-memory database with the real schema, staging tables and quality objects."""
    con = duckdb.connect()
    for sql_file in ["01_schema.sql", "04_staging.sql"]:
        con.execute((REPO / "sql" / sql_file).read_text())
    con.execute("INSERT INTO batches VALUES (1, DATE '2020-01-01', 'Site_A', NULL)")
    con.execute((REPO / "sql" / "06_dq_issues.sql").read_text())
    yield con
    con.close()
