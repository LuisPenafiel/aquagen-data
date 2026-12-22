# Practice workbook: a working day, again and again

This is a training guide for **you**. The project already has a working database. A real job is not "press three
keys": it is a day of small requests, checks, questions and decisions. This workbook lets you live that day
many times, with different numbers each time, and tells you immediately whether your SQL is right.

**How long:** one practice day takes 45 to 90 minutes at the start, 30 minutes when you are fast.
**How often:** one day per sitting. Five different days, then the random mix as often as you like.

---

## 1. The loop in one minute

```bash
python python/practice.py list                 # which days exist
python python/practice.py start day2           # start a day (a seed is chosen and shown)
#   -> open practice/answers/day2_seed<N>.sql and write one SELECT under each "-- TICKET n"
python python/practice.py check                # PASS / FAIL / TODO for each ticket
python python/practice.py hint 3               # a small push for ticket 3
python python/practice.py solution 3           # the reference SQL (try first, then look)
python python/practice.py start day2 --seed 5  # the SAME day again later (same numbers)
```

- Every day has a **seed**. Same seed = same numbers. New seed = new numbers (other generation, other threshold, other
  site), so you cannot just remember the answer: you must know how to get it.
- Your answers are saved in `practice/answers/` and never overwritten. You can commit them: they are your portfolio of
  exercises and your own notes.
- Free notebook for trying things: `practice/scratch.sql`. Run it with
  `python python/run_sql.py practice/scratch.sql --db warehouse`. It has twelve examples to copy.
- `check` compares **results**, not text. Any correct SQL passes: different style, different join, a CTE instead of a
  subquery. Column names should match the "return:" line. Order does not matter unless the ticket says "best first".
- What the checker says:

| Mark | Meaning |
|---|---|
| `PASS` | your result equals the reference |
| `FAIL` | wrong; it tells you if the number of rows or the columns are different |
| `TODO` | you have not written anything yet |
| `WRITE` | a free task (an email, for example). Nothing to check: write it in your own words, then read the model answer with `solution N` |
| `ERROR` | your SQL does not run (typo, unknown column). The message is from DuckDB: read it, it usually names the problem |

**Rules of honest practice**

1. Write your own SQL first, even if it is wrong. Wrong SQL teaches more than a copied solution.
2. Use `hint` before `solution`. Write down which tickets needed help (section 9).
3. After a `PASS`, ask yourself: *could I explain this query to a colleague line by line?* If not, do it once more.
4. Do not read the solutions in `practice_tickets.py` before you try. That file is the answer book.

---

## 2. A normal 8-hour day (the real one)

The practice tickets are the SQL part. A real day also has many small jobs that are not SQL. This is a realistic
shape for the job of a genetic data technician. Times are examples.

| Time | Job | What "good" looks like |
|---|---|---|
| 08:30 | Read mail and the shared folder: what arrived overnight? | You know which sources answered and which did not |
| 08:45 | **Morning check** of the database | Every file loaded once, row counts match, no failed load |
| 09:15 | Load new files (staging, never edit raw data) | Each file has a line in `data_load_log` |
| 09:45 | Check and apply corrections | Accepted ones in the final tables with an audit row; refused ones have a reason |
| 10:30 | Coffee, then read the corrections report | You can say in two sentences what changed and what did not |
| 10:45 | **Requests** from colleagues (breeding manager, farm, lab, director) | Each answer has a number, a short sentence and the SQL saved |
| 12:30 | Lunch | |
| 13:30 | Investigate one error type end to end | You know the cause, how many rows, who can fix it |
| 14:30 | Re-run the genetic evaluation if the pedigree or the data changed | Heritability and accuracy look normal; you compare with the last run |
| 15:30 | Write to the sources: which records, which file, which line, what you need, by when | One clear message per source |
| 16:30 | Weekly report and indicators | KPIs, trend, open issues |
| 17:15 | Tidy up: notes, saved queries, tomorrow's list | A colleague could continue your work |

Three habits that make a technician trusted:

- **Check before you analyse.** The first 30 minutes are checks, always.
- **Leave a trace.** Every change has who, when, old value, new value, reason.
- **Say what you did not do.** "I did not load the lab file because its header changed" is a good sentence.

---

## 3. The five practice days

| Day | Theme | Skills you train |
|---|---|---|
| `day1` Monday | Loads and corrections: a full procedure (commands + SQL checks) | The morning routine, reading logs, audit table, views |
| `day2` Tuesday | Pedigree | `GROUP BY`, `HAVING`, self join, `NULL`, error hunting in raw text |
| `day3` Wednesday | Weights | joins, averages, casts (text to number), anti join, window function |
| `day4` Thursday | Laboratory | left join, percentages, genotype codes, allele frequency, one stretch ticket |
| `day5` Friday | Reporting | KPIs, ranking, `UNION`, staged versus loaded, an email to write |
| `mix` | Six random SQL tickets from days 2 to 5 | Speed. Try it with a timer: 6 tickets in 30 minutes |

