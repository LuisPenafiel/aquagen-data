-- Day 8: tables and views for correction files sent back by the data sources.
-- This file is safe to run again and again.
--
-- Raw data is never changed. When a source sends a correction ("the sire of animal 328 is 142"),
-- the correction file is loaded as it is (staging), checked, and the accepted values are written
-- to the final tables. Every decision, accepted or not, is a row in data_corrections.

-- Correction files, raw copy (all text, like the other staging tables)
CREATE TABLE IF NOT EXISTS stg_corrections_animals (
    animal_id    VARCHAR,
    field        VARCHAR,   -- sire_id, dam_id or birth_date
    new_value    VARCHAR,
    note         VARCHAR,
    _load_id     INTEGER,
    _row_number  INTEGER
);

CREATE TABLE IF NOT EXISTS stg_corrections_phenotypes (
    animal_id    VARCHAR,
    trait        VARCHAR,
    value        VARCHAR,
    unit         VARCHAR,
    measured_on  VARCHAR,
    _load_id     INTEGER,
    _row_number  INTEGER
);

-- Audit trail: one row per correction received.
--   status 'applied'   the final table was changed (old_value and new_value show how)
--   status 'rejected'  nothing was changed; `reason` says why, so it can be sent back to the source
CREATE SEQUENCE IF NOT EXISTS correction_seq START 1;

CREATE TABLE IF NOT EXISTS data_corrections (
    correction_id  INTEGER DEFAULT nextval('correction_seq') PRIMARY KEY,
    source_file    VARCHAR   NOT NULL,
    source_line    INTEGER   NOT NULL,
    target_table   VARCHAR   NOT NULL,
    record_key     VARCHAR   NOT NULL,   -- animal id, or "animal|trait" for phenotypes
    column_name    VARCHAR,
    old_value      VARCHAR,
    new_value      VARCHAR,
    status         VARCHAR   NOT NULL CHECK (status IN ('applied', 'rejected')),
    reason         VARCHAR,
    processed_at   TIMESTAMP NOT NULL
);

-- Where does each data quality issue stand?
--   automatic  the pipeline dealt with it (value fixed, duplicate dropped); nothing to do
--   resolved   a correction from the source was applied
--   open       a value is empty or a row is missing, and the source still owes us the answer
CREATE OR REPLACE VIEW v_issue_status AS
SELECT
    i.issue_id,
    i.check_name,
    CASE i.source_file
        WHEN 'animals_hatchery.csv' THEN 'hatchery'
        WHEN 'phenotypes_farm.csv'  THEN 'farm'
        ELSE 'lab'
    END AS source,
    i.source_file,
    i.source_line,
    i.record_key,
    i.column_name,
    i.action,
    i.detail,
    CASE
        WHEN c.record_key IS NOT NULL THEN 'resolved'
        WHEN i.action IN ('fix', 'drop_duplicate') THEN 'automatic'
        ELSE 'open'
    END AS status
FROM dq_issues AS i
LEFT JOIN (
    SELECT DISTINCT target_table, record_key, column_name
    FROM data_corrections
    WHERE status = 'applied'
) AS c
  ON c.record_key = i.record_key
 AND (
       (i.source_file = 'animals_hatchery.csv' AND c.target_table = 'animals'
            AND c.column_name = i.column_name)
    OR (i.source_file = 'phenotypes_farm.csv' AND c.target_table = 'phenotypes')
 );

CREATE OR REPLACE VIEW v_open_issues AS
SELECT * FROM v_issue_status WHERE status = 'open';
