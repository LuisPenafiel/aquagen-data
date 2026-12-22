-- Your free notebook. Write any query here and run it with:
--   python python/run_sql.py practice/scratch.sql --db warehouse
-- Every statement ends with a semicolon. Do not put a semicolon inside a comment.

-- 1. Look at a table
SELECT * FROM animals LIMIT 5;

-- 2. Count rows
SELECT COUNT(*) AS animals FROM animals;

-- 3. Filter
SELECT animal_id, sex, generation FROM animals WHERE generation = 3 AND sex = 'F' LIMIT 5;

-- 4. Group
SELECT generation, COUNT(*) AS n FROM animals GROUP BY generation ORDER BY generation;

-- 5. Join
SELECT b.site, COUNT(*) AS animals
FROM animals AS a JOIN batches AS b USING (batch_id)
GROUP BY b.site;

-- 6. NULL
SELECT COUNT(*) AS without_sire FROM animals WHERE sire_id IS NULL;

-- 7. Conditional count
SELECT COUNT(*) FILTER (WHERE sex = 'M') AS males, COUNT(*) FILTER (WHERE sex = 'F') AS females FROM animals;

-- 8. Text to number (raw tables are text)
SELECT value, TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE) AS as_number FROM stg_phenotypes LIMIT 3;

-- 9. Window function
SELECT animal_id, generation, value,
       RANK() OVER (PARTITION BY generation ORDER BY value DESC) AS rank_in_generation
FROM phenotypes JOIN animals USING (animal_id)
WHERE trait = 'body_weight'
QUALIFY rank_in_generation <= 2
ORDER BY generation, rank_in_generation;

-- 10. A common table expression (a named step)
WITH per_sire AS (
    SELECT sire_id, COUNT(*) AS offspring FROM animals WHERE sire_id IS NOT NULL GROUP BY sire_id
)
SELECT offspring, COUNT(*) AS sires FROM per_sire GROUP BY offspring ORDER BY offspring DESC LIMIT 5;

-- 11. Rows that have no match (anti join)
SELECT COUNT(*) AS animals_without_weight
FROM animals AS a
WHERE NOT EXISTS (SELECT 1 FROM phenotypes AS p WHERE p.animal_id = a.animal_id AND p.trait = 'body_weight');

-- 12. A view that the pipeline created
SELECT status, COUNT(*) AS issues FROM v_issue_status GROUP BY status
