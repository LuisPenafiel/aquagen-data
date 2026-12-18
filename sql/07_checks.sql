-- Day 4: data quality checks on the staging tables.
--
-- Each block below is one check: a SELECT that returns the bad rows, with four columns:
-- source_line, record_key, column_name, detail. The three comment lines above each SELECT
-- (name, file, action) tell validate.py how to record the problems it finds.
--
-- ORDER MATTERS: the pedigree checks run first. The genotype check at the end only trusts
-- parent links that passed them (a wrong pedigree would look like thousands of genetic errors).


-- ============================ ANIMALS (hatchery file) ============================

-- check: duplicate_animal_id
-- file: animals_hatchery.csv
-- action: drop_duplicate
SELECT _row_number AS source_line, animal_id AS record_key,
       CAST(NULL AS VARCHAR) AS column_name, 'animal_id repeated' AS detail
FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY animal_id ORDER BY _row_number) AS n
    FROM stg_animals
)
WHERE n > 1;

-- check: missing_birth_date
-- file: animals_hatchery.csv
-- action: fix
SELECT _row_number AS source_line, animal_id AS record_key,
       'birth_date' AS column_name,
       CASE WHEN birth_date IS NULL THEN 'empty, estimated from batch spawn date'
            ELSE 'unreadable: ' || birth_date END AS detail
FROM stg_animals
WHERE TRY_CAST(birth_date AS DATE) IS NULL;

-- check: sex_coding
-- file: animals_hatchery.csv
-- action: fix
SELECT _row_number AS source_line, animal_id AS record_key,
       'sex' AS column_name, sex || ' -> ' || UPPER(LEFT(sex, 1)) AS detail
FROM stg_animals
WHERE UPPER(sex) IN ('M', 'F', 'MALE', 'FEMALE') AND sex NOT IN ('M', 'F');

-- check: invalid_sex
-- file: animals_hatchery.csv
-- action: quarantine
SELECT _row_number AS source_line, animal_id AS record_key,
       'sex' AS column_name, 'sex=' || COALESCE(sex, '(empty)') AS detail
FROM stg_animals
WHERE sex IS NULL OR UPPER(sex) NOT IN ('M', 'F', 'MALE', 'FEMALE');

-- check: unknown_parent
-- file: animals_hatchery.csv
-- action: set_null
SELECT s._row_number AS source_line, s.animal_id AS record_key,
       'sire_id' AS column_name, 'sire_id=' || s.sire_id || ' is not in the animal list' AS detail
FROM stg_animals s
WHERE s.sire_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM stg_animals p WHERE p.animal_id = s.sire_id)
UNION ALL
SELECT s._row_number, s.animal_id, 'dam_id',
       'dam_id=' || s.dam_id || ' is not in the animal list'
FROM stg_animals s
WHERE s.dam_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM stg_animals p WHERE p.animal_id = s.dam_id);

-- check: self_parent
-- file: animals_hatchery.csv
-- action: set_null
SELECT _row_number AS source_line, animal_id AS record_key,
       'sire_id' AS column_name, 'animal is its own sire' AS detail
FROM stg_animals
WHERE sire_id = animal_id
UNION ALL
SELECT _row_number, animal_id, 'dam_id', 'animal is its own dam'
FROM stg_animals
WHERE dam_id = animal_id;

-- check: parent_not_older
-- file: animals_hatchery.csv
-- action: set_null
SELECT s._row_number AS source_line, s.animal_id AS record_key,
       'sire_id' AS column_name,
       'sire born ' || CAST(p.birth_date_used AS VARCHAR)
           || ', animal born ' || CAST(c.birth_date_used AS VARCHAR) AS detail
FROM stg_animals s
JOIN v_animal_birth c ON c.animal_id = s.animal_id
JOIN v_animal_birth p ON p.animal_id = s.sire_id
WHERE s.sire_id <> s.animal_id AND p.birth_date_used >= c.birth_date_used
UNION ALL
SELECT s._row_number, s.animal_id, 'dam_id',
       'dam born ' || CAST(p.birth_date_used AS VARCHAR)
           || ', animal born ' || CAST(c.birth_date_used AS VARCHAR)
