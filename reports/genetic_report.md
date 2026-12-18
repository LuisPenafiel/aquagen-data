Breeding programme report
================

All data in this report is **simulated**. It comes from the cleaned
tables of the working database, after the data quality step (see
`data_quality_report.md`).

## 1. Key indicators

| Indicator                             |         Value |
|:--------------------------------------|--------------:|
| Animals in the database               |         5,000 |
| Generations                           |             4 |
| Animals with a weight record          | 4,703 (94.1%) |
| Animals with a DNA sample (genotyped) |   990 (19.8%) |
| Mean weight, generation 3 (g)         |           514 |
| Weight gain per generation (g)        |          26.7 |

## 2. Genetic trend

Every generation, the heavier half of the fish become parents of the
next one. Because weight is partly inherited, the average weight rises
from one generation to the next.

<img src="genetic_report_files/figure-gfm/trend-1.png" alt="Line chart of mean body weight by generation, rising from the first to the last generation."  />

| Generation | Animals | Measured | Mean weight (g) | SD weight (g) | Mean length (cm) | Condition factor K |
|-----------:|--------:|---------:|----------------:|--------------:|-----------------:|-------------------:|
|          0 |     200 |      183 |           434.0 |          81.4 |             29.6 |               1.66 |
|          1 |    1000 |      949 |           472.4 |          80.1 |             30.5 |               1.66 |
|          2 |    1800 |     1692 |           493.8 |          80.7 |             30.9 |               1.65 |
|          3 |    2000 |     1879 |           514.3 |          78.3 |             31.4 |               1.65 |

The condition factor K = 100 × weight / length³ describes how heavy a
fish is for its length. It stays almost constant, so the weight gain
comes from larger fish and not from fatter ones.

<img src="genetic_report_files/figure-gfm/distribution-1.png" alt="Boxplots of body weight for each generation, moving up generation after generation."  />

## 3. Environment: site and batch

Each generation is spawned in two batches, one per site. Differences
between sites are environmental (tanks, temperature, feeding), not
genetic. They add noise to every comparison. In this data the gap is of
the order of 10 to 15 g and does not always favour the same site.

<img src="genetic_report_files/figure-gfm/site-1.png" alt="Mean body weight of each site in each generation, with confidence intervals. The gap between sites changes sign from one generation to the next."  />

## 4. Growth by family

A paternal family is formed by all the offspring of one sire. The chart
compares the families of generation 1, the offspring of the founders,
that have at least 10 weighed offspring. In later generations many more
sires are used, so each family is too small to compare.

<img src="genetic_report_files/figure-gfm/families-1.png" alt="Dot plot of the mean weight of each sire's offspring, ranked, with confidence intervals and a line at the generation mean."  />

The five sires with the heaviest offspring:

| Sire id | Weighed offspring | Mean weight (g) | Difference from generation mean (g) |
|--------:|------------------:|----------------:|------------------------------------:|
|     115 |                13 |           545.4 |                                73.1 |
|     135 |                26 |           540.9 |                                68.5 |
|      83 |                14 |           526.8 |                                54.4 |
|     191 |                12 |           500.3 |                                28.0 |
|       1 |                20 |           500.2 |                                27.8 |

Family means differ because of genetics, but also because of chance and
batch. Ranking families by raw averages is a first look. A proper
genetic evaluation uses a model that takes the whole pedigree and the
environment into account (see the notes at the end).

## 5. Heritability

Heritability (h²) is the share of the differences in weight that is
passed on from parents to offspring. It decides how fast selection can
improve the population. Two classic estimates:

1.  **Parent-offspring regression.** The slope of the offspring weight
    on the average weight of its two parents equals h². Weights are
    expressed as differences from their generation mean.
2.  **Sire family variance.** Offspring of the same sire are half-sibs.
    The variation between sires (only sires with at least 5 weighed
    offspring), from a one-way ANOVA, gives h² = 4 σ²sire / (σ²sire +
    σ²within).

<img src="genetic_report_files/figure-gfm/heritability-plot-1.png" alt="Scatter plot of offspring weight against the average weight of the parents, both as differences from the generation mean, with an upward regression line."  />

| Method                       |             h2 | Based on                                      |
|:-----------------------------|---------------:|:----------------------------------------------|
| Parent-offspring regression  | 0.23 (SE 0.04) | 3,934 offspring, generations 1-3              |
| Sire family variance         |           0.29 | 3,660 offspring of 448 sires, generations 1-3 |
| Value used in the simulation |           0.30 | founder population                            |

The simulation used h² = 0.30 in the founder population. The estimates
are not identical to it or to each other, because every estimate has a
sampling error (for the regression it is shown in brackets), and because
selection slowly reduces the genetic variation of the population while
the site differences add variation that is counted as non-genetic.

## 6. Data quality

How much of what arrived could be used, and what had to be fixed.

| Table       | Received | Loaded | Not loaded | Loaded (%) |
|:------------|---------:|-------:|-----------:|-----------:|
| animals     |     5000 |   5000 |          0 |      100.0 |
| phenotypes  |     9552 |   9432 |        120 |       98.7 |
| lab_samples |     1000 |    990 |         10 |       99.0 |
| genotypes   |   100000 |  99000 |       1000 |       99.0 |

<img src="genetic_report_files/figure-gfm/dq-plot-1.png" alt="Horizontal bar chart of the number of problems found by each check, coloured by what the pipeline does with them."  />

| Load | File                 |   Rows | Status |
|-----:|:---------------------|-------:|:-------|
|    1 | animals_hatchery.csv |   5000 | OK     |
|    2 | phenotypes_farm.csv  |   9552 | OK     |
|    3 | lab_samples.csv      |   1000 | OK     |
|    4 | genotypes_lab.csv    | 100000 | OK     |

## Notes and limits

-   The data is simulated. The simulation uses 100 SNP markers and a
    quantitative trait (weight) with h² = 0.30.
-   Weight and length are measured at about 18 months of age. Fish that
    were not measured, or whose records were quarantined, are not part
    of the weight statistics.
-   The two heritability estimates are simple and transparent. A real
    genetic evaluation fits an *animal model* (BLUP) that uses the whole
    pedigree, or the genotypes, to estimate a breeding value for each
    fish and accounts for site and batch at the same time.
