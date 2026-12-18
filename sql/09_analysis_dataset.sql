-- Day 5: datasets prepared for analysis and reporting.
-- Reports should read from a tidy, documented dataset, not from the raw tables.

-- One row per animal: pedigree, site, weight, length, condition factor and genotyping status.
-- Fulton's condition factor K = 100 * weight (g) / length (cm)^3 is a standard indicator of how
-- "well fed" a fish is for its size.
CREATE OR REPLACE VIEW v_analysis_animals AS
SELECT
    a.animal_id,
    a.sex,
    a.generation,
    a.birth_date,
    a.sire_id,
    a.dam_id,
    a.batch_id,
    b.site,
    w.body_weight_g,
    w.body_length_cm,
    ROUND(100 * w.body_weight_g / POWER(w.body_length_cm, 3), 3) AS fulton_k,
    CASE WHEN s.sample_id IS NULL THEN 0 ELSE 1 END AS genotyped
FROM animals AS a
JOIN batches AS b ON b.batch_id = a.batch_id
LEFT JOIN (
    SELECT
        animal_id,
        MAX(CASE WHEN trait = 'body_weight' THEN value END) AS body_weight_g,
        MAX(CASE WHEN trait = 'body_length' THEN value END) AS body_length_cm
    FROM phenotypes
    GROUP BY animal_id
) AS w ON w.animal_id = a.animal_id
LEFT JOIN lab_samples AS s ON s.animal_id = a.animal_id;

-- Rows received versus rows loaded, per table.
CREATE OR REPLACE VIEW v_row_counts AS
SELECT 'animals' AS table_name,
       (SELECT COUNT(*) FROM stg_animals) AS received,
       (SELECT COUNT(*) FROM animals) AS loaded
UNION ALL
SELECT 'phenotypes', (SELECT COUNT(*) FROM stg_phenotypes), (SELECT COUNT(*) FROM phenotypes)
UNION ALL
SELECT 'lab_samples', (SELECT COUNT(*) FROM stg_lab_samples), (SELECT COUNT(*) FROM lab_samples)
UNION ALL
SELECT 'genotypes', (SELECT COUNT(*) FROM stg_genotypes), (SELECT COUNT(*) FROM genotypes);

-- Problems found by the data quality checks, summarised.
CREATE OR REPLACE VIEW v_dq_summary AS
SELECT check_name, source_file, action, COUNT(*) AS n_issues
FROM dq_issues
GROUP BY ALL;
