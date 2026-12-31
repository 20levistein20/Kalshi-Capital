"""The hold-out vault: engine.panel leaves history markets that close before the boundary out of every reader by
default, the engine's own filing still sees everything, and scripts/holdout.py lets a registered question look once."""
import json
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import holdout  # noqa: E402
from engine import panel  # noqa: E402

DAY = 86400.0
B = panel._day_ts("2026-08-22")                 # the boundary used by every test here


@pytest.fixture(autouse=True)
def boundary():
    old = panel.set_holdout(before=B, mode="exclude")
    yield
    panel.set_holdout(before=old[0], mode=old[1])


def day(ts):
    import time
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def write_history(data, events):
    """events: [(series, event name, close ts, [(market id, yb, ya, yes payout)])]: one candle an hour before each close."""
    root = pathlib.Path(data) / "meta" / "panel" / "history"
    (root / "candles").mkdir(parents=True, exist_ok=True)
    with open(root / "markets.jsonl", "a", encoding="utf-8") as f:
        for series, ev, close, rungs in events:
            for mid, yb, ya, pay in rungs:
                m = {"id": mid, "event": ev, "series": series, "close": close, "strike": {"type": "greater"},
                     "fee": ["k", 1.0, 0], "kind": "binary"}
                f.write(json.dumps({"id": mid, "m": m, "res": pay, "ts": close + 600.0, "v": 1.0, "vol": 10.0}) + "\n")
                with open(root / "candles" / f"{day(close)}.jsonl", "a", encoding="utf-8") as g:
                    g.write(json.dumps({"id": mid, "c": [[close - 3600.0, yb, ya, yb, 5.0, 5.0]]}) + "\n")


def cell_events(n_hold, hold_losers, n_in, in_losers, series="KXA"):
    """n_hold close days before the boundary and n_in after it, one 14/16c rung a day; `*_losers` are the day indices
    on which YES wins (so NO loses)."""
    ev = []
    for i in range(n_hold):
        c = B - (i + 1) * DAY + 22 * 3600.0
        ev.append((series, f"H{i}", c, [(f"H{i}-T1", 0.14, 0.16, 1.0 if i in hold_losers else 0.0)]))
    for i in range(n_in):
        c = B + i * DAY + 22 * 3600.0
        ev.append((series, f"I{i}", c, [(f"I{i}-T1", 0.14, 0.16, 1.0 if i in in_losers else 0.0)]))
    return ev


def health(data, todo=0, done=3, series=3, halt=None):
    st = {"todo": todo, "series_done": done, "series": series, "markets": 99, "from": "2025-12-19"}
    if halt:
        st["halt"] = halt
    (pathlib.Path(data) / "health.json").write_text(json.dumps({"stats": {"history": st}}))


CFG = {"history": {"holdout_before": "2026-08-22", "holdout_looks_per_pod": 2, "holdout_looks_fund": 3}}
REG = {"id": "HO-P3-001", "pod": "P3", "author": "Quant P3", "created": "2026-12-31", "tool": "cell",
       "args": {"series": ["KXA"], "band": [10, 25], "side": "no", "h": [0.5, 1.5], "max_spread": 5.0},
       "hypothesis": "NO on the 10-25c rung an hour out pays", "in_sample": "x", "kill": "close the idea"}


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", *args],
                   check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "fund").mkdir(parents=True)
    (root / "fund" / "pods.json").write_text(json.dumps({"pods": {"P3": {}, "P7": {}}}))
    (root / "research" / "holdout" / "prereg").mkdir(parents=True)
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    data = tmp_path / "data"
    data.mkdir()
    return root, data


def register(root, reg=REG, commit=True):
    p = holdout.prereg_path(reg["id"], root)
    p.write_text(json.dumps(reg, indent=1) + "\n")
    if commit:
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", f"prereg {reg['id']}")
    return p


