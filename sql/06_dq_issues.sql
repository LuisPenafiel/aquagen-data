-- Day 4: objects used by the data quality step.
-- This file is run every time validate.py starts, so it is safe to repeat.

-- Every problem found by a check becomes one row here.
--   check_name   which check found it
--   source_file  which incoming file
--   source_line  line number in that file (header is line 1)
--   record_key   which record (animal id, or "animal|trait", or "sample|snp")
--   column_name  which column is affected, when it matters
--   action       what the pipeline does with it:
--                  fix             value is corrected automatically
--                  set_null        the value is removed, the rest of the row is kept
--                  quarantine      the row is NOT loaded; the source must correct it
--                  drop_duplicate  repeated row, only the first copy is kept
DROP TABLE IF EXISTS dq_issues;
DROP SEQUENCE IF EXISTS dq_issue_seq;
CREATE SEQUENCE dq_issue_seq START 1;

CREATE TABLE dq_issues (
    issue_id     INTEGER DEFAULT nextval('dq_issue_seq') PRIMARY KEY,
    check_name   VARCHAR NOT NULL,
    source_file  VARCHAR NOT NULL,
    source_line  INTEGER NOT NULL,
    record_key   VARCHAR,
    column_name  VARCHAR,
    detail       VARCHAR,
    action       VARCHAR NOT NULL CHECK (action IN ('fix', 'set_null', 'quarantine', 'drop_duplicate'))
);

-- Birth date of each staged animal. If the date is missing it is estimated with the spawn
-- date of its batch, so that later checks (parent older than child, measured after birth)
-- can still be done.
CREATE OR REPLACE VIEW v_animal_birth AS
SELECT
    s.animal_id,
    COALESCE(TRY_CAST(s.birth_date AS DATE), b.spawn_date) AS birth_date_used
FROM stg_animals AS s
LEFT JOIN batches AS b ON b.batch_id = TRY_CAST(s.batch_id AS INTEGER);
