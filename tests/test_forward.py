"""The forward board (scripts/forward.py): a frozen strategy file is replayed only on books recorded after its
registration; the record ends when the file changes; the verdict is fixed in code; validate guards the register."""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import forward as FW  # noqa: E402
import test_backtest_fine as TF  # noqa: E402  (the fine-mode ledger and probe bot)

NOW = TF.NOW
CFG = dict(TF.CFG, forward={"max_open_per_pod": 2, "max_open_fund": 1})


def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "strategies" / "p3_natgas").mkdir(parents=True)
    (root / "fund").mkdir()
    (root / "fund" / "pods.json").write_text(json.dumps({"pods": {"P3": {}, "P4": {}}}))
    return root


def strat(root, name="probe", body=None):
    body = f"# Strategy {name}\n" if body is None else body
    p = root / "strategies" / "p3_natgas" / f"{name}.py"
    p.write_text(body)
    return p


def reg(root, pid="FW-P3-001", pod="P3", name="probe", now=NOW, **kw):
    f = root / "strategies" / "p3_natgas" / f"{name}.py"
    if not f.exists():
        strat(root, name)
    return FW.do_register(f"strategies/p3_natgas/{name}.py", pid, pod, "Quant", "a claim", "close it", root=root,
                          cfg=CFG, now=now, **kw)


def refused(fn, *a, **kw):
    with pytest.raises(FW.Refused) as e:
        fn(*a, **kw)
    return str(e.value)


def test_register_freezes_the_file_and_the_instant_and_writes_one_register_line(tmp_path):
    root = repo(tmp_path)
    r = reg(root, series=["KXNATGASD", " "], clock="fast")
    assert r["sha256"] == FW.file_sha(root / r["file"]) and r["registered"] == NOW and r["series"] == ["KXNATGASD"]
    assert json.loads(FW.reg_path("FW-P3-001", root).read_text()) == r
    line = FW.register_lines(root)
    assert len(line) == 1 and line[0]["id"] == "FW-P3-001" and line[0]["sha256"] == r["sha256"]
    assert FW.repo_checks(root, CFG, now=NOW + 10) == ([], [])


def test_register_refuses_bad_ids_reuse_duplicates_and_a_full_desk(tmp_path):
    root = repo(tmp_path)
    assert "FW-<POD>-<nnn>" in refused(reg, root, pid="P3-1")
    assert "names desk P3" in refused(reg, root, pid="FW-P3-001", pod="P4")
    assert "not a desk" in refused(reg, root, pid="FW-P9-001", pod="P9")
    assert "not a strategy file" in refused(FW.do_register, "strategies/p3_natgas/nope.py", "FW-P3-001", "P3", "q", "w", "k",
                                           root=root, cfg=CFG)
    (root / "scripts").mkdir()
    (root / "scripts" / "x.py").write_text("")
    assert "only files under strategies/" in refused(FW.do_register, "scripts/x.py", "FW-P3-001", "P3", "q", "w", "k",
                                                     root=root, cfg=CFG)
    assert "--kill is required" in refused(FW.do_register, "strategies/p3_natgas/probe.py", "FW-P3-001", "P3", "q", "w", " ",
                                           root=(strat(root) and root), cfg=CFG)
    reg(root)
    assert "already used" in refused(reg, root)
    assert "already on the board as FW-P3-001" in refused(reg, root, pid="FW-P3-002")
    reg(root, pid="FW-P3-002", clock="fast")                       # the same file on another clock is another record
    strat(root, "other", "# Strategy 2\n")
    assert "already has 2 open registrations (cap 2)" in refused(reg, root, pid="FW-P3-003", name="other")
    FW.do_close("FW-P3-002", "LOSING FORWARD", root=root, now=NOW + 5)
    reg(root, pid="FW-P3-003", name="other")                       # a close frees the slot
    assert "already used" in refused(reg, root, pid="FW-P3-002", name="other", clock="fast")   # an ID is never reused
    assert "already closed" in refused(FW.do_close, "FW-P3-002", "again", root=root)
    assert "no such registration" in refused(FW.do_close, "FW-P3-009", "x", root=root)
    reg(root, pid="FW-FUND-001", pod="FUND", clock="slow")
    assert "cap 1" in refused(reg, root, pid="FW-FUND-002", pod="FUND", name="other", clock="slow")


