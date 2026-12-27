"""engine/perpprints.py: the perp trade tape (every public print of every traded perp, filed for good)."""
import gzip
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine import panel, perpprints as PP                       # noqa: E402
from engine.http import HttpError                               # noqa: E402

TK = "KXGOLDPERP"
T0 = 1798372800.0                                                # 2026-12-27 12:00:00Z
CFG = {"perps": {"base": "http://x", "print_record": {"every_s": 300, "pages": 3}}}
PERPS = {"P:" + TK: {"id": "P:" + TK}, "P:KXWTIFUTURE": {"id": "P:KXWTIFUTURE"}}


def venue(rows_by_ticker, calls=None):
    def http(url, **kw):
        if calls is not None:
            calls.append(url)
        for t, rows in rows_by_ticker.items():
            if f"ticker={t}" in url or t in str(kw):
                return {"trades": rows}
        return {"trades": []}
    return http


def pr(i, ts, px=0.81, n=3, side="sell"):
    return {"trade_id": f"id{i}", "ticker": TK, "price": str(px), "count": n, "taker_side": side, "ts": ts}


def test_records_dedupes_overlap_and_reads_back_in_order():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        carry = {}
        rows = [pr(1, T0 - 20), pr(2, T0 - 10)]
        st = PP.step(CFG, d, PERPS, carry, T0, venue({TK: rows}))
        assert st["prints"] == 2 and st["errors"] == 0
        # next pass: the venue repeats ids 1-2 (overlap) and adds 3; nothing is written twice
        rows = rows + [pr(3, T0 + 100, side="buy")]
        st = PP.step(CFG, d, PERPS, carry, T0 + 360, venue({TK: rows}))
        assert st["prints"] == 1
        got = panel.perp_prints(d)
        assert [p["id"] for p in got] == ["id1", "id2", "id3"] and got[2]["side"] == "buy" and got[0]["t"] == TK
        assert panel.perp_prints(d, start=T0 - 15)[0]["id"] == "id2"
        assert panel.perp_prints(d, tickers=["KXWTIFUTURE"]) == []


def test_cadence_gate_and_restart_resume_from_state_not_carry():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        carry, calls = {}, []
        PP.step(CFG, d, PERPS, carry, T0, venue({TK: [pr(1, T0 - 5)]}, calls))
        n = len(calls)
        assert PP.step(CFG, d, PERPS, carry, T0 + 120, venue({}, calls)) == {"skip": 1} and len(calls) == n
        # a restart empties carry: the state file still holds the cursor and the ids, so id1 is not recorded twice
        PP.step(CFG, d, PERPS, {}, T0 + 130, venue({TK: [pr(1, T0 - 5), pr(2, T0 + 120)]}))
        assert [p["id"] for p in PP.read(d)] == ["id1", "id2"]
        raw = (d / "meta/panel/perp_prints" / (PP._day(T0) + ".jsonl")).read_text().strip().splitlines()
        assert len(raw) == 2


def test_disabled_and_no_perps_do_nothing():
    with tempfile.TemporaryDirectory() as d:
        off = {"perps": {"print_record": {"enabled": False}}}
        assert PP.step(off, Path(d), PERPS, {}, T0, venue({})) == {"off": 1}
        assert PP.step(CFG, Path(d), {}, {}, T0, venue({})) == {"off": 1}
        assert not (Path(d) / "meta").exists()


def test_a_failing_ticker_never_raises_and_does_not_advance_its_cursor():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)

        def boom(url, **kw):
            raise HttpError(500, "x")
        st = PP.step(CFG, d, PERPS, {}, T0, boom)
        assert st["errors"] >= 1 and st["prints"] == 0 and PP.read(d) == []
        st = PP.step(CFG, d, PERPS, {}, T0 + 400, venue({TK: [pr(1, T0 + 390)]}))   # the next pass still records
        assert st["prints"] == 1


def test_garbage_future_stamp_is_dropped_and_does_not_freeze_the_ticker():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        bad = dict(pr(9, T0 + 10), ts=1.7e15)
        st = PP.step(CFG, d, PERPS, {}, T0, venue({TK: [bad, pr(1, T0 - 5)]}))
        assert st["future"] == 1 and st["prints"] == 1
        st = PP.step(CFG, d, PERPS, {}, T0 + 400, venue({TK: [pr(2, T0 + 300)]}))
        assert st["prints"] == 1 and [p["id"] for p in PP.read(d)] == ["id1", "id2"]


def test_prints_without_an_id_get_a_stable_one_and_are_not_duplicated():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        row = {"ticker": TK, "price": "0.8", "count": 2, "taker_side": "buy", "ts": T0 - 3}
        PP.step(CFG, d, PERPS, {}, T0, venue({TK: [row]}))
        PP.step(CFG, d, PERPS, {}, T0 + 400, venue({TK: [row, dict(row, ts=T0 + 100)]}))
        got = PP.read(d)
        assert len(got) == 2 and got[0]["id"].startswith("~") and got[0]["id"] != got[1]["id"]


def test_finished_day_is_compressed_atomically_and_late_print_still_reads_back():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        y = T0 - 86400 + 30
        PP.step(CFG, d, PERPS, {}, y + 5, venue({TK: [pr(1, y)]}))
        root = d / "meta/panel/perp_prints"
        assert (root / (PP._day(y) + ".jsonl")).exists()
        PP.step(CFG, d, PERPS, {}, T0, venue({TK: [pr(2, T0 - 4)]}))              # today's step compresses yesterday
        assert (root / (PP._day(y) + ".jsonl.gz")).exists() and not (root / (PP._day(y) + ".jsonl")).exists()
        assert not list(root.glob("*.tmp"))
        # a print stamped yesterday arrives late: new plain file, compressed as a second member, one read
        PP._append(root, [[TK, y + 1, 0.8, 1, "buy", "late"]])
        PP._compress_finished_days(root, PP._day(T0))
        assert [p["id"] for p in PP.read(d)] == ["id1", "late", "id2"]


def test_torn_lines_and_a_damaged_gz_never_break_the_read():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        root = d / "meta/panel/perp_prints"
        root.mkdir(parents=True)
        y = PP._day(T0 - 86400)
        (root / f"{y}.jsonl").write_text(json.dumps([TK, T0 - 86000, 0.8, 1, "buy", "a"]) + '\n["KXGOLDPERP",17983')   # torn tail
        PP._compress_finished_days(root, PP._day(T0))                              # gets a newline, then compresses
        PP._append(root, [[TK, T0 - 85000, 0.8, 1, "buy", "b"]])
        PP._compress_finished_days(root, PP._day(T0))
        assert [p["id"] for p in PP.read(d)] == ["a", "b"]                         # the torn fragment did not eat "b"
        gz = root / f"{y}.jsonl.gz"
        gz.write_bytes(gz.read_bytes()[:-6])                                       # a truncated member
        assert isinstance(PP.read(d), list)                                        # no exception


def test_runner_wiring_calls_step_on_live_ticks_and_survives_its_failure(monkeypatch):
    src = (Path(__file__).resolve().parent.parent / "engine" / "runner.py").read_text()
    assert "perpprints.step(" in src and "try:" in src.split("perpprints.step(")[0][-400:]
    cfg = json.load(open(Path(__file__).resolve().parent.parent / "config" / "fund.json"))
    pr_cfg = cfg["perps"]["print_record"]
    assert pr_cfg["enabled"] is True and pr_cfg["every_s"] >= 120 and pr_cfg["pages"] >= 1
