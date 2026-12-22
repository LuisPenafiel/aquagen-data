"""Tests of Day 8, "a day in the job": corrections, the inbox, the issue status and the weekly report."""

import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

import apply_corrections as ac

REPO = Path(__file__).resolve().parents[1]

DAY_STEPS = [
    "workday_deliveries.py",
    "load_inbox.py",
    "apply_corrections.py",
    "genetic_evaluation.py",
    "weekly_report.py",
]


def run_script(folder, script):
    result = subprocess.run([sys.executable, f"python/{script}"], cwd=folder, capture_output=True, text=True)
    assert result.returncode == 0, f"{script} failed:\n{result.stdout}\n{result.stderr}"
    return result.stdout


def copy_project(pipeline, destination):
    shutil.copytree(pipeline, destination, ignore=shutil.ignore_patterns("__pycache__"))
    return destination


@pytest.fixture(scope="module")
def workday(pipeline, tmp_path_factory):
    """A copy of the finished pipeline, on which the whole working day is run once."""
    folder = copy_project(pipeline, tmp_path_factory.mktemp("workday") / "project")
    for script in DAY_STEPS:
        run_script(folder, script)
    return folder


@pytest.fixture
def day_db(workday):
    con = duckdb.connect(str(workday / "data" / "warehouse.duckdb"), read_only=True)
    yield con
    con.close()


# ---------------------------------------------------------------- unit tests of the rules
@pytest.fixture
def small(mini):
    """Four animals: 1 male and 2 female founders (2020), 4 their offspring (2022), one weight record."""
    mini.execute(
        """
        INSERT INTO animals VALUES
          (1, 'M', DATE '2020-03-01', NULL, NULL, 0, 1),
          (2, 'F', DATE '2020-03-01', NULL, NULL, 0, 1),
          (3, 'M', DATE '2020-03-02', NULL, NULL, 0, 1),
          (4, 'F', DATE '2022-03-01', NULL, NULL, 1, 1)
        """
    )
    mini.execute("INSERT INTO data_load_log VALUES (1, 'x.csv', now(), 1, 'OK', NULL)")
    mini.execute(
        "INSERT INTO phenotypes VALUES (1, 4, 'body_weight', 450, 'g', DATE '2023-09-01', 1)"
    )
    return mini


def test_a_correct_sire_is_accepted(small):
    assert ac.check_animal_correction(small, "4", "sire_id", "1") is None


def test_a_sire_that_is_female_is_refused(small):
    assert ac.check_animal_correction(small, "4", "sire_id", "2") == "sire is not male"


def test_a_dam_that_is_male_is_refused(small):
    assert ac.check_animal_correction(small, "4", "dam_id", "1") == "dam is not female"


def test_a_parent_younger_than_the_animal_is_refused(small):
    assert ac.check_animal_correction(small, "1", "dam_id", "4") == "parent is not older than the animal"


def test_an_animal_cannot_be_its_own_parent(small):
    assert ac.check_animal_correction(small, "4", "dam_id", "4") == "an animal cannot be its own parent"


def test_a_parent_that_does_not_exist_is_refused(small):
    assert ac.check_animal_correction(small, "4", "sire_id", "999") == "parent is not in the animals table"


def test_text_instead_of_an_id_is_refused(small):
    assert ac.check_animal_correction(small, "4", "sire_id", "one") == "parent id is not a number"


def test_a_correction_for_an_unknown_animal_is_refused(small):
    assert ac.check_animal_correction(small, "999", "sire_id", "1") == "animal is not in the animals table"


def test_a_field_that_may_not_be_corrected_is_refused(small):
    assert "unknown field" in ac.check_animal_correction(small, "4", "sex", "M")


def test_a_birth_date_that_does_not_exist_is_refused(small):
    assert ac.check_animal_correction(small, "4", "birth_date", "2022-02-30") == "not a valid date"


def test_a_birth_date_after_a_measurement_is_refused(small):
    assert ac.check_animal_correction(small, "4", "birth_date", "2024-01-01") == (
        "a measurement is dated before this birth date"
    )


