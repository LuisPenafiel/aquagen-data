"""Unit tests of the relationship matrices and the mixed model (Day 7).

All of them use tiny examples whose answers are known by hand or by brute force.
"""

import numpy as np
import pandas as pd
import pytest

import genetic_evaluation as ge
import relationships as rel
import simulate_data

# A small pedigree with full sibs, a half sib and an inbred animal (row numbers; -1 = unknown):
#   0, 1 founders          2, 3 = full sibs (0 x 1)
#   4 = child of 2 x 3     5 = child of 0 and an unknown dam (half sib of 2 and 3)
SIRE = np.array([-1, -1, 0, 0, 2, 0])
DAM = np.array([-1, -1, 1, 1, 3, -1])


def random_pedigree(n, rng, n_founders=10):
    """A random pedigree where parents always come before offspring (inbreeding included)."""
    sire = np.full(n, -1)
    dam = np.full(n, -1)
    for i in range(n_founders, n):
        sire[i], dam[i] = rng.choice(i, 2, replace=False)
    return sire, dam


# ---------------------------------------------------------------- pedigree reading
def test_unknown_parents_become_minus_one():
    sire, dam = rel.pedigree_positions([10, 20, 30], [None, None, 10], [pd.NA, np.nan, 20])
    assert sire.tolist() == [-1, -1, 0]
    assert dam.tolist() == [-1, -1, 1]


def test_a_parent_after_its_child_is_rejected():
    with pytest.raises(ValueError, match="does not come before"):
        rel.pedigree_positions([1, 2], [2, None], [None, None])


def test_a_parent_missing_from_the_pedigree_is_rejected():
    with pytest.raises(ValueError, match="not in the pedigree"):
        rel.pedigree_positions([1, 2], [None, 99], [None, None])


# ---------------------------------------------------------------- A matrix
def test_known_relationships():
    A, F = rel.relationship_matrix(SIRE, DAM)
    assert A[2, 0] == pytest.approx(0.5)  # parent and child
    assert A[2, 3] == pytest.approx(0.5)  # full sibs
    assert A[5, 2] == pytest.approx(0.25)  # half sibs (same sire)
    assert A[0, 1] == 0  # unrelated founders
    assert F[4] == pytest.approx(0.25)  # child of full sibs
    assert A[4, 4] == pytest.approx(1.25)
    assert A[4, 2] == pytest.approx(0.75)  # 0.5 * (A[2,2] + A[3,2])


def test_a_is_symmetric_and_founders_are_not_inbred():
    A, F = rel.relationship_matrix(SIRE, DAM)
    assert np.allclose(A, A.T)
    assert (F[:4] == 0).all()


def test_inverse_matches_the_matrix_inverse_on_the_small_pedigree():
    A, F = rel.relationship_matrix(SIRE, DAM)
    Ainv = rel.inverse_relationship_matrix(SIRE, DAM, F)
    assert np.allclose(Ainv.toarray(), np.linalg.inv(A))


def test_inverse_matches_on_a_random_pedigree_with_inbreeding():
    sire, dam = random_pedigree(150, np.random.default_rng(3))
    A, F = rel.relationship_matrix(sire, dam)
    assert F.max() > 0  # the example really contains inbreeding
    Ainv = rel.inverse_relationship_matrix(sire, dam, F)
    assert np.allclose(Ainv.toarray(), np.linalg.inv(A), atol=1e-9)


def test_inverse_is_sparse():
    sire, dam = random_pedigree(300, np.random.default_rng(4))
    _, F = rel.relationship_matrix(sire, dam)
    Ainv = rel.inverse_relationship_matrix(sire, dam, F)
    assert Ainv.nnz < 0.1 * 300 * 300


# ---------------------------------------------------------------- G matrix
def simulate_markers(n, m, rng, p=None):
    """Random 0/1/2 genotypes in Hardy-Weinberg proportions (same allele frequencies if p is given)."""
    if p is None:
        p = rng.uniform(0.2, 0.8, m)
    return (rng.random((n, m)) < p).astype(float) + (rng.random((n, m)) < p).astype(float)


def test_g_for_unrelated_animals_has_diagonal_near_one_and_offdiagonal_near_zero():
    G = rel.genomic_relationship_matrix(simulate_markers(300, 2000, np.random.default_rng(1)))
    off_diagonal = (G.sum() - np.trace(G)) / (G.size - len(G))
    assert np.diag(G).mean() == pytest.approx(1.0, abs=0.05)
    assert off_diagonal == pytest.approx(0.0, abs=0.01)
    assert np.allclose(G, G.T)


