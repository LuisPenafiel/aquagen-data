"""Tests of the whole project: one full run, then checks on what every step produced."""

import csv

import pandas as pd
from openpyxl import load_workbook

# Errors planted by make_incoming_files.py: 125 in animals, 150 in phenotypes, 10 in lab samples,
# 200 invalid genotype codes and 50 Mendelian errors.
PLANTED_ERRORS = 535


# ---------------------------------------------------------------- Day 2: simulated data
def test_simulated_population_has_the_expected_size(truth):
    assert truth.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 5000
    assert truth.execute("SELECT COUNT(DISTINCT generation) FROM animals").fetchone()[0] == 4


def test_simulated_pedigree_is_consistent(truth):
    sire_not_male = truth.execute(
        "SELECT COUNT(*) FROM animals a JOIN animals p ON p.animal_id = a.sire_id WHERE p.sex <> 'M'"
    ).fetchone()[0]
    dam_not_female = truth.execute(
        "SELECT COUNT(*) FROM animals a JOIN animals p ON p.animal_id = a.dam_id WHERE p.sex <> 'F'"
    ).fetchone()[0]
    parent_not_older = truth.execute(
        "SELECT COUNT(*) FROM animals a JOIN animals p ON p.animal_id IN (a.sire_id, a.dam_id) "
        "WHERE p.birth_date >= a.birth_date"
    ).fetchone()[0]
    assert (sire_not_male, dam_not_female, parent_not_older) == (0, 0, 0)


def test_clean_genotypes_follow_mendel(truth):
    conflicts = truth.execute(
        """
        SELECT COUNT(*) FROM lab_samples c
        JOIN animals a ON a.animal_id = c.animal_id
        JOIN lab_samples p ON p.animal_id IN (a.sire_id, a.dam_id)
        JOIN genotypes gc ON gc.sample_id = c.sample_id
        JOIN genotypes gp ON gp.sample_id = p.sample_id AND gp.snp_id = gc.snp_id
        WHERE gc.genotype IN (0, 2) AND gp.genotype IN (0, 2) AND gc.genotype <> gp.genotype
        """
    ).fetchone()[0]
    assert conflicts == 0


def test_genotypes_are_only_0_1_2_or_missing(truth):
    values = {r[0] for r in truth.execute("SELECT DISTINCT genotype FROM genotypes").fetchall()}
    assert values <= {0, 1, 2, None}


def test_selection_raises_the_weight_generation_after_generation(truth):
    means = [
        r[0]
        for r in truth.execute(
            """
            SELECT AVG(p.value) FROM phenotypes p JOIN animals a USING (animal_id)
            WHERE p.trait = 'body_weight' GROUP BY a.generation ORDER BY a.generation
            """
        ).fetchall()
    ]
    assert means == sorted(means)


# ---------------------------------------------------------------- Day 3: incoming files and staging
def test_incoming_files_exist_and_have_the_source_formats(pipeline):
    incoming = pipeline / "data" / "incoming"
    for name in ["animals_hatchery.csv", "phenotypes_farm.csv", "lab_samples.csv",
                 "genotypes_lab.csv", "_injected_errors.csv"]:
        assert (incoming / name).exists(), name
    first_lines = (incoming / "phenotypes_farm.csv").read_text().splitlines()[:3]
    assert first_lines[0] == "animal_id;trait;value;unit;measured_on"   # farm: semicolon
    assert "," in first_lines[1].split(";")[2]                         # decimal comma
    assert first_lines[1].split(";")[4].count("/") == 2                # dd/mm/yyyy


def test_manifest_lists_every_planted_error(pipeline):
    manifest = pd.read_csv(pipeline / "data" / "incoming" / "_injected_errors.csv")
    assert len(manifest) == PLANTED_ERRORS
    assert manifest["error_type"].nunique() == 15


def test_staging_is_an_exact_raw_copy_of_the_files(pipeline, warehouse):
    incoming = pipeline / "data" / "incoming"
    for file_name, table, delimiter in [
        ("animals_hatchery.csv", "stg_animals", ","),
        ("phenotypes_farm.csv", "stg_phenotypes", ";"),
        ("lab_samples.csv", "stg_lab_samples", ","),
        ("genotypes_lab.csv", "stg_genotypes", ","),
    ]:
        with open(incoming / file_name, newline="") as f:
            data_rows = sum(1 for _ in csv.reader(f, delimiter=delimiter)) - 1
        staged = warehouse.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert staged == data_rows, table


def test_staging_columns_are_all_text(warehouse):
    not_text = warehouse.execute(
        """
        SELECT table_name, column_name, data_type FROM information_schema.columns
        WHERE table_name LIKE 'stg_%' AND column_name NOT LIKE '\\_%' ESCAPE '\\'
          AND data_type <> 'VARCHAR'
        """
    ).fetchall()
    assert not_text == []


