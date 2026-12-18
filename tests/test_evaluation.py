"""Full-run tests of Day 7: the genetic evaluation and the export for evaluation software."""

import re

import pandas as pd


def report_number(pipeline, row_label):
    """Read the number in the last column of a report table row that starts with `row_label`."""
    text = (pipeline / "reports" / "genetic_evaluation.md").read_text()
    match = re.search(rf"\|\s*{re.escape(row_label)}\s*\|.*?([-\d.,]+)\s*\|\s*$", text, re.MULTILINE)
    assert match, f"row '{row_label}' not found in the report"
    return float(match.group(1).replace(",", ""))


# ---------------------------------------------------------------- the simulator keeps the answer key
def test_true_breeding_values_are_stored_for_every_animal(truth):
    n = truth.execute(
        "SELECT COUNT(*) FROM true_breeding_values t JOIN animals a USING (animal_id)"
    ).fetchone()[0]
    assert n == 5000


def test_true_genetic_level_rises_with_selection(truth):
    means = [
        r[0]
        for r in truth.execute(
            """
            SELECT AVG(t.true_bv) FROM true_breeding_values t JOIN animals a USING (animal_id)
            GROUP BY a.generation ORDER BY a.generation
            """
        ).fetchall()
    ]
    assert means == sorted(means)


# ---------------------------------------------------------------- the evaluation
def test_every_animal_has_a_breeding_value_in_the_database(warehouse):
    n_animals, n_ebv, n_null = warehouse.execute(
        """
        SELECT (SELECT COUNT(*) FROM animals),
               (SELECT COUNT(*) FROM breeding_values b JOIN animals a USING (animal_id)),
               (SELECT COUNT(*) FROM breeding_values WHERE ebv_weight IS NULL OR inbreeding IS NULL)
        """
    ).fetchone()
    assert n_ebv == n_animals == 5000
    assert n_null == 0


def test_inbreeding_coefficients_are_valid(warehouse):
    low, high = warehouse.execute("SELECT MIN(inbreeding), MAX(inbreeding) FROM breeding_values").fetchone()
    assert low == 0  # founders and first generation are not inbred
    assert 0 < high <= 0.5


def test_estimated_breeding_values_agree_with_the_true_ones(warehouse, truth):
    ebv = warehouse.execute("SELECT animal_id, ebv_weight FROM breeding_values").df()
    true = truth.execute("SELECT animal_id, true_bv FROM true_breeding_values").df()
    merged = ebv.merge(true, on="animal_id")
    assert merged["ebv_weight"].corr(merged["true_bv"]) > 0.6


def test_estimated_trend_is_upwards(warehouse):
    means = [
        r[0]
        for r in warehouse.execute(
            """
            SELECT AVG(b.ebv_weight) FROM breeding_values b JOIN animals a USING (animal_id)
            GROUP BY a.generation ORDER BY a.generation
            """
        ).fetchall()
    ]
    assert means == sorted(means)


def test_estimated_heritability_is_close_to_the_simulated_one(pipeline):
    h2 = report_number(pipeline, "Heritability h2")
    assert 0.15 < h2 < 0.45  # simulated value: 0.30


def test_markers_predict_young_animals_better_than_the_pedigree_alone(pipeline):
    pedigree = report_number(pipeline, "Pedigree BLUP, own weight hidden")
    genomic = report_number(pipeline, "Genomic GBLUP, own weight hidden")
    assert genomic > pedigree
    assert genomic > 0.6


def test_pedigree_and_marker_relationships_agree(pipeline):
    text = (pipeline / "reports" / "genetic_evaluation.md").read_text()
    rows = re.findall(r"^\| (?:full sibs|unrelated)[^|]*\|[^|]*\|\s*([-\d.]+)\s*\|\s*([-\d.]+)\s*\|", text, re.MULTILINE)
    mean_g = {"unrelated": None, "full": None}
    for (mean_a, g), key in zip(rows, ["unrelated", "full"]):
        mean_g[key] = float(g)
    assert abs(mean_g["unrelated"]) < 0.05
    assert 0.35 < mean_g["full"] < 0.65


def test_report_and_figures_are_written(pipeline):
    assert (pipeline / "reports" / "genetic_evaluation.md").stat().st_size > 2000
    for figure in ["ebv_vs_true.png", "genetic_trend.png", "accuracy.png"]:
        assert (pipeline / "reports" / "genetic_evaluation_files" / figure).stat().st_size > 5000


# ---------------------------------------------------------------- files for evaluation software
def test_pedigree_file_lists_parents_before_offspring(pipeline):
    ped = pd.read_csv(pipeline / "data/export/evaluation/pedigree.txt", sep=" ", header=None,
                      names=["animal", "sire", "dam", "sex"])
    assert len(ped) == 5000
    assert ped["animal"].tolist() == list(range(1, 5001))
    assert ((ped["sire"] < ped["animal"]) & (ped["dam"] < ped["animal"])).all()
    assert set(ped["sex"]) == {1, 2}


def test_phenotype_file_matches_the_database(pipeline, warehouse):
    ph = pd.read_csv(pipeline / "data/export/evaluation/phenotypes.txt", sep=" ", header=None,
                     names=["animal", "batch", "weight"])
    n_weights = warehouse.execute(
        "SELECT COUNT(DISTINCT animal_id) FROM phenotypes WHERE trait = 'body_weight'"
    ).fetchone()[0]
    assert len(ph) == n_weights
    assert ph["weight"].between(50, 1500).all()
    assert ph["animal"].is_unique


def test_genotype_file_has_one_character_per_snp(pipeline):
    lines = (pipeline / "data/export/evaluation/genotypes.txt").read_text().splitlines()
    assert len(lines) == 990
    for line in lines:
        animal, genotype_string = line.split()
        assert len(genotype_string) == 100
        assert set(genotype_string) <= set("0125")
    assert len({len(line) for line in lines}) == 1  # fixed width, as the programs expect


def test_id_map_translates_back_to_the_database(pipeline, warehouse):
    id_map = pd.read_csv(pipeline / "data/export/evaluation/animal_id_map.csv")
    in_db = warehouse.execute("SELECT animal_id FROM animals").df()["animal_id"]
    assert set(id_map["animal_id"]) == set(in_db)


# ---------------------------------------------------------------- re-running steps
def test_promote_can_be_rerun_after_the_evaluation(pipeline, tmp_path):
    """The breeding_values table points to animals; reloading the animals must not fail because of it."""
    import shutil
    import subprocess
    import sys

    for folder in ["python", "sql"]:
        shutil.copytree(pipeline / folder, tmp_path / folder, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "data").mkdir()
    for name in ["warehouse.duckdb", "aquagen.duckdb"]:
        shutil.copy(pipeline / "data" / name, tmp_path / "data" / name)
    for script in ["promote.py", "genetic_evaluation.py"]:
        result = subprocess.run(
            [sys.executable, f"python/{script}"], cwd=tmp_path, capture_output=True, text=True
        )
        assert result.returncode == 0, f"{script} failed:\n{result.stdout}\n{result.stderr}"
