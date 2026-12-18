-- Exploring raw data: the first thing to do with any new file.
-- Run with: python python/run_sql.py sql/05_look_at_the_mess.sql --db warehouse

-- Query 1: what happened in each load?
SELECT load_id, source_file, rows_loaded, status
FROM data_load_log
ORDER BY load_id;

-- Query 2: how is sex written? (should only be M and F)
SELECT sex, COUNT(*) AS n
FROM stg_animals
GROUP BY sex
ORDER BY n DESC;

-- Query 3: which units appear in the phenotype file?
SELECT trait, unit, COUNT(*) AS n
FROM stg_phenotypes
GROUP BY trait, unit
ORDER BY trait, unit;

-- Query 4: weights in grams that look too big or too small
SELECT animal_id, value, unit, measured_on, _row_number
FROM stg_phenotypes
WHERE trait = 'body_weight'
  AND unit = 'g'
  AND (CAST(REPLACE(value, ',', '.') AS DOUBLE) > 1000
       OR CAST(REPLACE(value, ',', '.') AS DOUBLE) < 100)
ORDER BY CAST(REPLACE(value, ',', '.') AS DOUBLE) DESC
LIMIT 8;

-- Query 5: animal + trait pairs that appear more than once
SELECT animal_id, trait, COUNT(*) AS times_sent
FROM stg_phenotypes
GROUP BY animal_id, trait
HAVING COUNT(*) > 1
ORDER BY animal_id
LIMIT 8;

-- Query 6: which genotype codes appear? (valid: 0, 1, 2, or empty)
SELECT COALESCE(genotype, '(empty)') AS genotype, COUNT(*) AS n
FROM stg_genotypes
GROUP BY 1
ORDER BY n DESC;
