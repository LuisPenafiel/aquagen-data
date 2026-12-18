"""Day 7: genetic evaluation. Which fish carry the best genes?

Takes the CLEAN data (Day 4) and estimates the breeding value (EBV) of every animal for body
weight with the standard tool of animal breeding, the "animal model" (BLUP):

    weight = batch effect + animal's breeding value + random environment

Steps:
  1. Pedigree relationship matrix A and its inverse                    (python/relationships.py)
  2. Variance components and heritability by REML                      (profile likelihood)
  3. Breeding values by solving Henderson's mixed model equations      (sparse linear algebra)
  4. Check against the TRUE breeding values (only known because the data is simulated)
  5. Pedigree versus markers, and genomic prediction (GBLUP) for young animals

Writes: reports/genetic_evaluation.md (+ 3 figures) and the table `breeding_values` in the
working database. Run python/promote.py first.

Usage:
    python python/genetic_evaluation.py
"""

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import minimize_scalar
from scipy.sparse.linalg import splu

sys.path.insert(0, str(Path(__file__).resolve().parent))
import relationships as rel  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
TRUTH = ROOT / "data" / "aquagen.duckdb"
REPORT = ROOT / "reports" / "genetic_evaluation.md"
FIGURES = ROOT / "reports" / "genetic_evaluation_files"

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#6b7280"


# ------------------------------------------------------------------------------ the model
def build_design(batch_of_record, animal_of_record, n_batches, n_animals):
    """Design matrices: X links each record to its batch, Z links it to its animal."""
    n = len(batch_of_record)
    X = sparse.csr_matrix(
        (np.ones(n), (np.arange(n), batch_of_record)), shape=(n, n_batches)
    )
    Z = sparse.csr_matrix(
        (np.ones(n), (np.arange(n), animal_of_record)), shape=(n, n_animals)
    )
    return X, Z


def solve_mme(y, X, Z, Ainv, lam):
    """Henderson's mixed model equations for a given lambda = sigma_e^2 / sigma_a^2.

        [ X'X   X'Z          ] [ b ]   [ X'y ]
        [ Z'X   Z'Z + L A^-1 ] [ u ] = [ Z'y ]            (L = lambda)

    Returns the batch effects b, the breeding values u, the residual variance, and the
    REML profile value (smaller is better) used to choose lambda.
    """
    n, r, q = len(y), X.shape[1], Z.shape[1]
    W = sparse.hstack([X, Z]).tocsc()
    penalty = sparse.block_diag([sparse.csc_matrix((r, r)), lam * Ainv])
    C = (W.T @ W + penalty).tocsc()
    rhs = W.T @ y
    lu = splu(C)
    theta = lu.solve(rhs)
    log_det_C = np.log(np.abs(lu.U.diagonal())).sum()
    sigma_e2 = (y @ y - theta @ rhs) / (n - r)
    # -2 log restricted likelihood, up to a constant (log|A| does not depend on lambda)
    reml = (n - r) * np.log(sigma_e2) - q * np.log(lam) + log_det_C
    return theta[:r], theta[r:], sigma_e2, reml


def estimate_lambda(y, X, Z, Ainv):
    """Find the lambda with the best REML value (one-dimensional search)."""
    result = minimize_scalar(
        lambda log_lam: solve_mme(y, X, Z, Ainv, np.exp(log_lam))[3],
        bounds=(np.log(0.3), np.log(20)),
        method="bounded",
        options={"xatol": 0.01},
    )
    return float(np.exp(result.x))


# ------------------------------------------------------------------------------ the data
def load_data(warehouse_path, truth_path):
    """Read the clean tables (and, if present, the answer key) into pandas."""
    con = duckdb.connect(str(warehouse_path), read_only=True)
    animals = con.execute(
        "SELECT animal_id, sex, generation, batch_id, sire_id, dam_id FROM animals ORDER BY animal_id"
    ).df()
    weights = con.execute(
        "SELECT animal_id, value AS weight FROM phenotypes WHERE trait = 'body_weight'"
    ).df()
    calls = con.execute(
        """
        SELECT s.animal_id, g.snp_id, g.genotype
        FROM genotypes g JOIN lab_samples s USING (sample_id)
        """
    ).df()
    con.close()

    truth_bv = None
    if Path(truth_path).exists():
        tcon = duckdb.connect(str(truth_path), read_only=True)
        tables = {r[0] for r in tcon.execute("SHOW TABLES").fetchall()}
        if "true_breeding_values" in tables:
            truth_bv = tcon.execute(
                "SELECT animal_id, true_bv FROM true_breeding_values"
            ).df()
        tcon.close()
    return animals, weights, calls, truth_bv


