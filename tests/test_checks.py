"""Unit tests of the SQL data quality checks, each one on a handful of hand-made rows.

Every test builds a tiny staging table, runs all the checks, and looks at what was reported.
This shows exactly what each check does and does not flag.
"""

import validate


def add_animals(con, rows):
    """rows: (animal_id, sex, birth_date, sire_id, dam_id). Generation and batch are fixed."""
    for line, (animal_id, sex, birth, sire, dam) in enumerate(rows, start=2):
        values = [animal_id, sex, birth, sire, dam]
        values = [None if v is None else str(v) for v in values]
        con.execute(
            "INSERT INTO stg_animals VALUES (?, ?, ?, ?, ?, '1', '1', 1, ?)", [*values, line]
        )


def add_phenotypes(con, rows):
    """rows: (animal_id, trait, value, unit, measured_on)."""
    for line, row in enumerate(rows, start=2):
        con.execute("INSERT INTO stg_phenotypes VALUES (?, ?, ?, ?, ?, 2, ?)", [*row, line])


def add_samples(con, rows):
    """rows: (sample_id, animal_id, dna_quality)."""
    for line, (sample, animal, quality) in enumerate(rows, start=2):
        con.execute(
            "INSERT INTO stg_lab_samples VALUES (?, ?, '2022-01-01', ?, 3, ?)",
            [str(sample), str(animal), quality, line],
        )


def add_genotypes(con, rows):
    """rows: (sample_id, snp_id, genotype)."""
    for line, (sample, snp, genotype) in enumerate(rows, start=2):
        con.execute(
            "INSERT INTO stg_genotypes VALUES (?, ?, ?, 4, ?)", [str(sample), str(snp), genotype, line]
        )


def found(con, check):
    """Run all the checks from scratch and return what one of them reported: (record_key, action)."""
    con.execute("DELETE FROM dq_issues")
    validate.run_checks(con)
    return con.execute(
        "SELECT record_key, action FROM dq_issues WHERE check_name = ? ORDER BY source_line", [check]
    ).fetchall()


# ---------------------------------------------------------------- animals and pedigree
def test_sex_written_in_words_is_fixed_and_unknown_sex_is_quarantined(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None),
                       (2, "Male", "2018-01-01", None, None),
                       (3, "f", "2018-01-01", None, None),
                       (4, "X", "2018-01-01", None, None)])
    assert found(mini, "sex_coding") == [("2", "fix"), ("3", "fix")]
    assert found(mini, "invalid_sex") == [("4", "quarantine")]


def test_missing_birth_date_is_estimated_from_the_batch(mini):
    add_animals(mini, [(1, "M", None, None, None)])
    assert found(mini, "missing_birth_date") == [("1", "fix")]
    estimated = mini.execute("SELECT birth_date_used FROM v_animal_birth").fetchone()[0]
    assert str(estimated) == "2020-01-01"  # spawn date of batch 1


def test_parent_that_does_not_exist_is_reported_but_founders_are_not(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None),   # founder: no parents is fine
                       (2, "F", "2018-01-01", None, None),
                       (3, "M", "2020-01-01", 1, 2),         # real parents
                       (4, "M", "2020-01-01", 99, 2)])       # sire 99 does not exist
    assert found(mini, "unknown_parent") == [("4", "set_null")]


def test_animal_cannot_be_its_own_parent(mini):
    add_animals(mini, [(1, "M", "2018-01-01", 1, None)])
    assert found(mini, "self_parent") == [("1", "set_null")]


def test_parent_must_be_older_than_offspring(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None),
                       (2, "M", "2020-06-01", None, None),
                       (3, "F", "2018-01-01", None, None),
                       (4, "M", "2020-01-01", 1, 3),    # sire born 2 years earlier: correct
                       (5, "M", "2020-01-01", 2, 3)])   # sire born AFTER the animal
    assert found(mini, "parent_not_older") == [("5", "set_null")]


def test_sire_must_be_male_and_dam_female(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None),
                       (2, "F", "2018-01-01", None, None),
                       (3, "M", "2020-01-01", 1, 2),    # correct
                       (4, "M", "2020-01-01", 2, 1)])   # sire is a female, dam is a male
    found(mini, "wrong_sex_parent")
    columns = mini.execute(
        "SELECT record_key, column_name FROM dq_issues WHERE check_name = 'wrong_sex_parent' "
        "ORDER BY column_name"
    ).fetchall()
    assert columns == [("4", "dam_id"), ("4", "sire_id")]


