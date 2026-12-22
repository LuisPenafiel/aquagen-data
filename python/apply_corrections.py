"""Day 8, 09:30: check the corrections sent by the sources and apply the good ones.

Every correction row goes through the same rules as normal data (the sire must be male and older,
a weight must be between 50 and 1500 g, a measurement cannot be before birth...):

    accepted  the final table is changed, and the old and new value are written to data_corrections
    rejected  nothing is changed; the reason is written to data_corrections and to the report,
              so that it can be sent back to the source

Raw staging tables are never touched. If promote.py rebuilds the final tables, run this script
again: the staged correction files are still there.

Usage:
    python python/apply_corrections.py
"""

import sys
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import promote  # noqa: E402  (its FINAL_CHECKS are the integrity rules of the final tables)

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
TRUTH = ROOT / "data" / "aquagen.duckdb"
SQL_FILE = ROOT / "sql" / "10_corrections.sql"
REPORT = ROOT / "reports" / "corrections_report.md"

SAME_VALUE = "the database already has this value"
PARENT_FIELDS = {"sire_id": ("M", "sire"), "dam_id": ("F", "dam")}
TRAIT_UNIT = {"body_weight": "g", "body_length": "cm"}
TRAIT_RANGE = {"body_weight": (50, 1500), "body_length": (10, 60)}


# ------------------------------------------------------------------ rules for one correction
def to_int(text):
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def check_animal_correction(con, animal_id, field, value):
    """Return the reason why this correction must be refused, or None if it is acceptable."""
    animal_id = to_int(animal_id)
    if animal_id is None:
        return "animal id is not a number"
    animal = con.execute(
        "SELECT sex, birth_date, sire_id, dam_id FROM animals WHERE animal_id = ?", [animal_id]
    ).fetchone()
    if animal is None:
        return "animal is not in the animals table"
    sex, birth_date, sire_id, dam_id = animal

    if field in PARENT_FIELDS:
        wanted_sex, role = PARENT_FIELDS[field]
        parent_id = to_int(value)
        if parent_id is None:
            return "parent id is not a number"
        if parent_id == animal_id:
            return "an animal cannot be its own parent"
        parent = con.execute(
            "SELECT sex, birth_date FROM animals WHERE animal_id = ?", [parent_id]
        ).fetchone()
        if parent is None:
            return "parent is not in the animals table"
        if parent[0] != wanted_sex:
            return f"{role} is not {'male' if wanted_sex == 'M' else 'female'}"
        if parent[1] >= birth_date:
            return "parent is not older than the animal"
        if parent_id == (sire_id if field == "sire_id" else dam_id):
            return SAME_VALUE
        return None

    if field == "birth_date":
        new_date = con.execute("SELECT TRY_CAST(? AS DATE)", [str(value).strip()]).fetchone()[0]
        if new_date is None:
            return "not a valid date"
        if new_date == birth_date:
            return SAME_VALUE
        queries = [
            ("SELECT COUNT(*) FROM phenotypes WHERE animal_id = ? AND measured_on < ?",
             "a measurement is dated before this birth date"),
            ("SELECT COUNT(*) FROM animals p JOIN animals a ON p.animal_id IN (a.sire_id, a.dam_id) "
             "WHERE a.animal_id = ? AND p.birth_date >= ?",
             "a parent would not be older than the animal"),
            ("SELECT COUNT(*) FROM animals WHERE (sire_id = ? OR dam_id = ?) AND birth_date <= ?",
             "an offspring would be older than the animal"),
        ]
        for sql, reason in queries:
            params = [animal_id, animal_id, new_date] if sql.count("?") == 3 else [animal_id, new_date]
            if con.execute(sql, params).fetchone()[0] > 0:
                return reason
        return None

    return "unknown field (allowed: sire_id, dam_id, birth_date)"


def check_phenotype_correction(con, animal_id, trait, value, unit, measured_on):
    """Return (reason, parsed) where parsed = (animal_id, number, date) when the row is acceptable."""
    animal_id = to_int(animal_id)
    if animal_id is None:
        return "animal id is not a number", None
    birth = con.execute("SELECT birth_date FROM animals WHERE animal_id = ?", [animal_id]).fetchone()
    if birth is None:
        return "animal is not in the animals table", None
    if trait not in TRAIT_UNIT:
        return "unknown trait", None
    try:
        number = float(str(value).replace(",", ".").strip())
    except ValueError:
        return "value is not a number", None
    if unit != TRAIT_UNIT[trait]:
        return f"unit must be {TRAIT_UNIT[trait]}", None
    low, high = TRAIT_RANGE[trait]
    if not low <= number <= high:
        return f"value outside {low}-{high} {unit}", None
    date = con.execute("SELECT CAST(TRY_STRPTIME(?, '%d/%m/%Y') AS DATE)", [str(measured_on).strip()]).fetchone()[0]
    if date is None:
        return "date is not in the format dd/mm/yyyy", None
    if date < birth[0]:
        return "measured before the animal was born", None
    already = con.execute(
        "SELECT COUNT(*) FROM phenotypes WHERE animal_id = ? AND trait = ?", [animal_id, trait]
    ).fetchone()[0]
    if already:
        return f"the animal already has a {trait} record", None
    return None, (animal_id, number, date)


