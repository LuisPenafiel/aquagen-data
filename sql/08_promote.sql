-- Day 4: build the final tables from the staging tables, using the findings in dq_issues.
--
-- Rules applied here:
--   fix             the value is corrected while copying (sex to M/F, kg to g, text to numbers and dates)
--   set_null        the wrong value is left empty, the rest of the row is loaded
--   quarantine      the row is not loaded
--   drop_duplicate  the repeated copy is not loaded
-- Rows are matched to their problems through source_file + source_line.


-- step: animals
INSERT INTO animals (animal_id, sex, birth_date, sire_id, dam_id, generation, batch_id)
SELECT
    CAST(s.animal_id AS INTEGER),
    UPPER(LEFT(s.sex, 1)),
    COALESCE(TRY_CAST(s.birth_date AS DATE), b.spawn_date),
    CASE WHEN f.null_sire THEN NULL ELSE TRY_CAST(s.sire_id AS INTEGER) END,
    CASE WHEN f.null_dam THEN NULL ELSE TRY_CAST(s.dam_id AS INTEGER) END,
    CAST(s.generation AS INTEGER),
    CAST(s.batch_id AS INTEGER)
FROM stg_animals s
JOIN batches b ON b.batch_id = TRY_CAST(s.batch_id AS INTEGER)
LEFT JOIN (
    SELECT source_line,
           BOOL_OR(column_name = 'sire_id') AS null_sire,
           BOOL_OR(column_name = 'dam_id') AS null_dam
    FROM dq_issues
    WHERE source_file = 'animals_hatchery.csv' AND action = 'set_null'
    GROUP BY source_line
) f ON f.source_line = s._row_number
WHERE s._row_number NOT IN (
    SELECT source_line FROM dq_issues
    WHERE source_file = 'animals_hatchery.csv' AND action IN ('quarantine', 'drop_duplicate')
);


-- step: phenotypes
INSERT INTO phenotypes (phenotype_id, animal_id, trait, value, unit, measured_on, load_id)
SELECT
    ROW_NUMBER() OVER (ORDER BY s._row_number),
    CAST(s.animal_id AS INTEGER),
    s.trait,
    CASE WHEN s.unit = 'kg' THEN ROUND(s.value_num * 1000, 1) ELSE s.value_num END,
    CASE WHEN s.unit = 'kg' THEN 'g' ELSE s.unit END,
    CAST(TRY_STRPTIME(s.measured_on, '%d/%m/%Y') AS DATE),
    s._load_id
FROM (
    SELECT *, TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE) AS value_num
    FROM stg_phenotypes
) s
WHERE s._row_number NOT IN (
        SELECT source_line FROM dq_issues
        WHERE source_file = 'phenotypes_farm.csv' AND action IN ('quarantine', 'drop_duplicate'))
  AND TRY_CAST(s.animal_id AS INTEGER) IN (SELECT animal_id FROM animals);


-- step: lab_samples
INSERT INTO lab_samples (sample_id, animal_id, collected_on, dna_quality)
SELECT
    CAST(s.sample_id AS INTEGER),
    CAST(s.animal_id AS INTEGER),
    CAST(s.collected_on AS DATE),
    CAST(s.dna_quality AS DOUBLE)
FROM stg_lab_samples s
WHERE s._row_number NOT IN (
        SELECT source_line FROM dq_issues
        WHERE source_file = 'lab_samples.csv' AND action IN ('quarantine', 'drop_duplicate'))
  AND TRY_CAST(s.collected_on AS DATE) IS NOT NULL
  AND TRY_CAST(s.animal_id AS INTEGER) IN (SELECT animal_id FROM animals);


-- step: genotypes
INSERT INTO genotypes (sample_id, snp_id, genotype)
SELECT
    CAST(s.sample_id AS INTEGER),
    CAST(s.snp_id AS INTEGER),
    CASE WHEN f.source_line IS NOT NULL THEN NULL ELSE TRY_CAST(s.genotype AS TINYINT) END
FROM stg_genotypes s
LEFT JOIN (
    SELECT DISTINCT source_line
    FROM dq_issues
    WHERE source_file = 'genotypes_lab.csv' AND action = 'set_null'
) f ON f.source_line = s._row_number
WHERE s._row_number NOT IN (
        SELECT source_line FROM dq_issues
        WHERE source_file = 'genotypes_lab.csv' AND action IN ('quarantine', 'drop_duplicate'))
  AND TRY_CAST(s.sample_id AS INTEGER) IN (SELECT sample_id FROM lab_samples)
  AND TRY_CAST(s.snp_id AS INTEGER) IN (SELECT snp_id FROM snps);