def test_a_birth_date_the_database_already_has_is_a_confirmation(small):
    assert ac.check_animal_correction(small, "4", "birth_date", "2022-03-01") == ac.SAME_VALUE


def test_a_birth_date_before_the_parents_is_refused(small):
    small.execute("UPDATE animals SET sire_id = 1 WHERE animal_id = 4")
    assert ac.check_animal_correction(small, "4", "birth_date", "2020-01-01") == (
        "a parent would not be older than the animal"
    )


def test_a_good_measurement_is_accepted(small):
    reason, parsed = ac.check_phenotype_correction(small, "1", "body_weight", "452,5", "g", "01/09/2023")
    assert reason is None
    assert parsed[1] == 452.5


@pytest.mark.parametrize(
    "args, reason",
    [
        (("1", "body_weight", "3850,0", "g", "01/09/2023"), "value outside 50-1500 g"),
        (("1", "body_weight", "0,45", "kg", "01/09/2023"), "unit must be g"),
        (("1", "body_length", "31,0", "cm", "01/13/2023"), "date is not in the format dd/mm/yyyy"),
        (("1", "body_weight", "abc", "g", "01/09/2023"), "value is not a number"),
        (("1", "body_colour", "5", "g", "01/09/2023"), "unknown trait"),
        (("99", "body_weight", "450,0", "g", "01/09/2023"), "animal is not in the animals table"),
        (("1", "body_weight", "450,0", "g", "01/09/2019"), "measured before the animal was born"),
        (("4", "body_weight", "450,0", "g", "02/09/2023"), "the animal already has a body_weight record"),
    ],
)
def test_bad_measurements_are_refused_with_a_reason(small, args, reason):
    assert ac.check_phenotype_correction(small, *args)[0] == reason


def test_issue_status_follows_the_corrections(small):
    small.execute((REPO / "sql" / "10_corrections.sql").read_text())
    small.execute(
        """
        INSERT INTO dq_issues (check_name, source_file, source_line, record_key, column_name, detail, action) VALUES
          ('unknown_parent', 'animals_hatchery.csv', 5, '4', 'sire_id', 'x', 'set_null'),
          ('unknown_parent', 'animals_hatchery.csv', 6, '4', 'dam_id', 'x', 'set_null'),
          ('sex_coding',     'animals_hatchery.csv', 7, '3', 'sex',    'x', 'fix'),
          ('missing_value',  'phenotypes_farm.csv',  8, '4|body_length', 'value', 'x', 'quarantine'),
          ('missing_value',  'phenotypes_farm.csv',  9, '4|body_weight', 'value', 'x', 'quarantine')
        """
    )
    small.execute(
        """
        INSERT INTO data_corrections (source_file, source_line, target_table, record_key, column_name, status, processed_at)
        VALUES ('h.csv', 1, 'animals', '4', 'sire_id', 'applied', now()),
               ('f.csv', 1, 'phenotypes', '4|body_length', 'value', 'applied', now()),
               ('f.csv', 2, 'phenotypes', '4|body_weight', 'value', 'rejected', now())
        """
    )
    status = dict(small.execute("SELECT source_line, status FROM v_issue_status").fetchall())
    assert status == {5: "resolved", 6: "open", 7: "automatic", 8: "resolved", 9: "open"}


# ---------------------------------------------------------------- the working day
def test_the_deliveries_have_each_sources_format(workday):
    hatchery = pd.read_csv(workday / "data/inbox/hatchery_corrections.csv")
    assert list(hatchery.columns) == ["animal_id", "field", "new_value", "note"]
    assert set(hatchery["field"]) == {"sire_id", "dam_id", "birth_date"}
    farm = (workday / "data/inbox/farm_remeasure.csv").read_text().splitlines()
    assert farm[0] == "animal_id;trait;value;unit;measured_on"
    assert "," in farm[1].split(";")[2]  # decimal comma


