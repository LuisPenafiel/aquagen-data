# Genetic evaluation

Which fish carry the best genes for growth? This report estimates the **breeding value** (EBV) of every one of the 5,000 animals in the pedigree, from 4,703 body weight records, with an *animal model* (BLUP). The data is simulated, so the true breeding values are known and the estimates can be checked. In a real programme that check is not possible.

## 1. Variance and heritability

| quantity | value |
|---|---|
| Additive genetic variance | 1,727.02 |
| Residual variance | 4,720.05 |
| Phenotypic variance (sum, after batch) | 6,447.07 |
| Heritability h2 | 0.27 |

Heritability was estimated by REML (restricted maximum likelihood), with batch (generation and site) as a fixed effect. It is the share of the weight differences between fish that parents pass on. The simulation used 0.30; the two estimates in the [R report](genetic_report.md) use simpler methods on the same data.

## 2. Breeding values and how good they are

Accuracy is the correlation between the estimated and the true breeding value. Over all animals it is **0.70**. Founders (generation 0) have the base-population level, so their mean is close to zero in both columns.

| generation | animals | mean EBV (g) | mean true BV (g) | accuracy (r) |
|---|---|---|---|---|
| 0 | 200 | -1.1 | 0.9 | 0.68 |
| 1 | 1,000 | 14.3 | 17.8 | 0.72 |
| 2 | 1,800 | 29.7 | 36.0 | 0.67 |
| 3 | 2,000 | 45.6 | 53.4 | 0.60 |

![Scatter plot of estimated against true breeding values. Points follow the diagonal line with moderate scatter.](genetic_evaluation_files/ebv_vs_true.png)

![Line chart of mean true and mean estimated breeding value by generation. Both rise steadily; the estimate rises slightly less.](genetic_evaluation_files/genetic_trend.png)

From generation 0 to 3 the true genetic level rose by 53 g and the estimate by 47 g. BLUP estimates are *shrunk* towards the mean, and the model ignores the small loss of genetic variance caused by selection, so the estimated trend tends to be a little flatter.

## 3. Pedigree against markers

For the 990 genotyped animals, the genomic relationship (G, from 100 SNPs) should agree with the pedigree relationship (A). The average G per class of pedigree relationship below follows the pedigree. Pairs with a large gap between A and G are the typical sign of a wrong parent in the pedigree, which is why labs and breeders run this check.

| pedigree relationship | pairs | mean A | mean G | sd of G |
|---|---|---|---|---|
| unrelated in the pedigree (A = 0) | 372,505 | 0.000 | -0.013 | 0.101 |
| distant (0 < A < 0.2) | 114,359 | 0.045 | 0.031 | 0.106 |
| half sibs / grandparent (0.2 to 0.4) | 2,367 | 0.255 | 0.238 | 0.104 |
| full sibs / parent-offspring (0.4 to 0.6) | 317 | 0.503 | 0.480 | 0.087 |

## 4. Predicting young fish with markers

A breeder wants to choose parents **before** the fish can be weighed. Here the weights of the 383 genotyped animals of generation 3 are hidden, and their breeding values are predicted in two ways. Pedigree BLUP only knows their ancestors and relatives; genomic BLUP (GBLUP) learns from the 540 genotyped animals of earlier generations.

| method | accuracy |
|---|---|
| Pedigree BLUP, own weight hidden | 0.31 |
| Genomic GBLUP, own weight hidden | 0.84 |
| Pedigree BLUP, own weight used | 0.57 |

![Bar chart with three accuracies: pedigree without own weight, genomic without own weight, and pedigree with own weight.](genetic_evaluation_files/accuracy.png)

Without the animal's own weight, genomic prediction reaches 0.84 and pedigree prediction 0.31. For comparison, the pedigree estimate that does use the animal's own weight reaches 0.57. **Caution:** in this simulation the 100 SNPs *are* the genes that control weight, so genomic prediction is about as good as it can get. With real markers that only tag the genes, accuracy is lower.

## 5. Best candidates of the last generation

The ten animals of generation 3 with the highest EBV. Choosing only the top animals tends to pick relatives, so the inbreeding coefficient F is shown next to the EBV.

| animal_id | sex | sire_id | dam_id | EBV (g) | inbreeding F |
|---|---|---|---|---|---|
| 4373 | F | 2890 | 2479 | 127.2 | 0.0000 |
| 4725 | M | 2039 | 2656 | 122.4 | 0.0000 |
| 4433 | F | 2566 | 2378 | 120.5 | 0.0625 |
| 3313 | M | 2890 | 2966 | 118.4 | 0.0312 |
| 3447 | F | 1997 | 2587 | 117.3 | 0.0000 |
| 3386 | F | 1691 | 2862 | 114.6 | 0.0312 |
| 3262 | M | 2129 | 2608 | 113.7 | 0.0000 |
| 3605 | M | 2999 | 2302 | 110.3 | 0.0000 |
| 4682 | M | 1461 | 2302 | 109.7 | 0.0000 |
| 3069 | M | 2173 | 2086 | 106.9 | 0.0000 |

## Inbreeding by generation

| generation | animals | mean_F | max_F | inbred |
|---|---|---|---|---|
| 0 | 200 | 0.0000 | 0.000 | 0 |
| 1 | 1,000 | 0.0000 | 0.000 | 0 |
| 2 | 1,800 | 0.0053 | 0.250 | 73 |
| 3 | 2,000 | 0.0067 | 0.156 | 340 |

## Notes and limits

- One trait (body weight), one record per animal, batch as the only fixed effect. Real evaluations add more traits, effects (age, sex) and several records per animal.
- The genetic variance is assumed to be the same in all generations. Selection reduces it a little, which is one reason why the estimated trend is flatter than the true one.
- Heritability is found by a simple one-dimensional REML search, not by a full software package. Real programmes use dedicated software (for example BLUPF90 or ASReml); see `python/export_for_evaluation.py` for files in the usual layout.
- The `breeding_values` table in the working database holds the EBVs, so they can be joined with SQL.

Generated by `python/genetic_evaluation.py`.
