"""Day 3: create the "incoming" files, with realistic errors, from the clean Day 2 database.

In a real job, data arrives as files from different sources (hatchery, farm, laboratory), each
with its own format and its own mistakes. This script plays the role of those sources.

It writes four CSV files to data/incoming/ and a manifest (_injected_errors.csv) that lists
every error we planted. On Day 4 we use the manifest to check that our validations find them.

Usage:
    python python/make_incoming_files.py
"""

import argparse
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TRUTH_DB = ROOT / "data" / "aquagen.duckdb"
OUT_DIR = ROOT / "data" / "incoming"

manifest = []  # one entry per planted error


def log(file, key, error_type, detail=""):
    manifest.append(
        {"file": file, "record_key": key, "error_type": error_type, "detail": detail}
    )


class Picker:
    """Choose rows at random, never the same row twice (one planted error per row)."""

    def __init__(self, rng):
        self.rng = rng
        self.used = set()

    def pick(self, candidates, n):
        pool = [i for i in candidates if i not in self.used]
        chosen = self.rng.choice(pool, n, replace=False)
        self.used.update(chosen.tolist())
        return chosen


def iso(series):
    return pd.to_datetime(series).dt.strftime("%Y-%m-%d")


# ---- Hatchery: animals and pedigree (comma separated, ISO dates) ------------------------
def make_animals_file(rng, animals):
    name = "animals_hatchery.csv"
    df = animals.copy()
    df["birth_date"] = iso(df["birth_date"])
    for col in ["sire_id", "dam_id"]:
        df[col] = df[col].astype("Int64")
    pick = Picker(rng)
    later = df["generation"] >= 1

    # Parent that does not exist in the animal list
    for n, i in enumerate(pick.pick(df.index[later], 25)):
        df.at[i, "sire_id"] = 90000 + n
        log(name, df.at[i, "animal_id"], "unknown_parent", f"sire_id={90000 + n}")

    # Parent born AFTER the offspring (taken from the next generation)
    for i in pick.pick(df.index[df["generation"].isin([1, 2])], 20):
        g = df.at[i, "generation"]
        males = animals[(animals["generation"] == g + 1) & (animals["sex"] == "M")]
        new_sire = int(rng.choice(males["animal_id"]))
        df.at[i, "sire_id"] = new_sire
        log(name, df.at[i, "animal_id"], "parent_not_older", f"sire_id={new_sire}")

    # Dam that is registered as a male
    for i in pick.pick(df.index[later], 20):
        g = df.at[i, "generation"]
        males = animals[(animals["generation"] == g - 1) & (animals["sex"] == "M")]
        new_dam = int(rng.choice(males["animal_id"]))
        df.at[i, "dam_id"] = new_dam
        log(name, df.at[i, "animal_id"], "wrong_sex_parent", f"dam_id={new_dam} is male")

    # Animal registered as its own parent
    for i in pick.pick(df.index[later], 5):
        df.at[i, "sire_id"] = df.at[i, "animal_id"]
        log(name, df.at[i, "animal_id"], "self_parent", "sire_id equals animal_id")

    # Missing birth date
    for i in pick.pick(df.index, 15):
        df.at[i, "birth_date"] = ""
        log(name, df.at[i, "animal_id"], "missing_birth_date")

    # Sex written in different ways (a format problem, easy to fix)
    variants = {"M": ["m", "male", "Male", "MALE"], "F": ["f", "female", "Female", "FEMALE"]}
    for i in pick.pick(df.index, 40):
        old = df.at[i, "sex"]
        new = str(rng.choice(variants[old]))
        df.at[i, "sex"] = new
        log(name, df.at[i, "animal_id"], "sex_coding", f"{old} -> {new}")

    df.to_csv(OUT_DIR / name, index=False)


# ---- Farm: phenotypes (semicolon separated, decimal comma, dd/mm/yyyy dates) ------------
def make_phenotypes_file(rng, pheno, animals):
    name = "phenotypes_farm.csv"
    df = pheno.merge(animals[["animal_id", "birth_date"]], on="animal_id", how="left")
    df["measured_on"] = pd.to_datetime(df["measured_on"])
    df["birth_date"] = pd.to_datetime(df["birth_date"])
    pick = Picker(rng)
    weights = df.index[df["trait"] == "body_weight"]

    def key(i):
        return f"{df.at[i, 'animal_id']}|{df.at[i, 'trait']}"

    # Weight reported in kilograms instead of grams
    for i in pick.pick(weights, 30):
        df.at[i, "value"] = df.at[i, "value"] / 1000
        df.at[i, "unit"] = "kg"
        log(name, key(i), "unit_error", "weight in kg")

    # Typing mistake: an extra zero
    for i in pick.pick(weights, 15):
        df.at[i, "value"] = df.at[i, "value"] * 10
        log(name, key(i), "outlier_value", "value multiplied by 10")

    # Empty value
    for i in pick.pick(df.index, 25):
        df.at[i, "value"] = np.nan
        log(name, key(i), "missing_value")

    # Measured 30 days before the animal was born
    for i in pick.pick(df.index, 20):
        df.at[i, "measured_on"] = df.at[i, "birth_date"] - pd.Timedelta(days=30)
        log(name, key(i), "date_before_birth")

    # Animal id that does not exist
    for i in pick.pick(df.index, 20):
        df.at[i, "animal_id"] = df.at[i, "animal_id"] + 100000
        log(name, key(i), "unknown_animal", "animal_id + 100000")

    # Spanish-style formatting, as exported from Excel
    def fmt(v, unit):
        if pd.isna(v):
            return ""
        return (f"{v:.3f}" if unit == "kg" else f"{v:.1f}").replace(".", ",")

    out = pd.DataFrame(
        {
            "animal_id": df["animal_id"],
            "trait": df["trait"],
            "value": [fmt(v, u) for v, u in zip(df["value"], df["unit"])],
            "unit": df["unit"],
            "measured_on": df["measured_on"].dt.strftime("%d/%m/%Y"),
        }
    )

    # Rows that were sent twice
    dup_idx = pick.pick(df.index, 40)
    for i in dup_idx:
        log(name, key(i), "duplicate_row", "row appears twice")
    out = pd.concat([out, out.loc[dup_idx]], ignore_index=True)
    out = out.sample(frac=1, random_state=int(rng.integers(1_000_000))).reset_index(drop=True)

    out.to_csv(OUT_DIR / name, index=False, sep=";")


