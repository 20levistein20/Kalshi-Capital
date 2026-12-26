"""backtest.py --mode history: a bot replayed through the real engine on Kalshi's own hourly candle frames.

The frames carry no size (engine/panel.py), so the backtester adds ONE stated assumption (a displayed size per quoted
side), reveals each result only at the venue's settle time, and reports P&L per independent event and close day."""
import json
import sys
import textwrap

import backtest as BT
from engine import panel

H = 3600.0
DAY = 86400.0
CLOSE = 1797544800.0            # 2026-12-17T22:00:00Z
SETTLE = CLOSE + 1200.0         # the venue's settle time, 20 minutes after the close


def static(t, series, close, floor):
    ev = t.rsplit("-", 1)[0]
    return {"id": "K:" + t, "desk": "kalshi", "kind": "binary", "title": t, "event": "K:" + ev, "series": series,
            "cat": "commodities", "close": close, "fee": ["k", 1.0, 0], "tick": 0.01, "min": 1, "open": close - 2 * DAY,
            "exp": close, "cce": 1, "strike": {"type": "greater", "floor": floor, "cap": None}, "und": "NG"}


def write_history(data, markets):
    """markets: [(ticker, series, close, floor, yes payout, settle ts, [[ts, yb, ya, last, volh, oi], ..])]"""
    d = data / "meta" / "panel" / "history"
    (d / "candles").mkdir(parents=True, exist_ok=True)
    by_day = {}
    with open(d / "markets.jsonl", "w") as f:
        for t, series, close, floor, res, sts, rows in markets:
            m = static(t, series, close, floor)
            f.write(json.dumps({"id": m["id"], "m": m, "res": res, "ts": sts, "v": 3.0, "vol": 100.0}) + "\n")
            by_day.setdefault(panel._day(close), []).append({"id": m["id"], "c": rows})
    for day, lines in by_day.items():
        with open(d / "candles" / f"{day}.jsonl", "w") as f:
            for ln in lines:
                f.write(json.dumps(ln) + "\n")


def rows(close, quotes, vol=5.0):
    """Hourly candles ending close - (n-1) h .. close - 0 h, one per (yb, ya) in `quotes` (the last is the closing hour)."""
    n = len(quotes)
    return [[close - (n - 1 - i) * H, yb, ya, None, vol, 10.0] for i, (yb, ya) in enumerate(quotes)]


def two_days(data):
    """Two natural-gas closes a day apart (the NO side wins the first rung of each, loses the second of day 2) and one
    gold rung with a crossed quote."""
    c1, c2 = CLOSE - DAY, CLOSE
    write_history(data, [
        ("KXNATGASD-26DEC1617-T3.30", "KXNATGASD", c1, 3.30, 0.0, c1 + 1200, rows(c1, [(0.20, 0.24)] * 4 + [(0.01, 0.03)])),
        ("KXNATGASD-26DEC1717-T3.20", "KXNATGASD", c2, 3.20, 0.0, SETTLE, rows(c2, [(0.20, 0.24)] * 4 + [(0.01, 0.03)])),
        ("KXNATGASD-26DEC1717-T3.15", "KXNATGASD", c2, 3.15, 1.0, SETTLE, rows(c2, [(0.20, 0.24)] * 3 + [(0.20, 0.24)] + [(0.97, 0.99)],
                                                                                 vol=0.0)),
        ("KXGOLDD-26DEC1717-T3600", "KXGOLDD", c2, 3600.0, 1.0, SETTLE, rows(c2, [(0.60, 0.55)] * 3)),
    ])


def write_strategy(tmp_path, monkeypatch, name, body):
    (tmp_path / f"{name}.py").write_text(textwrap.dedent(body))
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop(name, None)
    __import__(name)
    return name


NO_BUYER = """
    from engine.sdk import Strategy

    class NoBuyer(Strategy):
        NAME = "no buyer"
        POD = "P3"
        THESIS = "buys NO once on every natural gas rung quoted 20/24 one hour before its close. Wrong if it loses."
        PARAMS = {}
        CADENCE = "slow"
        def on_tick(self, ctx):
            for m in ctx.markets:
                h = (m.close - ctx.now) / 3600.0
                if m.series == "KXNATGASD" and 0.5 < h < 1.5 and m.yb == 0.20 and ctx.pos(m.token("N")) <= 0:
                    ctx.buy(m.token("N"), 1000, 0.10, limit=round(1 - m.yb, 4), tag="t")
"""


def test_no_history_is_reported_not_raised(tmp_path):
    snaps, info = BT.history_replay(tmp_path)
    assert snaps is None and info["frames"] == 0