FROM stg_animals s
JOIN v_animal_birth c ON c.animal_id = s.animal_id
JOIN v_animal_birth p ON p.animal_id = s.dam_id
WHERE s.dam_id <> s.animal_id AND p.birth_date_used >= c.birth_date_used;

-- check: wrong_sex_parent
-- file: animals_hatchery.csv
-- action: set_null
SELECT s._row_number AS source_line, s.animal_id AS record_key,
       'sire_id' AS column_name,
       'sire_id=' || s.sire_id || ' is registered as ' || p.sex AS detail
FROM stg_animals s
JOIN stg_animals p ON p.animal_id = s.sire_id
WHERE s.sire_id <> s.animal_id AND UPPER(LEFT(p.sex, 1)) <> 'M'
UNION ALL
SELECT s._row_number, s.animal_id, 'dam_id',
       'dam_id=' || s.dam_id || ' is registered as ' || p.sex
FROM stg_animals s
JOIN stg_animals p ON p.animal_id = s.dam_id
WHERE s.dam_id <> s.animal_id AND UPPER(LEFT(p.sex, 1)) <> 'F';


-- ============================ PHENOTYPES (farm file) ============================

-- check: non_numeric_value
-- file: phenotypes_farm.csv
-- action: quarantine
SELECT _row_number AS source_line, animal_id || '|' || trait AS record_key,
       'value' AS column_name, 'value=' || value AS detail
FROM stg_phenotypes
WHERE value IS NOT NULL AND TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE) IS NULL;

-- check: bad_date_format
-- file: phenotypes_farm.csv
-- action: quarantine
SELECT _row_number AS source_line, animal_id || '|' || trait AS record_key,
       'measured_on' AS column_name,
       'measured_on=' || COALESCE(measured_on, '(empty)') AS detail
FROM stg_phenotypes
WHERE TRY_STRPTIME(measured_on, '%d/%m/%Y') IS NULL;

-- check: unknown_trait
-- file: phenotypes_farm.csv
-- action: quarantine
SELECT _row_number AS source_line, animal_id || '|' || COALESCE(trait, '') AS record_key,
       'trait' AS column_name, 'trait=' || COALESCE(trait, '(empty)') AS detail
FROM stg_phenotypes
WHERE trait IS NULL OR trait NOT IN ('body_weight', 'body_length');

-- check: unknown_animal
-- file: phenotypes_farm.csv
-- action: quarantine
SELECT p._row_number AS source_line, p.animal_id || '|' || p.trait AS record_key,
       'animal_id' AS column_name, 'animal_id=' || p.animal_id || ' is not in the animal list' AS detail
FROM stg_phenotypes p
WHERE NOT EXISTS (SELECT 1 FROM stg_animals a WHERE a.animal_id = p.animal_id);

-- check: unit_error
-- file: phenotypes_farm.csv
-- action: fix
SELECT _row_number AS source_line, animal_id || '|' || trait AS record_key,
       'unit' AS column_name, 'weight ' || value || ' kg converted to grams' AS detail
FROM stg_phenotypes
WHERE trait = 'body_weight' AND unit = 'kg';

-- check: missing_value
-- file: phenotypes_farm.csv
-- action: quarantine
SELECT _row_number AS source_line, animal_id || '|' || trait AS record_key,
       'value' AS column_name, 'empty value' AS detail
FROM stg_phenotypes
WHERE value IS NULL;

-- check: outlier_value
-- file: phenotypes_farm.csv
-- action: quarantine
WITH v AS (
    SELECT *,
           TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE)
               * CASE WHEN unit = 'kg' THEN 1000 ELSE 1 END AS value_std
    FROM stg_phenotypes
)
SELECT _row_number AS source_line, animal_id || '|' || trait AS record_key,
       'value' AS column_name, 'value=' || value || ' ' || unit AS detail