def genotype_matrix(calls):
    """One row per genotyped animal, one column per SNP (NaN = missing call)."""
    wide = calls.pivot_table(
        index="animal_id", columns="snp_id", values="genotype", aggfunc="first", dropna=False
    )
    return wide.index.to_numpy(), wide.to_numpy(dtype=float)


def correlation(a, b):
    return float(np.corrcoef(a, b)[0, 1])


# ------------------------------------------------------------------------------ the analysis
def evaluate(animals, weights, calls, truth_bv):
    """Run the whole evaluation and return every number and table needed for the report."""
    ids = animals["animal_id"].to_numpy()
    position = {int(a): i for i, a in enumerate(ids)}
    q = len(ids)
    sire, dam = rel.pedigree_positions(ids, animals["sire_id"], animals["dam_id"])
    A, F = rel.relationship_matrix(sire, dam)
    Ainv = rel.inverse_relationship_matrix(sire, dam, F)

    # Records: one body weight per animal (animals without a weight add nothing to the model)
    weights = weights[weights["animal_id"].isin(position)].drop_duplicates("animal_id")
    animal_of_record = weights["animal_id"].map(position).to_numpy()
    y = weights["weight"].to_numpy()
    batch_ids = np.sort(animals["batch_id"].unique())
    batch_index = {b: i for i, b in enumerate(batch_ids)}
    batch_of_animal = np.array([batch_index[b] for b in animals["batch_id"]])
    batch_of_record = batch_of_animal[animal_of_record]
    X, Z = build_design(batch_of_record, animal_of_record, len(batch_ids), q)

    lam = estimate_lambda(y, X, Z, Ainv)
    b, u, sigma_e2, _ = solve_mme(y, X, Z, Ainv, lam)
    sigma_a2 = sigma_e2 / lam
    out = {
        "n_animals": q,
        "n_records": len(y),
        "lambda": lam,
        "sigma_a2": sigma_a2,
        "sigma_e2": sigma_e2,
        "h2": sigma_a2 / (sigma_a2 + sigma_e2),
        "inbreeding": F,
    }

    ebv = pd.DataFrame(
        {
            "animal_id": ids,
            "generation": animals["generation"].to_numpy(),
            "sex": animals["sex"].to_numpy(),
            "batch_id": animals["batch_id"].to_numpy(),
            "ebv": u,
            "inbreeding": F,
            "has_record": np.isin(ids, weights["animal_id"]),
        }
    )
    if truth_bv is not None:
        ebv = ebv.merge(truth_bv, on="animal_id", how="left")
    out["ebv"] = ebv

    # ---- Pedigree versus markers, and genomic prediction for the youngest generation
    geno_ids, M = genotype_matrix(calls)
    G = rel.genomic_relationship_matrix(M)
    rows = np.array([position[int(a)] for a in geno_ids])
    out["n_genotyped"] = len(geno_ids)
    out["a_vs_g"] = compare_a_and_g(A[np.ix_(rows, rows)], G)

    if truth_bv is not None:
        out["genomic"] = genomic_validation(
            animals, weights, geno_ids, rows, G, y, X, Z, Ainv, lam, ebv, truth_bv, position
        )
    return out


def compare_a_and_g(A_sub, G):
    """Average genomic relationship for pairs grouped by their pedigree relationship."""
    iu = np.triu_indices(len(G), k=1)
    a, g = A_sub[iu], G[iu]
    groups = [
        ("unrelated in the pedigree (A = 0)", a < 0.01),
        ("distant (0 < A < 0.2)", (a >= 0.01) & (a < 0.2)),
        ("half sibs / grandparent (0.2 to 0.4)", (a >= 0.2) & (a < 0.4)),
        ("full sibs / parent-offspring (0.4 to 0.6)", (a >= 0.4) & (a < 0.6)),
    ]
    rows = [
        {"pedigree relationship": name, "pairs": int(mask.sum()),
         "mean A": a[mask].mean(), "mean G": g[mask].mean(), "sd of G": g[mask].std()}
        for name, mask in groups
        if mask.sum() > 0
    ]
    return pd.DataFrame(rows)