def test_the_bar_is_set_by_the_budget_and_the_verdict_is_a_fixed_table():
    b = FW.bar({"forward": {"max_open_per_pod": 6, "max_open_fund": 8}})
    assert 3.11 < b < 3.13                                          # 8 desks x 6 + 8 = 56 slots
    v = FW.verdict
    assert v({"n": 0}, b).startswith("NO CLOSED BET")
    assert v({"n": 5, "mean": 3.0, "t": 9.0, "lost": 0}, b).startswith("TOO FEW DAYS: 5 of 20")
    assert v({"n": 12, "mean": -4.0, "t": -2.4, "lost": 9}, b).startswith("LOSING FORWARD")
    assert v({"n": 12, "mean": -4.0, "t": -1.0, "lost": 7}, b).startswith("TOO FEW DAYS")          # not the early stop
    assert v({"n": 25, "mean": -0.5, "t": -0.4, "lost": 13}, b).startswith("REJECTED FORWARD")
    assert v({"n": 25, "mean": 2.0, "t": 5.0, "lost": 0}, b).startswith("NOT CONFIRMED: no losing close day")
    assert "under the board's bar 3.12" in v({"n": 25, "mean": 2.0, "t": 2.9, "lost": 3, "worst": -9.0}, b)
    ok = v({"n": 25, "mean": 2.0, "t": 3.4, "lost": 3, "worst": -9.0}, b, "time")
    assert ok.startswith("CONFIRMED FORWARD") and "close times" in ok and "a seat is the test" in ok


def test_the_window_starts_at_the_registration_and_is_never_the_whole_coverage(tmp_path):
    TF.ledger(tmp_path)                                             # frames from NOW for 2.5 h, all on one UTC day
    days, why = FW.window_days(tmp_path, NOW + 900.0)
    from engine import panel
    end = panel._day_ts(TF.F._day(NOW)) + 86400.0
    assert why is None and abs(days * 86400.0 - (end - (NOW + 900.0))) < 1e-6
    assert FW.window_days(tmp_path, end + 1.0) == (None, "no frame since registration yet")     # never days <= 0
    assert FW.window_days(tmp_path / "empty", NOW)[0] is None


def test_a_quote_before_the_registration_is_not_taken_and_one_after_it_is(tmp_path, monkeypatch):
    TF.ledger(tmp_path)                                             # the 20/24 quote is in ONE frame, at NOW + 600 s
    root = pathlib.Path(FW.ROOT)
    name = TF.write_strategy(tmp_path, monkeypatch, "fw_probe_fast", TF.BOT % "fast")
    import backtest as BT
    monkeypatch.setattr(BT, "_load", lambda path: (name, sys.modules[name].Probe))
    base = {"file": "strategies/x.py", "series": [], "clock": None, "prints": "off", "perp_lag": 0}
    early = FW.replay(dict(base, registered=NOW - 60.0), tmp_path, TF.CFG, root)
    assert early["trades"] == 1 and early["units"]["n"] == 1 and early["units"]["net"] > 0 and early["unit"] == "day"
    assert early["sizes"]["got"] == 20.0 and early["sizes"]["shown"] == 40.0 and early["rows"][0]["event"] == "K:KXNATGASD-E1"
    assert FW.verdict(early["units"], 3.12).startswith("TOO FEW DAYS: 1 of 20")
    sys.modules[name].SEEN.clear()
    late = FW.replay(dict(base, registered=NOW + 1700.0), tmp_path, TF.CFG, root)   # registered after the quote was gone
    assert late["trades"] == 0 and late["units"]["n"] == 0
    assert min(t for t, _ in sys.modules[name].SEEN) >= NOW + 1700.0                # the bot never saw an older frame
    assert FW.verdict(late["units"], 3.12).startswith("NO CLOSED BET")


