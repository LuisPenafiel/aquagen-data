"""The practice tickets: small work requests on the database, with a reference solution for each.

Used by python/practice.py. A ticket is one of three kinds:

    query   you write a SELECT; the checker runs it and compares the result with the reference SQL
    action  you run a procedure (a script); the checker looks at the database or at the files
    free    you write something (an email); there is nothing to check, a model answer is shown

Many tickets have parameters that change with the seed (a generation, a threshold, a SNP), so the
same day can be repeated with different answers: `python python/practice.py start day2 --seed 5`.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Ticket:
    key: str                         # short unique name
    title: str                       # what the colleague asks (may use {parameters})
    kind: str = "query"              # query | action | free
    returns: str = ""                # columns expected in the answer
    hint: str = ""
    sql: str = ""                    # reference solution (may use {parameters})
    digits: int = 1                  # numbers are compared after rounding to this many decimals
    ordered: bool = False            # True when the order of the rows matters
    params: Optional[Callable] = None    # (con, rng) -> dict of parameters
    check: Optional[Callable] = None     # actions: (con, state) -> (ok, message)
    model_answer: str = ""           # free tickets
    topics: list = field(default_factory=list)


# ------------------------------------------------------------------ parameter helpers
def pick_threshold(con, rng, candidates, sql_template, low, high, **fixed):
    """Choose a threshold so that the reference query returns between `low` and `high` rows."""
    options = list(candidates)
    rng.shuffle(options)
    for value in options:
        n = len(con.execute(sql_template.format(value=value, **fixed)).fetchall())
        if low <= n <= high:
            return value
    return options[0]


def pick_combination(con, rng, options, sql_template, low, high, scalar=False):
    """Choose a combination of parameters (a dict) whose reference result has a sensible size."""
    options = list(options)
    rng.shuffle(options)
    for params in options:
        rows = con.execute(sql_template.format(**params)).fetchall()
        size = rows[0][0] if scalar else len(rows)
        if low <= size <= high:
            return params
    return options[0]


# ------------------------------------------------------------------ action checks
def check_inbox_loaded(con, state):
    n = con.execute(
        "SELECT COUNT(*) FROM data_load_log WHERE status = 'OK' "
        "AND source_file IN ('hatchery_corrections.csv', 'farm_remeasure.csv')"
    ).fetchone()[0]
    return n == 2, "both files are in data_load_log" if n == 2 else f"{n} of 2 inbox files are loaded"


def check_corrections_applied(con, state):
    n = con.execute("SELECT COUNT(*) FROM data_corrections").fetchone()[0]
    return n > 0, f"{n} corrections have a decision" if n else "data_corrections is empty"


def check_evaluation_rerun(con, state):
    tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    if "breeding_values" not in tables:
        return False, "the table breeding_values does not exist (run genetic_evaluation.py)"
    n = con.execute("SELECT COUNT(*) FROM breeding_values").fetchone()[0]
    return n > 0, f"breeding_values has {n} rows"


def check_weekly_report(con, state):
    report = ROOT / "reports" / "weekly_report.md"
    if not report.exists():
        return False, "reports/weekly_report.md does not exist"
    if report.stat().st_mtime < state.get("started_at", 0):
        return False, "reports/weekly_report.md is older than this practice day (run weekly_report.py)"
    lists = list((ROOT / "data" / "outbox").glob("*_open_issues.csv"))
    return len(lists) == 3, "report and the three lists for the sources are there" if len(lists) == 3 else "the lists in data/outbox/ are missing"


# ------------------------------------------------------------------ the tickets
T = {}


def add(ticket):
    T[ticket.key] = ticket
    return ticket


# ---- Day 1: Monday, loads and corrections ------------------------------------------------
add(Ticket(
    "load_inbox", "The hatchery and the farm have answered. Their files are in data/inbox/. Load them with "
    "`python python/load_inbox.py`.", kind="action", check=check_inbox_loaded,
    hint="One command. Then run it a second time and see what it says about files already loaded.",
    topics=["procedure"]))
add(Ticket(
    "loaded_rows", "Morning check: which files came from the inbox and how many rows does each have?",
    returns="source_file, rows_loaded",
    hint="data_load_log. The inbox files are hatchery_corrections.csv and farm_remeasure.csv.",
    sql="SELECT source_file, rows_loaded FROM data_load_log "
        "WHERE source_file IN ('hatchery_corrections.csv', 'farm_remeasure.csv')",
    topics=["select", "where"]))
add(Ticket(
    "load_health", "Morning check: one row with two numbers. How many loads failed, and how many files were loaded more than once?",
    returns="failed_loads, files_loaded_twice (two columns, one row)",
    hint="Two scalar subqueries in one SELECT. A file loaded twice appears twice with status OK: GROUP BY and HAVING.",
    sql="SELECT (SELECT COUNT(*) FROM data_load_log WHERE status <> 'OK'), "
        "(SELECT COUNT(*) FROM (SELECT source_file FROM data_load_log WHERE status = 'OK' "
        "GROUP BY source_file HAVING COUNT(*) > 1))",
    topics=["subquery", "group by", "having"]))
add(Ticket(
    "apply", "Check and apply the corrections with `python python/apply_corrections.py`. Read the output and "
    "reports/corrections_report.md.", kind="action", check=check_corrections_applied,
    hint="Look at the rejected corrections and their reasons. Would you have refused the same ones?",
    topics=["procedure"]))
add(Ticket(
    "applied_rejected", "How many corrections were applied and how many were rejected, per file?",
    returns="source_file, applied, rejected",
    hint="data_corrections. COUNT(*) FILTER (WHERE status = 'applied') is one way to count conditionally.",
    sql="SELECT source_file, COUNT(*) FILTER (WHERE status = 'applied'), COUNT(*) FILTER (WHERE status = 'rejected') "
        "FROM data_corrections GROUP BY source_file",
    topics=["group by", "filter"]))
add(Ticket(
    "rejected_reasons", "Why were corrections rejected? One row per reason with the number of corrections.",
    returns="reason, n",
    hint="Only rejected rows have a reason. GROUP BY reason.",
    sql="SELECT reason, COUNT(*) FROM data_corrections WHERE status = 'rejected' GROUP BY reason",
    topics=["group by"]))
add(Ticket(
    "still_unknown_parent", "The hatchery asks: which animals (not founders) still have an unknown sire or dam?",
    returns="animal_id, generation",
    hint="Founders are generation 0. A missing parent is NULL.",
    sql="SELECT animal_id, generation FROM animals WHERE generation > 0 AND (sire_id IS NULL OR dam_id IS NULL)",
    topics=["null", "where"]))
add(Ticket(
    "open_by_source", "The director asks: how many data problems are still open for each source?",
    returns="source, open_issues",
    hint="The view v_issue_status has a status column: automatic, resolved or open.",
    sql="SELECT source, COUNT(*) FROM v_issue_status WHERE status = 'open' GROUP BY source",
    topics=["view", "group by"]))
add(Ticket(
    "rerun_evaluation", "The pedigree changed. Re-estimate the breeding values: `python python/genetic_evaluation.py`.",
    kind="action", check=check_evaluation_rerun,
    hint="It takes about 10 seconds. Why does a change in the pedigree make the old estimates out of date?",
    topics=["procedure"]))
add(Ticket(
    "weekly", "End of the week: write the weekly report and the lists for the sources: `python python/weekly_report.py`. "
    "Open data/outbox/messages_to_sources.md.", kind="action", check=check_weekly_report,
    hint="The messages are drafts. Read them as if you were the person who has to send them.",
    topics=["procedure"]))

# ---- Day 2: Tuesday, pedigree -------------------------------------------------------------
add(Ticket(
    "animals_by_gen_sex", "How many animals are there in each generation, split by sex?",
    returns="generation, sex, n",
    hint="GROUP BY two columns.",
    sql="SELECT generation, sex, COUNT(*) FROM animals GROUP BY generation, sex",
    topics=["group by"]))
add(Ticket(
    "big_sires", "Which sires have at least {k} offspring in generation {g}?",
    returns="sire_id, offspring",
    hint="Filter the animals of generation {g}, GROUP BY sire_id, then HAVING COUNT(*) >= {k}.",
    sql="SELECT sire_id, COUNT(*) FROM animals WHERE generation = {g} AND sire_id IS NOT NULL "
        "GROUP BY sire_id HAVING COUNT(*) >= {k}",
    params=lambda con, rng: {
        "g": (g := rng.choice([1, 2, 3])),
        "k": pick_threshold(
            con, rng, range(6, 25),
            "SELECT sire_id FROM animals WHERE generation = {g} AND sire_id IS NOT NULL GROUP BY sire_id HAVING COUNT(*) >= {value}",
            4, 40, g=g),
    },
    topics=["group by", "having"]))
add(Ticket(
    "fullsib_groups", "Full sibs share both parents. In generation {g}, which pairs of parents have at least {m} offspring together?",
    returns="sire_id, dam_id, offspring",
    hint="GROUP BY sire_id, dam_id. Ignore animals whose parents are unknown.",
    sql="SELECT sire_id, dam_id, COUNT(*) FROM animals WHERE generation = {g} AND sire_id IS NOT NULL "
        "AND dam_id IS NOT NULL GROUP BY sire_id, dam_id HAVING COUNT(*) >= {m}",
    params=lambda con, rng: pick_combination(
        con, rng, [{"g": g, "m": m} for g in (1, 2, 3) for m in (2, 3)],
        "SELECT sire_id, dam_id FROM animals WHERE generation = {g} AND sire_id IS NOT NULL AND dam_id IS NOT NULL "
        "GROUP BY sire_id, dam_id HAVING COUNT(*) >= {m}", 3, 80),
    topics=["group by", "having"]))
add(Ticket(
    "inbred", "The breeding manager wants the animals with an inbreeding coefficient above {t}.",
    returns="animal_id, inbreeding",
    hint="The table breeding_values has an inbreeding column. If it is missing, run genetic_evaluation.py.",
    digits=4,
    sql="SELECT animal_id, inbreeding FROM breeding_values WHERE inbreeding > {t}",
    params=lambda con, rng: {"t": rng.choice([0.03, 0.06, 0.1])},
    topics=["select", "where"]))
add(Ticket(
    "raw_sex", "Error hunt in the RAW table stg_animals: which rows have a sex that is not exactly 'M' or 'F'?",
    returns="_row_number",
    hint="stg_animals has text columns and the column _row_number. Compare with IN ('M', 'F').",
    sql="SELECT _row_number FROM stg_animals WHERE sex IS NULL OR sex NOT IN ('M', 'F')",
    topics=["error hunting"]))
add(Ticket(
    "raw_self_parent", "Error hunt in stg_animals: which animals are listed as their own sire or dam?",
    returns="animal_id",
    hint="All columns are text. Compare animal_id with sire_id and with dam_id.",
    sql="SELECT animal_id FROM stg_animals WHERE animal_id = sire_id OR animal_id = dam_id",
    topics=["error hunting"]))
add(Ticket(
    "raw_unknown_parent", "Error hunt in stg_animals: which rows name a sire or dam that is not in the animal list?",
    returns="_row_number",
    hint="sire_id NOT IN (SELECT animal_id FROM stg_animals). Remember that NULL parents are not errors.",
    sql="SELECT _row_number FROM stg_animals WHERE (sire_id IS NOT NULL AND sire_id NOT IN (SELECT animal_id FROM stg_animals)) "
        "OR (dam_id IS NOT NULL AND dam_id NOT IN (SELECT animal_id FROM stg_animals))",
    topics=["error hunting", "subquery"]))
add(Ticket(
    "parent_generations", "For animals of generation 3 with both parents known: in which generations were the sire and the dam born?",
    returns="sire_generation, dam_generation, n",
    hint="Join animals to itself twice: once for the sire, once for the dam.",
    sql="SELECT s.generation, d.generation, COUNT(*) FROM animals a "
        "JOIN animals s ON s.animal_id = a.sire_id JOIN animals d ON d.animal_id = a.dam_id "
        "WHERE a.generation = 3 GROUP BY s.generation, d.generation",
    topics=["self join"]))

# ---- Day 3: Wednesday, weights --------------------------------------------------------------
add(Ticket(
    "weight_gen_site", "The farm manager asks for the mean body weight (g) per generation and per site.",
    returns="generation, site, mean_weight",
    hint="phenotypes joins animals (animal_id) and animals joins batches (batch_id).",
    sql="SELECT a.generation, b.site, AVG(p.value) FROM phenotypes p JOIN animals a USING (animal_id) "
        "JOIN batches b USING (batch_id) WHERE p.trait = 'body_weight' GROUP BY a.generation, b.site",
    topics=["join", "group by"]))
add(Ticket(
    "heavy", "How many animals of generation {g} weigh more than {x} g? (one number)",
    returns="n",
    hint="Count animals, not rows: there is one weight record per animal, but check with COUNT(DISTINCT animal_id).",
    sql="SELECT COUNT(DISTINCT p.animal_id) FROM phenotypes p JOIN animals a USING (animal_id) "
        "WHERE p.trait = 'body_weight' AND a.generation = {g} AND p.value > {x}",
    params=lambda con, rng: pick_combination(
        con, rng, [{"g": g, "x": x} for g in (1, 2, 3) for x in (550, 600, 650)],
        "SELECT COUNT(DISTINCT p.animal_id) FROM phenotypes p JOIN animals a USING (animal_id) "
        "WHERE p.trait = 'body_weight' AND a.generation = {g} AND p.value > {x}", 10, 900, scalar=True),
    topics=["join", "where"]))
add(Ticket(
    "raw_kg", "Error hunt in the RAW table stg_phenotypes: which rows are written in kg instead of g or cm?",
    returns="_row_number",
    hint="The column unit is text.",
    sql="SELECT _row_number FROM stg_phenotypes WHERE unit = 'kg'",
    topics=["error hunting"]))
add(Ticket(
    "raw_outliers", "Error hunt in stg_phenotypes: which body weights in grams are above 1500? The farm writes decimal commas (452,5).",
    returns="_row_number",
    hint="REPLACE(value, ',', '.') and TRY_CAST(... AS DOUBLE).",
    sql="SELECT _row_number FROM stg_phenotypes WHERE trait = 'body_weight' AND unit = 'g' "
        "AND TRY_CAST(REPLACE(value, ',', '.') AS DOUBLE) > 1500",
    topics=["error hunting", "cast"]))
add(Ticket(
    "raw_duplicates", "Error hunt in stg_phenotypes: which animal and trait combinations appear more than once?",
    returns="animal_id, trait, n",
    hint="GROUP BY animal_id, trait HAVING COUNT(*) > 1.",
    sql="SELECT animal_id, trait, COUNT(*) FROM stg_phenotypes GROUP BY animal_id, trait HAVING COUNT(*) > 1",
    topics=["error hunting", "having"]))
add(Ticket(
    "no_weight", "How many animals have no weight record, per generation?",
    returns="generation, n",
    hint="LEFT JOIN and look for NULL, or NOT EXISTS.",
    sql="SELECT a.generation, COUNT(*) FROM animals a WHERE NOT EXISTS "
        "(SELECT 1 FROM phenotypes p WHERE p.animal_id = a.animal_id AND p.trait = 'body_weight') GROUP BY a.generation",
    topics=["anti join"]))
add(Ticket(
    "condition_factor", "Mean Fulton condition factor K = 100 * weight / length^3 per generation (2 decimals). Only animals with both a weight and a length.",
    returns="generation, mean_k",
    hint="Join phenotypes twice, once for each trait, or use CASE WHEN in an aggregation per animal.",
    digits=2,
    sql="SELECT a.generation, AVG(100 * w.value / (l.value * l.value * l.value)) FROM animals a "
        "JOIN phenotypes w ON w.animal_id = a.animal_id AND w.trait = 'body_weight' "
        "JOIN phenotypes l ON l.animal_id = a.animal_id AND l.trait = 'body_length' GROUP BY a.generation",
    topics=["join", "arithmetic"]))
add(Ticket(
    "heaviest", "Who is the heaviest animal of each generation?",
    returns="generation, animal_id, weight",
    hint="A window function: RANK() OVER (PARTITION BY generation ORDER BY value DESC), then keep rank 1.",
    sql="SELECT generation, animal_id, value FROM (SELECT a.generation, a.animal_id, p.value, "
        "RANK() OVER (PARTITION BY a.generation ORDER BY p.value DESC) AS r FROM phenotypes p "
        "JOIN animals a USING (animal_id) WHERE p.trait = 'body_weight') WHERE r = 1",
    topics=["window function"]))
add(Ticket(
    "site_summary", "Generation {g}, {site}: how many animals were weighed and what is their mean weight?",
    returns="n_weighed, mean_weight",
    hint="Join to batches for the site.",
    sql="SELECT COUNT(DISTINCT p.animal_id), AVG(p.value) FROM phenotypes p JOIN animals a USING (animal_id) "
        "JOIN batches b USING (batch_id) WHERE p.trait = 'body_weight' AND a.generation = {g} AND b.site = '{site}'",
    params=lambda con, rng: {"g": rng.choice([0, 1, 2, 3]), "site": rng.choice(["Site_A", "Site_B"])},
    topics=["join", "aggregation"]))

# ---- Day 4: Thursday, laboratory --------------------------------------------------------------
add(Ticket(
    "genotyped_pct", "The laboratory manager asks: for each generation, how many animals are genotyped and what percentage is that?",
    returns="generation, genotyped, pct_genotyped (percentage with 1 decimal)",
    hint="LEFT JOIN lab_samples; COUNT(DISTINCT s.animal_id) over COUNT(*).",
    sql="SELECT a.generation, COUNT(DISTINCT s.animal_id), 100.0 * COUNT(DISTINCT s.animal_id) / COUNT(*) "
        "FROM animals a LEFT JOIN lab_samples s USING (animal_id) GROUP BY a.generation",
    topics=["left join"]))
add(Ticket(
    "low_dna", "Which DNA samples have a quality below {q}?",
    returns="sample_id",
    hint="The table lab_samples, column dna_quality. Samples of quality below about 1.7 are the weak ones.",
    digits=2,
    sql="SELECT sample_id FROM lab_samples WHERE dna_quality < {q}",
    params=lambda con, rng: {"q": rng.choice([1.7, 1.75, 1.8])},
    topics=["where"]))
add(Ticket(
    "raw_dna", "Error hunt in the RAW table stg_lab_samples: which samples have a DNA quality outside the possible range 1.0 to 2.5?",
    returns="sample_id",
    hint="Cast the text: TRY_CAST(dna_quality AS DOUBLE).",
    digits=2,
    sql="SELECT sample_id FROM stg_lab_samples WHERE TRY_CAST(dna_quality AS DOUBLE) NOT BETWEEN 1.0 AND 2.5",
    topics=["error hunting", "cast"]))
add(Ticket(
    "raw_codes", "Error hunt in stg_genotypes: which genotype values are not 0, 1, 2 or empty, and how many times does each appear?",
    returns="genotype, n",
    hint="The valid values are '0', '1', '2'. NULL means an empty call and is allowed.",
    sql="SELECT genotype, COUNT(*) FROM stg_genotypes WHERE genotype IS NOT NULL AND genotype NOT IN ('0', '1', '2') GROUP BY genotype",
    topics=["error hunting", "group by"]))
add(Ticket(
    "snp_missing", "Which SNPs have more than {k} missing calls in the final genotypes table?",
    returns="snp_id, missing",
    hint="A missing call is a row with genotype IS NULL.",
    sql="SELECT snp_id, COUNT(*) FROM genotypes WHERE genotype IS NULL GROUP BY snp_id HAVING COUNT(*) > {k}",
    params=lambda con, rng: {
        "k": pick_threshold(
            con, rng, range(8, 22),
            "SELECT snp_id FROM genotypes WHERE genotype IS NULL GROUP BY snp_id HAVING COUNT(*) > {value}", 3, 40)
    },
    topics=["group by", "having"]))
add(Ticket(
    "allele_freq", "Frequency of the alternative allele of SNP {snp} among the genotyped animals, with 3 decimals. "
    "Each genotype counts 0, 1 or 2 copies, so the frequency is the total number of copies divided by 2 x the number of called genotypes.",
    returns="frequency (one number)",
    hint="SUM(genotype) / (2.0 * COUNT(genotype)). COUNT(column) ignores NULL.",
    digits=3,
    sql="SELECT SUM(genotype) / (2.0 * COUNT(genotype)) FROM genotypes WHERE snp_id = {snp}",
    params=lambda con, rng: {"snp": rng.randint(1, 100)},
    topics=["aggregation", "null"]))
add(Ticket(
    "missing_by_sample", "Which samples have more than {p} missing calls out of their 100 SNPs?",
    returns="sample_id, missing",
    hint="Count rows with genotype IS NULL per sample.",
    sql="SELECT sample_id, COUNT(*) FROM genotypes WHERE genotype IS NULL GROUP BY sample_id HAVING COUNT(*) > {p}",
    params=lambda con, rng: {"p": rng.choice([2, 3, 4])},
    topics=["group by", "having"]))
add(Ticket(
    "raw_mendel", "STRETCH. The lab asks about the genotype conflict flagged for sample {sample}, SNP {snp}. "
    "In the RAW tables, what genotype does this sample have at this SNP, and what do the samples of its sire and its dam have? "
    "(Use the sire and dam from the animals table; NULL when the parent has no sample.)",
    returns="child_genotype, sire_genotype, dam_genotype",
    hint="stg_lab_samples links sample_id to animal_id (text). Join animals for the parents, then stg_lab_samples and stg_genotypes again for each parent.",
    sql="SELECT cg.genotype, sg.genotype, dg.genotype FROM stg_lab_samples cs "
        "JOIN animals a ON a.animal_id = CAST(cs.animal_id AS INTEGER) "
        "JOIN stg_genotypes cg ON cg.sample_id = cs.sample_id AND cg.snp_id = '{snp}' "
        "LEFT JOIN stg_lab_samples ss ON CAST(ss.animal_id AS INTEGER) = a.sire_id "
        "LEFT JOIN stg_genotypes sg ON sg.sample_id = ss.sample_id AND sg.snp_id = '{snp}' "
        "LEFT JOIN stg_lab_samples ds ON CAST(ds.animal_id AS INTEGER) = a.dam_id "
        "LEFT JOIN stg_genotypes dg ON dg.sample_id = ds.sample_id AND dg.snp_id = '{snp}' "
        "WHERE cs.sample_id = '{sample}'",
    params=lambda con, rng: dict(zip(
        ("sample", "snp"),
        rng.choice(con.execute(
            "SELECT split_part(record_key, '|', 1), split_part(record_key, '|', 2) FROM dq_issues "
            "WHERE check_name = 'mendelian_error' ORDER BY issue_id").fetchall()))),
    topics=["joins", "raw data"]))

# ---- Day 5: Friday, reporting ----------------------------------------------------------------------
add(Ticket(
    "kpis", "Weekly KPIs in one row: number of animals, percentage weighed (body weight), percentage genotyped (1 decimal each).",
    returns="animals, pct_weighed, pct_genotyped",
    hint="Scalar subqueries: (SELECT COUNT(DISTINCT animal_id) FROM phenotypes WHERE ...) * 100.0 / (SELECT COUNT(*) FROM animals).",
    sql="SELECT (SELECT COUNT(*) FROM animals), "
        "100.0 * (SELECT COUNT(DISTINCT animal_id) FROM phenotypes WHERE trait = 'body_weight') / (SELECT COUNT(*) FROM animals), "
        "100.0 * (SELECT COUNT(DISTINCT animal_id) FROM lab_samples) / (SELECT COUNT(*) FROM animals)",
    topics=["subquery"]))
add(Ticket(
    "candidates", "Broodstock candidates: the best 5 {sex} animals of the last generation by breeding value, with inbreeding below {t}. Best first.",
    returns="animal_id (best first)",
    hint="breeding_values (ebv_weight, inbreeding) joined to animals. ORDER BY ebv_weight DESC LIMIT 5.",
    ordered=True,
    sql="SELECT a.animal_id FROM animals a JOIN breeding_values b USING (animal_id) "
        "WHERE a.generation = (SELECT MAX(generation) FROM animals) AND a.sex = '{sex}' AND b.inbreeding < {t} "
        "ORDER BY b.ebv_weight DESC LIMIT 5",
    params=lambda con, rng: {"sex": rng.choice(["M", "F"]), "t": rng.choice([0.03, 0.05, 0.1])},
    topics=["join", "order by"]))
add(Ticket(
    "ebv_trend", "Genetic trend: the mean breeding value per generation.",
    returns="generation, mean_ebv",
    hint="breeding_values joined to animals.",
    sql="SELECT a.generation, AVG(b.ebv_weight) FROM animals a JOIN breeding_values b USING (animal_id) GROUP BY a.generation",
    topics=["join", "group by"]))
add(Ticket(
    "staged_vs_loaded", "For each data table, how many rows were staged, how many are in the final table, and how many were not loaded? "
    "(animals, phenotypes, lab_samples, genotypes)",
    returns="table_name, staged, loaded, not_loaded",
    hint="UNION ALL of four small SELECTs, each with two scalar subqueries.",
    sql="SELECT 'animals', (SELECT COUNT(*) FROM stg_animals), (SELECT COUNT(*) FROM animals), "
        "(SELECT COUNT(*) FROM stg_animals) - (SELECT COUNT(*) FROM animals) "
        "UNION ALL SELECT 'phenotypes', (SELECT COUNT(*) FROM stg_phenotypes), (SELECT COUNT(*) FROM phenotypes), "
        "(SELECT COUNT(*) FROM stg_phenotypes) - (SELECT COUNT(*) FROM phenotypes) "
        "UNION ALL SELECT 'lab_samples', (SELECT COUNT(*) FROM stg_lab_samples), (SELECT COUNT(*) FROM lab_samples), "
        "(SELECT COUNT(*) FROM stg_lab_samples) - (SELECT COUNT(*) FROM lab_samples) "
        "UNION ALL SELECT 'genotypes', (SELECT COUNT(*) FROM stg_genotypes), (SELECT COUNT(*) FROM genotypes), "
        "(SELECT COUNT(*) FROM stg_genotypes) - (SELECT COUNT(*) FROM genotypes)",
    topics=["union", "subquery"]))
add(Ticket(
    "open_by_check", "List the open issues by source and check, most frequent first within each source.",
    returns="source, check_name, open_issues",
    hint="v_open_issues is a view with only the open issues.",
    sql="SELECT source, check_name, COUNT(*) FROM v_open_issues GROUP BY source, check_name",
    topics=["view", "group by"]))
add(Ticket(
    "weekly_report", "Write the weekly report and the lists for the sources: `python python/weekly_report.py`.",
    kind="action", check=check_weekly_report,
    hint="Then open reports/weekly_report.md. Would you be comfortable sending it to your manager?",
    topics=["procedure"]))
add(Ticket(
    "email_lab", "FREE TASK. Write a short email (5 to 8 lines, in English) to the laboratory about the open items: "
    "which problems, how many, where to find the list, what you need from them and by when.",
    kind="free",
    hint="Look at data/outbox/messages_to_sources.md. Do not copy it: change it so it sounds like you.",
    model_answer=(
        "Subject: Open genotype items, week {week}\n\n"
        "Hi team,\n\n"
        "After this week's data check, 260 lab items are still open: 200 genotype calls with an invalid code, "
        "50 calls that conflict with the parents (possibly a swapped sample or a wrong parent), and 10 samples "
        "with a DNA quality value outside the possible range.\n"
        "The attached file lab_open_issues.csv has the file, line and sample/SNP of each one.\n"
        "Could you re-check them and send the corrected calls in the same file format by Thursday? "
        "I will load them on arrival and tell you what was accepted.\n\n"
        "Thanks,\n<your name>"),
    topics=["communication"]))


# ------------------------------------------------------------------ the practice days
DAYS = {
    "day1": ("Monday: loads and corrections",
             "The procedure of a normal morning: load, check, correct, re-evaluate, report.",
             ["load_inbox", "loaded_rows", "load_health", "apply", "applied_rejected", "rejected_reasons",
              "still_unknown_parent", "open_by_source", "rerun_evaluation", "weekly"]),
    "day2": ("Tuesday: pedigree",
             "Families, inbreeding and hunting errors in the raw pedigree file.",
             ["animals_by_gen_sex", "big_sires", "fullsib_groups", "inbred", "raw_sex", "raw_self_parent",
              "raw_unknown_parent", "parent_generations"]),
    "day3": ("Wednesday: weights",
             "Phenotypes: summaries by group, error hunting in the raw farm file, window functions.",
             ["weight_gen_site", "heavy", "raw_kg", "raw_outliers", "raw_duplicates", "no_weight",
              "condition_factor", "heaviest", "site_summary"]),
    "day4": ("Thursday: laboratory",
             "Samples and genotypes: coverage, DNA quality, invalid codes, allele frequency and a genotype conflict.",
             ["genotyped_pct", "low_dna", "raw_dna", "raw_codes", "snp_missing", "allele_freq",
              "missing_by_sample", "raw_mendel"]),
    "day5": ("Friday: reporting",
             "KPIs, candidates, trend, rows staged against loaded, open issues, weekly report and an email.",
             ["kpis", "candidates", "ebv_trend", "staged_vs_loaded", "open_by_check", "weekly_report", "email_lab"]),
}

# Everything that is a query, for the random "mix" day. Tickets of day 1 depend on files, so they are left out.
MIX_POOL = [k for day in ("day2", "day3", "day4", "day5") for k in DAYS[day][2] if T[k].kind == "query"]