def test_inbox_files_are_loaded_and_logged(day_db, workday):
    loads = day_db.execute(
        "SELECT source_file, rows_loaded, status FROM data_load_log WHERE load_id > 4 ORDER BY load_id"
    ).fetchall()
    assert {(f, s) for f, _, s in loads} == {("farm_remeasure.csv", "OK"), ("hatchery_corrections.csv", "OK")}
    for file_name, rows, _ in loads:
        lines = (workday / "data/inbox" / file_name).read_text().splitlines()
        assert rows == len(lines) - 1


def test_a_file_is_never_loaded_twice(workday, tmp_path):
    folder = copy_project(workday, tmp_path / "again")
    before = duckdb.connect(str(folder / "data/warehouse.duckdb"), read_only=True)
    n_before = before.execute("SELECT COUNT(*) FROM data_load_log").fetchone()[0]
    before.close()
    output = run_script(folder, "load_inbox.py")
    after = duckdb.connect(str(folder / "data/warehouse.duckdb"), read_only=True)
    assert after.execute("SELECT COUNT(*) FROM data_load_log").fetchone()[0] == n_before
    assert after.execute("SELECT COUNT(*) FROM stg_corrections_animals").fetchone()[0] == 81
    after.close()
    assert output.count("already loaded") == 2


def test_every_correction_has_a_decision(day_db):
    staged = day_db.execute(
        "SELECT (SELECT COUNT(*) FROM stg_corrections_animals) + (SELECT COUNT(*) FROM stg_corrections_phenotypes)"
    ).fetchone()[0]
    decided = day_db.execute("SELECT COUNT(*) FROM data_corrections").fetchone()[0]
    assert staged == decided
    assert day_db.execute("SELECT COUNT(*) FROM data_corrections WHERE status = 'rejected' AND reason IS NULL").fetchone()[0] == 0


def test_the_wrong_answers_of_the_sources_are_refused(day_db):
    reasons = {
        r[0]
        for r in day_db.execute("SELECT reason FROM data_corrections WHERE status = 'rejected'").fetchall()
    }
    assert {
        "sire is not male",
        "parent is not older than the animal",
        "not a valid date",
        "value outside 50-1500 g",
        "measured before the animal was born",
        "the animal already has a body_weight record",
    } <= reasons
    n_rejected = day_db.execute("SELECT COUNT(*) FROM data_corrections WHERE status = 'rejected'").fetchone()[0]
    assert n_rejected == 7  # exactly the seven planted wrong answers


def test_accepted_parent_corrections_match_the_clean_data(day_db, workday):
    day_db.execute(f"ATTACH '{workday / 'data/aquagen.duckdb'}' AS key (READ_ONLY)")
    wrong = day_db.execute(
        """
        SELECT COUNT(*) FROM data_corrections c
        JOIN animals a ON CAST(a.animal_id AS VARCHAR) = c.record_key
        JOIN key.animals t ON t.animal_id = a.animal_id
        WHERE c.status = 'applied' AND c.column_name = 'sire_id' AND a.sire_id IS DISTINCT FROM t.sire_id
        """
    ).fetchone()[0]
    applied = day_db.execute(
        "SELECT COUNT(*) FROM data_corrections WHERE status = 'applied' AND column_name IN ('sire_id', 'dam_id')"
    ).fetchone()[0]
    day_db.execute("DETACH key")
    assert applied > 50
    assert wrong == 0


def test_the_final_tables_are_closer_to_the_clean_data_after_the_corrections(day_db, workday):
    day_db.execute(f"ATTACH '{workday / 'data/aquagen.duckdb'}' AS key (READ_ONLY)")
    sire, dam, birth = day_db.execute(
        """
        SELECT COUNT(*) FILTER (WHERE a.sire_id IS DISTINCT FROM t.sire_id),
               COUNT(*) FILTER (WHERE a.dam_id IS DISTINCT FROM t.dam_id),
               COUNT(*) FILTER (WHERE a.birth_date <> t.birth_date)
        FROM animals a JOIN key.animals t USING (animal_id)
        """
    ).fetchone()
    missing = day_db.execute(
        "SELECT COUNT(*) FROM key.phenotypes t WHERE NOT EXISTS "
        "(SELECT 1 FROM phenotypes p WHERE p.animal_id = t.animal_id AND p.trait = t.trait)"
    ).fetchone()[0]
    day_db.execute("DETACH key")
    # before the corrections: 50 sires, 20 dams, 13 birth dates and 80 measurements were wrong or missing
    assert sire <= 15 and dam <= 10 and birth == 0 and missing <= 30


