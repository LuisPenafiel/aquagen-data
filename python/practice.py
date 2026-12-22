"""Practice days: work tickets on the database, with an automatic checker.

You get a list of small requests like a colleague would send them ("which animals still have an
unknown sire?"). You write the SQL in a file, and the checker tells you whether your result matches
the reference solution. Repeat a day with another seed and the numbers change.

    python python/practice.py list                   the practice days
    python python/practice.py start day2             start a day (a random seed is chosen and shown)
    python python/practice.py start day2 --seed 5    the same day again, with the same numbers
    python python/practice.py status                 today's tickets
    python python/practice.py check                  check your answers
    python python/practice.py hint 3                 a hint for ticket 3
    python python/practice.py solution 3             the reference SQL for ticket 3 (try first!)
    python python/practice.py start mix              six random SQL tickets from days 2 to 5

Your answers go in practice/answers/<day>_seed<N>.sql. Read docs/practice_workbook.md first.
"""

import argparse
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import practice_tickets as pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "data" / "warehouse.duckdb"
ANSWERS = ROOT / "practice" / "answers"
STATE = ROOT / "practice" / "state.json"
SQL_CORRECTIONS = ROOT / "sql" / "10_corrections.sql"

MARKER = re.compile(r"^--\s*TICKET\s+(\d+)\b.*$", re.MULTILINE)


# ------------------------------------------------------------------ small helpers
def run_script(script, *args):
    result = subprocess.run([sys.executable, str(ROOT / "python" / script), *args], cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"{script} failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout


def connect(read_only=True):
    if not WAREHOUSE.exists():
        raise SystemExit("The working database does not exist. Run first: make pipeline")
    return duckdb.connect(str(WAREHOUSE), read_only=read_only)


def tables(con):
    return {r[0] for r in con.execute("SHOW TABLES").fetchall()}


def render(text, params):
    return text.format(**params) if text else text


def load_state():
    if not STATE.exists():
        raise SystemExit("No practice day started. Run: python python/practice.py start day1")
    return json.loads(STATE.read_text())


# ------------------------------------------------------------------ starting a day
def reset_baseline():
    """Back to the state after the first week: raw data loaded, validated, promoted, no corrections."""
    if not (ROOT / "data" / "incoming").exists() or not (ROOT / "data" / "aquagen.duckdb").exists():
        raise SystemExit("The data does not exist yet. Run first: make pipeline")
    print("Resetting the working database (about 15 seconds)...")
    for folder in ("inbox", "outbox"):
        target = ROOT / "data" / folder
        if target.exists():
            for f in target.glob("*"):
                f.unlink()
    for script in ("load_staging.py", "validate.py", "promote.py"):
        run_script(script)


def prepare_database(day):
    """Make sure the tables and views the tickets need exist."""
    con = connect(read_only=False)
    con.execute(SQL_CORRECTIONS.read_text())  # data_corrections, v_issue_status, v_open_issues
    have_values = "breeding_values" in tables(con)
    con.close()
    needs_values = day in ("day2", "day5", "mix")
    if needs_values and not have_values:
        print("Estimating breeding values (about 10 seconds)...")
        run_script("genetic_evaluation.py")


def choose_tickets(day, rng):
    if day == "mix":
        keys = rng.sample(pt.MIX_POOL, 6)
        return keys, "Mix: six random tickets", "A random set of SQL tickets from days 2 to 5."
    title, goal, keys = pt.DAYS[day]
    return list(keys), title, goal


def start(day, seed, reset):
    if day not in pt.DAYS and day != "mix":
        raise SystemExit(f"Unknown day '{day}'. Choose from: {', '.join(list(pt.DAYS) + ['mix'])}")
    if day == "day1" or reset:
        reset_baseline()
    prepare_database(day)
    if day == "day1":
        run_script("workday_deliveries.py", "--seed", str(seed))

    rng = random.Random(seed)
    keys, title, goal = choose_tickets(day, rng)
    con = connect()
    tickets = []
    for key in keys:
        ticket = pt.T[key]
        params = ticket.params(con, rng) if ticket.params else {}
        tickets.append({"key": key, "params": params})
    con.close()

    state = {"day": day, "seed": seed, "title": title, "goal": goal, "started_at": time.time(), "tickets": tickets}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1))
    path = write_answer_template(state)
    print(f"\n{title}  (seed {seed})")
    print(goal)
    print_tickets(state)
    print(f"\nWrite your SQL in: {path.relative_to(ROOT)}")
    print("Then run:  python python/practice.py check")
    print(f"To repeat this exact day later:  python python/practice.py start {day} --seed {seed}")


def ticket_lines(state):
    for number, item in enumerate(state["tickets"], start=1):
        ticket = pt.T[item["key"]]
        yield number, ticket, item["params"]


def print_tickets(state):
    print()
    for number, ticket, params in ticket_lines(state):
        label = {"query": "SQL", "action": "ACTION", "free": "WRITE"}[ticket.kind]
        print(f"  {number}. [{label}] {render(ticket.title, params)}")
        if ticket.returns:
            print(f"       return: {ticket.returns}")


def answer_path(state):
    return ANSWERS / f"{state['day']}_seed{state['seed']}.sql"


def write_answer_template(state, solutions=False):
    ANSWERS.mkdir(parents=True, exist_ok=True)
    path = answer_path(state)
    if path.exists() and not solutions:
        return path  # never overwrite your own work
    lines = [f"-- {state['title']}  (seed {state['seed']})", "-- One SELECT per ticket, under its marker.", ""]
    for number, ticket, params in ticket_lines(state):
        lines.append(f"-- TICKET {number} ({ticket.kind}): {render(ticket.title, params)}")
        if ticket.returns:
            lines.append(f"-- return: {ticket.returns}")
        if ticket.kind == "query":
            lines.append(render(ticket.sql, params) + ";" if solutions else "")
        elif ticket.kind == "action":
            lines.append("-- (no SQL: run the procedure, then check)")
        else:
            lines.append("-- (write your text in practice/answers/notes.md if you like)")
        lines.append("")
    path.write_text("\n".join(lines))
    return path


