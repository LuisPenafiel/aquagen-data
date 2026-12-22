# Genetic evaluation in plain words

The question a breeder asks every generation is: **which fish should be the parents of the next
one?** A fish that is heavy may be heavy because of good genes, or because it had a good tank.
Genetic evaluation separates the two.

## Words you need

| Term | Meaning |
|---|---|
| **Phenotype** | what you measure: here, body weight in grams |
| **Breeding value** | the part of a fish's weight that it passes on to its offspring, shown as grams above or below the average |
| **EBV** | *estimated* breeding value. The true value is never known in real life |
| **Heritability (h2)** | the share of the differences in weight between fish that is genetic (here 0.30 was simulated) |
| **Pedigree** | who is the sire and dam of whom |
| **Accuracy** | correlation between the estimated and the true breeding value (1 = perfect) |

## How the estimate is made

**1. Relationship between animals (`relationships.py`).** From the pedigree we build a table with
the relationship of every pair of animals (the matrix **A**): 0.5 between parent and child or between
full sibs, 0.25 between half sibs, 0 between unrelated animals. Its diagonal is 1 plus the
inbreeding of the animal. A has 25 million cells for 5,000 animals, but its inverse is almost empty
and can be written directly from the pedigree (Henderson's rules). The model uses the inverse.

**2. The animal model (`genetic_evaluation.py`).** Each weight is split into three parts:

```
weight = batch effect + breeding value of the animal + random environment
```

The batch (a generation reared at one site) is a *fixed effect*: it shifts all its fish up or down.
The breeding values are *random effects*, and they are related to each other through A: if a fish
is heavy, its parents, sibs and offspring get a slightly higher estimate too. All of this is solved
as one system of linear equations (Henderson's mixed model equations). The solution is called **BLUP**,
best linear unbiased prediction.

**3. How much is genetic (REML).** To solve the equations we need the ratio between the genetic and
the environmental variance. The script tries many values and keeps the one that makes the observed
data most likely (restricted maximum likelihood). The result is the heritability: 0.27 to 0.28 here, against
0.30 simulated.

**4. Check against the truth.** Because the data is simulated, we know the true breeding values and
can compute the accuracy. That is a luxury of simulation, and the main reason to simulate.

**5. Markers instead of the pedigree (G and GBLUP).** Two full sibs get the same pedigree estimate, but
in reality one of them inherited more good alleles from the parents than the other. SNP genotypes
show this. The genomic relationship matrix **G** (VanRaden's method) measures how many alleles two animals
share. In section 3 of the report G is compared with A: they agree on average. A big gap for a pair is the classic
sign of a **wrong parent in the pedigree**, which is why labs run this check. In section 4, **GBLUP** predicts
young fish *without their own weight*, from their genotype and the genotyped fish of earlier generations.

## What the numbers say (default simulation)

- Heritability from REML is close to the simulated one.
- Accuracy over all animals is about 0.70.
- For young fish without their own weight, markers predict better than the pedigree alone.
  This is the reason why breeding companies genotype their candidates.

Read these with care: in the simulation the 100 SNPs *are* the genes that control weight, so the
genomic prediction is as good as it can be. Real markers only tag the genes, and real accuracy is lower.

## What is simplified

- One trait, one record per animal, batch as the only fixed effect.
- The genetic variance is the same in all generations (selection reduces it a little in reality).
- Variances come from a simple REML search written for this project. Real programmes use dedicated
  software such as BLUPF90 or ASReml. `export_for_evaluation.py` writes the input files in the usual layout.
- No single-step method (which combines pedigree and genotypes in one model) and no confidence
  intervals on the estimates.

## How it is tested

`tests/test_relationships.py` checks the code on tiny examples where the answer is known: full sibs
have 0.5, a child of full sibs has inbreeding 0.25, the sparse inverse equals the ordinary matrix inverse
(also with inbreeding), and the mixed model equations give the same answer as the long formula with the full
covariance matrix. `tests/test_evaluation.py` checks the results of the full run.
