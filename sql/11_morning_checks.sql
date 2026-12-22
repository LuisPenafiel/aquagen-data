-- Day 8, 09:15: the morning routine. Run with:
--   python python/run_sql.py sql/11_morning_checks.sql --db warehouse
-- Question: did everything that arrived load correctly?

-- 1. The last loads, newest first. Every file should appear once, with status OK
SELECT load_id, source_file, rows_loaded, status, message, loaded_at
FROM data_load_log
ORDER BY load_id DESC
LIMIT 8;

-- 2. Any load that failed? (should return no rows)
SELECT load_id, source_file, message
FROM data_load_log
WHERE status <> 'OK';

-- 3. Was a file loaded twice? (should return no rows)
SELECT source_file, COUNT(*) AS times_loaded
FROM data_load_log
WHERE status = 'OK'
GROUP BY source_file
HAVING COUNT(*) > 1;

-- 4. Rows in the log against rows really in the staging tables (difference must be 0)
SELECT l.source_file, l.rows_loaded,
       COUNT(*) AS rows_in_staging,
       l.rows_loaded - COUNT(*) AS difference
FROM data_load_log AS l
JOIN (
    SELECT _load_id FROM stg_animals
    UNION ALL SELECT _load_id FROM stg_phenotypes
    UNION ALL SELECT _load_id FROM stg_lab_samples
    UNION ALL SELECT _load_id FROM stg_genotypes
    UNION ALL SELECT _load_id FROM stg_corrections_animals
    UNION ALL SELECT _load_id FROM stg_corrections_phenotypes
) AS s ON s._load_id = l.load_id
GROUP BY l.source_file, l.rows_loaded
ORDER BY l.source_file;

-- 5. What was rejected or corrected today, and why
SELECT source_file, status, COALESCE(reason, 'accepted') AS reason, COUNT(*) AS n
FROM data_corrections
GROUP BY source_file, status, reason
ORDER BY source_file, status, n DESC;

-- 6. Issues by source and status: what is still open?
SELECT source, status, COUNT(*) AS issues
FROM v_issue_status
GROUP BY source, status
ORDER BY source, status