# ---------------------------------------------------------------------------------------------- the readers
def test_readers_exclude_the_hold_out_by_default_and_the_three_modes_partition_it(tmp_path):
    write_history(tmp_path, cell_events(3, set(), 2, set()))
    ids = lambda mode: sorted(panel.history_markets(tmp_path, holdout=mode))  # noqa: E731
    assert ids(None) == ids("exclude") == ["I0-T1", "I1-T1"]
    assert ids("only") == ["H0-T1", "H1-T1", "H2-T1"]
    assert sorted(ids("only") + ids("exclude")) == ids("all") and len(ids("all")) == 5
    assert all(panel._day_ts(d) >= B for d in panel.history_days(tmp_path))
    assert all(panel._day_ts(d) < B for d in panel.history_days(tmp_path, holdout="only"))
    assert len(panel.history_days(tmp_path, holdout="all")) == 5
    seen = lambda mode: sorted(m["id"] for fr in panel.history_frames(tmp_path, holdout=mode) for m in fr["markets"])  # noqa: E731
    assert seen(None) == ids("exclude") and seen("only") == ids("only") and seen("all") == ids("all")
    assert sorted(panel.outcomes(tmp_path)) == ids("exclude") and sorted(panel.outcomes(tmp_path, holdout="only")) == ids("only")
    assert sorted(panel.prints(tmp_path)) == ["I0", "I1"] and sorted(panel.prints(tmp_path, holdout="only")) == ["H0", "H1", "H2"]


def test_the_process_mode_is_the_default_and_no_boundary_means_no_hold_out(tmp_path):
    write_history(tmp_path, cell_events(2, set(), 1, set()))
    old = panel.set_holdout(mode="only")
    assert old[1] == "exclude" and sorted(panel.history_markets(tmp_path)) == ["H0-T1", "H1-T1"]
    assert sorted(panel.history_markets(tmp_path, holdout="exclude")) == ["I0-T1"]      # an explicit argument wins
    panel.set_holdout(mode="exclude")
    panel.set_holdout(before=None)
    assert len(panel.history_markets(tmp_path)) == len(panel.history_markets(tmp_path, holdout="only")) == 3
    with pytest.raises(ValueError):
        panel.set_holdout(mode="peek")
    with pytest.raises(ValueError):
        panel.history_markets(tmp_path, holdout="peek")


def test_a_day_cut_by_the_boundary_is_filtered_market_by_market_and_a_market_with_no_close_uses_its_settle_time(tmp_path):
    panel.set_holdout(before=B + 12 * 3600.0)                      # a boundary inside a UTC day
    write_history(tmp_path, [("KXA", "E1", B + 6 * 3600.0, [("A", 0.14, 0.16, 0.0)]),
                             ("KXA", "E2", B + 20 * 3600.0, [("C", 0.14, 0.16, 0.0)])])
    assert sorted(panel.history_markets(tmp_path)) == ["C"] and sorted(panel.history_markets(tmp_path, holdout="only")) == ["A"]
    assert panel.history_days(tmp_path) == panel.history_days(tmp_path, holdout="only") == ["2026-08-22"]
    assert [m["id"] for fr in panel.history_frames(tmp_path) for m in fr["markets"]] == ["C"]
    assert [m["id"] for fr in panel.history_frames(tmp_path, holdout="only") for m in fr["markets"]] == ["A"]
    root = tmp_path / "meta" / "panel" / "history"
    with open(root / "markets.jsonl", "a") as f:
        f.write(json.dumps({"id": "N", "m": {"id": "N", "series": "KXA"}, "res": 0.0, "ts": B - DAY}) + "\n")
        f.write(json.dumps({"id": "Z", "m": {"id": "Z", "series": "KXA"}, "res": 0.0}) + "\n")
    assert "N" in panel.history_markets(tmp_path, holdout="only")
    assert "Z" in panel.history_markets(tmp_path) and "Z" not in panel.history_markets(tmp_path, holdout="only")