def genomic_validation(animals, weights, geno_ids, rows, G, y, X, Z, Ainv, lam, ebv, truth_bv, position):
    """Predict the youngest generation WITHOUT their own weight, in two ways.

    The test animals are the genotyped animals of the last generation. Their weights are hidden.
      * pedigree: BLUP again, but with the test weights removed
      * genomic:  GBLUP trained on the genotyped animals of earlier generations
    Both are compared with the true breeding values, together with the normal EBV (own weight used).
    """
    last = animals["generation"].max()
    gen_of_geno = animals["generation"].to_numpy()[rows]
    has_weight = np.isin(geno_ids, weights["animal_id"])
    test = (gen_of_geno == last) & has_weight
    train = (gen_of_geno < last) & has_weight
    if test.sum() < 20 or train.sum() < 20:
        return None

    # 1. pedigree BLUP without the test weights
    hidden = np.isin(weights["animal_id"].to_numpy(), geno_ids[test])
    keep = ~hidden
    b0, u0, _, _ = solve_mme(y[keep], X[keep], Z[keep], Ainv, lam)
    test_rows = rows[test]
    pedigree_pred = u0[test_rows]

    # 2. GBLUP: weights of older genotyped animals, corrected for the batch effect of model 1
    weight_of = weights.set_index("animal_id")["weight"]
    batch_index = {b: i for i, b in enumerate(np.sort(animals["batch_id"].unique()))}
    batch_effect = np.array([b0[batch_index[b]] for b in animals["batch_id"]])
    y_train = weight_of.loc[geno_ids[train]].to_numpy() - batch_effect[rows[train]]
    mu = y_train.mean()
    Gtt = G[np.ix_(train, train)] + lam * np.eye(train.sum())
    genomic_pred = G[np.ix_(test, train)] @ np.linalg.solve(Gtt, y_train - mu)

    true_bv = truth_bv.set_index("animal_id")["true_bv"].loc[geno_ids[test]].to_numpy()
    own = ebv.set_index("animal_id")["ebv"].loc[geno_ids[test]].to_numpy()
    return {
        "generation": int(last),
        "n_test": int(test.sum()),
        "n_train": int(train.sum()),
        "accuracy": pd.DataFrame(
            [
                {"method": "Pedigree BLUP, own weight hidden", "accuracy": correlation(pedigree_pred, true_bv)},
                {"method": "Genomic GBLUP, own weight hidden", "accuracy": correlation(genomic_pred, true_bv)},
                {"method": "Pedigree BLUP, own weight used", "accuracy": correlation(own, true_bv)},
            ]
        ),
    }


# ------------------------------------------------------------------------------ outputs
def save_breeding_values(ebv):
    """Store the estimates in the working database so they can be queried with SQL."""
    con = duckdb.connect(str(WAREHOUSE))
    con.execute("DROP TABLE IF EXISTS breeding_values")
    con.execute(
        """
        CREATE TABLE breeding_values (
            animal_id   INTEGER PRIMARY KEY REFERENCES animals (animal_id),
            ebv_weight  DOUBLE  NOT NULL,   -- estimated breeding value for body weight (g)
            inbreeding  DOUBLE  NOT NULL    -- inbreeding coefficient from the pedigree
        )
        """
    )
    table = ebv[["animal_id", "ebv", "inbreeding"]].rename(columns={"ebv": "ebv_weight"})
    table = table.assign(ebv_weight=table["ebv_weight"].round(3), inbreeding=table["inbreeding"].round(5))
    con.register("tmp_ebv", table)
    con.execute("INSERT INTO breeding_values SELECT animal_id, ebv_weight, inbreeding FROM tmp_ebv")
    con.close()