def test_every_load_is_logged_as_ok(warehouse):
    log = warehouse.execute("SELECT status, rows_loaded FROM data_load_log").fetchall()
    assert len(log) == 4
    assert all(status == "OK" and rows > 0 for status, rows in log)


# ---------------------------------------------------------------- Day 4: validation and final tables
def test_every_planted_error_is_found_and_nothing_extra(pipeline, warehouse):
    planted = pd.read_csv(pipeline / "data" / "incoming" / "_injected_errors.csv", dtype=str)
    found = warehouse.execute(
        "SELECT DISTINCT check_name AS error_type, source_file AS file, record_key FROM dq_issues"
    ).fetchdf()
    key = ["file", "record_key", "error_type"]
    missed = planted.merge(found, on=key, how="left", indicator=True).query("_merge == 'left_only'")
    extra = found.merge(planted, on=key, how="left", indicator=True).query("_merge == 'left_only'")
    assert len(missed) == 0, missed.head()
    assert len(extra) == 0, extra.head()


def test_every_issue_has_a_valid_action_and_a_file_line(warehouse):
    bad = warehouse.execute(
        """
        SELECT COUNT(*) FROM dq_issues
        WHERE source_line < 2 OR action NOT IN ('fix', 'set_null', 'quarantine', 'drop_duplicate')
        """
    ).fetchone()[0]
    assert bad == 0


def test_final_tables_pass_all_integrity_checks(warehouse):
    import promote

    for label, sql in promote.FINAL_CHECKS:
        assert warehouse.execute(sql).fetchone()[0] == 0, label


def test_rows_not_loaded_are_exactly_the_quarantined_and_duplicate_rows(warehouse):
    staged = warehouse.execute("SELECT COUNT(*) FROM stg_phenotypes").fetchone()[0]
    loaded = warehouse.execute("SELECT COUNT(*) FROM phenotypes").fetchone()[0]
    removed = warehouse.execute(
        """
        SELECT COUNT(DISTINCT source_line) FROM dq_issues
        WHERE source_file = 'phenotypes_farm.csv' AND action IN ('quarantine', 'drop_duplicate')
        """
    ).fetchone()[0]
    assert staged - loaded == removed


def test_final_data_is_in_standard_form(warehouse):
    assert {r[0] for r in warehouse.execute("SELECT DISTINCT sex FROM animals").fetchall()} == {"M", "F"}
    assert {r[0] for r in warehouse.execute("SELECT DISTINCT unit FROM phenotypes").fetchall()} == {"g", "cm"}


def test_fixed_values_are_close_to_the_real_ones(warehouse, truth):
    """Weights sent in kg are converted back to grams; they match the answer key within 1 g."""
    truth_df = truth.execute("SELECT animal_id, trait, value FROM phenotypes").fetchdf()
    final = warehouse.execute("SELECT animal_id, trait, value FROM phenotypes").fetchdf()
    merged = final.merge(truth_df, on=["animal_id", "trait"], suffixes=("", "_truth"))
    assert len(merged) == len(final)                      # nothing invented
    assert (merged["value"] - merged["value_truth"]).abs().max() < 1.0


# ---------------------------------------------------------------- Day 5 and 6: exports
def test_r_export_files_exist(pipeline):
    export = pipeline / "data" / "export"
    for name in ["animals_analysis.csv", "dq_issues_summary.csv", "row_counts.csv", "load_log.csv"]:
        assert (export / name).exists(), name
    animals = pd.read_csv(export / "animals_analysis.csv")
    assert len(animals) == 5000
    assert {"body_weight_g", "fulton_k", "genotyped"} <= set(animals.columns)


def test_excel_workbook_has_the_expected_sheets_and_live_formulas(pipeline, warehouse):
    wb = load_workbook(pipeline / "reports" / "aquagen_indicators.xlsx")
    assert wb.sheetnames == ["Summary", "By generation", "Top sire families", "Data quality", "Issues detail"]
    summary = wb["Summary"]
    assert summary["B5"].value.startswith("=SUM(")                  # animals: a formula, not a number
    assert wb["By generation"]["I6"].value == "=E6-E5"              # gain between generations
    assert wb["Top sire families"]["E6"].value == "=C6-D6"
    assert len(wb["By generation"]._charts) == 1                    # the line chart
    issues = wb["Issues detail"]
    n_issues = warehouse.execute("SELECT COUNT(*) FROM dq_issues").fetchone()[0]
    assert issues.max_row == n_issues + 1                           # header + one row per issue