def test_the_engines_own_results_are_never_hold_out_and_the_engine_reads_everything(tmp_path):
    write_history(tmp_path, cell_events(2, set(), 1, set()))
    (tmp_path / "meta" / "settled.json").write_text(json.dumps({"LIVE-1": [1.0, B + 200 * DAY]}))
    for mode in (None, "only", "all"):
        assert "LIVE-1" in panel.outcomes(tmp_path, holdout=mode)
    cv = panel.coverage(tmp_path)
    assert cv["history_markets"] == 3 and cv["history_candle_days"] == 3          # status counts what is filed
    src = (pathlib.Path(panel.__file__).parent / "history.py").read_text()
    assert 'panel.history_markets(data, holdout="all")' in src                    # the filing must see every market
    assert "panel.history_markets(data)" not in src


# ---------------------------------------------------------------------------------------------- registrations
def test_spec_hash_ignores_key_order_and_prose_and_moves_with_the_cell():
    a = dict(REG)
    b = {**REG, "hypothesis": "other words", "args": dict(reversed(list(REG["args"].items())))}
    assert holdout.spec_hash(a) == holdout.spec_hash(b)
    assert holdout.spec_hash({**REG, "args": {**REG["args"], "band": [10, 30]}}) != holdout.spec_hash(a)


@pytest.mark.parametrize("change, word", [
    ({"pod": "P9"}, "pod"), ({"tool": "calibration"}, "tool"), ({"id": "HO-X"}, "id"), ({"kill": ""}, "kill"),
    ({"args": {**REG["args"], "band": [40, 60]}}, "straddles"), ({"args": {**REG["args"], "side": "both"}}, "side"),
    ({"args": {**REG["args"], "series": []}}, "series"), ({"args": {**REG["args"], "h": [2, 1]}}, "args.h"),
    ({"args": {**REG["args"], "horizons": [1]}}, "unknown"), ({"args": {**REG["args"], "max_spread": 0}}, "max_spread")])
def test_an_invalid_registration_says_what_is_wrong(repo, change, word):
    root, _ = repo
    errs = holdout.problems({**REG, **change}, "HO-P3-001", root)
    assert errs and any(word in e for e in errs)
    assert holdout.problems(REG, "HO-P3-001", root) == []
    assert holdout.problems({**REG, "pod": "FUND"}, "HO-P3-001", root) == []


def test_a_backtest_registration_freezes_the_strategy_file(repo):
    root, _ = repo
    (root / "strategies").mkdir()
    f = root / "strategies" / "bot.py"
    f.write_text("x = 1\n")
    reg = {**REG, "tool": "backtest", "args": {"file": "strategies/bot.py", "series": ["KXA"], "sha256": holdout.file_sha(f)}}
    assert holdout.problems(reg, "HO-P3-001", root) == []
    f.write_text("x = 2\n")
    assert any("sha256" in e for e in holdout.problems(reg, "HO-P3-001", root))
    assert any("strategies/" in e for e in holdout.problems({**reg, "args": {"file": "scripts/x.py"}}, "HO-P3-001", root))


# ---------------------------------------------------------------------------------------------- the look
def test_the_bar_is_one_number_for_every_look_and_comes_from_the_budget(repo):
    root, _ = repo
    assert holdout.total_looks(CFG, root) == 2 * 2 + 3
    assert holdout.bar(40) == pytest.approx(3.023, abs=2e-3) and holdout.bar(1) == pytest.approx(1.645, abs=2e-3)
    assert holdout.bar(40) > holdout.bar(7) > holdout.bar(1)


