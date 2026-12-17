-- Query 1: animals per generation and sex
SELECT generation, sex, COUNT(*) AS n_animals
FROM animals
GROUP BY generation, sex
ORDER BY generation, sex;

-- Query 2: average weight per generation (the programme should show genetic progress)
SELECT
    generation,
    COUNT(body_weight_g)           AS n_measured,
    ROUND(AVG(body_weight_g), 1)   AS mean_weight_g,
    ROUND(AVG(body_length_cm), 1)  AS mean_length_cm
FROM v_phenotypes_wide
GROUP BY generation
ORDER BY generation;

-- Query 3: the 5 sires with the most offspring
SELECT sire_id, COUNT(*) AS n_offspring
FROM animals
WHERE sire_id IS NOT NULL
GROUP BY sire_id
ORDER BY n_offspring DESC
LIMIT 5;

-- Query 4: percentage of missing genotype calls
SELECT
    COUNT(*)                                                  AS n_calls,
    ROUND(100.0 * COUNT(*) FILTER (WHERE genotype IS NULL) / COUNT(*), 2) AS pct_missing
FROM genotypes;