# ---------------------------------------------------------------- phenotypes
def test_decimal_comma_is_not_an_error_but_a_weight_in_kg_is_a_fix(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None), (2, "M", "2018-01-01", None, None)])
    add_phenotypes(mini, [("1", "body_weight", "452,5", "g", "01/09/2019"),
                          ("2", "body_weight", "0,452", "kg", "01/09/2019")])
    assert found(mini, "unit_error") == [("2|body_weight", "fix")]
    assert found(mini, "outlier_value") == []        # 0.452 kg = 452 g is a normal weight
    assert found(mini, "non_numeric_value") == []


def test_weight_ten_times_too_large_is_an_outlier(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None), (2, "M", "2018-01-01", None, None)])
    add_phenotypes(mini, [("1", "body_weight", "4520,0", "g", "01/09/2019"),
                          ("2", "body_weight", "452,0", "g", "01/09/2019")])
    assert found(mini, "outlier_value") == [("1|body_weight", "quarantine")]


def test_repeated_measurement_is_dropped_but_the_first_copy_is_kept(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None)])
    row = ("1", "body_weight", "452,0", "g", "01/09/2019")
    add_phenotypes(mini, [row, row])
    issues = found(mini, "duplicate_row")
    assert issues == [("1|body_weight", "drop_duplicate")]
    line = mini.execute("SELECT source_line FROM dq_issues WHERE check_name = 'duplicate_row'").fetchone()[0]
    assert line == 3  # the second copy; line 2 is kept


def test_measurement_before_birth_and_unknown_animal(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None)])
    add_phenotypes(mini, [("1", "body_weight", "452,0", "g", "01/09/2019"),   # fine
                          ("1", "body_length", "30,0", "cm", "01/12/2017"),   # before birth
                          ("7", "body_weight", "452,0", "g", "01/09/2019")])  # animal 7 unknown
    assert found(mini, "date_before_birth") == [("1|body_length", "quarantine")]
    assert found(mini, "unknown_animal") == [("7|body_weight", "quarantine")]


def test_empty_value_is_quarantined(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None)])
    add_phenotypes(mini, [("1", "body_weight", None, "g", "01/09/2019")])
    assert found(mini, "missing_value") == [("1|body_weight", "quarantine")]


# ---------------------------------------------------------------- laboratory
def test_dna_quality_outside_range_is_quarantined(mini):
    add_samples(mini, [(1, 1, "1.85"), (2, 2, "0.30"), (3, 3, "12.0")])
    assert found(mini, "dna_quality_out_of_range") == [("2", "quarantine"), ("3", "quarantine")]


def test_impossible_genotype_codes_are_emptied(mini):
    add_genotypes(mini, [(1, 1, "0"), (1, 2, "1"), (1, 3, "2"), (1, 4, None),   # valid
                         (1, 5, "3"), (1, 6, "-1"), (1, 7, "NN")])               # not valid
    assert [k for k, _ in found(mini, "invalid_genotype_code")] == ["1|5", "1|6", "1|7"]


def test_opposite_homozygotes_between_parent_and_child_are_a_mendelian_error(mini):
    add_animals(mini, [(1, "M", "2018-01-01", None, None),
                       (2, "F", "2018-01-01", None, None),
                       (3, "M", "2020-01-01", 1, 2)])
    add_samples(mini, [(10, 1, "1.9"), (30, 3, "1.9")])      # sire (animal 1) and child (animal 3)
    add_genotypes(mini, [(10, 1, "0"), (30, 1, "2"),         # 0 vs 2: impossible
                         (10, 2, "0"), (30, 2, "1"),         # 0 vs 1: possible
                         (10, 3, "2"), (30, 3, "2"),         # 2 vs 2: possible
                         (10, 4, "1"), (30, 4, "2")])        # 1 vs 2: possible
    assert found(mini, "mendelian_error") == [("30|1", "set_null")]


def test_mendelian_check_ignores_parents_that_failed_the_pedigree_checks(mini):
    """A wrong pedigree link must not be reported as a genetic error."""
    add_animals(mini, [(1, "M", "2018-01-01", None, None),
                       (2, "F", "2018-01-01", None, None),
                       (4, "M", "2020-01-01", 2, None)])   # 'sire' 2 is a female: pedigree error
    add_samples(mini, [(20, 2, "1.9"), (40, 4, "1.9")])
    add_genotypes(mini, [(20, 1, "0"), (40, 1, "2")])      # looks like a conflict, but the link is wrong
    assert found(mini, "wrong_sex_parent") == [("4", "set_null")]
    assert found(mini, "mendelian_error") == []