# ------------------------------------------------------------------ processing the staged files
def processed(con):
    return set(con.execute("SELECT source_file, source_line FROM data_corrections").fetchall())


def log(con, source_file, line, table, key, column, old, new, status, reason):
    con.execute(
        """
        INSERT INTO data_corrections
            (source_file, source_line, target_table, record_key, column_name, old_value, new_value,
             status, reason, processed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [source_file, line, table, key, column, old, new, status, reason, datetime.now()],
    )


def process_animal_corrections(con):
    rows = con.execute(
        """
        SELECT l.source_file, c._row_number, c.animal_id, c.field, c.new_value, c._load_id
        FROM stg_corrections_animals c JOIN data_load_log l ON l.load_id = c._load_id
        ORDER BY (c.field <> 'birth_date'), c._load_id, c._row_number   -- dates first: parents are checked against them
        """
    ).fetchall()
    done = processed(con)
    for source_file, line, animal_id, field, value, _ in rows:
        if (source_file, line) in done:
            continue
        reason = check_animal_correction(con, animal_id, field, value)
        key = str(animal_id).strip()
        if reason == SAME_VALUE:
            # The source confirms what we already have (for example an estimated birth date that
            # turned out to be right). Nothing to change, but the issue is resolved.
            log(con, source_file, line, "animals", key, field, str(value).strip(), str(value).strip(),
                "applied", "confirmed: the database already had this value")
            continue
        if reason:
            log(con, source_file, line, "animals", key, field, None, value, "rejected", reason)
            continue
        old = con.execute(f"SELECT {field} FROM animals WHERE animal_id = ?", [int(animal_id)]).fetchone()[0]
        new = str(value).strip()
        new_sql = new if field == "birth_date" else int(new)
        con.execute(f"UPDATE animals SET {field} = ? WHERE animal_id = ?", [new_sql, int(animal_id)])
        log(con, source_file, line, "animals", key, field, None if old is None else str(old), new, "applied", None)


def process_phenotype_corrections(con):
    rows = con.execute(
        """
        SELECT l.source_file, c._row_number, c.animal_id, c.trait, c.value, c.unit, c.measured_on, c._load_id
        FROM stg_corrections_phenotypes c JOIN data_load_log l ON l.load_id = c._load_id
        ORDER BY c._load_id, c._row_number
        """
    ).fetchall()
    done = processed(con)
    for source_file, line, animal_id, trait, value, unit, measured_on, load_id in rows:
        if (source_file, line) in done:
            continue
        reason, parsed = check_phenotype_correction(con, animal_id, trait, value, unit, measured_on)
        key = f"{str(animal_id).strip()}|{trait}"
        if reason:
            log(con, source_file, line, "phenotypes", key, "value", None, value, "rejected", reason)
            continue
        animal, number, date = parsed
        con.execute(
            "INSERT INTO phenotypes (phenotype_id, animal_id, trait, value, unit, measured_on, load_id) "
            "SELECT COALESCE(MAX(phenotype_id), 0) + 1, ?, ?, ?, ?, ?, ? FROM phenotypes",
            [animal, trait, number, unit, date, load_id],
        )
        log(con, source_file, line, "phenotypes", key, "value", None, f"{number} {unit}", "applied", None)


# ------------------------------------------------------------------ report
def table_md(df):
    if df.empty:
        return "_none_"
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "|".join("---" for _ in df.columns) + "|"]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def compare_with_answer_key(con):
    """Only possible in this simulation: how close are the final tables to the clean data?"""
    if not TRUTH.exists():
        return None
    con.execute(f"ATTACH '{TRUTH}' AS key (READ_ONLY)")
    try:
        row = con.execute(
            """
            SELECT
              COUNT(*) FILTER (WHERE a.sire_id IS DISTINCT FROM t.sire_id),
              COUNT(*) FILTER (WHERE a.dam_id IS DISTINCT FROM t.dam_id),
              COUNT(*) FILTER (WHERE a.birth_date <> t.birth_date)
            FROM animals a JOIN key.animals t USING (animal_id)
            """
        ).fetchone()
        missing = con.execute(
            """
            SELECT COUNT(*) FROM key.phenotypes t
            WHERE NOT EXISTS (SELECT 1 FROM phenotypes p
                              WHERE p.animal_id = t.animal_id AND p.trait = t.trait)
            """
        ).fetchone()[0]
    finally:
        con.execute("DETACH key")
    return {"sire": row[0], "dam": row[1], "birth_date": row[2], "phenotypes": missing}


def write_report(con, key_check, checks):
    summary = con.execute(
        """
        SELECT source_file AS file,
               COUNT(*) FILTER (WHERE status = 'applied')  AS applied,
               COUNT(*) FILTER (WHERE status = 'rejected') AS rejected
        FROM data_corrections GROUP BY source_file ORDER BY source_file
        """
    ).fetchdf()
    rejected = con.execute(
        """
        SELECT source_file AS file, source_line AS line, record_key AS record, column_name AS field,
               new_value AS "value sent", reason
        FROM data_corrections WHERE status = 'rejected' ORDER BY source_file, source_line
        """
    ).fetchdf()
    status = con.execute(
        "SELECT source, status, COUNT(*) AS issues FROM v_issue_status GROUP BY ALL ORDER BY source, status"
    ).fetchdf()
    lines = [
        "# Corrections report",
        "",
        "Generated by `python/apply_corrections.py`. Every correction sent by a source is checked with the same "
        "rules as normal data. Accepted ones change the final tables; rejected ones change nothing and go "
        "back to the source with the reason.",
        "",
        "## Result by file",
        "",
        table_md(summary),
        "",
        "## Rejected corrections (to send back)",
        "",
        table_md(rejected),
        "",
        "## Where the data quality issues stand now",
        "",
        table_md(status),
        "",
        "`automatic` = fixed by the pipeline, `resolved` = a correction was applied, `open` = the source still owes an answer.",
        "",
        "## Integrity checks on the final tables after the corrections",
        "",
        table_md(pd.DataFrame(checks)),
        "",
    ]
    if key_check:
        lines += [
            "## Check against the answer key (only possible because the data is simulated)",
            "",
            f"Differences from the clean data that remain: {key_check['sire']} sire links, "
            f"{key_check['dam']} dam links, {key_check['birth_date']} birth dates, "
            f"{key_check['phenotypes']} measurements still missing.",
            "",
        ]
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines))


def main():
    if not WAREHOUSE.exists():
        raise SystemExit("Run the pipeline first: make pipeline")
    con = duckdb.connect(str(WAREHOUSE))
    con.execute(SQL_FILE.read_text())
    n_staged = con.execute(
        "SELECT (SELECT COUNT(*) FROM stg_corrections_animals) + (SELECT COUNT(*) FROM stg_corrections_phenotypes)"
    ).fetchone()[0]
    if n_staged == 0:
        raise SystemExit("No correction files loaded. Run first: python python/load_inbox.py")
    if con.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 0:
        raise SystemExit("The final tables are empty. Run first: python python/promote.py")

    con.execute("BEGIN")
    process_animal_corrections(con)
    process_phenotype_corrections(con)
    con.execute("COMMIT")

    print("09:30  Corrections checked and applied\n")
    summary = con.execute(
        """
        SELECT source_file AS file,
               COUNT(*) FILTER (WHERE status = 'applied')  AS applied,
               COUNT(*) FILTER (WHERE status = 'rejected') AS rejected
        FROM data_corrections GROUP BY source_file ORDER BY source_file
        """
    ).fetchdf()
    print(summary.to_string(index=False))
    print("\nWhy corrections were rejected:")
    reasons = con.execute(
        "SELECT reason, COUNT(*) AS n FROM data_corrections WHERE status = 'rejected' GROUP BY reason ORDER BY n DESC, reason"
    ).fetchdf()
    print(reasons.to_string(index=False) if len(reasons) else "  (none)")

    print("\nIntegrity checks on the final tables (all must be 0):")
    checks = []
    for label, sql in promote.FINAL_CHECKS:
        n = con.execute(sql).fetchone()[0]
        checks.append({"check": label, "problems": n, "result": "PASS" if n == 0 else "FAIL"})
        print(f"  {'PASS' if n == 0 else 'FAIL'}  {label:<36}{n:>4}")

    write_report(con, compare_with_answer_key(con), checks)
    con.close()
    print(f"\nReport written to {REPORT.relative_to(ROOT)}")
    if any(c["result"] == "FAIL" for c in checks):
        raise SystemExit("Integrity checks failed after the corrections.")
    print("Next: python python/genetic_evaluation.py  (the pedigree changed, so re-estimate the breeding values)")


if __name__ == "__main__":
    main()
