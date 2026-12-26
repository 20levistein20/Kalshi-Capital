import json
import shutil
import subprocess
import sys

from kc_helpers import ROOT


def _repo(tmp):
    r = tmp / "repo"
    for d in ("engine", "fund", "config", "scripts", "roles"):
        if (ROOT / d).exists():
            shutil.copytree(ROOT / d, r / d, ignore=shutil.ignore_patterns("__pycache__"))
    (r / "research" / "ideas").mkdir(parents=True)
    (r / "forecasts").mkdir()
    (r / "strategies").mkdir()
    json.dump({"bots": []}, open(r / "fund" / "roster.json", "w"))
    for pid in json.load(open(r / "fund" / "pods.json"))["pods"]:
        (r / "pods" / pid).mkdir(parents=True)
        (r / "pods" / pid / "CHARTER.md").write_text("charter\n")
    for f in ("PM.md", "CIO.md", "CRO.md", "RESEARCH.md", "ENGINEERING.md", "FORECASTER.md"):
        (r / "roles").mkdir(exist_ok=True)
        (r / "roles" / f).write_text("role\n")
    return r


def _seat(r, *args):
    return subprocess.run([sys.executable, str(r / "scripts" / "new_bot.py"), "--data", str(r / "nodata"), *args],
                          capture_output=True, text=True, cwd=r)


def test_seating_writes_roster_card_allocation_and_decision_atomically(tmp_path):
    r = _repo(tmp_path)
    p = _seat(r, "--forecaster", "--pod", "P7", "--name", "Deadline watcher", "--beat", "federal deadlines",
              "--decision", "seat: narrow beat, early-lifecycle filter")
    assert p.returncode == 0, p.stdout + p.stderr
    ros = json.load(open(r / "fund" / "roster.json"))["bots"]
    assert ros[0]["id"] == "P7-01" and ros[0]["species"] == "forecaster"
    assert (r / "pods" / "P7" / "bots" / "P7-01.md").exists()
    assert json.load(open(r / "pods" / "P7" / "allocations.json")) == {"P7-01": 10000.0}
    assert (r / "pods" / "P7" / "decisions.jsonl").read_text().count("P7-01") == 1
    assert (r / "forecasts" / "P7-01.json").exists()


def test_seating_rolls_everything_back_when_validation_fails(tmp_path):
    r = _repo(tmp_path)
    json.dump({"bots": [{"id": "P1-01", "pod": "P1", "name": "orphan", "module": "x.y", "decision": "d"}]},
              open(r / "fund" / "roster.json", "w"))           # an invalid existing entry makes --strict fail
    before = (r / "fund" / "roster.json").read_text()
    p = _seat(r, "--forecaster", "--pod", "P7", "--name", "x", "--beat", "b", "--decision", "seat")
    assert p.returncode != 0 and "NOT seated" in (p.stdout + p.stderr)
    assert (r / "fund" / "roster.json").read_text() == before
    assert not (r / "pods" / "P7" / "bots" / "P7-01.md").exists() and not (r / "pods" / "P7" / "allocations.json").exists()
    assert not (r / "forecasts" / "P7-01.json").exists()


def test_quant_seating_requires_a_ship_report(tmp_path):
    r = _repo(tmp_path)
    (r / "strategies" / "p1_tail").mkdir(parents=True)
    (r / "strategies" / "p1_tail" / "p1_x.py").write_text("x = 1\n")
    p = _seat(r, "strategies/p1_tail/p1_x.py", "--pod", "P1", "--name", "x", "--decision", "seat")
    assert p.returncode != 0 and "SHIP" in (p.stdout + p.stderr)


def test_seating_refuses_a_parent_that_is_not_a_roster_bot_id(tmp_path):
    """2026-12-26: P3-03 was written with parent = a strategy FILE path; tests/test_admit_lineage.py went red.
    The lineage walk follows bot ids, so --parent must name a bot in the roster."""
    r = _repo(tmp_path)
    p = _seat(r, "--forecaster", "--pod", "P7", "--name", "Kid", "--beat", "b", "--decision", "seat",
              "--parent", "strategies/p7_x/p7_x.py")
    assert p.returncode != 0 and "roster bot id" in (p.stdout + p.stderr)
    assert json.load(open(r / "fund" / "roster.json"))["bots"] == []
    ok = _seat(r, "--forecaster", "--pod", "P7", "--name", "Parent", "--beat", "b", "--decision", "seat")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    kid = _seat(r, "--forecaster", "--pod", "P7", "--name", "Kid", "--beat", "b", "--decision", "seat", "--parent", "P7-01")
    assert kid.returncode == 0, kid.stdout + kid.stderr
    assert json.load(open(r / "fund" / "roster.json"))["bots"][1]["parent"] == "P7-01"
