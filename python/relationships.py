"""Day 7: how related are the animals? Pedigree and genomic relationship matrices.

Quantitative genetics needs to know how much of the genome two animals share. There are two ways
to measure it:

  * From the PEDIGREE (who is the sire and dam of whom): the additive relationship matrix A.
  * From the MARKERS (SNP genotypes): the genomic relationship matrix G.

Functions in this file (all small and tested in tests/test_relationships.py):

    pedigree_positions(animal_ids, sire_ids, dam_ids)   ids -> row numbers (-1 = unknown parent)
    relationship_matrix(sire, dam)                      A (dense) and the inbreeding coefficients
    inverse_relationship_matrix(sire, dam, inbreeding)  A inverse (sparse), by Henderson's rules
    genomic_relationship_matrix(genotypes)              G by VanRaden's method 1

Convention: `sire` and `dam` are integer arrays with one entry per animal, giving the ROW NUMBER
of the parent, or -1 when the parent is unknown. Parents must come before their offspring.
"""

import numpy as np
import pandas as pd
from scipy import sparse


def pedigree_positions(animal_ids, sire_ids, dam_ids):
    """Turn animal ids into row numbers. Unknown parents become -1.

    Raises ValueError if a parent is missing from the list or does not come before its offspring,
    because the recursive formulas below need parents first.
    """
    position = {int(a): i for i, a in enumerate(animal_ids)}
    if len(position) != len(animal_ids):
        raise ValueError("animal ids are not unique")

    def convert(parent_ids):
        out = np.full(len(animal_ids), -1, dtype=np.int64)
        for i, p in enumerate(parent_ids):
            if pd.isna(p):
                continue
            p = int(p)
            if p not in position:
                raise ValueError(f"animal {animal_ids[i]}: parent {p} is not in the pedigree")
            if position[p] >= i:
                raise ValueError(f"animal {animal_ids[i]}: parent {p} does not come before it")
            out[i] = position[p]
        return out

    return convert(sire_ids), convert(dam_ids)


def relationship_matrix(sire, dam):
    """Additive relationship matrix A by the tabular method (Henderson).

    A[i, j] is twice the probability that a random allele of i is identical by descent to a random
    allele of j. For two animals that are not inbred, parent and child have 0.5, full sibs 0.5,
    half sibs 0.25. The diagonal is 1 + F, where F is the inbreeding coefficient.

    Returns (A, F): the dense n x n matrix and the inbreeding coefficient of every animal.
    """
    n = len(sire)
    A = np.zeros((n, n))
    for i in range(n):
        s, d = sire[i], dam[i]
        if s >= 0 and d >= 0:
            row = 0.5 * (A[s, :i] + A[d, :i])
            diagonal = 1.0 + 0.5 * A[s, d]
        elif s >= 0:
            row = 0.5 * A[s, :i]
            diagonal = 1.0
        elif d >= 0:
            row = 0.5 * A[d, :i]
            diagonal = 1.0
        else:
            row = 0.0
            diagonal = 1.0
        A[i, :i] = row
        A[:i, i] = row
        A[i, i] = diagonal
    return A, np.diag(A) - 1.0


def inverse_relationship_matrix(sire, dam, inbreeding):
    """Inverse of A as a sparse matrix, built directly from the pedigree (Henderson's rules).

    Every animal i adds (1 / d_i) * v v' where v has +1 at i and -0.5 at each known parent, and
    d_i is the variance of its Mendelian sampling:
        both parents known   d = 0.5 - 0.25 (F_sire + F_dam)
        one parent known     d = 0.75 - 0.25 F_parent
        no parent known      d = 1
    The inverse is sparse (only animals and their parents are connected), the matrix itself is not.
    That is why mixed-model software works with the inverse.
    """
    n = len(sire)
    F = np.asarray(inbreeding)
    rows, cols, vals = [], [], []
    for i in range(n):
        s, d = sire[i], dam[i]
        if s >= 0 and d >= 0:
            var = 0.5 - 0.25 * (F[s] + F[d])
            members = [(i, 1.0), (s, -0.5), (d, -0.5)]
        elif s >= 0 or d >= 0:
            parent = s if s >= 0 else d
            var = 0.75 - 0.25 * F[parent]
            members = [(i, 1.0), (parent, -0.5)]
        else:
            var = 1.0
            members = [(i, 1.0)]
        for a, wa in members:
            for b, wb in members:
                rows.append(a)
                cols.append(b)
                vals.append(wa * wb / var)
    # coo_matrix adds up repeated (row, column) pairs when converted
    return sparse.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsc()


def genomic_relationship_matrix(genotypes, allele_freq=None):
    """Genomic relationship matrix G (VanRaden 2008, method 1).

    `genotypes` is an animals x SNPs array of 0, 1, 2 (copies of the alternative allele), with NaN
    for a missing call. Missing calls get the expected value 2p, which contributes nothing.

        Z = M - 2p            (genotypes centred on the allele frequency)
        G = Z Z' / (2 sum p (1 - p))

    With this scaling, the average diagonal of G is close to 1 and G is comparable with A.
    """
    M = np.asarray(genotypes, dtype=float)
    p = np.nanmean(M, axis=0) / 2 if allele_freq is None else np.asarray(allele_freq)
    centred = np.where(np.isnan(M), 0.0, M - 2 * p)
    scale = 2 * np.sum(p * (1 - p))
    return centred @ centred.T / scale