# ------------------------------------------------------------------ checking
def read_answers(state):
    path = answer_path(state)
    if not path.exists():
        raise SystemExit(f"Answer file not found: {path}")
    text = path.read_text()
    parts = MARKER.split(text)
    answers = {}
    for i in range(1, len(parts), 2):
        body = "\n".join(l for l in parts[i + 1].splitlines() if not l.strip().startswith("--"))
        statements = [s.strip() for s in body.split(";") if s.strip()]
        answers[int(parts[i])] = statements[-1] if statements else ""
    return answers


def normalise(value, digits):
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) or type(value).__name__ == "Decimal":
        number = round(float(value), digits)
        return int(number) if number == int(number) and digits == 0 else number
    return str(value).strip()


def normalise_rows(rows, digits, ordered):
    rows = [tuple(normalise(v, digits) for v in row) for row in rows]
    return rows if ordered else sorted(rows, key=repr)


def compare(expected, got, ticket):
    exp = normalise_rows(expected, ticket.digits, ticket.ordered)
    mine = normalise_rows(got, ticket.digits, ticket.ordered)
    if exp == mine:
        return True, "correct"
    if exp and mine and len(exp[0]) != len(mine[0]):
        return False, f"expected {len(exp[0])} column(s), your query returns {len(mine[0])}"
    if len(exp) != len(mine):
        return False, f"expected {len(exp)} row(s), your query returns {len(mine)}"
    return False, "same number of rows, but some values differ (check filters, joins and rounding)"


def check(show):
    state = load_state()
    answers = read_answers(state)
    con = connect()
    print(f"\n{state['title']}  (seed {state['seed']})\n")
    passed = total = 0
    for number, ticket, params in ticket_lines(state):
        label = f"  {number}. {ticket.key:<22}"
        if ticket.kind == "free":
            print(f"{label}WRITE  (nothing to check; see the model answer with: solution {number})")
            continue
        total += 1
        if ticket.kind == "action":
            ok, message = ticket.check(con, state)
            passed += ok
            print(f"{label}{'PASS ' if ok else 'TODO '} {message}")
            continue
        sql = answers.get(number, "")
        if not sql:
            print(f"{label}TODO   (no SQL yet)")
            continue
        try:
            expected = con.execute(render(ticket.sql, params)).fetchall()
            got = con.execute(sql).fetchall()
        except Exception as error:  # a mistake in the student's SQL is information, not a crash
            print(f"{label}ERROR  {str(error).splitlines()[0][:110]}")
            continue
        ok, message = compare(expected, got, ticket)
        passed += ok
        print(f"{label}{'PASS ' if ok else 'FAIL '} {message}")
        if show and not ok:
            print(f"        yours:    {got[:3]}")
            print(f"        expected: {expected[:3]}")
    con.close()
    print(f"\n{passed} of {total} checked tickets passed.")
    return passed, total


# ------------------------------------------------------------------ hints and solutions
def ticket_by_number(state, number):
    items = list(ticket_lines(state))
    if not 1 <= number <= len(items):
        raise SystemExit(f"This day has tickets 1 to {len(items)}.")
    return items[number - 1]


def show_hint(number):
    _, ticket, params = ticket_by_number(load_state(), number)
    print(render(ticket.hint, params) or "(no hint for this ticket)")


def show_solution(number):
    _, ticket, params = ticket_by_number(load_state(), number)
    if ticket.kind == "free":
        print(render(ticket.model_answer, {"week": "51"}))
    elif ticket.kind == "action":
        print("This ticket is a procedure; the checker looks at the result. Hint:", render(ticket.hint, params))
    else:
        print(render(ticket.sql, params) + ";")


def status():
    state = load_state()
    print(f"\n{state['title']}  (seed {state['seed']})  {state['goal']}")
    print_tickets(state)
    print(f"\nAnswers: {answer_path(state).relative_to(ROOT)}")


def list_days():
    print()
    for key, (title, goal, keys) in pt.DAYS.items():
        print(f"  {key}   {title:<32}{len(keys)} tickets   {goal}")
    print(f"  mix    Random mix of six SQL tickets from days 2 to 5")
    print("\nStart one with: python python/practice.py start day1")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    p = sub.add_parser("start")
    p.add_argument("day")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--reset", action="store_true", help="rebuild the working database first")
    sub.add_parser("status")
    p = sub.add_parser("check")
    p.add_argument("--show", action="store_true", help="show the first rows of your result and of the expected one")
    p = sub.add_parser("hint")
    p.add_argument("number", type=int)
    p = sub.add_parser("solution")
    p.add_argument("number", type=int)
    sub.add_parser("fill-solutions", help=argparse.SUPPRESS)  # used by the tests: spoils the day!
    args = parser.parse_args()

    if args.command == "list":
        list_days()
    elif args.command == "start":
        seed = args.seed if args.seed is not None else random.randint(1, 999)
        start(args.day, seed, args.reset)
    elif args.command == "status":
        status()
    elif args.command == "check":
        check(args.show)
    elif args.command == "hint":
        show_hint(args.number)
    elif args.command == "solution":
        show_solution(args.number)
    elif args.command == "fill-solutions":
        write_answer_template(load_state(), solutions=True)


if __name__ == "__main__":
    main()