def test_final_tables_still_pass_the_integrity_checks(day_db):
    import promote

    for label, sql in promote.FINAL_CHECKS:
        assert day_db.execute(sql).fetchone()[0] == 0, label


def test_every_issue_has_exactly_one_status(day_db):
    total, distinct = day_db.execute(
        "SELECT (SELECT COUNT(*) FROM dq_issues), (SELECT COUNT(DISTINCT issue_id) FROM v_issue_status)"
    ).fetchone()
    assert total == distinct == 535
    status = dict(day_db.execute("SELECT status, COUNT(*) FROM v_issue_status GROUP BY status").fetchall())
    assert sum(status.values()) == 535
    assert status["resolved"] > 100 and status["open"] > 0


def test_the_laboratory_still_owes_everything(day_db):
    lab = dict(
        day_db.execute("SELECT status, COUNT(*) FROM v_issue_status WHERE source = 'lab' GROUP BY status").fetchall()
    )
    assert lab == {"open": 260}


def test_corrections_can_be_applied_again_after_the_tables_are_rebuilt(workday, tmp_path):
    """promote.py rebuilds the final tables from raw data; apply_corrections.py must restore the same result."""
    folder = copy_project(workday, tmp_path / "rebuilt")
    run_script(folder, "promote.py")
    con = duckdb.connect(str(folder / "data/warehouse.duckdb"), read_only=True)
    assert con.execute("SELECT COUNT(*) FROM data_corrections").fetchone()[0] == 0
    con.close()
    run_script(folder, "apply_corrections.py")
    con = duckdb.connect(str(folder / "data/warehouse.duckdb"), read_only=True)
    result = dict(con.execute("SELECT status, COUNT(*) FROM data_corrections GROUP BY status").fetchall())
    con.close()
    assert result == {"applied": 134, "rejected": 7}


def test_applying_twice_does_not_repeat_anything(workday, tmp_path):
    folder = copy_project(workday, tmp_path / "twice")
    run_script(folder, "apply_corrections.py")
    con = duckdb.connect(str(folder / "data/warehouse.duckdb"), read_only=True)
    assert con.execute("SELECT COUNT(*) FROM data_corrections").fetchone()[0] == 141
    con.close()


def test_the_request_queries_run(workday):
    result = subprocess.run(
        [sys.executable, "python/run_sql.py", "sql/12_requests.sql", "--db", "warehouse"],
        cwd=workday, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "rank_in_sex" in result.stdout and "pct_genotyped" in result.stdout


def test_the_morning_checks_find_nothing_wrong(workday):
    result = subprocess.run(
        [sys.executable, "python/run_sql.py", "sql/11_morning_checks.sql", "--db", "warehouse"],
        cwd=workday, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("Empty DataFrame") == 2  # no failed load, no file loaded twice
    assert " difference" in result.stdout


def test_the_weekly_report_and_the_lists_for_the_sources(workday, day_db):
    report = (workday / "reports/weekly_report.md").read_text()
    for heading in ["Files loaded", "Data quality issues by source", "Corrections received", "Coverage by generation"]:
        assert heading in report
    for source in ["hatchery", "farm", "lab"]:
        n_open = day_db.execute("SELECT COUNT(*) FROM v_open_issues WHERE source = ?", [source]).fetchone()[0]
        listed = pd.read_csv(workday / f"data/outbox/{source}_open_issues.csv")
        assert len(listed) == n_open
    messages = (workday / "data/outbox/messages_to_sources.md").read_text()
    assert "Drafts only: nothing has been sent" in messages
    lab_part = messages.split("## Laboratory team")[1]
    assert "Thank you for the corrections" not in lab_part  # the laboratory sent nothing