def make_figures(result):
    """Three simple charts. Palette and mark rules follow the dataviz skill used on Day 5."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGURES.mkdir(parents=True, exist_ok=True)
    ebv = result["ebv"]

    def tidy(ax):
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#9ca3af")
        ax.grid(True, color="#e5e7eb", linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(colors="#374151", labelsize=9)

    # 1. true versus estimated breeding value
    if "true_bv" in ebv:
        r = correlation(ebv["ebv"], ebv["true_bv"])
        fig, ax = plt.subplots(figsize=(5.2, 4.4), dpi=150)
        ax.scatter(ebv["true_bv"], ebv["ebv"], s=5, alpha=0.35, color=BLUE, linewidths=0)
        lims = [min(ebv["true_bv"].min(), ebv["ebv"].min()), max(ebv["true_bv"].max(), ebv["ebv"].max())]
        ax.plot(lims, lims, color=GREY, linewidth=1, linestyle="--")
        ax.text(0.97, 0.05, "dashed line = perfect estimate", color=GREY, fontsize=8,
                va="bottom", ha="right", transform=ax.transAxes)
        ax.set_xlabel("True breeding value (g)", fontsize=9)
        ax.set_ylabel("Estimated breeding value, EBV (g)", fontsize=9)
        ax.set_title(f"EBVs follow the true values (r = {r:.2f})", fontsize=11, loc="left", color="#111827")
        tidy(ax)
        fig.tight_layout()
        fig.savefig(FIGURES / "ebv_vs_true.png")
        plt.close(fig)

        # 2. genetic trend
        trend = ebv.groupby("generation")[["ebv", "true_bv"]].mean()
        fig, ax = plt.subplots(figsize=(5.2, 3.6), dpi=150)
        for column, color, label in [("true_bv", ORANGE, "True"), ("ebv", BLUE, "Estimated")]:
            ax.plot(trend.index, trend[column], color=color, linewidth=2, marker="o", markersize=5)
            ax.text(trend.index[-1] + 0.08, trend[column].iloc[-1], label, color="#111827",
                    fontsize=9, va="center")
        ax.set_xticks(trend.index)
        ax.set_xlim(-0.2, trend.index.max() + 0.9)
        ax.set_xlabel("Generation", fontsize=9)
        ax.set_ylabel("Mean breeding value (g)", fontsize=9)
        ax.set_title("Selection raises the genetic level every generation", fontsize=11, loc="left", color="#111827")
        tidy(ax)
        fig.tight_layout()
        fig.savefig(FIGURES / "genetic_trend.png")
        plt.close(fig)

    # 3. accuracy of the three ways to predict the youngest generation
    genomic = result.get("genomic")
    if genomic:
        acc = genomic["accuracy"]
        fig, ax = plt.subplots(figsize=(5.2, 3.4), dpi=150)
        labels = ["Pedigree\n(no own weight)", "Genomic\n(no own weight)", "Pedigree\n(own weight)"]
        colors = [BLUE, ORANGE, BLUE]
        bars = ax.bar(labels, acc["accuracy"], color=colors, width=0.5)
        for bar, value in zip(bars, acc["accuracy"]):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.02, f"{value:.2f}", ha="center", fontsize=9)
        ax.set_ylim(0, 1)
        ax.set_ylabel("Accuracy (r with true value)", fontsize=9)
        ax.set_title("Markers predict young fish better", fontsize=11, loc="left", color="#111827")
        tidy(ax)
        ax.grid(False, axis="x")
        fig.tight_layout()
        fig.savefig(FIGURES / "accuracy.png")
        plt.close(fig)


def markdown_table(df, formats=None):
    formats = formats or {}
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "|".join("---" for _ in df.columns) + "|"]
    for values in zip(*[df[c] for c in df.columns]):
        cells = []
        for c, v in zip(df.columns, values):
            if c in formats:
                cells.append(formats[c].format(v))
            elif isinstance(v, (int, np.integer)):
                cells.append(f"{v:,}")
            else:
                cells.append(str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_report(result, animals, warehouse_path):
    ebv = result["ebv"]
    has_truth = "true_bv" in ebv
    sigma_p2 = result["sigma_a2"] + result["sigma_e2"]

    variance = pd.DataFrame(
        [
            {"quantity": "Additive genetic variance", "value": result["sigma_a2"]},
            {"quantity": "Residual variance", "value": result["sigma_e2"]},
            {"quantity": "Phenotypic variance (sum, after batch)", "value": sigma_p2},
            {"quantity": "Heritability h2", "value": result["h2"]},
        ]
    )
    variance_md = markdown_table(variance, {"value": "{:,.2f}"})

    inbreeding = (
        ebv.groupby("generation")["inbreeding"]
        .agg(animals="count", mean_F="mean", max_F="max", inbred=lambda s: int((s > 0).sum()))
        .reset_index()
    )
    inbreeding_md = markdown_table(
        inbreeding, {"mean_F": "{:.4f}", "max_F": "{:.3f}", "animals": "{:,}", "inbred": "{:,}"}
    )

    lines = [
        "# Genetic evaluation",
        "",
        "Which fish carry the best genes for growth? This report estimates the **breeding value** (EBV) of "
        f"every one of the {result['n_animals']:,} animals in the pedigree, from {result['n_records']:,} body "
        "weight records, with an *animal model* (BLUP). The data is simulated, so the true breeding values "
        "are known and the estimates can be checked. In a real programme that check is not possible.",
        "",
        "## 1. Variance and heritability",
        "",
        variance_md,
        "",
        f"Heritability was estimated by REML (restricted maximum likelihood), with batch (generation and "
        f"site) as a fixed effect. It is the share of the weight differences between fish that parents pass "
        f"on. The simulation used 0.30; the two estimates in the [R report](genetic_report.md) use simpler "
        f"methods on the same data.",
        "",
    ]

    if has_truth:
        by_gen = (
            ebv.groupby("generation")
            .apply(
                lambda d: pd.Series(
                    {
                        "animals": len(d),
                        "mean EBV (g)": d["ebv"].mean(),
                        "mean true BV (g)": d["true_bv"].mean(),
                        "accuracy (r)": correlation(d["ebv"], d["true_bv"]),
                    }
                ),
                include_groups=False,
            )
            .reset_index()
        )
        overall = correlation(ebv["ebv"], ebv["true_bv"])
        gain_true = by_gen["mean true BV (g)"].iloc[-1] - by_gen["mean true BV (g)"].iloc[0]
        gain_est = by_gen["mean EBV (g)"].iloc[-1] - by_gen["mean EBV (g)"].iloc[0]
        lines += [
            "## 2. Breeding values and how good they are",
            "",
            f"Accuracy is the correlation between the estimated and the true breeding value. Over all animals "
            f"it is **{overall:.2f}**. Founders (generation 0) have the base-population level, so their mean is "
            "close to zero in both columns.",
            "",
            markdown_table(by_gen, {"mean EBV (g)": "{:.1f}", "mean true BV (g)": "{:.1f}",
                                    "accuracy (r)": "{:.2f}", "animals": "{:,.0f}", "generation": "{:.0f}"}),
            "",
            "![Scatter plot of estimated against true breeding values. Points follow the diagonal line "
            "with moderate scatter.](genetic_evaluation_files/ebv_vs_true.png)",
            "",
            "![Line chart of mean true and mean estimated breeding value by generation. Both rise steadily; "
            "the estimate rises slightly less.](genetic_evaluation_files/genetic_trend.png)",
            "",
            f"From generation 0 to {int(by_gen['generation'].max())} the true genetic level rose by "
            f"{gain_true:.0f} g and the estimate by {gain_est:.0f} g. BLUP estimates are *shrunk* towards the "
            "mean, and the model ignores the small loss of genetic variance caused by selection, so the "
            "estimated trend tends to be a little flatter.",
            "",
        ]

    a_vs_g = result["a_vs_g"]
    lines += [
        "## 3. Pedigree against markers",
        "",
        f"For the {result['n_genotyped']:,} genotyped animals, the genomic relationship (G, from 100 SNPs) "
        "should agree with the pedigree relationship (A). The average G per class of pedigree "
        "relationship below follows the pedigree. Pairs with a large gap between A and G are the typical "
        "sign of a wrong parent in the pedigree, which is why labs and breeders run this check.",
        "",
        markdown_table(a_vs_g, {"mean A": "{:.3f}", "mean G": "{:.3f}", "sd of G": "{:.3f}", "pairs": "{:,}"}),
        "",
    ]

    genomic = result.get("genomic")
    if genomic:
        acc = genomic["accuracy"]
        ped, gen, own = acc["accuracy"]
        lines += [
            "## 4. Predicting young fish with markers",
            "",
            f"A breeder wants to choose parents **before** the fish can be weighed. Here the weights of the "
            f"{genomic['n_test']:,} genotyped animals of generation {genomic['generation']} are hidden, and their "
            f"breeding values are predicted in two ways. Pedigree BLUP only knows their ancestors and relatives; "
            f"genomic BLUP (GBLUP) learns from the {genomic['n_train']:,} genotyped animals of earlier generations.",
            "",
            markdown_table(acc, {"accuracy": "{:.2f}"}),
            "",
            "![Bar chart with three accuracies: pedigree without own weight, genomic without own weight, "
            "and pedigree with own weight.](genetic_evaluation_files/accuracy.png)",
            "",
            f"Without the animal's own weight, genomic prediction reaches {gen:.2f} and pedigree prediction "
            f"{ped:.2f}. For comparison, the pedigree estimate that does use the animal's own weight reaches "
            f"{own:.2f}. **Caution:** in this simulation the 100 SNPs *are* the genes that control weight, "
            "so genomic prediction is about as good as it can get. With real markers that only tag the genes, "
            "accuracy is lower.",
            "",
        ]

    top = (
        ebv[ebv["generation"] == ebv["generation"].max()]
        .merge(animals[["animal_id", "sire_id", "dam_id"]], on="animal_id")
        .sort_values("ebv", ascending=False)
        .head(10)
    )
    top = top[["animal_id", "sex", "sire_id", "dam_id", "ebv", "inbreeding"]].rename(
        columns={"ebv": "EBV (g)", "inbreeding": "inbreeding F"}
    )
    top["sire_id"] = top["sire_id"].astype("Int64").astype(str)
    top["dam_id"] = top["dam_id"].astype("Int64").astype(str)
    lines += [
        f"## {5 if genomic else 4}. Best candidates of the last generation",
        "",
        f"The ten animals of generation {int(ebv['generation'].max())} with the highest EBV. Choosing only the "
        "top animals tends to pick relatives, so the inbreeding coefficient F is shown next to the EBV.",
        "",
        markdown_table(top, {"EBV (g)": "{:.1f}", "inbreeding F": "{:.4f}", "animal_id": "{}"}),
        "",
        "## Inbreeding by generation",
        "",
        inbreeding_md,
        "",
        "## Notes and limits",
        "",
        "- One trait (body weight), one record per animal, batch as the only fixed effect. Real evaluations "
        "add more traits, effects (age, sex) and several records per animal.",
        "- The genetic variance is assumed to be the same in all generations. Selection reduces it a little, "
        "which is one reason why the estimated trend is flatter than the true one.",
        "- Heritability is found by a simple one-dimensional REML search, not by a full software package. "
        "Real programmes use dedicated software (for example BLUPF90 or ASReml); see "
        "`python/export_for_evaluation.py` for files in the usual layout.",
        "- The `breeding_values` table in the working database holds the EBVs, so they can be joined with SQL.",
        "",
        "Generated by `python/genetic_evaluation.py`.",
        "",
    ]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines))


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run first: python python/promote.py")
    animals, weights, calls, truth_bv = load_data(WAREHOUSE, TRUTH)
    if animals.empty:
        raise SystemExit("The animals table is empty. Run first: python python/promote.py")

    print(f"Pedigree of {len(animals):,} animals, {len(weights):,} weight records, "
          f"{calls['animal_id'].nunique():,} genotyped animals")
    print("Estimating variances (REML) and breeding values...")
    result = evaluate(animals, weights, calls, truth_bv)
    print(f"  heritability h2 = {result['h2']:.3f}  (lambda = {result['lambda']:.2f})")
    ebv = result["ebv"]
    if "true_bv" in ebv:
        print(f"  accuracy (correlation with the true breeding value) = "
              f"{correlation(ebv['ebv'], ebv['true_bv']):.3f}")
    if result.get("genomic"):
        print(result["genomic"]["accuracy"].to_string(index=False, float_format="{:.2f}".format))

    save_breeding_values(ebv)
    make_figures(result)
    write_report(result, animals, WAREHOUSE)
    print(f"\nTable breeding_values written to the working database")
    print(f"Report written to {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
