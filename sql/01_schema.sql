-- Day 2: database schema (DuckDB)
-- Tables are created in dependency order: parents first, children after.

-- Every data load is recorded here (traceability).
CREATE TABLE data_load_log (
    load_id      INTEGER PRIMARY KEY,
    source_file  VARCHAR   NOT NULL,
    loaded_at    TIMESTAMP NOT NULL,
    rows_loaded  INTEGER   NOT NULL,
    status       VARCHAR   NOT NULL CHECK (status IN ('OK', 'ERROR')),
    message      VARCHAR
);

-- A batch is a group of fish spawned together at one site.
CREATE TABLE batches (
    batch_id    INTEGER PRIMARY KEY,
    spawn_date  DATE    NOT NULL,
    site        VARCHAR NOT NULL,
    notes       VARCHAR
);

-- One row per animal. Sire and dam form the pedigree.
-- sire_id / dam_id are deliberately NOT foreign keys: real pedigrees contain unknown or
-- wrong parents, and we want to load them and report them (Day 4), not reject the file.
CREATE TABLE animals (
    animal_id   INTEGER PRIMARY KEY,
    sex         VARCHAR NOT NULL CHECK (sex IN ('M', 'F')),
    birth_date  DATE    NOT NULL,
    sire_id     INTEGER,
    dam_id      INTEGER,
    generation  INTEGER NOT NULL,
    batch_id    INTEGER NOT NULL REFERENCES batches (batch_id)
);

-- Long format: one row per animal, trait and date. New traits need no schema change.
CREATE TABLE phenotypes (
    phenotype_id  INTEGER PRIMARY KEY,
    animal_id     INTEGER NOT NULL REFERENCES animals (animal_id),
    trait         VARCHAR NOT NULL CHECK (trait IN ('body_weight', 'body_length')),
    value         DOUBLE  NOT NULL,
    unit          VARCHAR NOT NULL,
    measured_on   DATE    NOT NULL,
    load_id       INTEGER NOT NULL REFERENCES data_load_log (load_id),
    UNIQUE (animal_id, trait, measured_on)
);

-- A DNA sample taken from an animal for genotyping.
CREATE TABLE lab_samples (
    sample_id     INTEGER PRIMARY KEY,
    animal_id     INTEGER NOT NULL REFERENCES animals (animal_id),
    collected_on  DATE    NOT NULL,
    dna_quality   DOUBLE  NOT NULL CHECK (dna_quality BETWEEN 1.0 AND 2.5)
);

-- SNP markers: position in the genome.
CREATE TABLE snps (
    snp_id      INTEGER PRIMARY KEY,
    chromosome  INTEGER NOT NULL,
    position    INTEGER NOT NULL
);

-- Genotype = number of copies (0, 1 or 2) of the alternative allele.
-- NULL means a missing call.
CREATE TABLE genotypes (
    sample_id  INTEGER NOT NULL REFERENCES lab_samples (sample_id),
    snp_id     INTEGER NOT NULL REFERENCES snps (snp_id),
    genotype   TINYINT CHECK (genotype IN (0, 1, 2)),
    PRIMARY KEY (sample_id, snp_id)
);