Day 1 is different: it starts with `python python/practice.py start day1`, which **resets the working database**
to the morning state (about 15 seconds) and drops the files of the day in `data/inbox/`. The tickets are the
steps of the procedure in section 5. Days 2 to 5 do not reset anything: they only read.

Note: the first time you start a day that needs breeding values (`day2`, `day5`, `mix`), the evaluation is run for
you once. That takes about 15 seconds.

---

## 4. Data cheat sheet

Two databases. For practice you always use the **working** one: `--db warehouse`.

**Final tables (clean, typed)**

| Table | Columns | One row is |
|---|---|---|
| `animals` | `animal_id`, `sex` (M/F), `birth_date`, `sire_id`, `dam_id`, `generation`, `batch_id` | one fish |
| `batches` | `batch_id`, `spawn_date`, `site`, `notes` | one spawning |
| `phenotypes` | `phenotype_id`, `animal_id`, `trait` (`body_weight` g, `body_length` cm), `value`, `unit`, `measured_on`, `load_id` | one measurement |
| `lab_samples` | `sample_id`, `animal_id`, `collected_on`, `dna_quality` (1.0 to 2.5) | one DNA sample |
| `snps` | `snp_id`, `chromosome`, `position` | one marker |
| `genotypes` | `sample_id`, `snp_id`, `genotype` (0, 1, 2 or NULL) | one call |
| `breeding_values` | `animal_id`, `ebv_weight` (g), `inbreeding` | one evaluated animal |

**Raw tables (everything is text, nothing is trusted)**

`stg_animals`, `stg_phenotypes`, `stg_lab_samples`, `stg_genotypes`. Same column names as the final tables, all
`VARCHAR`, plus `_load_id` (which file) and `_row_number` (which line of that file). When the ticket says
"error hunt", you work here, and you often need `TRY_CAST(... AS DOUBLE)` and `REPLACE(value, ',', '.')`.

**Control tables and views**

| Name | What it tells you |
|---|---|
| `data_load_log` | one line per loaded file: `source_file`, `loaded_at`, `rows_loaded`, `status`, `message` |
| `dq_issues` | every problem found by the 20 checks: `check_name`, `source_file`, `source_line`, `record_key`, `detail`, `action` |
| `data_corrections` | audit trail: `source_file`, `target_table`, `record_key`, `column_name`, `old_value`, `new_value`, `status` (applied / rejected), `reason` |
| `v_issue_status` | `dq_issues` plus a `status`: `automatic` (fixed by the pipeline), `resolved` (fixed by a correction), `open` |
| `v_open_issues` | only the open ones, with the source (hatchery, farm, lab) |
| `v_row_counts`, `v_dq_summary`, `v_analysis_animals`, `v_phenotypes_wide`, `v_animal_birth` | small helpers made in earlier days |

Names of the checks you will see: `unknown_parent`, `self_parent`, `sex_coding`, `wrong_sex_parent`,
`parent_not_older`, `missing_birth_date`, `date_before_birth`, `unit_error`, `outlier_value`, `duplicate_row`,
`missing_value`, `unknown_animal`, `dna_quality_out_of_range`, `invalid_genotype_code`, `mendelian_error`.

**Sources and who owns what:** the hatchery owns the pedigree, the farm owns weights and lengths, the lab owns
samples and genotypes.

---

## 5. Procedures (SOPs): do it the same way every time

An SOP is a short recipe you follow so that nothing is forgotten. Copy these into your own notes.

### SOP 1: A new file arrives

1. Look at the file before loading: name, size, separator, header, decimal comma or point.
2. Load it into staging with the load script. Never open the file in Excel and save it (it changes dates and decimals).
3. Morning check: did it load, once, with the number of rows you expected? (`sql/11_morning_checks.sql`)
4. Compare `rows_loaded` in the log with `COUNT(*)` in the staging table.
5. If it loaded twice or the counts differ: stop, do not analyse, find out why.

```bash
python python/load_inbox.py
python python/run_sql.py sql/11_morning_checks.sql --db warehouse
```

### SOP 2: Investigate an error

1. Name the check: which `check_name` in `dq_issues`?
2. Count it: how many rows, in which source, in which file?
3. Look at five examples in the raw table. Is the cause always the same?
4. Decide: can the pipeline fix it by rule (e.g. `m` to `M`), or does the source need to answer?
5. Write down: cause, number of rows, decision, who you asked.

```sql
SELECT check_name, source_file, COUNT(*) FROM v_issue_status WHERE status = 'open' GROUP BY ALL ORDER BY 3 DESC;
```

### SOP 3: Ask a source to fix something

