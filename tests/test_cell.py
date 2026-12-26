"""scripts/cell.py: one observation per rung at the newest frame in the window, fee-net arithmetic on both sides,
nested rungs one bet, events on one day one day, the mirror cell, and every verdict branch."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import cell  # noqa: E402

DAY = 86400.0
CLOSE = 20_000 * DAY + 22 * 3600.0          # a 22:00Z close


def mkt(mid, event="E1", yb=0.14, ya=0.16, series="KXA", close=CLOSE, typ="greater", **kw):
    return {"id": mid, "event": event, "series": series, "close": close, "yb": yb, "ya": ya,
            "strike": {"type": typ}, "fee": ["k", 1.0, 0], **kw}


def frame(hours, markets, close=CLOSE):
    return {"ts": close - hours * 3600.0, "ok": True, "markets": markets}


W = {"main": (0.5, 1.5)}


def test_fee_net_no_and_yes_taker():
    row = {"yb": 0.14, "ya": 0.16, "pay": 0.0, "mult": 1.0, "ybs": 500.0, "yas": 40.0}
    net, size, px = cell.score(row, "no")
    # NO costs 1 - 0.14 = 0.86; fee on 100 = ceil(0.07 * 100 * 0.86 * 0.14 = 0.8428) = $0.85
    assert px == pytest.approx(0.86) and size == 500.0
    assert net == pytest.approx((1.0 - 0.86 - 0.0085) * 100.0)
    row["pay"] = 1.0
    assert cell.score(row, "no")[0] == pytest.approx((0.0 - 0.86 - 0.0085) * 100.0)
    net, size, px = cell.score(row, "yes")
    # YES costs the ask 0.16; fee on 100 = ceil(0.07 * 100 * 0.16 * 0.84 = 0.9408) = $0.95
    assert px == pytest.approx(0.16) and size == 40.0
    assert net == pytest.approx((1.0 - 0.16 - 0.0095) * 100.0)


def test_newest_frame_in_window_wins_and_frames_outside_are_ignored():
    frames = [frame(3.0, [mkt("A", yb=0.40, ya=0.42)]),       # outside
              frame(1.4, [mkt("A", yb=0.20, ya=0.22)]),       # inside, older
              frame(0.7, [mkt("A", yb=0.14, ya=0.16)]),       # inside, newest: this one counts
              frame(0.2, [mkt("A", yb=0.02, ya=0.04)])]       # too close
    got = cell.collect(frames, {"A": 0.0}, ["KXA"], W)["main"]
    assert list(got) == [("KXA", "E1")]
    assert got[("KXA", "E1")]["rows"][0]["yb"] == 0.14
    assert cell.collect(reversed(frames), {"A": 0.0}, ["KXA"], W)["main"][("KXA", "E1")]["rows"][0]["yb"] == 0.14


def test_dropped_rows_one_sided_no_result_non_binary_other_series_and_strike_type():
    frames = [frame(1.0, [mkt("A", ya=None), mkt("B"), mkt("C"), mkt("D", series="KXB"),
                          mkt("E", typ="between"), mkt("F", yb=0.16, ya=0.16), mkt("G")])]
    res = cell.binary({"A": [0.0, 1], "C": [0.5, 1], "D": [0.0, 1], "E": [0.0, 1], "F": [0.0, 1], "G": [1.0, 1]})
    assert "C" not in res
    got = cell.collect(frames, res, ["KXA"], W)["main"]
    assert [r["id"] for r in got[("KXA", "E1")]["rows"]] == ["G"]


def test_band_spread_and_nested_rungs_are_one_bet():
    frames = [frame(1.0, [mkt("A", yb=0.10, ya=0.12),            # mid 11: in
                          mkt("B", yb=0.22, ya=0.26),            # mid 24: in
                          mkt("C", yb=0.24, ya=0.26),            # mid 25: out (high is exclusive)
                          mkt("D", yb=0.10, ya=0.17)])]          # spread 7c: out
    res = {"A": 0.0, "B": 1.0, "C": 0.0, "D": 0.0}
    ev = cell.events_of(cell.collect(frames, res, ["KXA"], W)["main"], (10, 25), "no", 5.0)
    assert len(ev) == 1 and ev[0]["rungs"] == 2 and ev[0]["hit"] == 0.5
    a = (1 - 0.90 - cell.fee_per_contract(0.90)) * 100
    b = (0 - 0.78 - cell.fee_per_contract(0.78)) * 100
    assert ev[0]["net"] == pytest.approx((a + b) / 2)


def test_mirror_is_the_other_side_of_the_ladder():
    frames = [frame(1.0, [mkt("A", yb=0.14, ya=0.16), mkt("B", yb=0.84, ya=0.86)])]
    picked = cell.collect(frames, {"A": 0.0, "B": 1.0}, ["KXA"], W)["main"]
    ev = cell.events_of(picked, (10, 25), "no", 5.0)
    mir = cell.events_of(picked, (10, 25), "no", 5.0, mirror=True)
    assert ev[0]["mid"] == pytest.approx(15.0) and mir[0]["mid"] == pytest.approx(85.0)
    assert mir[0]["net"] == pytest.approx((1 - 0.86 - cell.fee_per_contract(0.86)) * 100)   # bought YES at the ask


def test_events_on_one_close_day_are_one_day():
    ev = [{"series": "KXA", "event": "a", "close": CLOSE, "day": "d1", "net": 10.0},
          {"series": "KXB", "event": "b", "close": CLOSE, "day": "d1", "net": -30.0},
          {"series": "KXA", "event": "c", "close": CLOSE + DAY, "day": "d2", "net": 8.0}]
    assert cell.by_day(ev) == [("d1", -10.0), ("d2", 8.0)]
    st = cell.pooled(ev)
    assert st["n"] == 2 and st["events"] == 3 and st["lost"] == 1 and st["mean"] == pytest.approx(-1.0)


def _st(days):
    st = cell.stats(days)
    st["h1"], st["h2"] = cell.halves(days)
    st["events"] = len(days)
    return st


def test_verdict_branches():
    assert cell.verdict(_st([5.0] * 10)).startswith("not evidence yet")
    assert cell.verdict(_st([5.0, -9.0] * 12)).startswith("LOSES")
    assert cell.verdict(_st([5.0 + 0.1 * i for i in range(24)])).startswith("unproven: no losing day")
    assert cell.verdict(_st([12.0, -80.0, 15.0, 14.0, 60.0, 11.0] * 4)).startswith("positive but not told apart")
    one_half = [-1.0, -2.0, 1.0, -1.5, 0.5, -1.0, -2.0, 1.0, -1.5, 0.5, -1.0, -0.5] + [9.0, 10.0, 11.0, 12.0] * 3
    assert cell.verdict(_st(one_half)).startswith("one half only")
    good = [10.0, 12.0, 9.0, 11.0, -5.0, 13.0] * 4
    v = cell.verdict(_st(good))
    assert v.startswith("holds on candle quotes") and "not a seat on its own" in v


def test_study_end_to_end_on_a_tiny_ledger(tmp_path, monkeypatch):
    hist = [frame(1.0, [mkt("A", yb=0.14, ya=0.16), mkt("P", series="KXP", event="EP", yb=0.14, ya=0.16)]),
            frame(2.0, [mkt("A", yb=0.20, ya=0.22)])]
    rec = [frame(0.9, [mkt("R", event="E2", close=CLOSE + DAY, yb=0.12, ya=0.14, ybs=500.0)], close=CLOSE + DAY)]
    monkeypatch.setattr(cell.panel, "outcomes", lambda data: {"A": [0.0, 1], "P": [1.0, 1], "R": [0.0, 1]})
    monkeypatch.setattr(cell.panel, "history_frames", lambda data: iter(hist))
    monkeypatch.setattr(cell.panel, "frames", lambda data, **kw: iter(rec))
    res = cell.study(tmp_path, ["KXA"], (10, 25), "no", (0.5, 1.5), placebo=["KXP"], horizons=(1.0, 2.0))
    assert res["pool"]["events"] == 1 and res["pool"]["n"] == 1           # the placebo is never pooled
    assert res["placebo_rows"][0]["series"] == "KXP" and res["placebo_rows"][0]["mean"] < 0
    assert res["horizons"][1]["cell"]["events"] == 1                       # the 2 h frame, its own window
    assert res["recorded"]["events"] == 1 and res["recorded"]["size_median"] == 500.0
    assert res["verdict"].startswith("not evidence yet")
    md = cell.markdown(res)
    assert "KXP (placebo)" in md and "Verdict" in md and "median 500" in md