# ---- Laboratory: samples ---------------------------------------------------------------
def make_lab_samples_file(rng, lab):
    name = "lab_samples.csv"
    df = lab.copy()
    df["collected_on"] = iso(df["collected_on"])
    idx = rng.choice(df.index, 10, replace=False)
    for i, value in zip(idx, rng.choice([0.3, 0.5, 9.8, 12.0], 10)):
        df.at[i, "dna_quality"] = value
        log(name, df.at[i, "sample_id"], "dna_quality_out_of_range", f"dna_quality={value}")
    df.to_csv(OUT_DIR / name, index=False)


# ---- Laboratory: genotypes ---------------------------------------------------------------
def make_genotypes_file(rng, con):
    name = "genotypes_lab.csv"
    geno = con.execute(
        "SELECT sample_id, snp_id, genotype FROM genotypes ORDER BY sample_id, snp_id"
    ).fetchdf()
    sample_ids = np.sort(geno["sample_id"].unique())
    snp_ids = np.sort(geno["snp_id"].unique())
    pos = {s: i for i, s in enumerate(sample_ids)}
    original = geno["genotype"].astype(float).to_numpy().reshape(len(sample_ids), len(snp_ids))
    calls = original.copy()
    touched = set()

    # Mendelian errors: child homozygous for one allele, sire homozygous for the other
    pairs = con.execute(
        """
        SELECT c.sample_id AS child, s.sample_id AS sire
        FROM lab_samples c
        JOIN animals a ON a.animal_id = c.animal_id
        JOIN lab_samples s ON s.animal_id = a.sire_id
        """
    ).fetchdf()
    chosen = rng.choice(len(pairs), min(10, len(pairs)), replace=False)
    for k in chosen:
        child, sire = int(pairs.at[k, "child"]), int(pairs.at[k, "sire"])
        ci, si = pos[child], pos[sire]
        homozygous = np.where(np.isin(original[si], [0, 2]))[0]
        for j in rng.choice(homozygous, 5, replace=False):
            calls[ci, j] = 2 - original[si, j]
            touched.add((ci, j))
            log(
                name,
                f"{child}|{snp_ids[j]}",
                "mendelian_error",
                f"sire sample {sire} has {int(original[si, j])}, child set to {int(calls[ci, j])}",
            )

    text = np.array(
        ["" if np.isnan(x) else str(int(x)) for x in calls.ravel()], dtype=object
    ).reshape(calls.shape)

    # Impossible genotype codes
    free = [k for k in range(text.size) if (k // len(snp_ids), k % len(snp_ids)) not in touched]
    for k in rng.choice(free, 200, replace=False):
        value = str(rng.choice(["3", "-1", "NN"]))
        text.flat[k] = value
        log(name, f"{sample_ids[k // len(snp_ids)]}|{snp_ids[k % len(snp_ids)]}",
            "invalid_genotype_code", f"genotype={value}")

    out = pd.DataFrame(
        {
            "sample_id": np.repeat(sample_ids, len(snp_ids)),
            "snp_id": np.tile(snp_ids, len(sample_ids)),
            "genotype": text.ravel(),
        }
    )
    out.to_csv(OUT_DIR / name, index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--seed", type=int, default=2026, help="random seed (default 2026)")
    args = parser.parse_args()
    rng = np.random.default_rng(args.seed)

    if not TRUTH_DB.exists():
        raise SystemExit("Run first: python python/simulate_data.py")
    con = duckdb.connect(str(TRUTH_DB), read_only=True)
    animals = con.execute("SELECT * FROM animals").fetchdf()
    pheno = con.execute(
        "SELECT animal_id, trait, value, unit, measured_on FROM phenotypes"
    ).fetchdf()
    lab = con.execute("SELECT * FROM lab_samples").fetchdf()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_animals_file(rng, animals)
    make_phenotypes_file(rng, pheno, animals)
    make_lab_samples_file(rng, lab)
    make_genotypes_file(rng, con)
    con.close()

    errors = pd.DataFrame(manifest)
    errors.to_csv(OUT_DIR / "_injected_errors.csv", index=False)

    print(f"Files written to {OUT_DIR.relative_to(ROOT)}/")
    for f in sorted(OUT_DIR.glob("*.csv")):
        print(f"  {f.name:<26}{f.stat().st_size / 1024:>9,.0f} KB")
    print("\nPlanted errors (kept in _injected_errors.csv for Day 4):")
    summary = errors.groupby(["file", "error_type"]).size()
    for (file, error_type), n in summary.items():
        print(f"  {file:<24}{error_type:<26}{n:>4}")
    print(f"  {'TOTAL':<50}{len(errors):>4}")


if __name__ == "__main__":
    main()