@pytest.mark.parametrize("st, word", [
    ({"n": 19, "mean": 9.0, "t": 9.0, "lost": 1, "worst": -80.0}, "TOO FEW DAYS"),
    ({"n": 40, "mean": -0.5, "t": -0.4, "lost": 9, "worst": -80.0}, "REJECTED"),
    ({"n": 40, "mean": 0.0, "t": 0.0, "lost": 9, "worst": -80.0}, "REJECTED"),
    ({"n": 40, "mean": 9.0, "t": 30.0, "lost": 0, "worst": 5.0}, "NOT CONFIRMED: no losing day"),
    ({"n": 40, "mean": 2.0, "t": 2.9, "lost": 3, "worst": -80.0}, "NOT CONFIRMED: +2.00"),
    ({"n": 40, "mean": 2.0, "t": None, "lost": 3, "worst": -80.0}, "NOT CONFIRMED"),
    ({"n": 40, "mean": 9.0, "t": 3.1, "lost": 3, "worst": -80.0}, "CONFIRMED out of sample")])
def test_every_verdict_branch(st, word):
    v = holdout.verdict(st, 3.02)
    assert v.startswith(word)
    assert ("NOT CONFIRMED" in v) == word.startswith("NOT")


def test_run_refuses_until_the_registration_is_committed_and_unchanged(repo):
    root, data = repo
    write_history(data, cell_events(60, {7}, 25, set()))
    health(data)
    with pytest.raises(holdout.Refused, match="no registration"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    p = register(root, commit=False)
    with pytest.raises(holdout.Refused, match="not tracked"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "prereg")
    p.write_text(json.dumps({**REG, "args": {**REG["args"], "band": [10, 30]}}))
    with pytest.raises(holdout.Refused, match="differs from HEAD"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    assert holdout.looks(root) == []


def test_run_refuses_while_the_backfill_is_filling_and_partial_is_marked(repo):
    root, data = repo
    write_history(data, cell_events(60, {7}, 25, set()))
    register(root)
    with pytest.raises(holdout.Refused, match="unknown"):
        holdout.do_run("HO-P3-001", root, data, CFG)                       # no health.json
    health(data, todo=500)
    with pytest.raises(holdout.Refused, match="500 markets still to candle"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    health(data, halt="shape")
    with pytest.raises(holdout.Refused, match="halted"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    health(data, todo=0, done=2, series=3)
    with pytest.raises(holdout.Refused, match="2 of 3 series"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    assert holdout.looks(root) == []
    look = holdout.do_run("HO-P3-001", root, data, CFG, partial=True)
    assert look["partial"] is True and "PARTIAL" in (root / "research" / "holdout" / "results" / "HO-P3-001.md").read_text()


def test_one_look_reads_the_hold_out_only_files_it_and_cannot_be_repeated(repo):
    root, data = repo
    # hold-out: 60 close days, NO loses once; in sample: 25 days on which NO loses every time
    write_history(data, cell_events(60, {7}, 25, set(range(25))))
    health(data)
    register(root)
    reg, lines = holdout.do_check("HO-P3-001", root, data, CFG)
    assert "25 close days" in lines[1] and "LOSES" in lines[1]              # check is the in-sample line
    assert holdout.looks(root) == [] and panel.holdout_mode() == "exclude"
    look = holdout.do_run("HO-P3-001", root, data, CFG, now=1.8e9)
    assert look["n"] == 60 and look["lost"] == 1 and look["look"] == 1 and look["partial"] is False
    win, lose = (1 - 0.86 - 0.0085) * 100, (0 - 0.86 - 0.0085) * 100
    assert look["mean"] == pytest.approx((59 * win + lose) / 60, abs=1e-3)
    assert look["verdict"].startswith("CONFIRMED out of sample") and look["bar"] == pytest.approx(holdout.bar(7), abs=1e-3)
    assert look["spec"] == holdout.spec_hash(REG) and look["first_day"] < "2026-08-22" and look["last_day"] < "2026-08-22"
    assert panel.holdout_mode() == "exclude"                                # the mode is restored
    assert holdout.looks(root) == [look]
    md = (root / "research" / "holdout" / "results" / "HO-P3-001.md").read_text()
    assert "CONFIRMED out of sample" in md and "NO on the 10-25c rung" in md and "close the idea" in md
    with pytest.raises(holdout.Refused, match="has had its look"):
        holdout.do_run("HO-P3-001", root, data, CFG)
    assert len(holdout.looks(root)) == 1
    assert holdout.repo_checks(root, CFG) == ([], [])


def test_the_mode_is_restored_when_the_tool_fails(repo, monkeypatch):
    root, data = repo
    monkeypatch.setattr(holdout, "_cell", lambda reg, data: (_ for _ in ()).throw(RuntimeError("boom")))
    with pytest.raises(RuntimeError):
        holdout.run_tool(REG, data, "only", root)
    assert panel.holdout_mode() == "exclude"


def test_a_desk_has_a_budget_and_fund_has_its_own(repo):
    root, data = repo
    write_history(data, cell_events(30, {3}, 5, set()))
    health(data)
    for i in (1, 2, 3):
        register(root, {**REG, "id": f"HO-P3-00{i}", "args": {**REG["args"], "band": [10, 20 + i]}})
    register(root, {**REG, "id": "HO-FUND-001", "pod": "FUND"})
    holdout.do_run("HO-P3-001", root, data, CFG)
    holdout.do_run("HO-P3-002", root, data, CFG)
    with pytest.raises(holdout.Refused, match="used its 2 looks"):
        holdout.do_run("HO-P3-003", root, data, CFG)
    assert holdout.do_run("HO-FUND-001", root, data, CFG)["look"] == 3
    out = "\n".join(holdout.status_lines(root, data, CFG))
    assert "3 of 7 made" in out and "FUND 1, P3 2" in out and "HO-P3-003 REGISTERED" in out and "HO-P3-001 LOOKED" in out


# ---------------------------------------------------------------------------------------------- validate
def test_validate_catches_a_look_without_its_registration_an_edited_registration_and_a_bypass(repo):
    root, data = repo
    write_history(data, cell_events(30, {3}, 5, set()))
    health(data)
    p = register(root)
    holdout.do_run("HO-P3-001", root, data, CFG)
    assert holdout.repo_checks(root, CFG) == ([], [])
    p.write_text(json.dumps({**REG, "args": {**REG["args"], "band": [5, 25]}}))
    assert any("changed after its look" in e for e in holdout.repo_checks(root, CFG)[0])
    p.unlink()
    assert any("no registration" in e for e in holdout.repo_checks(root, CFG)[0])
    register(root)
    notes = root / "research" / "notes"
    notes.mkdir(parents=True)
    (notes / "peek.py").write_text('from engine import panel\nfr = panel.history_frames("data", holdout="only")\n')
    (notes / "direct.py").write_text('p = data / "meta" / "panel" / "history" / "markets.jsonl"\n')
    (notes / "old.py").write_text('open("data/meta/panel/history/candles/2026-09-01.jsonl")\n')
    (notes / "fine.py").write_text('from engine import panel\nfr = panel.history_frames("data")\nx = panel.outcomes("data", holdout="exclude")\n')
    (root / "research" / "holdout" / holdout.LEGACY).write_text("# grandfathered\nresearch/notes/old.py\n")
    errs, _ = holdout.repo_checks(root, CFG)
    assert any("peek.py asks a panel reader for the hold-out" in e for e in errs)
    assert any("direct.py opens the history files itself" in e for e in errs)
    assert not any("old.py" in e or "fine.py" in e for e in errs)


def test_the_real_tree_is_clean_and_its_registrations_are_valid():
    root = pathlib.Path(__file__).resolve().parent.parent
    cfg = json.loads((root / "config" / "fund.json").read_text())
    assert cfg["history"]["holdout_before"] == "2026-08-22"
    assert holdout.repo_checks(root, cfg) == ([], [])
    regs = holdout.registrations(root)
    assert {"HO-FUND-001", "HO-FUND-002", "HO-FUND-003"} <= set(regs)
    for pid, reg in regs.items():
        assert holdout.problems(reg, pid, root) == [], pid
    done = {x["id"] for x in holdout.looks(root)}
    for pid, reg in regs.items():
        assert pid in done or reg.get("in_sample"), f"{pid}: paste the in-sample line before committing"
