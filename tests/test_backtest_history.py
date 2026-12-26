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
    assert "ASSUMED: 20 contracts" in text and "taker fills only" in text and "perps: none in this replay" in text
    assert "did not trade: 1 of 3" in text and "stale-quote risk" in text and "verdict: LOSES" in text


def test_a_perp_bot_with_no_fills_is_told_why():
    rr = {"history": None, "reads_perps": True,
          "by_event": {"events": BT._cluster([]), "days": BT._cluster([]), "series": {}, "untraded_fills": [0, 0], "open_events": 0}}
    text = "\n".join(BT.report_lines("history", rr))
    assert "nothing shown" in text and "history frames carry none" in text
    rr["by_event"]["untraded_fills"] = [0, 2]
    assert "history frames carry none" not in "\n".join(BT.report_lines("history", rr))


# ------------------------------------------------------------------ perps in the history frames (2026-12-26)
PERP = "KXHHGASFUTURE"


def _pcfg():
    from kc_helpers import cfg
    c = cfg()
    c["perps"] = dict(c["perps"], tickers={PERP: {"grp": "NATGAS", "und": "NG", "idio": 0.05}})
    c["perps"].pop("candles_only", None)
    return c


def perp_candles(data, hours, px=0.33, record_only=None):
    """Hourly candles of the gas perp ENDING at CLOSE - h hours for h in `hours` (in the rolling cache)."""
    rows = sorted([CLOSE - h * H, px, px, px, px + 0.001 * i, 10.0] for i, h in enumerate(hours))
    c = {PERP: rows}
    if record_only:
        c[record_only] = rows
    (data / "cache").mkdir(parents=True, exist_ok=True)
    (data / "cache" / "perp_candles.json").write_text(json.dumps({"ts": CLOSE, "candles": c}))


def test_frames_carry_the_perp_of_their_own_hour_and_only_that(tmp_path):
    two_days(tmp_path)
    perp_candles(tmp_path, [10, 3, 2, 1, 0], record_only="KXTTFFUTURE")       # none at CLOSE - 4 h; one in an hour with no ladder quote
    snaps, info = BT.history_replay(tmp_path, cfg=_pcfg())
    snaps = list(snaps)
    by_ts = {s["ts"]: s for s in snaps}
    assert "perps" not in by_ts[CLOSE - 4 * H]                                   # the perp had no candle that hour: no quote
    q = by_ts[CLOSE - 1 * H]["perps"]["P:" + PERP]
    assert set(by_ts[CLOSE - 1 * H]["perps"]) == {"P:" + PERP}                   # a record-only ticker is never a quote
    assert q["bid"] < q["last"] < q["ask"] and q["ref"] == q["last"] and q["open"] == 1 and q["bs"] == BT.ASSUMED_DEPTH
    assert q["last"] == 0.33 + 0.001 * 3                                         # the candle ENDING at this frame, not a later one
    assert by_ts[CLOSE - 10 * H]["markets"] == [] and "P:" + PERP in by_ts[CLOSE - 10 * H]["perps"]   # a perps-only frame
    p = info["perps"]
    assert p["frames"] == 5 and p["perp_only_frames"] == 1 and p["tickers"][PERP]["candles"] == 5
    assert "KXTTFFUTURE" in info["seed"]["candles"]["candles"]                   # readable as history, as live
    assert [s["ts"] for s in snaps] == sorted(s["ts"] for s in snaps)


def test_no_perps_flag_and_no_cfg_give_the_old_frames(tmp_path):
    two_days(tmp_path)
    old = [dict(s) for s in BT.history_replay(tmp_path)[0]]
    perp_candles(tmp_path, [3, 2, 1, 0])
    for kw in ({}, {"cfg": _pcfg(), "perps": False}):
        snaps, info = BT.history_replay(tmp_path, **kw)
        assert list(snaps) == old and "perps" not in info and "seed" not in info


