# Roadmap

Tick each box when the day is done and pushed.

- [x] **Day 0** – Create the repo and open a Codespace
- [x] **Day 1** – Environment (Python + R), folder structure, data model diagram
- [x] **Day 2** – SQL schema and data simulator (pedigree, phenotypes, genotypes)
- [x] **Day 3** – Incoming files with planted errors, staging load, load log
- [x] **Day 4** – Data quality checks, error report, and clean final tables
- [x] **Day 5** – R report with indicators: genetic trend, growth by family, heritability
- [x] **Day 6** – Excel workbook, `pytest` tests, GitHub Actions (tests run on every push)
- [x] **Day 7** – Genetic evaluation (BLUP and genomic prediction), files for evaluation software,
      `make` for the whole project, final English README, cloud notes (Azure / Snowflake)
- [ ] **Day 8** – A day in the job: a simulated working day on the database
      (corrections arrive, check the loads, apply them with an audit trail, answer requests,
      re-run the evaluation, weekly report and messages to the sources). See [a_day_in_the_job.md](a_day_in_the_job.md)
- [ ] **Day 8b** – Practice days: tickets with an automatic SQL checker, repeatable with new numbers.
      See [practice_workbook.md](practice_workbook.md). Tick this when you have passed each day once without the solution.

## Daily routine

1. Open your codespace (github.com/codespaces).
2. Do the day's work.
3. Save to GitHub:
   ```
   git add .
   git commit -m "short message about what you did"
   git push
   ```
4. Close the tab. The codespace stops by itself after a while.