def test_run_voids_an_edited_file_keeps_closed_rows_and_survives_a_bad_file(tmp_path, monkeypatch):
    root = repo(tmp_path)
    reg(root)
    reg(root, pid="FW-P3-002", name="other")
    calls = []

    def fake(r, data, cfg, rt, since=None):
        calls.append(r["id"])
        if r["id"] == "FW-P3-002":
            return {"error": "ValueError: boom"}
        return {"unit": "day", "units": {"n": 3, "net": 6.0, "mean": 2.0, "t": 1.5, "lost": 1, "worst": -1.0},
                "late": {"net": 4.0}, "sizes": {"fills": 3, "got": 30.0, "shown": 90.0}, "rows": []}

    monkeypatch.setattr(FW, "replay", fake)
    board = FW.do_run(root=root, data=tmp_path, cfg=CFG, now=NOW + 100)
    rows = {r["id"]: r for r in board["rows"]}
    assert rows["FW-P3-001"]["verdict"].startswith("TOO FEW DAYS: 3 of 20") and rows["FW-P3-001"]["state"] == "open"
    assert rows["FW-P3-002"]["verdict"] == "REPLAY ERROR: ValueError: boom" and calls == ["FW-P3-001", "FW-P3-002"]
    md = (FW.fdir(root) / "BOARD.md").read_text()
    assert "| FW-P3-001 | `probe.py` |" in md and "30 / 90" in md and "+4.00" in md and "a claim" in md
    assert any("FW-P3-001 probe.py: TOO FEW DAYS" in ln for ln in FW.status_lines(root))

    strat(root, "probe", "# Strategy, edited\n")                    # the record ends at the edit
    FW.do_close("FW-P3-002", "the null is written", root=root, now=NOW + 200)
    calls.clear()
    board = FW.do_run(root=root, data=tmp_path, cfg=CFG, now=NOW + 300)
    rows = {r["id"]: r for r in board["rows"]}
    assert rows["FW-P3-001"]["state"] == "void" and "file changed since registration" in rows["FW-P3-001"]["verdict"]
    assert rows["FW-P3-002"]["state"] == "closed" and rows["FW-P3-002"]["verdict"] == "CLOSED: the null is written"
    assert rows["FW-P3-002"]["last_verdict"].startswith("REPLAY ERROR") and calls == []
    (root / "strategies" / "p3_natgas" / "probe.py").unlink()
    assert "VOID (file gone)" in FW.do_run(root=root, data=tmp_path, cfg=CFG, now=NOW + 400)["rows"][0]["verdict"]


def test_run_of_one_id_keeps_the_other_rows_as_last_run(tmp_path, monkeypatch):
    root = repo(tmp_path)
    reg(root)
    reg(root, pid="FW-P3-002", name="other")
    n = {"x": 0}

    def fake(r, data, cfg, rt, since=None):
        n["x"] += 1
        return {"unit": "day", "units": {"n": n["x"], "net": 1.0, "mean": 1.0, "t": None, "lost": 0, "worst": 1.0}, "rows": []}

    monkeypatch.setattr(FW, "replay", fake)
    FW.do_run(root=root, data=tmp_path, cfg=CFG, now=NOW)
    board = FW.do_run(["FW-P3-002"], root=root, data=tmp_path, cfg=CFG, now=NOW + 1)
    assert [(r["id"], r["units"]["n"]) for r in board["rows"]] == [("FW-P3-001", 1), ("FW-P3-002", 3)]


def test_validate_fails_an_edited_registration_a_hand_made_one_the_future_and_a_deleted_file(tmp_path):
    root = repo(tmp_path)
    r = reg(root)
    assert FW.repo_checks(root, CFG, now=NOW + 1)[0] == []
    p = FW.reg_path("FW-P3-001", root)
    p.write_text(json.dumps(dict(r, registered=NOW - 86400.0)))     # backdated by hand
    assert any("never edited" in e for e in FW.repo_checks(root, CFG, now=NOW + 1)[0])
    p.write_text(json.dumps(r))
    assert any("in the future" in e for e in FW.repo_checks(root, CFG, now=NOW - 3600.0)[0])
    hand = dict(r, id="FW-P3-007")
    FW.reg_path("FW-P3-007", root).write_text(json.dumps(hand))     # written by hand: no register line
    assert any("FW-P3-007.json: no line in REGISTER.jsonl" in e for e in FW.repo_checks(root, CFG, now=NOW + 1)[0])
    FW.reg_path("FW-P3-007", root).unlink()
    p.unlink()
    assert any("FW-P3-001 has no registration file" in e for e in FW.repo_checks(root, CFG, now=NOW + 1)[0])


def test_a_registration_older_than_the_commit_that_added_it_fails(tmp_path, monkeypatch):
    root = repo(tmp_path)
    reg(root)
    monkeypatch.setattr(FW, "_git_added", lambda rt, rel: NOW + 2 * 86400.0)       # committed two days after `registered`
    assert any("before the commit that added it" in e for e in FW.repo_checks(root, CFG, now=NOW + 3 * 86400.0)[0])
    monkeypatch.setattr(FW, "_git_added", lambda rt, rel: NOW + 3600.0)            # an hour later: the ordinary case
    assert FW.repo_checks(root, CFG, now=NOW + 3 * 86400.0)[0] == []