PERP_BUYER = """
    from engine.sdk import Strategy

    SEEN = []

    class PerpBuyer(Strategy):
        NAME = "perp priced buyer"
        POD = "P3"
        THESIS = "buys NO on the 3.20 rung one hour before the close when the gas perp ref is under the strike. Wrong if it loses."
        PARAMS = {}
        CADENCE = "slow"
        def on_tick(self, ctx):
            q = ctx.perp("KXHHGASFUTURE")
            h = ctx.perp_hist("KXHHGASFUTURE", "mid", "hourly")
            SEEN.append((ctx.now, h[-1][0] if h else None, bool(q)))
            if not q:
                return
            for m in ctx.markets:
                hrs = (m.close - ctx.now) / 3600.0
                if m.id.endswith("T3.20") and 0.5 < hrs < 1.5 and q.ref / q.cs < 3.20 * 1.5 and ctx.pos(m.token("N")) <= 0:
                    ctx.buy(m.token("N"), 1000, 0.10, limit=round(1 - m.yb, 4), tag="t")
"""


def test_a_perp_priced_bot_trades_on_the_history_and_never_sees_a_later_candle(tmp_path, monkeypatch):
    two_days(tmp_path)
    perp_candles(tmp_path, [3, 2, 1, 0, -1])
    mod = write_strategy(tmp_path, monkeypatch, "bt_hist_perp_buyer", PERP_BUYER)
    seen = sys.modules[mod].SEEN
    snaps, info = BT.history_replay(tmp_path, cfg=_pcfg())
    r = BT._run(mod, "P3", snaps, None, 0.5, seed=info.pop("seed", None), keep_fills=True)
    assert r["errors"] == []
    buys = [f for f in r["_fills"] if f["side"] == "buy"]
    assert len(buys) == 1 and buys[0]["ts"] == CLOSE - H and buys[0]["qty"] == 10.0     # half the assumed 20
    assert seen and all(last is None or last <= now for now, last, _ in seen), "a frame saw a candle from its future"
    assert any(last == now for now, last, _ in seen)                                     # and it does see its own hour's
    assert [has for now, _, has in seen if now == CLOSE - 4 * H] == [False]             # no candle that hour: no quote
    # without perps the same bot cannot trade, and the report says why
    del seen[:]
    snaps, info = BT.history_replay(tmp_path, cfg=_pcfg(), perps=False)
    r0 = BT._run(mod, "P3", snaps, None, 0.5, keep_fills=True)
    assert [f for f in r0["_fills"] if f["side"] == "buy"] == []


def test_a_ladder_bot_that_reads_no_perp_gets_the_same_fills_either_way(tmp_path, monkeypatch):
    two_days(tmp_path)
    perp_candles(tmp_path, [30, 29, 28, 3, 2, 1, 0])
    mod = write_strategy(tmp_path, monkeypatch, "bt_hist_no_buyer_p", NO_BUYER)
    out = []
    for kw in ({}, {"cfg": _pcfg()}):
        snaps, info = BT.history_replay(tmp_path, **kw)
        r = BT._run(mod, "P3", snaps, None, 0.5, seed=info.pop("seed", None), keep_fills=True)
        out.append(([(f["ts"], f["inst"], f["side"], f["qty"], f["px"], f.get("fee")) for f in r["_fills"]], r["all"]["pnl"]))
    assert out[0] == out[1] and out[0][0]


def test_report_says_what_the_perps_were(tmp_path):
    two_days(tmp_path)
    perp_candles(tmp_path, [3, 2, 1, 0])
    snaps, info = BT.history_replay(tmp_path, cfg=_pcfg())
    list(snaps)
    info.pop("seed")
    text = "\n".join(BT.hist_perp_lines(info))
    assert "perps: on 4 of" in text and "hourly close" in text and "basis 0" in text and "no perp quote" in text
    json.dumps(info)                                                             # the info is saved with the result
    snaps, info = BT.history_replay(tmp_path, cfg=_pcfg(), days=0.01)
    list(snaps)
    assert "no hourly perp candle inside the replayed hours" in "\n".join(BT.hist_perp_lines(info))
    rr = {"history": dict(info, frames=7, perps=dict(info["perps"], frames=3)), "reads_perps": True,
          "by_event": {"events": BT._cluster([]), "days": BT._cluster([]), "series": {}, "untraded_fills": [0, 0], "open_events": 0}}
    assert "perps were present on 3 of 7 frames" in "\n".join(BT.report_lines("history", rr))