A good message has: **which file, which line, which record, what is wrong, what we need, by when.**
Never "your data has errors". Example:

> Hi, in `farm_phenotypes.csv` line 1043 (animal 2210) the body weight is 0.62 with unit kg. All other rows are in g.
> Please confirm if it is 620 g. Four more rows have the same problem, listed in the attached CSV.
> If you can answer by Thursday we can include them in Friday's evaluation. Thanks!

`python python/weekly_report.py` prepares drafts like this in `data/outbox/messages_to_sources.md`. You always read
and edit them before sending.

### SOP 4: Apply corrections

1. The correction file is loaded to staging first (SOP 1).
2. Run `python python/apply_corrections.py`.
3. Read `reports/corrections_report.md`: how many applied, how many refused, why.
4. Check that the integrity checks at the end of the output are all OK.
5. Pick two applied corrections and see them in `data_corrections` (old and new value).

```sql
SELECT target_table, column_name, old_value, new_value, status, reason FROM data_corrections LIMIT 10;
```

### SOP 5: Re-run the genetic evaluation

1. Only after SOP 4 (the pedigree or data changed).
2. `python python/genetic_evaluation.py`
3. Compare with the last run: heritability (about 0.27 to 0.28), accuracy (about 0.70), number of animals.
4. If a number jumps, do not publish. Look for the cause in the data first.

### SOP 6: Weekly report

1. `python python/weekly_report.py`
2. Read `reports/weekly_report.md`: KPIs, trend, open issues by source.
3. Read the drafts in `data/outbox/messages_to_sources.md`, edit, send.
4. Save the open-issue lists (`data/outbox/*_open_issues.csv`) with the message.

---

## 6. SQL cheat sheet (with examples on these tables)

```sql
-- Look
SELECT * FROM animals LIMIT 5;
SELECT COUNT(*) FROM animals;                                   -- rows
SELECT DISTINCT site FROM batches;                              -- different values

-- Filter
SELECT * FROM animals WHERE generation = 3 AND sex = 'F';
SELECT * FROM animals WHERE sire_id IS NULL;                    -- NULL needs IS NULL, never = NULL
SELECT * FROM animals WHERE generation IN (2, 3);

-- Group
SELECT generation, sex, COUNT(*) AS n FROM animals GROUP BY generation, sex ORDER BY 1, 2;
SELECT sire_id, COUNT(*) AS offspring FROM animals GROUP BY sire_id HAVING COUNT(*) >= 10;
-- WHERE filters rows BEFORE grouping. HAVING filters groups AFTER.

-- Join
SELECT a.animal_id, b.site
FROM animals AS a JOIN batches AS b ON a.batch_id = b.batch_id;
-- LEFT JOIN keeps rows with no match (the other side is NULL):
SELECT a.animal_id, s.sample_id
FROM animals AS a LEFT JOIN lab_samples AS s ON s.animal_id = a.animal_id;

-- Rows with NO match (anti join)
SELECT a.animal_id FROM animals a
WHERE NOT EXISTS (SELECT 1 FROM phenotypes p WHERE p.animal_id = a.animal_id);

-- Self join: the same table twice (an animal and its sire)
SELECT k.animal_id, s.generation AS sire_generation
FROM animals AS k JOIN animals AS s ON k.sire_id = s.animal_id;

-- Text to number (raw tables)
SELECT TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE) AS grams FROM stg_phenotypes;
-- TRY_CAST gives NULL instead of an error when the text is not a number. That is how you find bad values:
SELECT * FROM stg_phenotypes WHERE value IS NOT NULL AND TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE) IS NULL;

-- Conditional counts and percentages
SELECT COUNT(*) FILTER (WHERE sex = 'M') AS males,
       ROUND(100.0 * COUNT(*) FILTER (WHERE sex = 'M') / COUNT(*), 1) AS pct_males
FROM animals;

-- Duplicates
SELECT animal_id, trait, COUNT(*) FROM phenotypes GROUP BY animal_id, trait HAVING COUNT(*) > 1;

-- Best per group (window function)
SELECT * FROM (
  SELECT a.generation, p.animal_id, p.value,
         ROW_NUMBER() OVER (PARTITION BY a.generation ORDER BY p.value DESC) AS rk
  FROM phenotypes p JOIN animals a USING (animal_id) WHERE p.trait = 'body_weight'
) WHERE rk = 1;

-- A named step (CTE): easier to read than nested subqueries
WITH per_sire AS (SELECT sire_id, COUNT(*) AS n FROM animals GROUP BY sire_id)
SELECT AVG(n) FROM per_sire;

-- Stack two results with the same columns
SELECT 'animals' AS tbl, COUNT(*) AS n FROM animals
UNION ALL
SELECT 'phenotypes', COUNT(*) FROM phenotypes;
```

Five mistakes everybody makes:

