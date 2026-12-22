"""Day 8, 16:00: the weekly report and the lists to send back to each source.

Writes:
    reports/weekly_report.md               loads, data quality, corrections, coverage, open items
    data/outbox/<source>_open_issues.csv   one list per source (hatchery, farm, lab) with every open issue
    data/outbox/messages_to_sources.md     draft messages to go with the lists (nothing is sent)

Run python/apply_corrections.py first (and python/genetic_evaluation.py for the genetic section).

Usage:
    python python/weekly_report.py
"""

from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
REPORT = ROOT / "reports" / "weekly_report.md"
OUTBOX = ROOT / "data" / "outbox"

SOURCES = {
    "hatchery": "Hatchery team",
    "farm": "Farm team",
    "lab": "Laboratory team",
}

# What each check means, in words the source understands
ASK = {
    "unknown_parent": "the parent id does not exist in the animal list",
    "parent_not_older": "the parent is not older than its offspring",
    "self_parent": "the animal is listed as its own parent",
    "wrong_sex_parent": "the sire is a female or the dam is a male",
    "unknown_animal": "the animal id does not exist in the hatchery list",
    "missing_value": "the measurement is empty",
    "outlier_value": "the measurement is not plausible",
    "date_before_birth": "the measurement is dated before the animal was born",
    "dna_quality_out_of_range": "the DNA quality value is outside the possible range",
    "invalid_genotype_code": "the genotype code is not 0, 1 or 2",
    "mendelian_error": "the genotype cannot come from the parents (sample swap or wrong parent?)",
}


def table_md(df):
    if df.empty:
        return "_none_"
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "|".join("---" for _ in df.columns) + "|"]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def tables_in(con):
    return {r[0] for r in con.execute("SHOW TABLES").fetchall()}