def test_panel_frames_still_carry_no_size_and_the_replay_adds_the_stated_one(tmp_path):
    two_days(tmp_path)
    assert all(m["ybs"] == 0.0 and m["nas"] == 0.0 for f in panel.history_frames(tmp_path) for m in f["markets"])
    snaps, info = BT.history_replay(tmp_path, depth=20.0)
    snaps = list(snaps)
    gas = [m for s in snaps for m in s["markets"] if m["series"] == "KXNATGASD"]
    assert gas and all(m["ybs"] == m["nas"] == m["yas"] == m["nbs"] == 20.0 for m in gas)
    gold = [m for s in snaps for m in s["markets"] if m["series"] == "KXGOLDD"]
    assert len(gold) == 3 and all(m["ybs"] == 0.0 and m["nas"] == 0.0 and m["yas"] == 0.0 for m in gold)   # crossed: no size
    assert info["crossed"] == 3 and info["depth"] == 20.0 and info["markets"] == 4 and info["events"] == 3
    assert [s["ts"] for s in snaps] == sorted(s["ts"] for s in snaps)


def test_results_appear_once_and_never_before_the_settle_time(tmp_path):
    two_days(tmp_path)
    snaps, info = BT.history_replay(tmp_path)
    snaps = list(snaps)
    settle = {mid: v[1] for mid, v in panel.outcomes(tmp_path).items()}
    shown = {}
    for s in snaps:
        for mid, pay in s["resolved"].items():
            assert s["ts"] >= settle[mid], "a result was shown before the venue settled it"
            assert mid not in shown, "a result was shown twice"
            shown[mid] = pay
    assert set(shown) == set(settle) and info["resolved"] == 4 and info["unresolved_seen"] == 0
    # day 1's result is in a day-2 frame (the first at or after its settle time); day 2's only in the closing frame
    d1 = "K:KXNATGASD-26DEC1617-T3.30"
    first = next(s for s in snaps if d1 in s["resolved"])
    assert first["markets"] and first["ts"] == CLOSE - 4 * H
    assert snaps[-1]["markets"] == [] and snaps[-1]["ts"] > SETTLE and len(snaps[-1]["resolved"]) == 3


def test_series_filter_and_days_window(tmp_path):
    two_days(tmp_path)
    snaps, info = BT.history_replay(tmp_path, series=["KXGOLD"])
    snaps = list(snaps)
    assert {m["series"] for s in snaps for m in s["markets"]} == {"KXGOLDD"} and info["markets"] == 1
    assert set(snaps[-1]["resolved"]) == {"K:KXGOLDD-26DEC1717-T3600"}            # only what was replayed is revealed
    snaps, info = BT.history_replay(tmp_path, days=0.25)                           # the last six hours of the history
    snaps = list(snaps)
    assert snaps[0]["ts"] >= CLOSE + (DAY - CLOSE % DAY) - 0.25 * DAY and info["markets"] == 3


def test_a_no_taker_fills_at_the_assumed_size_settles_and_is_scored_per_event(tmp_path, monkeypatch):
    two_days(tmp_path)
    mod = write_strategy(tmp_path, monkeypatch, "bt_hist_no_buyer", NO_BUYER)
    snaps, info = BT.history_replay(tmp_path, depth=20.0)
    out = BT._run(mod, "P3", snaps, None, 0.5, keep_fills=True)
    assert not out["errors"], out["errors"]
    fills = out.pop("_fills")
    buys = [f for f in fills if f["side"] == "buy"]
    # three rungs, each 50% of the assumed 20 lots at the NO ask 1 - 0.20, one hour before its close
    assert len(buys) == 3 and all(f["qty"] == 10 and abs(f["px"] - 0.80) < 1e-9 for f in buys)
    assert sorted(f["ts"] for f in buys) == [CLOSE - DAY - H, CLOSE - H, CLOSE - H]
    assert out.pop("_open") == {}                                                 # everything settled
    ev = BT.history_events(tmp_path, fills)
    fee = buys[0]["fee"]
    assert fee > 0
    win, lose = round(10 * 0.20 - fee, 2), round(-10 * 0.80 - fee, 2)
    by = {r["event"]: r for r in ev["rows"]}
    assert by["K:KXNATGASD-26DEC1617"]["net"] == win and by["K:KXNATGASD-26DEC1617"]["rungs"] == 1
    assert by["K:KXNATGASD-26DEC1717"]["net"] == round(win + lose, 2) and by["K:KXNATGASD-26DEC1717"]["rungs"] == 2
    e = ev["events"]
    assert (e["n"], e["won"], e["lost"]) == (2, 1, 1) and e["worst"] == round(win + lose, 2) and e["best"] == win
    assert abs(e["net"] - out["all"]["pnl"]) < 0.02                               # the table ties to the equity curve
    assert ev["days"]["n"] == 2 and ev["series"]["KXNATGASD"]["n"] == 2
    assert ev["untraded_fills"] == [1, 3]                                         # T3.15 did not trade in its fill hour
    assert out["steps"] == info["frames"] + 1 and info["frames"] == 10
    assert out["idle_rule"]["longest_fill_less_days"] > 0