FROM v
WHERE value_std IS NOT NULL
  AND ((trait = 'body_weight' AND value_std NOT BETWEEN 50 AND 1500)
    OR (trait = 'body_length' AND value_std NOT BETWEEN 10 AND 60));

-- check: date_before_birth
-- file: phenotypes_farm.csv
-- action: quarantine
SELECT p._row_number AS source_line, p.animal_id || '|' || p.trait AS record_key,
       'measured_on' AS column_name,
       'measured ' || p.measured_on || ', animal born ' || CAST(b.birth_date_used AS VARCHAR) AS detail
FROM stg_phenotypes p
JOIN v_animal_birth b ON b.animal_id = p.animal_id
WHERE CAST(TRY_STRPTIME(p.measured_on, '%d/%m/%Y') AS DATE) < b.birth_date_used;

-- check: duplicate_row
-- file: phenotypes_farm.csv
-- action: drop_duplicate
SELECT _row_number AS source_line, animal_id || '|' || trait AS record_key,
       CAST(NULL AS VARCHAR) AS column_name, 'same animal, trait and date sent twice' AS detail
FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY animal_id, trait, measured_on ORDER BY _row_number) AS n
    FROM stg_phenotypes
)
WHERE n > 1;


-- ============================ LAB SAMPLES ============================

-- check: dna_quality_out_of_range
-- file: lab_samples.csv
-- action: quarantine
SELECT _row_number AS source_line, sample_id AS record_key,
       'dna_quality' AS column_name, 'dna_quality=' || COALESCE(dna_quality, '(empty)') AS detail
FROM stg_lab_samples
WHERE COALESCE(TRY_CAST(dna_quality AS DOUBLE) NOT BETWEEN 1.0 AND 2.5, TRUE);


-- ============================ GENOTYPES ============================

-- check: invalid_genotype_code
-- file: genotypes_lab.csv
-- action: set_null
SELECT _row_number AS source_line, sample_id || '|' || snp_id AS record_key,
       'genotype' AS column_name, 'genotype=' || genotype AS detail
FROM stg_genotypes
WHERE genotype IS NOT NULL AND genotype NOT IN ('0', '1', '2');

-- check: mendelian_error
-- file: genotypes_lab.csv
-- action: set_null
WITH links AS (
    SELECT c.sample_id AS child_sample, p.sample_id AS parent_sample, 'sire' AS role
    FROM stg_lab_samples c
    JOIN stg_animals a ON a.animal_id = c.animal_id
    JOIN stg_lab_samples p ON p.animal_id = a.sire_id
    WHERE NOT EXISTS (
        SELECT 1 FROM dq_issues d
        WHERE d.source_file = 'animals_hatchery.csv' AND d.record_key = a.animal_id
          AND d.column_name = 'sire_id' AND d.action = 'set_null')
    UNION ALL
    SELECT c.sample_id, p.sample_id, 'dam'
    FROM stg_lab_samples c
    JOIN stg_animals a ON a.animal_id = c.animal_id
    JOIN stg_lab_samples p ON p.animal_id = a.dam_id
    WHERE NOT EXISTS (
        SELECT 1 FROM dq_issues d
        WHERE d.source_file = 'animals_hatchery.csv' AND d.record_key = a.animal_id
          AND d.column_name = 'dam_id' AND d.action = 'set_null')
)
SELECT g._row_number AS source_line, g.sample_id || '|' || g.snp_id AS record_key,
       'genotype' AS column_name,
       STRING_AGG(links.role || ' sample ' || links.parent_sample || ' has ' || pg.genotype
           || ', child has ' || g.genotype, ' / ') AS detail
FROM links
JOIN stg_genotypes g ON g.sample_id = links.child_sample
JOIN stg_genotypes pg ON pg.sample_id = links.parent_sample AND pg.snp_id = g.snp_id
WHERE g.genotype IN ('0', '2') AND pg.genotype IN ('0', '2') AND g.genotype <> pg.genotype
GROUP BY g._row_number, g.sample_id, g.snp_id;
