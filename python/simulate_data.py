"""Day 2: simulate a gilthead sea bream breeding programme and load it into DuckDB.

Creates data/aquagen.duckdb with CLEAN data. Errors are injected on Day 3.

Usage:
    python python/simulate_data.py
    python python/simulate_data.py --seed 7
"""

import argparse
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "aquagen.duckdb"
SQL_DIR = ROOT / "sql"

# ---- Simulation settings -------------------------------------------------------------
N_SNPS = 100
N_CHROMOSOMES = 24                          # gilthead sea bream: 24 chromosome pairs
GENERATION_SIZES = [200, 1000, 1800, 2000]  # 5,000 animals in total
N_GENOTYPED = 1000                          # animals with a DNA sample
HERITABILITY = 0.3
MEAN_WEIGHT_G = 450
SD_WEIGHT_G = 80
BATCH_SD_G = 15                             # environmental difference between batches
FIRST_SPAWN = date(2018, 3, 1)
GENERATION_INTERVAL_DAYS = 730              # 2 years between generations
SITES = ["Site_A", "Site_B"]
MEASURED_AT_DAYS = 540                      # about 18 months old
MISSING_PHENOTYPE_RATE = 0.05
MISSING_GENOTYPE_RATE = 0.01


def simulate_snps(rng):
    """SNP map, allele frequencies and (hidden) effects of each SNP on weight."""
    chromosome = np.sort(rng.integers(1, N_CHROMOSOMES + 1, N_SNPS))
    position = rng.choice(np.arange(100_000, 30_000_000, 1000), N_SNPS, replace=False)
    snps = pd.DataFrame(
        {"snp_id": np.arange(1, N_SNPS + 1), "chromosome": chromosome, "position": position}
    )
    snps["position"] = snps.groupby("chromosome")["position"].transform(np.sort)
    allele_freq = rng.uniform(0.15, 0.85, N_SNPS)
    effects = rng.normal(0, 1, N_SNPS)
    return snps, allele_freq, effects


def transmit(parent_genotype, rng):
    """Mendel: a parent passes the alternative allele with probability genotype / 2."""
    return (rng.random(parent_genotype.shape) < parent_genotype / 2).astype(np.int8)