def test_event_table_counts_same_day_ladders_as_one_day_and_skips_open_events(tmp_path):
    c = CLOSE
    write_history(tmp_path, [("KXNATGASD-26DEC1717-T3.20", "KXNATGASD", c, 3.2, 0.0, SETTLE, rows(c, [(0.2, 0.24)] * 2)),
                             ("KXNATGASW-26DEC1717-T3.20", "KXNATGASW", c, 3.2, 0.0, SETTLE, rows(c, [(0.2, 0.24)] * 2)),
                             ("KXGOLDD-26DEC1817-T3600", "KXGOLDD", c + DAY, 3600.0, 1.0, SETTLE + DAY, rows(c + DAY, [(0.5, 0.52)]))])
    mk = lambda t, side, q, px, ts=c - H: {"ts": ts, "bot": "BT-1", "inst": f"K:{t}:N", "side": side, "qty": q, "px": px, "fee": 0.1}
    fills = [mk("KXNATGASD-26DEC1717-T3.20", "buy", 10, 0.8), mk("KXNATGASD-26DEC1717-T3.20", "settle", 10, 1.0, SETTLE),
             mk("KXNATGASW-26DEC1717-T3.20", "buy", 10, 0.8), mk("KXNATGASW-26DEC1717-T3.20", "settle", 10, 0.0, SETTLE),
             mk("KXGOLDD-26DEC1817-T3600", "buy", 5, 0.5, c + DAY)]
    ev = BT.history_events(tmp_path, fills, {"K:KXGOLDD-26DEC1817-T3600:N": 5})
    assert ev["events"]["n"] == 2 and ev["days"]["n"] == 1 and ev["open_events"] == 1
    assert ev["days"]["net"] == round((2.0 - 0.2) + (-8.0 - 0.2), 2) and ev["days"]["t"] is None
    assert set(ev["series"]) == {"KXNATGASD", "KXNATGASW"}


def test_verdict_needs_days_and_a_t_and_is_never_proof():
    c = BT._cluster
    assert "nothing shown" in BT.history_verdict({"days": c([])})
    assert "LOSES" in BT.history_verdict({"days": c([-1.0] * 30)})
    assert "not evidence yet" in BT.history_verdict({"days": c([1.0, 2.0, 1.5])})
    luck = [2.0] * 20 + [-18.0] * 2
    assert "luck" in BT.history_verdict({"days": c(luck)})
    one = [0.1, 0.2] * 12 + [40.0]
    v = BT.history_verdict({"days": c(one)})
    assert "luck" in v or "one day" in v
    good = BT.history_verdict({"days": c([1.0, 2.0, 1.5, 0.5, -0.5] * 6)})
    assert "quotes-only evidence" in good and "ASSUMED" in good and "not proof" in good


def test_a_single_mode_run_keeps_the_other_modes_of_the_same_source():
    prev = {"file": "s.py", "src": "aa", "params": {}, "ran": 1.0, "modes": {"snaps": {"steps": 3}, "history": {"steps": 9}}}
    new = lambda **kw: dict({"file": "s.py", "src": "aa", "params": {}, "ran": 2.0, "modes": {"history": {"steps": 10}}}, **kw)
    out = BT.merge_result(prev, new())
    assert out["modes"]["history"] == {"steps": 10, "ran": 2.0} and out["modes"]["snaps"] == {"steps": 3, "ran": 1.0}
    assert list(BT.merge_result(prev, new(src="bb"))["modes"]) == ["history"]         # the strategy changed: nothing kept
    assert list(BT.merge_result(prev, new(params={"a": 1}))["modes"]) == ["history"]
    assert list(BT.merge_result(None, new())["modes"]) == ["history"]
    legacy = {"file": "s.py", "params": {}, "ran": 1.0, "modes": {"snaps": {"steps": 3}}}
    assert set(BT.merge_result(legacy, new())["modes"]) == {"history", "snaps"}


def test_report_lines_state_the_assumption(tmp_path):
    rr = {"history": {"depth": 20.0, "frames": 10, "markets": 4, "events": 3, "first": CLOSE - DAY, "last": CLOSE,
                      "series": "all", "crossed": 3, "unresolved_seen": 0},
          "by_event": {"events": BT._cluster([1.0, -2.0]), "days": BT._cluster([1.0, -2.0]), "series": {"KXNATGASD": BT._cluster([1.0, -2.0])},
                       "untraded_fills": [1, 3], "open_events": 0, "rows": []},
          "idle_rule": {"off_in_replay": True, "longest_fill_less_days": 1.0}}
    text = "\n".join(BT.report_lines("history", rr))
    assert "ASSUMED: 20 contracts" in text and "taker fills only" in text and "no perps" in text
    assert "did not trade: 1 of 3" in text and "stale-quote risk" in text and "verdict: LOSES" in text


def test_a_perp_bot_with_no_fills_is_told_why():
    rr = {"history": None, "reads_perps": True,
          "by_event": {"events": BT._cluster([]), "days": BT._cluster([]), "series": {}, "untraded_fills": [0, 0], "open_events": 0}}
    text = "\n".join(BT.report_lines("history", rr))
    assert "nothing shown" in text and "history frames carry none" in text
    rr["by_event"]["untraded_fills"] = [0, 2]
    assert "history frames carry none" not in "\n".join(BT.report_lines("history", rr))
