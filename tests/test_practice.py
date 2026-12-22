"""Tests of the practice days: every ticket must have a working reference solution and the checker must be fair."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import practice_tickets as pt

REPO = Path(__file__).resolve().parents[1]


def run(folder, script, *args, check=True):
    result = subprocess.run(
        [sys.executable, f"python/{script}", *args], cwd=folder, capture_output=True, text=True
    )
    if check:
        assert result.returncode == 0, f"{script} {args} failed:\n{result.stdout}\n{result.stderr}"
    return result.stdout + result.stderr


@pytest.fixture(scope="module")
def project(pipeline, tmp_path_factory):
    """A copy of the finished pipeline to practise on (the real data is never touched)."""
    folder = tmp_path_factory.mktemp("practice") / "project"
    shutil.copytree(pipeline, folder, ignore=shutil.ignore_patterns("__pycache__"))
    return folder


def state_of(folder):
    return json.loads((folder / "practice/state.json").read_text())


def put_sql(path, number, sql):
    """Write `sql` as the answer to ticket `number` of an answer file (like a student would)."""
    parts = re.split(r"(?m)^(-- TICKET \d+\b.*)$", path.read_text())
    for i in range(1, len(parts), 2):
        if parts[i].startswith(f"-- TICKET {number} "):
            comments = [l for l in parts[i + 1].splitlines() if l.strip().startswith("--")]
            parts[i + 1] = "\n" + "\n".join(comments) + f"\n{sql}\n\n"
    path.write_text("".join(parts))


# ---------------------------------------------------------------- the tickets themselves
def test_every_day_uses_known_tickets():
    for key, (_, _, tickets) in pt.DAYS.items():
        assert tickets and all(t in pt.T for t in tickets), key
    assert len(pt.MIX_POOL) >= 20


def test_every_ticket_has_what_the_student_needs():
    for key, t in pt.T.items():
        assert t.title and t.hint, key
        if t.kind == "query":
            assert t.sql and t.returns, key
        if t.kind == "action":
            assert t.check, key
        if t.kind == "free":
            assert t.model_answer, key


# ---------------------------------------------------------------- the days, with the reference answers
@pytest.mark.parametrize("day", ["day2", "day3", "day4", "day5", "mix"])
@pytest.mark.parametrize("seed", [1, 2])
def test_reference_solutions_pass_their_own_check(project, day, seed):
    run(project, "practice.py", "start", day, "--seed", str(seed))
    run(project, "practice.py", "fill-solutions")
    for number, item in enumerate(state_of(project)["tickets"], start=1):
        if pt.T[item["key"]].kind == "action":
            run(project, "weekly_report.py")  # the only action of days 2 to 5
    output = run(project, "practice.py", "check")
    assert "FAIL" not in output and "ERROR" not in output and "TODO" not in output, output
    n_checked = sum(1 for item in state_of(project)["tickets"] if pt.T[item["key"]].kind != "free")
    assert output.count("PASS") == n_checked


def test_a_fresh_template_has_nothing_passing(project):
    run(project, "practice.py", "start", "day3", "--seed", "50")
    output = run(project, "practice.py", "check")
    assert output.count("TODO") >= 8 and "PASS" not in output


def test_a_wrong_answer_fails_with_a_useful_message(project):
    run(project, "practice.py", "start", "day3", "--seed", "51")
    put_sql(project / "practice/answers/day3_seed51.sql", 3, "SELECT _row_number FROM stg_phenotypes WHERE unit = 'g';")
    output = run(project, "practice.py", "check")
    ticket3 = [l for l in output.splitlines() if l.strip().startswith("3.")][0]
    assert "FAIL" in ticket3 and "expected 30 row(s)" in ticket3


def test_an_sql_error_is_reported_not_crashed(project):
    run(project, "practice.py", "start", "day3", "--seed", "52")
    put_sql(project / "practice/answers/day3_seed52.sql", 1, "SELECT nonsense FROM nowhere;")
    output = run(project, "practice.py", "check")
    assert "ERROR" in output


def test_the_same_seed_gives_the_same_day_and_other_seeds_differ(project):
    run(project, "practice.py", "start", "day4", "--seed", "7")
    first = state_of(project)["tickets"]
    run(project, "practice.py", "start", "day4", "--seed", "7")
    assert state_of(project)["tickets"] == first
    seen = {json.dumps(first)}
    for seed in (8, 9, 10, 11):
        run(project, "practice.py", "start", "day4", "--seed", str(seed))
        seen.add(json.dumps(state_of(project)["tickets"]))
    assert len(seen) > 1


def test_starting_again_never_overwrites_your_answers(project):
    run(project, "practice.py", "start", "day2", "--seed", "60")
    path = project / "practice/answers/day2_seed60.sql"
    path.write_text(path.read_text() + "\n-- my own note\n")
    run(project, "practice.py", "start", "day2", "--seed", "60")
    assert "my own note" in path.read_text()


def test_hint_and_solution_commands_work(project):
    run(project, "practice.py", "start", "day2", "--seed", "61")
    assert run(project, "practice.py", "hint", "1").strip()
    assert "SELECT" in run(project, "practice.py", "solution", "1")
    assert "day1" in run(project, "practice.py", "list")


def test_day_one_is_a_full_procedure(project):
    """Reset, deliveries, load, apply, re-evaluate, report: the whole Monday, then the reference answers."""
    run(project, "practice.py", "start", "day1", "--seed", "3")
    assert (project / "data/inbox/hatchery_corrections.csv").exists()
    assert "0 of 10 checked tickets passed" in run(project, "practice.py", "check")  # nothing done yet
    run(project, "load_inbox.py")
    run(project, "apply_corrections.py")
    run(project, "genetic_evaluation.py")
    run(project, "weekly_report.py")
    run(project, "practice.py", "fill-solutions")
    output = run(project, "practice.py", "check")
    assert "FAIL" not in output and "ERROR" not in output and "TODO" not in output, output
    assert "10 of 10 checked tickets passed" in output


def test_different_deliveries_for_different_seeds(project, tmp_path):
    run(project, "practice.py", "start", "day1", "--seed", "3")
    a = (project / "data/inbox/hatchery_corrections.csv").read_text()
    run(project, "practice.py", "start", "day1", "--seed", "4")
    b = (project / "data/inbox/hatchery_corrections.csv").read_text()
    assert a != b