def simulate_population(rng, allele_freq, effects):
    """Simulate generation by generation. The heaviest half of each generation breeds."""
    animals, batches, weights_by_animal = [], [], {}
    all_genotypes, all_breeding_values = [], []
    next_animal_id, next_batch_id = 1, 1
    prev = None
    bv_scale = None

    for gen, size in enumerate(GENERATION_SIZES):
        ids = np.arange(next_animal_id, next_animal_id + size)
        next_animal_id += size

        if gen == 0:  # founders: random genotypes, unknown parents
            sex = np.array(["M", "F"] * (size // 2))
            sire = np.full(size, np.nan)
            dam = np.full(size, np.nan)
            geno = (rng.random((size, N_SNPS)) < allele_freq).astype(np.int8) + (
                rng.random((size, N_SNPS)) < allele_freq
            ).astype(np.int8)
        else:  # offspring of selected parents from the previous generation
            sex = rng.choice(["M", "F"], size)
            selected = prev["weight"] >= np.median(prev["weight"])
            sire_pool = np.where(selected & (prev["sex"] == "M"))[0]
            dam_pool = np.where(selected & (prev["sex"] == "F"))[0]
            sire_idx = rng.choice(sire_pool, size)
            dam_idx = rng.choice(dam_pool, size)
            sire, dam = prev["ids"][sire_idx], prev["ids"][dam_idx]
            geno = transmit(prev["geno"][sire_idx], rng) + transmit(prev["geno"][dam_idx], rng)

        # Batches: two per generation (one per site); each animal belongs to one of them
        spawn = FIRST_SPAWN + timedelta(days=gen * GENERATION_INTERVAL_DAYS)
        batch_ids = []
        for site in SITES:
            batches.append(
                {
                    "batch_id": next_batch_id,
                    "spawn_date": spawn,
                    "site": site,
                    "notes": f"Generation {gen}",
                }
            )
            batch_ids.append(next_batch_id)
            next_batch_id += 1
        animal_batch = rng.choice(batch_ids, size)
        batch_effect = {b: rng.normal(0, BATCH_SD_G) for b in batch_ids}
        birth_offset = rng.integers(0, 8, size)
        birth_date = [spawn + timedelta(days=int(d)) for d in birth_offset]

        # Weight = mean + genetic value + batch effect + random environment
        bv_raw = (geno - 2 * allele_freq) @ effects
        if bv_scale is None:  # fix the scale on the founders so genetic variance is realistic
            bv_scale = np.sqrt(HERITABILITY) * SD_WEIGHT_G / bv_raw.std()
        breeding_value = bv_raw * bv_scale
        residual = rng.normal(0, np.sqrt(1 - HERITABILITY) * SD_WEIGHT_G, size)
        weight = (
            MEAN_WEIGHT_G
            + breeding_value
            + np.array([batch_effect[b] for b in animal_batch])
            + residual
        ).clip(min=50)

        animals.append(
            pd.DataFrame(
                {
                    "animal_id": ids,
                    "sex": sex,
                    "birth_date": birth_date,
                    "sire_id": pd.array(sire, dtype="Int64"),
                    "dam_id": pd.array(dam, dtype="Int64"),
                    "generation": gen,
                    "batch_id": animal_batch,
                }
            )
        )
        all_genotypes.append(geno)
        all_breeding_values.append(breeding_value)
        weights_by_animal.update(zip(ids, weight))
        prev = {"ids": ids, "sex": sex, "geno": geno, "weight": weight}

    animals = pd.concat(animals, ignore_index=True)
    genotypes = np.vstack(all_genotypes)
    weights = np.array([weights_by_animal[i] for i in animals["animal_id"]])
    breeding_values = np.concatenate(all_breeding_values)
    return animals, pd.DataFrame(batches), genotypes, weights, breeding_values


def make_phenotypes(rng, animals, weights):
    """Weight (g) and length (cm) measured at about 18 months. Some animals are not measured."""
    measured = rng.random(len(animals)) > MISSING_PHENOTYPE_RATE
    sub = animals[measured].reset_index(drop=True)
    w = weights[measured].round(1)
    # Weight-length relationship W = a * L^3, with a little measurement noise
    length = ((w / 0.0165) ** (1 / 3) * (1 + rng.normal(0, 0.02, len(w)))).round(1)
    offset = rng.integers(-15, 16, len(sub))
    measured_on = [
        b + timedelta(days=MEASURED_AT_DAYS + int(o)) for b, o in zip(sub["birth_date"], offset)
    ]
    n = len(sub)
    rows = pd.concat(
        [
            pd.DataFrame(
                {
                    "animal_id": sub["animal_id"],
                    "trait": "body_weight",
                    "value": w,
                    "unit": "g",
                    "measured_on": measured_on,
                }
            ),
            pd.DataFrame(
                {
                    "animal_id": sub["animal_id"],
                    "trait": "body_length",
                    "value": length,
                    "unit": "cm",
                    "measured_on": measured_on,
                }
            ),
        ],
        ignore_index=True,
    )
    rows.insert(0, "phenotype_id", np.arange(1, 2 * n + 1))
    rows["load_id"] = 1
    return rows


def make_lab_samples_and_genotypes(rng, animals, genotypes):
    """DNA samples for a random subset of animals (not the founders) and their SNP calls."""
    candidates = np.where(animals["generation"].to_numpy() >= 1)[0]
    chosen = rng.choice(candidates, N_GENOTYPED, replace=False)
    sample_ids = np.arange(1, N_GENOTYPED + 1)
    lab = pd.DataFrame(
        {
            "sample_id": sample_ids,
            "animal_id": animals["animal_id"].to_numpy()[chosen],
            "collected_on": [
                d + timedelta(days=400) for d in animals["birth_date"].to_numpy()[chosen]
            ],
            "dna_quality": rng.normal(1.85, 0.08, N_GENOTYPED).clip(1.6, 2.1).round(2),
        }
    )
    calls = genotypes[chosen].astype(float).ravel()
    calls[rng.random(calls.size) < MISSING_GENOTYPE_RATE] = np.nan
    geno_long = pd.DataFrame(
        {
            "sample_id": np.repeat(sample_ids, N_SNPS),
            "snp_id": np.tile(np.arange(1, N_SNPS + 1), N_GENOTYPED),
            "genotype": pd.array(calls, dtype="Int8"),
        }
    )
    return lab, geno_long


def insert(con, table, df):
    """Insert a DataFrame into a table, matching columns by name."""
    cols = ", ".join(df.columns)
    con.register("tmp_df", df)
    con.execute(f"INSERT INTO {table} ({cols}) SELECT {cols} FROM tmp_df")
    con.unregister("tmp_df")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    args = parser.parse_args()
    rng = np.random.default_rng(args.seed)

    print("Simulating population...")
    snps, allele_freq, effects = simulate_snps(rng)
    animals, batches, genotypes, weights, breeding_values = simulate_population(
        rng, allele_freq, effects
    )
    phenotypes = make_phenotypes(rng, animals, weights)
    lab, geno_long = make_lab_samples_and_genotypes(rng, animals, genotypes)

    print(f"Creating database {DB_PATH.relative_to(ROOT)} ...")
    DB_PATH.parent.mkdir(exist_ok=True)
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))
    for sql_file in ["01_schema.sql", "02_views.sql"]:
        con.execute((SQL_DIR / sql_file).read_text())

    load_log = pd.DataFrame(
        [
            {
                "load_id": 1,
                "source_file": f"simulate_data.py (seed {args.seed})",
                "loaded_at": datetime.now(),
                "rows_loaded": len(phenotypes),
                "status": "OK",
            }
        ]
    )
    insert(con, "data_load_log", load_log)
    insert(con, "batches", batches)
    insert(con, "animals", animals)
    insert(con, "phenotypes", phenotypes)
    insert(con, "lab_samples", lab)
    insert(con, "snps", snps)
    insert(con, "genotypes", geno_long)

    # The TRUE breeding value of every animal. In real life nobody knows it; we know it only
    # because we simulated the data. Day 7 uses it to check how good the estimates are.
    con.execute(
        "CREATE TABLE true_breeding_values (animal_id INTEGER PRIMARY KEY, true_bv DOUBLE NOT NULL)"
    )
    insert(
        con,
        "true_breeding_values",
        pd.DataFrame({"animal_id": animals["animal_id"], "true_bv": breeding_values.round(3)}),
    )

    print("\nRows per table:")
    for table in [
        "data_load_log", "batches", "animals", "phenotypes", "lab_samples", "snps", "genotypes",
        "true_breeding_values",
    ]:
        n = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<15}{n:>8,}")
    con.close()
    print("\nDone. Try: python python/run_sql.py sql/03_example_queries.sql")


if __name__ == "__main__":
    main()
