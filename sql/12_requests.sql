-- Day 8: the requests of the day, answered with SQL. Run with:
--   python python/run_sql.py sql/12_requests.sql --db warehouse
-- (run python/genetic_evaluation.py first, request 1 needs the breeding values)

-- Request 1 (08:45, breeding manager)
-- "Give me the 5 best males and the 5 best females of the last generation by breeding value,
--  with inbreeding below 0.05, so we can choose the broodstock."
SELECT * FROM (
    SELECT a.animal_id, a.sex, a.sire_id, a.dam_id,
           ROUND(b.ebv_weight, 1) AS ebv_g, b.inbreeding,
           ROW_NUMBER() OVER (PARTITION BY a.sex ORDER BY b.ebv_weight DESC) AS rank_in_sex
    FROM animals AS a
    JOIN breeding_values AS b USING (animal_id)
    WHERE a.generation = (SELECT MAX(generation) FROM animals)
      AND b.inbreeding < 0.05
)
WHERE rank_in_sex <= 5
ORDER BY sex, rank_in_sex;

-- Request 2 (10:15, laboratory manager)
-- "How many animals are genotyped in each generation, and what share is that?"
SELECT a.generation,
       COUNT(*) AS animals,
       COUNT(DISTINCT s.animal_id) AS genotyped,
       ROUND(100.0 * COUNT(DISTINCT s.animal_id) / COUNT(*), 1) AS pct_genotyped
FROM animals AS a
LEFT JOIN lab_samples AS s USING (animal_id)
GROUP BY a.generation
ORDER BY a.generation;

-- Request 3 (11:30, farm manager)
-- "Mean weight of each site in each generation, and the difference between the two sites."
SELECT a.generation,
       ROUND(AVG(p.value) FILTER (WHERE b.site = 'Site_A'), 1) AS site_a_g,
       ROUND(AVG(p.value) FILTER (WHERE b.site = 'Site_B'), 1) AS site_b_g,
       ROUND(AVG(p.value) FILTER (WHERE b.site = 'Site_A') - AVG(p.value) FILTER (WHERE b.site = 'Site_B'), 1) AS difference_g
FROM phenotypes AS p
JOIN animals AS a USING (animal_id)
JOIN batches AS b USING (batch_id)
WHERE p.trait = 'body_weight'
GROUP BY a.generation
ORDER BY a.generation;

-- Request 4 (13:00, hatchery)
-- "Which animals still have an unknown sire or dam? We will look for the paper records."
SELECT a.animal_id, a.generation, a.birth_date,
       a.sire_id IS NULL AS sire_unknown,
       a.dam_id IS NULL AS dam_unknown
FROM animals AS a
WHERE a.generation > 0 AND (a.sire_id IS NULL OR a.dam_id IS NULL)
ORDER BY a.generation, a.animal_id;

-- Request 5 (15:00, director)
-- "How many data problems are still open, and who owes us what?"
SELECT source, check_name, COUNT(*) AS open_issues
FROM v_open_issues
GROUP BY source, check_name
ORDER BY source, open_issues DESC
