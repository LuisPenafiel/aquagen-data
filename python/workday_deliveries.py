"""Day 8, 08:30: the files that arrive on the day (simulation).

In the project's first week the pipeline found problems and a technician sent lists back to the
hatchery, the farm and the laboratory. Today they answer. This script creates their answers in
data/inbox/ so that the working day can start:

    hatchery_corrections.csv   the correct parent or birth date for animals that had an error
    farm_remeasure.csv         the weights and lengths of rows that were quarantined

The answers come from the clean answer key (data/aquagen.duckdb), but, like in real life,
they are not perfect: some questions are not answered, and a few answers are themselves wrong.

Run python/validate.py and python/promote.py first.

Usage:
    python python/workday_deliveries.py
    python python/workday_deliveries.py --seed 5     another set of answers (used by the practice days)
"""

import argparse

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
TRUTH = ROOT / "data" / "aquagen.duckdb"
INBOX = ROOT / "data" / "inbox"

SEED = 2027
HATCHERY_ANSWER_RATE = 0.9   # share of the questions the hatchery can answer
FARM_ANSWER_RATE = 0.93      # share of the re-measurements the farm can find

PARENT_ERRORS = ["unknown_parent", "parent_not_older", "self_parent", "wrong_sex_parent"]
WEIGHT_LENGTH_ERRORS = ["outlier_value", "missing_value", "date_before_birth"]


def hatchery_corrections(wh, truth, rng):
    """Correct parents and confirmed birth dates, from the issues the pipeline reported."""
    issues = wh.execute(
        "SELECT check_name, record_key, column_name FROM dq_issues WHERE source_file = 'animals_hatchery.csv'"
    ).df()
    animals = truth.execute(
        "SELECT animal_id, sex, birth_date, sire_id, dam_id, generation FROM animals"
    ).df().set_index("animal_id")

    rows = []
    parents = issues[issues["check_name"].isin(PARENT_ERRORS)]
    answered = parents.sample(frac=HATCHERY_ANSWER_RATE, random_state=int(rng.integers(1_000_000)))
    for issue in answered.itertuples():
        true_parent = animals.loc[int(issue.record_key), issue.column_name]
        if pd.isna(true_parent):
            continue
        rows.append((issue.record_key, issue.column_name, int(true_parent), "checked in the hatchery records"))
    for issue in issues[issues["check_name"] == "missing_birth_date"].itertuples():
        date = animals.loc[int(issue.record_key), "birth_date"]
        rows.append((issue.record_key, "birth_date", pd.Timestamp(date).strftime("%Y-%m-%d"), "date from the spawning log"))

    # Three answers that are wrong, as happens in real life. The pipeline must refuse them.
    used = {int(r[0]) for r in rows}
    young = animals[(animals["generation"] == 3) & (~animals.index.isin(used))].index.to_numpy()
    first_gen = animals[(animals["generation"] == 1) & (~animals.index.isin(used))].index.to_numpy()
    old_females = animals[(animals["generation"] == 0) & (animals["sex"] == "F")].index.to_numpy()
    late_females = animals[(animals["generation"] == 3) & (animals["sex"] == "F")].index.to_numpy()
    rows.append((int(rng.choice(young)), "sire_id", int(rng.choice(old_females)), "typed from memory"))
    rows.append((int(rng.choice(first_gen)), "dam_id", int(rng.choice(late_females)), "typed from memory"))
    rows.append((int(rng.choice(young[young != rows[-2][0]])), "birth_date", "2021-02-30", "typed from memory"))

    out = pd.DataFrame(rows, columns=["animal_id", "field", "new_value", "note"])
    return out.sample(frac=1, random_state=int(rng.integers(1_000_000))).reset_index(drop=True)


def farm_remeasure(wh, truth, rng):
    """New measurements for quarantined rows, in the farm's own format (decimal comma, dd/mm/yyyy)."""
    issues = wh.execute(
        """
        SELECT record_key FROM dq_issues
        WHERE source_file = 'phenotypes_farm.csv' AND check_name IN ('outlier_value', 'missing_value', 'date_before_birth')
        """
    ).df()
    keys = issues["record_key"].str.split("|", expand=True)
    keys.columns = ["animal_id", "trait"]
    keys["animal_id"] = keys["animal_id"].astype(int)
    keys = keys.sample(frac=FARM_ANSWER_RATE, random_state=int(rng.integers(1_000_000)))

    truth_rows = truth.execute("SELECT animal_id, trait, value, unit, measured_on FROM phenotypes").df()
    rows = keys.merge(truth_rows, on=["animal_id", "trait"], how="inner")

    # Four answers that must be refused: two measurements that are already in the database
    # (sent twice), one impossible weight, one measurement dated before the animal was born.
    existing = wh.execute(
        "SELECT animal_id, trait, value, unit, measured_on FROM phenotypes WHERE trait = 'body_weight' LIMIT 500"
    ).df()
    twice = existing.sample(2, random_state=int(rng.integers(1_000_000)))
    impossible = existing.sample(1, random_state=int(rng.integers(1_000_000))).assign(value=3850.0)
    born = wh.execute("SELECT animal_id, birth_date FROM animals").df().set_index("animal_id")
    early_row = existing.sample(1, random_state=int(rng.integers(1_000_000))).copy()
    early_row["measured_on"] = born.loc[early_row["animal_id"].iloc[0], "birth_date"] - pd.Timedelta(days=20)
    early_row["value"] = early_row["value"] + 1.0  # not an exact repeat, only the date is wrong

    rows = pd.concat([rows, twice, impossible, early_row], ignore_index=True)
    rows = rows.sample(frac=1, random_state=int(rng.integers(1_000_000))).reset_index(drop=True)
    return pd.DataFrame(
        {
            "animal_id": rows["animal_id"],
            "trait": rows["trait"],
            "value": [f"{v:.1f}".replace(".", ",") for v in rows["value"]],
            "unit": rows["unit"],
            "measured_on": pd.to_datetime(rows["measured_on"]).dt.strftime("%d/%m/%Y"),
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--seed", type=int, default=SEED, help=f"random seed (default {SEED})")
    args = parser.parse_args()
    for path in (WAREHOUSE, TRUTH):
        if not path.exists():
            raise SystemExit("Run the pipeline first: make pipeline")
    wh = duckdb.connect(str(WAREHOUSE), read_only=True)
    if "dq_issues" not in [r[0] for r in wh.execute("SHOW TABLES").fetchall()]:
        raise SystemExit("Run first: python python/validate.py and python python/promote.py")
    truth = duckdb.connect(str(TRUTH), read_only=True)
    rng = np.random.default_rng(args.seed)

    INBOX.mkdir(parents=True, exist_ok=True)
    hatchery = hatchery_corrections(wh, truth, rng)
    farm = farm_remeasure(wh, truth, rng)
    hatchery.to_csv(INBOX / "hatchery_corrections.csv", index=False)
    farm.to_csv(INBOX / "farm_remeasure.csv", index=False, sep=";")
    wh.close()
    truth.close()

    print(f"08:30  New files in {INBOX.relative_to(ROOT)}/\n")
    print(f"  hatchery_corrections.csv   {len(hatchery):>4} corrections (comma separated)")
    print(f"  farm_remeasure.csv         {len(farm):>4} measurements (semicolon, decimal comma)")
    print("\nNext: python python/load_inbox.py")


if __name__ == "__main__":
    main()
