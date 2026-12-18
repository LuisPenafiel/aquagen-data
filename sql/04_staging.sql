-- Day 3: staging tables = a raw copy of each incoming file.
--
-- Every column is text (VARCHAR) on purpose: nothing is rejected when loading, even if a
-- weight says "abc" or a date is written the wrong way. Cleaning and validation come later.
--
-- _load_id    links each row to data_load_log (which file, when, how many rows)
-- _row_number is the line number in the original file, so any problem can be traced back

CREATE TABLE stg_animals (
    animal_id     VARCHAR,
    sex           VARCHAR,
    birth_date    VARCHAR,
    sire_id       VARCHAR,
    dam_id        VARCHAR,
    generation    VARCHAR,
    batch_id      VARCHAR,
    _load_id      INTEGER,
    _row_number   INTEGER
);

CREATE TABLE stg_phenotypes (
    animal_id     VARCHAR,
    trait         VARCHAR,
    value         VARCHAR,
    unit          VARCHAR,
    measured_on   VARCHAR,
    _load_id      INTEGER,
    _row_number   INTEGER
);

CREATE TABLE stg_lab_samples (
    sample_id     VARCHAR,
    animal_id     VARCHAR,
    collected_on  VARCHAR,
    dna_quality   VARCHAR,
    _load_id      INTEGER,
    _row_number   INTEGER
);

CREATE TABLE stg_genotypes (
    sample_id     VARCHAR,
    snp_id        VARCHAR,
    genotype      VARCHAR,
    _load_id      INTEGER,
    _row_number   INTEGER
);