def write_outbox(con):
    """One CSV per source with the open issues, and draft messages. Returns counts per source."""
    OUTBOX.mkdir(parents=True, exist_ok=True)
    open_issues = con.execute(
        """
        SELECT source, source_file, source_line, record_key, column_name, check_name, detail
        FROM v_open_issues ORDER BY source, check_name, source_line
        """
    ).df()
    counts = {}
    sent_corrections = {
        r[0] for r in con.execute(
            "SELECT DISTINCT CASE target_table WHEN 'animals' THEN 'hatchery' ELSE 'farm' END "
            "FROM data_corrections WHERE status = 'applied'"
        ).fetchall()
    }
    messages = [
        "# Draft messages to the sources",
        "",
        "Drafts only: nothing has been sent. Each message goes with the CSV of the same name.",
        "",
    ]
    for source, team in SOURCES.items():
        items = open_issues[open_issues["source"] == source]
        items.drop(columns="source").to_csv(OUTBOX / f"{source}_open_issues.csv", index=False)
        counts[source] = len(items)
        by_check = items.groupby("check_name").size().sort_values(ascending=False)
        messages += [f"## {team}", ""]
        if items.empty:
            messages += ["Nothing open. No message needed.", ""]
            continue
        opening = "Thank you for the corrections." if source in sent_corrections else "After this week's data check,"
        messages += [
            f"Hello {team},",
            "",
            f"{opening} {len(items)} items are still open. The attached file "
            f"`{source}_open_issues.csv` lists them with the file name, line number and record, so you can find each one.",
            "",
        ]
        messages += [f"- {n} where {ASK.get(check, check)}" for check, n in by_check.items()]
        messages += ["", "Could you check these and send the corrected values in the same file format as before?", ""]
    (OUTBOX / "messages_to_sources.md").write_text("\n".join(messages))
    return counts


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run the pipeline first: make pipeline")
    con = duckdb.connect(str(WAREHOUSE))
    if "v_issue_status" not in {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}:
        raise SystemExit("Run first: python python/load_inbox.py and python python/apply_corrections.py")
    tables = tables_in(con)

    today = date.today()
    year, week, _ = today.isocalendar()
    loads = con.execute(
        "SELECT load_id, source_file AS file, rows_loaded AS rows, status FROM data_load_log ORDER BY load_id"
    ).df()
    quality = con.execute(
        """
        SELECT source,
               COUNT(*) AS issues,
               COUNT(*) FILTER (WHERE status = 'automatic') AS automatic,
               COUNT(*) FILTER (WHERE status = 'resolved')  AS resolved,
               COUNT(*) FILTER (WHERE status = 'open')      AS open
        FROM v_issue_status GROUP BY source ORDER BY source
        """
    ).df()
    corrections = con.execute(
        """
        SELECT source_file AS file,
               COUNT(*) FILTER (WHERE status = 'applied')  AS applied,
               COUNT(*) FILTER (WHERE status = 'rejected') AS rejected
        FROM data_corrections GROUP BY source_file ORDER BY source_file
        """
    ).df()
    coverage = con.execute(
        """
        SELECT a.generation,
               COUNT(*) AS animals,
               ROUND(100.0 * COUNT(DISTINCT w.animal_id) / COUNT(*), 1) AS "weighed %",
               ROUND(100.0 * COUNT(DISTINCT s.animal_id) / COUNT(*), 1) AS "genotyped %",
               COUNT(*) FILTER (WHERE a.sire_id IS NULL OR a.dam_id IS NULL) AS "missing a parent"
        FROM animals AS a
        LEFT JOIN (SELECT DISTINCT animal_id FROM phenotypes WHERE trait = 'body_weight') AS w USING (animal_id)
        LEFT JOIN lab_samples AS s USING (animal_id)
        GROUP BY a.generation ORDER BY a.generation
        """
    ).df()
    counts = write_outbox(con)

    lines = [
        f"# Weekly data report, week {week} of {year}",
        "",
        f"Generated on {today.isoformat()} by `python/weekly_report.py`. All numbers come from the working database.",
        "",
        "## 1. Files loaded",
        "",
        table_md(loads),
        "",
        "## 2. Data quality issues by source",
        "",
        table_md(quality),
        "",
        "`automatic` = fixed by the pipeline, `resolved` = corrected by the source, `open` = waiting for the source.",
        "",
        "## 3. Corrections received",
        "",
        table_md(corrections),
        "",
        "Rejected corrections and the reason for each are in [corrections_report.md](corrections_report.md).",
        "",
        "## 4. Coverage by generation",
        "",
        table_md(coverage),
        "",
    ]
    if "breeding_values" in tables:
        genetic = con.execute(
            """
            SELECT a.generation, COUNT(*) AS animals, ROUND(AVG(b.ebv_weight), 1) + 0.0 AS "mean EBV (g)",
                   ROUND(AVG(b.inbreeding), 4) AS "mean inbreeding"
            FROM breeding_values b JOIN animals a USING (animal_id)
            GROUP BY a.generation ORDER BY a.generation
            """
        ).df()
        lines += [
            "## 5. Genetic level",
            "",
            table_md(genetic),
            "",
            "Method and accuracy: [genetic_evaluation.md](genetic_evaluation.md).",
            "",
        ]
    total_open = sum(counts.values())
    lines += [
        f"## {6 if 'breeding_values' in tables else 5}. Open items and next steps",
        "",
        f"**{total_open} issues are open.** Lists and draft messages were written to `data/outbox/` "
        f"({counts['hatchery']} for the hatchery, {counts['farm']} for the farm, {counts['lab']} for the laboratory).",
        "",
        "- Send each source its list and ask for the corrected values.",
        "- Load the answers when they arrive (`load_inbox.py`, `apply_corrections.py`).",
        "- Re-estimate the breeding values after every change in the pedigree (`genetic_evaluation.py`).",
        "",
    ]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines))
    con.close()

    print("16:00  Weekly report written")
    print(f"  {REPORT.relative_to(ROOT)}")
    print(f"  {OUTBOX.relative_to(ROOT)}/ ({', '.join(f'{k}: {v}' for k, v in counts.items())} open issues)")


if __name__ == "__main__":
    main()