1. `= NULL` instead of `IS NULL`.
2. `COUNT(*)` after a `LEFT JOIN` counts the empty rows too. Count a column of the right table: `COUNT(s.sample_id)`.
3. Putting a condition on the right table of a `LEFT JOIN` in `WHERE`: it turns it into a normal join. Put it in `ON`.
4. Joining on a column that is not unique and getting more rows than before. Always compare the row count before and after a join.
5. Integer division. `100 * 3 / 4` can lose decimals. Use `100.0 *`.

---

## 7. How to work a ticket (the method)

1. **Read it twice.** What is the question? Which table holds the answer? One row per what?
2. **Look at the table**: `SELECT * FROM ... LIMIT 5`.
3. **Write the simplest version** that returns something, then add one thing at a time (filter, group, join).
4. **Check the size**: is the number of rows reasonable? Can you check one value by hand?
5. **Name your columns** as in the "return:" line.
6. Run `check`. If it fails, compare the number of rows first, then the values.

A habit worth building: after every answer, write one sentence a manager could read.
"Eleven sires have 12 or more offspring in generation 2; the largest family has 19." That is the real job.

---

## 8. A plan for several days

| Session | Do | Goal |
|---|---|---|
| 1 | `day2` with hints allowed | Learn the loop. Do not worry about speed |
| 2 | `day3` | Casts and error hunting. Use `scratch.sql` freely |
| 3 | `day4` | Left join and percentages. Try the stretch ticket |
| 4 | `day5` and write the email in your own words | Reporting. Check the model answer for the email only afterwards |
| 5 | `day1` (the procedure) | Commands + SQL. Say each step aloud as if training a colleague |
| 6 | `day2` again with a **new seed**, no hints | Did it stick? |
| 7 | `day3`, `day4` again, new seeds, no hints | Same |
| 8+ | `mix` with a timer: 6 tickets in 30 minutes | Speed and calm |
| Later | `day1` again with a new seed, then explain what the corrections report says | Ready to talk about the job |

When you pass a day without hints and without solutions, you have the skill. Then change the question: ask your own
(for example "average weight per sire" or "which batch has most missing genotypes") and answer it. A technician is
asked questions that are not in any list.

---

## 9. Self-assessment log

Copy this table into a note or a file `practice/my_log.md` and fill one row per session.

| Date | Day / seed | Passed without help | Needed hint | Looked at solution | Time | What I learned / what I still confuse |
|---|---|---|---|---|---|---|
| | day2 / seed | / | | | | |

Checklist, tick when you can do it **without looking**:

- [ ] Filter with `WHERE`, including `IS NULL` and `IN`
- [ ] `GROUP BY` with `COUNT`, `AVG`, `MIN`, `MAX`
- [ ] Explain `WHERE` versus `HAVING`
- [ ] `JOIN` and `LEFT JOIN`, and say when each gives more or fewer rows
- [ ] Find rows with no match (anti join)
- [ ] Self join on the pedigree
- [ ] `TRY_CAST` and `REPLACE` to read messy text
- [ ] Percentages with `FILTER` or `CASE`
- [ ] A window function (`ROW_NUMBER` or `RANK`)
- [ ] A CTE (`WITH`)
- [ ] Run the morning check and say what each result means
- [ ] Load a file, apply corrections, re-run the evaluation, write the report
- [ ] Write a message to a source with file, line, record, request and date
- [ ] Explain the project in 2 minutes and say honestly what the AI helped with and what you now understand

---

## 10. Troubleshooting

| Problem | What to do |
|---|---|
| `ModuleNotFoundError` | `pip install -r requirements.txt` |
| `No such file` for a database | `make pipeline` (builds everything, about 25 seconds) |
| `Catalog Error: Table ... does not exist` | Wrong database or a typo. Use `--db warehouse`; check the names in section 4 |
| `Binder Error: column ... not found` | Typo, or the column is in the other table of the join. Run `DESCRIBE table_name;` |
| `Conversion Error` | You cast text that is not a number. Use `TRY_CAST` |
| `check` says `ERROR` for only one ticket | The other tickets are still checked; fix that query and run `check` again |
| `check` says "No practice day started" | Run `start` first |
| I changed the database and want a clean start | `python python/practice.py start day1` resets it, or `make pipeline` |
| I want to repeat a day | `python python/practice.py start day2 --seed 5` (use the same seed) |
| The numbers differ from my friend's | Different seed. Compare with `--seed` |
| A semicolon inside a comment breaks the run | Do not write `;` inside `--` comments |

If you want to understand how the checker works: it runs your SQL and the reference SQL, rounds numbers, sorts the
rows (unless the ticket asks for an order) and compares. It is in `python/practice.py`; the tickets are in
`python/practice_tickets.py`. It is tested in `tests/test_practice.py`.
