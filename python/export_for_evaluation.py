"""Day 7: export pedigree, phenotypes and genotypes as plain text files for genetic evaluation software.

Programs such as BLUPF90 read simple, space-separated text files with numeric codes and no header.
This script writes them from the clean tables, so a geneticist can run the evaluation with the
software of their choice. Files go to data/export/evaluation/ together with a README.

    pedigree.txt     animal sire dam sex          (animals numbered 1..N, parents before offspring, 0 = unknown)
    phenotypes.txt   animal batch body_weight     (one line per weighed animal, grams)
    genotypes.txt    animal genotype_string       (one character per SNP: 0, 1, 2; 5 = missing)
    animal_id_map.csv   original animal_id <-> number used in the files

Run python/promote.py first.

Usage:
    python python/export_for_evaluation.py
"""

from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
OUT_DIR = ROOT / "data" / "export" / "evaluation"

MISSING_GENOTYPE = "5"

README = """# Files for genetic evaluation

Written by `python/export_for_evaluation.py` from the clean tables. All files are plain text,
space separated, with no header line. Animals are renumbered 1..N (see `animal_id_map.csv`)
because evaluation programs need consecutive integer codes, with parents listed before offspring.

| File | Columns |
|---|---|
| `pedigree.txt` | animal, sire, dam, sex (1 = male, 2 = female). 0 = unknown parent |
| `phenotypes.txt` | animal, batch (fixed effect), body weight in grams |
| `genotypes.txt` | animal (right-aligned, same width on every line), then one character per SNP: 0, 1, 2 = copies of the alternative allele, 5 = missing call |
| `animal_id_map.csv` | `animal` (number used in these files) and `animal_id` (original id in the database) |

Each file ends with a newline and lists SNPs in `snp_id` order.
A parameter file for the chosen program (model, variance components, file layout) still has to be
written; the layout above is the one such programs normally expect.
"""


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run first: python python/promote.py")
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    animals = con.execute(
        "SELECT animal_id, sex, batch_id, sire_id, dam_id FROM animals ORDER BY animal_id"
    ).df()
    if animals.empty:
        raise SystemExit("The animals table is empty. Run first: python python/promote.py")
    weights = con.execute(
        "SELECT animal_id, value FROM phenotypes WHERE trait = 'body_weight' ORDER BY animal_id"
    ).df()
    calls = con.execute(
        """
        SELECT s.animal_id, g.snp_id, g.genotype
        FROM genotypes g JOIN lab_samples s USING (sample_id)
        ORDER BY s.animal_id, g.snp_id
        """
    ).df()
    con.close()

    number = {int(a): i + 1 for i, a in enumerate(animals["animal_id"])}
    code = lambda parent: 0 if pd.isna(parent) else number[int(parent)]  # noqa: E731

    pedigree = pd.DataFrame(
        {
            "animal": range(1, len(animals) + 1),
            "sire": [code(p) for p in animals["sire_id"]],
            "dam": [code(p) for p in animals["dam_id"]],
            "sex": animals["sex"].map({"M": 1, "F": 2}),
        }
    )
    if ((pedigree["sire"] >= pedigree["animal"]) | (pedigree["dam"] >= pedigree["animal"])).any():
        raise SystemExit("A parent comes after its offspring; the pedigree cannot be exported.")

    batch_number = {b: i + 1 for i, b in enumerate(sorted(animals["batch_id"].unique()))}
    batch_of = animals.set_index("animal_id")["batch_id"].map(batch_number)
    weights = weights.drop_duplicates("animal_id")
    phenotypes = pd.DataFrame(
        {
            "animal": weights["animal_id"].map(number),
            "batch": weights["animal_id"].map(batch_of),
            "body_weight": weights["value"].round(1),
        }
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pedigree.to_csv(OUT_DIR / "pedigree.txt", sep=" ", header=False, index=False)
    phenotypes.to_csv(OUT_DIR / "phenotypes.txt", sep=" ", header=False, index=False)

    width = len(str(len(animals)))
    all_snps = sorted(calls["snp_id"].unique())
    n_genotyped = 0
    with open(OUT_DIR / "genotypes.txt", "w") as f:
        for animal_id, group in calls.groupby("animal_id"):
            # every line must have one character per SNP, so a SNP without a row counts as missing
            row = group.set_index("snp_id")["genotype"].reindex(all_snps)
            digits = row.map(lambda g: MISSING_GENOTYPE if pd.isna(g) else str(int(g)))
            f.write(f"{number[int(animal_id)]:>{width}} {''.join(digits)}\n")
            n_genotyped += 1

    pd.DataFrame({"animal": pedigree["animal"], "animal_id": animals["animal_id"]}).to_csv(
        OUT_DIR / "animal_id_map.csv", index=False
    )
    (OUT_DIR / "README.md").write_text(README)

    print(f"Files written to {OUT_DIR.relative_to(ROOT)}/")
    print(f"  pedigree.txt    {len(pedigree):>6,} animals")
    print(f"  phenotypes.txt  {len(phenotypes):>6,} weighed animals")
    print(f"  genotypes.txt   {n_genotyped:>6,} genotyped animals, {calls['snp_id'].nunique()} SNPs each")


if __name__ == "__main__":
    main()