def test_g_of_parent_and_offspring_is_about_one_half():
    rng = np.random.default_rng(2)
    p = rng.uniform(0.2, 0.8, 3000)
    parents = simulate_markers(300, 3000, rng, p)
    # each child gets one allele from the parent and one from an unrelated animal
    others = simulate_markers(300, 3000, rng, p)
    children = simulate_data.transmit(parents, rng) + simulate_data.transmit(others, rng)
    G = rel.genomic_relationship_matrix(np.vstack([parents, children]))
    pairs = [G[i, 300 + i] for i in range(300)]
    assert np.mean(pairs) == pytest.approx(0.5, abs=0.05)


def test_a_missing_call_counts_as_the_expected_value():
    M = simulate_markers(20, 50, np.random.default_rng(5))
    p = M.mean(axis=0) / 2
    with_gap = M.copy()
    with_gap[3, 7] = np.nan
    filled = M.copy()
    filled[3, 7] = 2 * p[7]
    assert np.allclose(
        rel.genomic_relationship_matrix(with_gap, allele_freq=p),
        rel.genomic_relationship_matrix(filled, allele_freq=p),
    )


# ---------------------------------------------------------------- the mixed model
@pytest.fixture
def small_model():
    """40 animals, 2 batches, a simulated weight for 35 of them, and brute-force helpers."""
    rng = np.random.default_rng(11)
    n = 40
    sire, dam = random_pedigree(n, rng, n_founders=8)
    A, F = rel.relationship_matrix(sire, dam)
    Ainv = rel.inverse_relationship_matrix(sire, dam, F)
    batch = rng.integers(0, 2, n)
    true_u = np.linalg.cholesky(A + 1e-9 * np.eye(n)) @ rng.normal(0, 5, n)
    weight = 100 + 10 * batch + true_u + rng.normal(0, 10, n)
    recorded = np.sort(rng.choice(n, 35, replace=False))
    y = weight[recorded]
    X, Z = ge.build_design(batch[recorded], recorded, 2, n)
    return {"A": A, "Ainv": Ainv, "X": X, "Z": Z, "y": y, "n": n, "Xd": X.toarray(), "Zd": Z.toarray()}


def brute_force(m, lam):
    """The same model written the long way, with the full covariance matrix V."""
    V0 = m["Zd"] @ m["A"] @ m["Zd"].T / lam + np.eye(len(m["y"]))
    V0inv = np.linalg.inv(V0)
    XtVX = m["Xd"].T @ V0inv @ m["Xd"]
    b = np.linalg.solve(XtVX, m["Xd"].T @ V0inv @ m["y"])
    resid = m["y"] - m["Xd"] @ b
    u = m["A"] @ m["Zd"].T @ V0inv @ resid / lam
    r = m["Xd"].shape[1]
    sigma_e2 = resid @ V0inv @ resid / (len(m["y"]) - r)
    reml = (
        (len(m["y"]) - r) * np.log(sigma_e2)
        + np.linalg.slogdet(V0)[1]
        + np.linalg.slogdet(XtVX)[1]
    )
    return b, u, sigma_e2, reml


def test_mixed_model_equations_give_the_same_answer_as_the_long_formula(small_model):
    m = small_model
    b, u, sigma_e2, _ = ge.solve_mme(m["y"], m["X"], m["Z"], m["Ainv"], lam=2.5)
    b_ref, u_ref, sigma_e2_ref, _ = brute_force(m, 2.5)
    assert np.allclose(b, b_ref)
    assert np.allclose(u, u_ref)
    assert sigma_e2 == pytest.approx(sigma_e2_ref)


def test_reml_value_differs_between_lambdas_exactly_as_in_the_long_formula(small_model):
    m = small_model
    mine = [ge.solve_mme(m["y"], m["X"], m["Z"], m["Ainv"], lam)[3] for lam in (1.0, 3.0)]
    reference = [brute_force(m, lam)[3] for lam in (1.0, 3.0)]
    assert mine[0] - mine[1] == pytest.approx(reference[0] - reference[1])


def test_animals_without_a_record_still_get_a_breeding_value_from_relatives(small_model):
    m = small_model
    _, u, _, _ = ge.solve_mme(m["y"], m["X"], m["Z"], m["Ainv"], lam=2.5)
    assert len(u) == m["n"]
    assert np.abs(u).min() > 0  # every animal, with or without record, gets an estimate


def test_estimated_lambda_is_within_the_search_range(small_model):
    m = small_model
    lam = ge.estimate_lambda(m["y"], m["X"], m["Z"], m["Ainv"])
    assert 0.3 <= lam <= 20
