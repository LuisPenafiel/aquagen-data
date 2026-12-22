# A day in the job

This is a simulation of a normal working day for the person who looks after the genetic data of a
breeding programme. You do the day with real commands on the database built in Days 1 to 7.

**In one sentence:** the sources (hatchery, farm, laboratory) send data and make mistakes; your job is to
load it without losing anything, find the problems, get them corrected, keep a record of every change,
answer questions from colleagues, and make sure the genetic evaluation runs on data that can be trusted.

## Before you start

The week's data must already be loaded and cleaned (Days 3 and 4). If you have not run it for a while:

```bash
make pipeline
```

Everything you do today is saved in the working database, so you can stop and continue later.

## The rules of the job

1. **Raw data is never edited.** A file is loaded as it arrived. If something is wrong, you ask the source.
2. **Every change leaves a trace.** Who sent it, when it was loaded, what changed from which value to which.
3. **A file is loaded once.** Loading the same file twice counts everything twice.
4. **Corrections get the same checks as any other data.** The source can be wrong too.
5. **After every change, check again.** Integrity checks first, then the evaluation.
6. **Tell the source what is wrong,** with file, line and record, so they can find it in minutes.

## The day

| Time | What happens | What you do | Command |
|---|---|---|---|
| 08:30 | Answers arrive from the hatchery and the farm | read what arrived | `python python/workday_deliveries.py` |
| 08:45 | Request 1 from the breeding manager | wait, it needs fresh breeding values | (later, 14:00) |
| 09:00 | Load the files | copy them as they are, with a log line | `python python/load_inbox.py` |
| 09:15 | Morning check | did every file load, once, with the right number of rows? | `python python/run_sql.py sql/11_morning_checks.sql --db warehouse` |
| 09:30 | Check and apply the corrections | accept the good ones, refuse the bad ones with a reason | `python python/apply_corrections.py` |
| 10:00 | Read the report | which corrections were refused, what is still open | open `reports/corrections_report.md` |
| 10:15 to 13:00 | Requests 2, 3 and 4 | answer with SQL | `python python/run_sql.py sql/12_requests.sql --db warehouse` |
| 14:00 | Re-estimate breeding values | the pedigree changed, so the evaluation is out of date | `python python/genetic_evaluation.py` |
| 14:30 | Request 1 and Request 5 | broodstock candidates, open problems | `python python/run_sql.py sql/12_requests.sql --db warehouse` |
| 16:00 | Weekly report and messages | send each source its list | `python python/weekly_report.py` |

Or all at once: `make workday`.

## 08:30 What arrived

Two files, in the format each source always uses:

- `hatchery_corrections.csv` (comma separated): the correct sire, dam or birth date for animals that were reported
  last week. Columns: `animal_id`, `field`, `new_value`, `note`.
- `farm_remeasure.csv` (semicolon separated, decimal comma): new weights and lengths for rows that were quarantined.

In real life the files just appear in a shared folder or in your mail. Here the script creates them from the clean
answer key, the way a source would answer if it looked up the right values. Like in real life, the answers are not
perfect: some questions are not answered, and a few answers are wrong.

## 09:00 Load and check the load

`load_inbox.py` copies each file as text into a staging table and writes a line in `data_load_log`. Run it a second time:
it will say *already loaded* and do nothing. That is rule 3.

The morning check (`sql/11_morning_checks.sql`) answers six questions: what loaded, did anything fail, was anything loaded
twice, do the rows in the log equal the rows in staging, what was rejected, what is open. Learn this routine: it is
the first thing to do every day, before any analysis.

## 09:30 Corrections

`apply_corrections.py` goes through every correction one by one. Examples of what it checks:

| Correction | Accepted if |
|---|---|
| a new sire or dam | the parent exists, has the right sex, is older than the animal, is not the animal itself |
| a birth date | it is a real date, no measurement is before it, no parent is younger, no offspring is older |
| a new weight or length | the animal exists, unit and range are right, the date is after birth, the animal has no record for that trait yet |

Accepted corrections change the final table and write a row to `data_corrections` with the old and the new value.
Rejected ones change nothing and keep the reason. With the default simulation about 134 corrections are applied and
7 are refused, among them a sire that is a female, a parent younger than the animal, and a date that does not exist (30 February).

Afterwards the eight integrity checks of the final tables run again. They must all pass.

The view `v_issue_status` links every data quality issue with the corrections: `automatic` (the pipeline fixed it),
`resolved` (a correction was applied) or `open` (the source still owes the answer).

## Requests

These arrive during the day as messages. Each one is a SQL query in `sql/12_requests.sql`.

| Time | From | Request |
|---|---|---|
| 08:45 | Breeding manager | The 5 best males and 5 best females of the last generation by breeding value, with inbreeding below 0.05 |
| 10:15 | Laboratory manager | How many animals are genotyped in each generation? |
| 11:30 | Farm manager | Mean weight of each site in each generation |
| 13:00 | Hatchery | Which animals still have an unknown sire or dam? |
| 15:00 | Director | How many data problems are still open and who owes us what? |

A good answer is a table, not an essay. Check the numbers against the weekly report before you send them.

## 14:00 Re-estimate

The pedigree changed (about 60 parent links were restored), so the breeding values from the morning are out of date.
`genetic_evaluation.py` runs again. In the simulation the accuracy goes up a little, because the pedigree is more complete.
Request 1 is answered after this step, never before.

## 16:00 Weekly report and messages to the sources

`weekly_report.py` writes `reports/weekly_report.md` and, in `data/outbox/`, a CSV of open issues for each source
and a draft message to go with it. The script does not send anything: you read the message, you send it.

## What this teaches about the role

- Most of the work is **checking and communicating**, not analysis.
- A good routine is the same every day: load, check, correct, answer, report.
- Traceability makes the work possible: when the director asks "where does this number come from?", the log answers.
- The evaluation is only as good as the pedigree and the phenotypes. Data quality work is genetic work.

## Re-running the day

`make clean && make pipeline && make workday` builds everything again from zero. You can also run
`python python/promote.py` and then `python python/apply_corrections.py`: the final tables are rebuilt from the raw
data and the staged correction files are applied again, with the same result.
