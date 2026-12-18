"""Unit tests of small pure functions."""

import numpy as np

import promote
import simulate_data
import validate


def test_parent_with_no_alternative_allele_never_passes_one_on():
    rng = np.random.default_rng(1)
    parent = np.zeros(1000, dtype=np.int8)
    assert simulate_data.transmit(parent, rng).sum() == 0


def test_parent_homozygous_for_the_alternative_allele_always_passes_it_on():
    rng = np.random.default_rng(1)
    parent = np.full(1000, 2, dtype=np.int8)
    assert simulate_data.transmit(parent, rng).sum() == 1000


def test_heterozygous_parent_passes_each_allele_about_half_the_time():
    rng = np.random.default_rng(1)
    parent = np.ones(20000, dtype=np.int8)
    share = simulate_data.transmit(parent, rng).mean()
    assert abs(share - 0.5) < 0.02


def test_markdown_table_has_header_divider_and_rows():
    import pandas as pd

    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    lines = validate.markdown_table(df).splitlines()
    assert lines[0] == "| a | b |"
    assert lines[1] == "|---|---|"
    assert lines[2] == "| 1 | x |"
    assert len(lines) == 4


def test_final_integrity_checks_are_all_defined_as_count_queries():
    assert len(promote.FINAL_CHECKS) >= 8
    for label, sql in promote.FINAL_CHECKS:
        assert label and sql.lstrip().upper().startswith("SELECT COUNT(*)")
