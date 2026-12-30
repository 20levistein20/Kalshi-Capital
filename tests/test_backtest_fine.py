"""Fine mode (scripts/backtest.py --mode fine): the ledger's two-minute near-close books replayed through the real
engine on the live clocks. Full frames are slow ticks, fine-only frames fast ticks; a slow bot acts on the former
only; sizes are the recorded ones; results appear at their settle time; the table counts independent bets."""
import gzip
import json
import sys
import textwrap
from pathlib import Path

import backtest as BT
import kc_helpers as K
from engine import fine as F

NOW = K.NOW
CLOSE = NOW + 2 * 3600.0                 # the natgas event closes two hours after the first full frame
SETTLE = CLOSE + 300.0
CFG = K.cfg()


def rung(t, yb, ya, now, ybs=40.0, yas=30.0, series="KXNATGASD", event="KXNATGASD-E1", close=CLOSE):
    m = K.mkt(t, yb=yb, ya=ya, ybs=ybs, yas=yas, close=close, series=series, event=event,
              strike={"type": "greater", "floor": 3.0})
    for k in ("nbs", "nas", "min"):                          # recorded rows carry neither (engine/runner._compact)
        m.pop(k, None)
    return m


def full(data, ts, markets):
    p = Path(data) / "snaps" / F._day(ts) / (F._hms(ts)[:4] + ".json.gz")
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", encoding="utf-8") as f:
        json.dump({"ts": ts, "ok": True, "markets": markets}, f)


def near(data, ts, markets, perps=None):
    fr = F.build_frame(F.conf({}), {"ts": ts, "ok": True, "markets": markets, **({"perps": perps} if perps else {})}, ts)
    assert fr is not None
    F.write_frame(data, fr)


def settled(data, results):
    p = Path(data) / "meta" / "settled.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({mid: [pay, ts] for mid, (pay, ts) in results.items()}))


def ledger(data, quote_at=600.0, gap=False):
    """Full frames every 30 minutes for 2.5 hours and a fine frame every 120 s for the first hour. The rung A is quoted
    40/42 everywhere except in ONE fine-only frame (NOW + quote_at), where it is 20/24 with 40 contracts on the bid.
    A far market sits in the full frames only; B is quoted only near the close (fine frames only). `gap` drops the
    full frame at NOW + 1800, as a slow tick whose frame is missing from the ledger."""
    far = K.mkt("KXFAR-1", close=NOW + 30 * 86400.0)
    for i in range(6):
        t = NOW + i * 1800.0
        if gap and i == 1:
            continue
        full(data, t, [rung("KXNATGASD-E1-A", 0.40, 0.42, t), far] if t < CLOSE else [far])
    for j in range(0, 31):
        t = NOW + j * 120.0
        a = rung("KXNATGASD-E1-A", 0.20, 0.24, t) if t == NOW + quote_at else rung("KXNATGASD-E1-A", 0.40, 0.42, t)
        near(data, t, [a, rung("KXNATGASD-E1-B", 0.05, 0.07, t)])
    settled(data, {"K:KXNATGASD-E1-A": (0.0, SETTLE), "K:KXNATGASD-E1-B": (0.0, SETTLE)})


def write_strategy(tmp_path, monkeypatch, name, body):
    (tmp_path / f"{name}.py").write_text(textwrap.dedent(body))
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop(name, None)
    __import__(name)
    return name


BOT = """
    from engine.sdk import Strategy

    SEEN = []          # (now, ids shown) on every tick the bot acted

    class Probe(Strategy):
        NAME = "fine probe"
        POD = "P3"
        THESIS = "buys NO on a natural gas rung quoted 20/24. Wrong if it loses."
        PARAMS = {}
        CADENCE = "%s"
        def on_tick(self, ctx):
            SEEN.append((ctx.now, sorted(m.id for m in ctx.markets)))
            for m in ctx.markets:
                if m.series == "KXNATGASD" and m.yb == 0.20 and ctx.pos(m.token("N")) <= 0:
                    ctx.buy(m.token("N"), 1000, 0.10, limit=round(1 - m.yb, 4), tag="t")
"""


def test_no_near_close_frames_is_reported_not_raised(tmp_path):
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG)
    assert snaps is None and "no near-close frames" in info["why"]
    assert "skipped" in BT.run_fine("x", "P3", "fast", tmp_path, CFG)
    near(tmp_path, NOW, [rung("KXNATGASD-E1-A", 0.4, 0.42, NOW)])            # fine frames but no full frame at all
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG)
    assert snaps is None and "no full" in info["why"]


def test_one_tick_is_one_snapshot_full_frames_are_slow_and_fine_only_frames_are_partial_and_fast(tmp_path):
    ledger(tmp_path)
    near(tmp_path, NOW - 240.0, [rung("KXNATGASD-E1-A", 0.4, 0.42, NOW - 240.0)])     # before the first full frame
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG)
    snaps = list(snaps)
    ts = [s["ts"] for s in snaps]
    assert ts == sorted(ts) and len(set(ts)) == len(ts) and ts[0] == NOW        # starts on a full frame, one per tick
    by = {s["ts"]: s for s in snaps}
    first = by[NOW]
    assert first["clock"] == "slow"
    assert sorted(m["id"] for m in first["markets"]) == ["K:KXFAR-1", "K:KXNATGASD-E1-A", "K:KXNATGASD-E1-B"]   # B from the fine frame
    assert sum(1 for m in first["markets"] if m["id"] == "K:KXNATGASD-E1-A") == 1
    part = by[NOW + 120.0]
    assert part["clock"] == "fast" and sorted(m["id"] for m in part["markets"]) == ["K:KXNATGASD-E1-A", "K:KXNATGASD-E1-B"]
    assert all(m["nas"] == m["ybs"] and m["nbs"] == m["yas"] for m in part["markets"])       # NO sizes derived, none invented
    assert by[NOW + 1800.0]["clock"] == "slow" and by[NOW + 3600.0]["clock"] == "slow"
    assert [s["clock"] for s in snaps].count("slow") == 6                        # the six full frames
    assert info["full_frames"] == 6 and info["fine_frames"] == 28 and info["merged"] == 3
    assert info["dropped_before_first_full"] == 0                                # it lies before the window's start
    assert info["markets"] == 3 and info["events"] == 2


def test_results_appear_once_and_never_before_the_settle_time(tmp_path):
    ledger(tmp_path)
    snaps = list(BT.fine_replay(tmp_path, cfg=CFG)[0])
    shown = {}
    for s in snaps:
        for mid, pay in s["resolved"].items():
            assert s["ts"] >= SETTLE and mid not in shown
            shown[mid] = pay
    assert shown == {"K:KXNATGASD-E1-A": 0.0, "K:KXNATGASD-E1-B": 0.0}
    assert all(not s["resolved"] for s in snaps if s["ts"] < SETTLE)
    assert snaps[-1]["markets"] and snaps[-1]["ts"] == NOW + 5 * 1800.0         # a recorded frame showed them: no closing frame
    # results that settle after the last recorded frame come in a closing frame of their own, a slow tick with no market
    late = NOW + 5 * 1800.0 + 60.0
    settled(tmp_path, {"K:KXNATGASD-E1-A": (0.0, late), "K:KXNATGASD-E1-B": (1.0, late)})
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG)
    snaps = list(snaps)
    assert all(not s["resolved"] for s in snaps[:-1]) and snaps[-1]["ts"] > late and snaps[-1]["clock"] == "slow"
    assert snaps[-1]["markets"] == [] and snaps[-1]["resolved"] == {"K:KXNATGASD-E1-A": 0.0, "K:KXNATGASD-E1-B": 1.0}
    assert info["resolved"] == 2 and info["unresolved_seen"] == 1               # the far market has no result yet


def test_series_filter_skips_empty_fine_frames_and_never_a_full_frame(tmp_path):
    ledger(tmp_path)
    snaps, info = BT.fine_replay(tmp_path, series=["KXFAR"], cfg=CFG)
    snaps = list(snaps)
    assert [s["clock"] for s in snaps] == ["slow"] * 6 and info["skipped_no_market"] == 28
    assert all(m["series"] == "KXFAR" for s in snaps for m in s["markets"])
    snaps, info = BT.fine_replay(tmp_path, days=0.0001, cfg=CFG)                # a window with no full frame in it
    assert snaps is None and "no full" in info["why"]
    # a window shorter than the coverage starts on the first full frame inside it and says older days were left out
    old = NOW - 3 * 86400.0
    full(tmp_path, old, [K.mkt("KXFAR-1", close=NOW + 30 * 86400.0)])
    near(tmp_path, old, [rung("KXNATGASD-E0-A", 0.4, 0.42, old, event="KXNATGASD-E0", close=old + 3600.0)])
    snaps, info = BT.fine_replay(tmp_path, days=1.0, cfg=CFG)
    assert next(iter(snaps))["ts"] == NOW and info["window_cut"] and info["recorded_days"] == 2
    snaps, info = BT.fine_replay(tmp_path, days=30.0, cfg=CFG)
    assert next(iter(snaps))["ts"] == old and not info["window_cut"]


def test_a_fast_bot_takes_the_two_minute_quote_at_its_recorded_size_and_a_slow_bot_never_sees_it(tmp_path, monkeypatch):
    ledger(tmp_path)
    fast = write_strategy(tmp_path, monkeypatch, "bt_fine_fast", BOT % "fast")
    r = BT.run_fine(fast, "P3", "fast", tmp_path, CFG)
    assert not r["errors"], r["errors"]
    seen = sys.modules[fast].SEEN
    assert len(seen) == r["steps"] == r["fine"]["bot_ticks"] == 34 and r["fine"]["clock_forced"] == 0
    assert [ids for now, ids in seen if now == NOW + 120.0] == [["K:KXNATGASD-E1-A", "K:KXNATGASD-E1-B"]]   # partial
    ev, sz = r["by_event"], r["sizes"]
    # one NO buy at 1 - 0.20 in the frame at +600 s: half of the 40 contracts on the YES bid, settled NO
    assert sz == {"fills": 1, "got": 20.0, "shown": 40.0, "no_row": 0, "under_5": 0, "share": 0.5, "median_shown": 40.0}
    assert ev["trades"] == 1 and ev["events"]["n"] == 1 and ev["events"]["won"] == 1 and ev["open_events"] == 0
    row = ev["rows"][0]
    assert row["event"] == "K:KXNATGASD-E1" and row["series"] == "KXNATGASD" and row["close"] == CLOSE
    assert 0 < row["net"] < 20 * 0.20 and abs(row["net"] - r["all"]["pnl"]) < 0.02      # net of the fee; ties to the curve
    assert ev["unit"] == "day" and "only 1 independent close day:" in BT.fine_verdict(ev)

    slow = write_strategy(tmp_path, monkeypatch, "bt_fine_slow", BOT % "slow")
    r = BT.run_fine(slow, "P3", "slow", tmp_path, CFG)
    seen = sys.modules[slow].SEEN
    assert [now for now, _ in seen] == [NOW + i * 1800.0 for i in range(6)]     # the full frames, nothing between
    assert r["fine"]["bot_ticks"] == 6 and r["steps"] == 34 and r["sizes"]["fills"] == 0 and r["by_event"]["trades"] == 0
    assert all("K:KXFAR-1" in ids for _, ids in seen)                           # never a partial cross-section
    # the same slow FILE on the fast clock is the fast bot: one flag, no mutant
    sys.modules[slow].SEEN.clear()
    r = BT.run_fine(slow, "P3", "slow", tmp_path, CFG, clock="fast")
    assert r["sizes"]["fills"] == 1 and r["fine"]["cadence"] == "fast" and r["fine"]["cadence_from"] == "--clock"
    lines = "\n".join(BT.report_lines("fine", r))
    assert "clock: fast (--clock)" in lines and "NOT THERE: prints" in lines and "20 contracts got of 40 displayed" in lines
    assert "verdict (unit: close day)" in lines and "proof" not in lines.replace("it is not proof of an edge", "")


def test_a_missing_full_frame_never_lets_a_slow_bot_act_on_a_partial_frame(tmp_path, monkeypatch):
    ledger(tmp_path, gap=True)                 # 60 minutes between two full frames, fine frames all the way through
    slow = write_strategy(tmp_path, monkeypatch, "bt_fine_gap", BOT % "slow")
    r = BT.run_fine(slow, "P3", "slow", tmp_path, CFG)
    seen = sys.modules[slow].SEEN
    assert all("K:KXFAR-1" in ids for _, ids in seen) and [now for now, _ in seen] == [NOW + i * 1800.0 for i in (0, 2, 3, 4, 5)]
    assert r["fine"]["clock_forced"] >= 1 and r["sizes"]["fills"] == 0
    assert "set to the recorded tick kind" in "\n".join(BT.report_lines("fine", r))


def test_force_clock_moves_only_the_sandbox_clock_and_only_on_a_disagreement(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    assert BT.force_clock(tmp_path, {"ts": NOW, "clock": "slow"}, 1800.0) == 0          # no state yet: the engine's first tick is slow
    p = d / "tick_state.json"
    p.write_text(json.dumps({"n": 3, "slow_ts": NOW, "week": "w"}))
    assert BT.force_clock(tmp_path, {"ts": NOW + 120, "clock": "fast"}, 1800.0) == 0     # the engine agrees: fast
    assert BT.force_clock(tmp_path, {"ts": NOW + 1790, "clock": "slow"}, 1800.0) == 0    # the engine agrees: slow (30 min less 20 s)
    assert json.loads(p.read_text()) == {"n": 3, "slow_ts": NOW, "week": "w"}
    n = [0]
    assert BT.force_clock(tmp_path, {"ts": NOW + 2400, "clock": "fast"}, 1800.0, n) == 1  # engine would say slow: held fast
    st = json.loads(p.read_text())
    assert st["n"] == 3 and st["week"] == "w" and NOW + 2400 - st["slow_ts"] < 1780
    assert BT.force_clock(tmp_path, {"ts": NOW + 2500, "clock": "slow"}, 1800.0, n) == 1  # a full frame is a slow tick
    assert NOW + 2500 - json.loads(p.read_text())["slow_ts"] >= 1780 and n == [2]


def _fill(mid, side, qty, px, fee=0.0, kind="buy"):
    return {"inst": mid + ":" + side, "side": kind, "qty": qty, "px": px, "fee": fee, "ts": NOW}


def test_event_table_units_close_times_for_markets_that_close_many_times_a_day_and_days_otherwise():
    meta, fills = {}, []
    for i in range(8):                                      # two metals, four 15-minute closes: the same close times
        for s in ("KXPLATINUM15M", "KXPALLADIUM15M"):
            mid = f"K:{s}-E{i}-00"
            meta[mid] = (f"K:{s}-E{i}", s, NOW + (i // 2) * 900.0)
            fills += [_fill(mid, "Y", 10, 0.90, 0.07), _fill(mid, "Y", 10, 1.0 if i != 5 else 0.0, kind="settle")]
    ev = BT.fine_events(fills, {}, meta)
    assert ev["unit"] == "time" and ev["events"]["n"] == 16 and ev["times"]["n"] == 4 and ev["days"]["n"] == 1
    assert ev["events"]["lost"] == 2 and ev["times"]["lost"] == 1 and ev["trades"] == 16
    assert abs(ev["events"]["net"] - (14 * (1.0 - 0.07) + 2 * (-9.0 - 0.07))) < 1e-6
    assert "close time" in BT.fine_verdict(ev)
    # a daily ladder: nested rungs are one event, the unit is the close day, an event with an open rung is not counted
    meta = {"K:KXNATGASD-D1-A": ("K:KXNATGASD-D1", "KXNATGASD", NOW), "K:KXNATGASD-D1-B": ("K:KXNATGASD-D1", "KXNATGASD", NOW),
            "K:KXNATGASD-D2-A": ("K:KXNATGASD-D2", "KXNATGASD", NOW + 86400.0)}
    fills = [_fill("K:KXNATGASD-D1-A", "N", 10, 0.8), _fill("K:KXNATGASD-D1-A", "N", 10, 1.0, kind="settle"),
             _fill("K:KXNATGASD-D1-B", "N", 10, 0.9), _fill("K:KXNATGASD-D1-B", "N", 10, 1.0, kind="settle"),
             _fill("K:KXNATGASD-D2-A", "N", 10, 0.8)]
    ev = BT.fine_events(fills, {"K:KXNATGASD-D2-A:N": 10}, meta)
    assert ev["unit"] == "day" and ev["events"]["n"] == 1 and ev["rows"][0]["rungs"] == 2 and ev["open_events"] == 1
    assert abs(ev["events"]["net"] - 3.0) < 1e-9


def test_verdict_needs_units_and_a_t_and_is_never_proof():
    def ev(nets, unit="time"):
        c = BT._cluster(nets)
        return {"unit": unit, "times": c, "days": c}
    assert BT.fine_verdict(ev([])) == "no closed bet: nothing shown"
    assert BT.fine_verdict(ev([1.0, -3.0] * 15)).startswith("LOSES on the recorded books")
    assert "not evidence yet" in BT.fine_verdict(ev([1.0] * 5, "day"))
    assert "not told apart from luck" in BT.fine_verdict(ev([5.0, -4.0] * 15))
    lumpy = {"n": 25, "net": 10.0, "mean": 0.4, "t": 2.5, "lost": 0, "worst": 0.1, "best_share": 0.6}
    assert "one of them is 60% of the profit: not evidence" in BT.fine_verdict({"unit": "day", "days": lumpy, "times": lumpy})
    good = BT.fine_verdict(ev([1.0, 1.2, 0.8, 1.1] * 6))
    assert good.startswith("recorded-books evidence") and "it is not proof of an edge" in good


def test_a_bot_that_reads_ext_feeds_and_made_no_fill_is_told_why():
    rr = {"by_event": BT.fine_events([], {}, {}), "reads_ext": True}
    assert "ext feeds are not in the recorded frames" in "\n".join(BT.fine_lines(rr))
    rr["by_event"]["trades"] = 2
    assert "ext feeds are not" not in "\n".join(BT.fine_lines(rr))


def test_the_other_modes_keep_the_slow_roster_and_their_clock(tmp_path):
    tmp = BT._sandbox("x", "P3")
    try:
        assert json.load(open(tmp / "root" / "fund" / "roster.json"))["bots"][0]["cadence"] == "slow"
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    tmp = BT._sandbox("x", "P3", cadence="fast")
    try:
        assert json.load(open(tmp / "root" / "fund" / "roster.json"))["bots"][0]["cadence"] == "fast"
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


# ---- the perp clock: an index newer than the quote it prices is look-ahead (engine/fetch.py fetches the perps first
#      since 2026-12-29; the frames recorded before keep an index 18 to 68 s newer than their quotes) ------------------
def perp_ledger(data, lead):
    """The ledger of `ledger`, with a gold perp in every near-close frame whose `ref` names its tick (3.000 + j/1000)
    and whose `ref_ts` is `lead` seconds after the frame's start."""
    far = K.mkt("KXFAR-1", close=NOW + 30 * 86400.0)
    for i in range(6):
        t = NOW + i * 1800.0
        full(data, t, [rung("KXNATGASD-E1-A", 0.40, 0.42, t), far] if t < CLOSE else [far])
    for j in range(0, 31):
        t = NOW + j * 120.0
        gold = {"id": "P:KXGOLDPERP", "ticker": "KXGOLDPERP", "kind": "perp", "bid": 3.0, "ask": 3.01, "open": 1,
                "ref": round(3.0 + j / 1000.0, 3), "ref_ts": t + lead}
        shut = {"id": "P:KXSILVERPERP", "ticker": "KXSILVERPERP", "kind": "perp", "open": 0, "ref": 4.0,
                "ref_ts": t - 2 * 86400.0}                               # a closed perp never enters the lead
        near(data, t, [rung("KXNATGASD-E1-A", 0.40, 0.42, t)], perps={"P:KXGOLDPERP": gold, "P:KXSILVERPERP": shut})
    settled(data, {"K:KXNATGASD-E1-A": (0.0, SETTLE)})


def _tick_of(snap):
    return round((snap["perps"]["P:KXGOLDPERP"]["ref"] - 3.0) * 1000)


def test_frames_recorded_perps_last_are_counted_as_an_index_newer_than_the_quotes(tmp_path):
    perp_ledger(tmp_path, lead=26.0)
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG)
    snaps = list(snaps)
    with_p = [s for s in snaps if s.get("perps")]
    assert len(with_p) == 31 == info["perp_frames"] == info["perp_ahead"] and info["perp_no_lagged"] == 0
    assert all(_tick_of(s) == round((s["ts"] - NOW) / 120.0) for s in with_p)       # lag 0: each tick its own perps
    assert sorted(info["_leads"])[15] == 26.0                                       # the closed perp's old stamp is not in it
    line = "\n".join(BT.perp_clock_lines(dict(info, perp_lead_med=26.0)))
    assert "in 31 of 31 replayed ticks" in line and "NEWER" in line and "+26 s" in line and "--perp-lag 1" in line


def test_frames_recorded_perps_first_are_not_flagged(tmp_path):
    perp_ledger(tmp_path, lead=1.2)
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG)
    list(snaps)
    assert info["perp_frames"] == 31 and info["perp_ahead"] == 0
    line = "\n".join(BT.perp_clock_lines(dict(info, perp_lead_med=1.2)))
    assert "no index newer than a quote" in line and "UPPER" not in line
    assert BT.perp_lead({"a": {"open": 0, "ref_ts": NOW + 99}, "b": {"open": 1}}, NOW) is None


def test_perp_lag_serves_the_perps_of_the_tick_before_and_none_on_the_first(tmp_path):
    perp_ledger(tmp_path, lead=26.0)
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG, perp_lag=1)
    snaps = list(snaps)
    by = {s["ts"]: s for s in snaps}
    assert "perps" not in by[NOW] and info["perp_no_lagged"] == 1                   # nothing before the first tick
    for j in range(1, 31):
        s = by[NOW + j * 120.0]
        assert _tick_of(s) == j - 1                                                 # the index of the tick before
        assert s["perps"]["P:KXGOLDPERP"]["ref_ts"] < s["ts"]                       # and older than this tick's start
    assert info["perp_frames"] == 30 and info["perp_ahead"] == 0
    assert sorted(info["_leads"])[15] == 26.0 - 120.0
    line = "\n".join(BT.perp_clock_lines(dict(info, perp_lead_med=-94.0)))
    assert "--perp-lag 1" in line and "LOWER BOUND" in line and "94 s" in line and "1 ticks had none" in line
    # two ticks back
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG, perp_lag=2)
    by = {s["ts"]: s for s in snaps}
    assert "perps" not in by[NOW + 120.0] and _tick_of(by[NOW + 240.0]) == 0 and info["perp_no_lagged"] == 2


def test_a_tick_skipped_by_the_series_filter_still_counts_for_the_lag(tmp_path):
    perp_ledger(tmp_path, lead=26.0)
    snaps, info = BT.fine_replay(tmp_path, series=["KXFAR"], cfg=CFG, perp_lag=1)
    snaps = list(snaps)
    assert info["skipped_no_market"] == 28                                          # only the six full frames are replayed
    by = {s["ts"]: s for s in snaps if s.get("perps")}
    assert _tick_of(by[NOW + 1800.0]) == 14 and _tick_of(by[NOW + 3600.0]) == 29    # the tick 120 s before, not 30 minutes


def test_the_verdict_of_a_perp_reading_file_on_perps_last_frames_is_an_upper_bound(tmp_path):
    ev = {"unit": "day", "days": {"n": 3, "net": 12.5}, "times": {"n": 9, "net": -4.0}}
    rr = {"reads_perps": True, "by_event": ev, "fine": {"perp_frames": 10, "perp_ahead": 9, "perp_lag": 0}}
    assert "UPPER BOUND" in BT.upper_bound_note(rr) and "90%" in BT.upper_bound_note(rr) and "--perp-lag 1" in BT.upper_bound_note(rr)
    assert BT.upper_bound_note(dict(rr, reads_perps=False)) == ""                   # a bot that never reads the perps
    assert BT.upper_bound_note(dict(rr, fine=dict(rr["fine"], perp_lag=1))) == ""   # the lagged run is the lower bound
    assert BT.upper_bound_note(dict(rr, fine=dict(rr["fine"], perp_ahead=4))) == "" # most ticks recorded perps-first
    assert BT.upper_bound_note(dict(rr, by_event=dict(ev, unit="time"))) == ""      # a loss needs no warning
    assert BT.upper_bound_note({"reads_perps": True, "by_event": ev, "fine": {"perp_frames": 0}}) == ""
    reader = tmp_path / "reader.py"
    reader.write_text("def decide(ctx):\n    q = ctx.perps.get('KXGOLDPERP')\n    return q.ref\n")
    plain = tmp_path / "plain.py"
    plain.write_text("def decide(ctx):\n    return [m for m in ctx.markets if m.yb > 0.75]\n")
    assert BT.reads_perps(reader) and not BT.reads_perps(plain) and not BT.reads_perps(tmp_path / "missing.py")


def test_fine_mode_with_no_lag_reports_the_perp_clock_and_trades_as_before(tmp_path, monkeypatch):
    perp_ledger(tmp_path, lead=26.0)
    fast = write_strategy(tmp_path, monkeypatch, "bt_fine_perpclock", BOT % "fast")
    r0 = BT.run_fine(fast, "P3", "fast", tmp_path, CFG)
    r1 = BT.run_fine(fast, "P3", "fast", tmp_path, CFG, perp_lag=1)
    assert r0["fine"]["perp_lead_med"] == 26.0 and r1["fine"]["perp_lead_med"] == -94.0
    assert "_leads" not in r0["fine"] and r0["fine"]["perp_lag"] == 0 and r1["fine"]["perp_lag"] == 1
    assert r0["all"]["pnl"] == r1["all"]["pnl"] and r0["sizes"] == r1["sizes"]     # this bot never reads the perps
    json.dumps(r0["fine"])
    lines = "\n".join(BT.report_lines("fine", r0))
    assert "perp clock: in 31 of 31" in lines and "UPPER BOUND:" not in lines       # reads_perps not set: no suffix


# ------------------------------------------------------------------ resting orders filled from volume steps (--prints)
def test_a_volume_step_becomes_one_print_on_the_side_the_last_trade_names():
    prev = (NOW, 1000.0, 0.40, 0.44)                       # previous row: ts, vol, yes bid, yes ask
    row = lambda vol, last: {"vol": vol, "last": last, "tick": 0.01}
    # at or under the old bid a taker sold YES (it hits resting YES bids): side "no"; at or over the old ask: "yes"
    assert BT.volume_print(prev, row(1030.0, 0.40), NOW + 120, "volume") == (
        {"ts": NOW + 120, "yp": 0.40, "n": 30.0, "side": "no"}, "print")
    assert BT.volume_print(prev, row(1030.0, 0.45), NOW + 120, "volume")[0]["side"] == "yes"
    # inside the old spread: the side of the mid it is on; on the mid itself, or with a one-sided old book, no print
    assert BT.volume_print(prev, row(1030.0, 0.41), NOW + 120, "volume")[0]["side"] == "no"
    assert BT.volume_print(prev, row(1030.0, 0.43), NOW + 120, "volume")[0]["side"] == "yes"
    assert BT.volume_print(prev, row(1030.0, 0.42), NOW + 120, "volume") == (None, "ambiguous")
    assert BT.volume_print((NOW, 1000.0, None, 0.44), row(1030.0, 0.41), NOW + 120, "volume") == (None, "ambiguous")
    # no step, a restated (falling) volume, no last price: nothing
    assert BT.volume_print(prev, row(1000.0, 0.40), NOW + 120, "volume") == (None, "none")
    assert BT.volume_print(prev, row(990.0, 0.40), NOW + 120, "volume") == (None, "none")
    assert BT.volume_print(prev, {"vol": 1030.0}, NOW + 120, "volume") == (None, "no_last")
    assert BT.volume_print(prev, {"last": 0.40}, NOW + 120, "volume") == (None, "none")


def test_strict_prints_and_old_books_are_trade_through_only():
    prev = (NOW, 1000.0, 0.40, 0.44)
    row = lambda last: {"vol": 1030.0, "last": last, "tick": 0.01}
    # strict: half a tick against the maker, so a bid at 0.40 is hit only by a last trade UNDER 0.40
    assert BT.volume_print(prev, row(0.40), NOW + 120, "strict")[0]["yp"] == 0.405
    assert BT.volume_print(prev, row(0.39), NOW + 120, "strict")[0]["yp"] == 0.395
    assert BT.volume_print(prev, row(0.45), NOW + 120, "strict")[0] == {"ts": NOW + 120, "yp": 0.445, "n": 30.0, "side": "yes"}
    assert BT.volume_print(prev, row(0.41), NOW + 120, "strict") == (None, "ambiguous")          # inside the old spread
    # a step between frames more than PRINT_MAX_GAP_S apart is trade-through only even with --prints volume
    late = NOW + BT.PRINT_MAX_GAP_S + 1.0
    assert BT.volume_print(prev, row(0.40), late, "volume") == ({"ts": late, "yp": 0.405, "n": 30.0, "side": "no"}, "long")
    assert BT.volume_print(prev, row(0.41), late, "volume") == (None, "ambiguous")
    assert BT.volume_print(prev, row(0.40), NOW + BT.PRINT_MAX_GAP_S, "volume")[1] == "print"


MAKER = """
    from engine.sdk import Strategy

    class Probe(Strategy):
        NAME = "fine maker probe"
        POD = "P3"
        THESIS = "rests one post-only YES bid at the best bid of a natural gas rung. Wrong if it loses."
        PARAMS = {}
        CADENCE = "fast"
        def on_tick(self, ctx):
            for m in ctx.markets:
                tok = m.token("Y")
                if m.id == "K:KXNATGASD-E1-A" and ctx.pos(tok) <= 0 and not list(ctx.resting):
                    ctx.buy(tok, 10, 0.45, limit=0.40, post_only=True, ttl=40, tag="m")
"""


def maker_ledger(data, last, vol_after=1100.0, step_at=600.0):
    """Rung A quoted 40/42 with 40 contracts on the bid in every frame; its volume is 1000 until NOW + step_at and
    `vol_after` from then on, the frame of the step carrying `last` as the last trade's price. Settles YES."""
    for i in range(6):
        t = NOW + i * 1800.0
        if t < CLOSE:
            full(data, t, [dict(rung("KXNATGASD-E1-A", 0.40, 0.42, t), vol=vol_after if t >= NOW + step_at else 1000.0,
                                last=last if t >= NOW + step_at else 0.41)])
        else:
            full(data, t, [K.mkt("KXFAR-1", close=NOW + 30 * 86400.0)])
    for j in range(0, 31):
        t = NOW + j * 120.0
        after = t >= NOW + step_at
        near(data, t, [dict(rung("KXNATGASD-E1-A", 0.40, 0.42, t), vol=vol_after if after else 1000.0,
                            last=last if after else 0.41)])
    settled(data, {"K:KXNATGASD-E1-A": (1.0, SETTLE)})


def test_a_resting_order_is_filled_from_a_volume_step_only_when_prints_are_asked_for(tmp_path, monkeypatch):
    maker_ledger(tmp_path, last=0.40)                 # 100 contracts traded at the bid the order joined
    bot = write_strategy(tmp_path, monkeypatch, "bt_fine_maker", MAKER)
    off = BT.run_fine(bot, "P3", "fast", tmp_path, CFG)
    assert not off["errors"] and off["all"]["fills"] == 0 and "prints" not in off["fine"]
    lines = "\n".join(BT.report_lines("fine", off))
    assert "\nprints:" not in "\n" + lines.replace("      ", "") and "--prints volume and --prints strict" in lines

    vol = BT.run_fine(bot, "P3", "fast", tmp_path, CFG, prints="volume")
    p = vol["fine"]["prints"]
    # ONE step of 100 contracts at 0.40: the fund's share is half (50), 40 displayed were ahead in the queue, 10 are left
    assert not vol["errors"], vol["errors"]
    assert p["mode"] == "volume" and p["n"] == 1 and p["contracts"] == 100.0 and p["long"] == 0 and p["ambiguous"] == 0
    assert p["maker_fills"] == 1 and p["maker_contracts"] == 10.0 and vol["all"]["fees"] == 0.0
    assert vol["sizes"]["fills"] == 0                                        # no taker fill: the table of takers is empty
    row = vol["by_event"]["rows"][0]
    assert abs(row["net"] - 10 * (1.0 - 0.40)) < 1e-6                        # bought 10 YES at the limit, settled YES
    json.dumps(vol["fine"])
    lines = "\n".join(BT.report_lines("fine", vol))
    assert "prints: --prints volume" in lines and "maker fills 1 (10 contracts" in lines
    assert "UPPER BOUND ON FILLS: 1 maker fills" in lines and "see the prints line" in lines

    # the same step is not a trade THROUGH 0.40: the strict run fills nothing
    strict = BT.run_fine(bot, "P3", "fast", tmp_path, CFG, prints="strict")
    assert strict["fine"]["prints"]["n"] == 1 and strict["fine"]["prints"]["maker_fills"] == 0
    assert strict["all"]["fills"] == 0 and "UPPER BOUND ON FILLS" not in "\n".join(BT.report_lines("fine", strict))


def test_a_trade_through_fills_in_both_modes_and_a_step_under_the_queue_fills_in_neither(tmp_path, monkeypatch):
    bot = write_strategy(tmp_path, monkeypatch, "bt_fine_maker2", MAKER)
    through = tmp_path / "through"
    maker_ledger(through, last=0.39)                  # the last trade went through the resting bid
    for mode in ("volume", "strict"):
        r = BT.run_fine(bot, "P3", "fast", through, CFG, prints=mode)
        assert r["fine"]["prints"]["maker_fills"] == 1 and r["fine"]["prints"]["maker_contracts"] == 10.0, mode
    note = BT.prints_note(BT.run_fine(bot, "P3", "fast", through, CFG, prints="strict"))
    assert note.startswith("  [1 maker fills made from volume steps (--prints strict)")
    small = tmp_path / "small"
    maker_ledger(small, last=0.40, vol_after=1060.0)  # 60 traded at the bid: the fund's 30 never pass the 40 ahead
    r = BT.run_fine(bot, "P3", "fast", small, CFG, prints="volume")
    assert r["fine"]["prints"]["n"] == 1 and r["fine"]["prints"]["maker_fills"] == 0
    lifted = tmp_path / "lifted"
    maker_ledger(lifted, last=0.42)                   # a taker BOUGHT yes at the ask: a YES bid is not hit
    r = BT.run_fine(bot, "P3", "fast", lifted, CFG, prints="volume")
    assert r["fine"]["prints"]["n"] == 1 and r["fine"]["prints"]["maker_fills"] == 0


def test_prints_do_not_change_a_taker_run_and_a_bad_mode_is_refused(tmp_path, monkeypatch):
    ledger(tmp_path)
    fast = write_strategy(tmp_path, monkeypatch, "bt_fine_fast_p", BOT % "fast")
    r0 = BT.run_fine(fast, "P3", "fast", tmp_path, CFG)
    r1 = BT.run_fine(fast, "P3", "fast", tmp_path, CFG, prints="volume")
    assert r0["all"] == r1["all"] and r0["sizes"] == r1["sizes"] and r0["by_event"] == r1["by_event"]
    assert r1["fine"]["prints"]["maker_fills"] == 0 and BT.prints_note(r1) == ""
    try:
        BT.fine_replay(tmp_path, prints="guess")
    except ValueError as e:
        assert "prints must be one of" in str(e)
    else:
        raise AssertionError("a wrong --prints mode must be refused")


# ------------------------------------------------- volume-step rows: markets outside their last hours (engine/fine.py)
FAR_ID = "K:KXNATGASW-E9-A"
FAR_MAKER = """
    from engine.sdk import Strategy

    SEEN = []

    class Probe(Strategy):
        NAME = "far maker probe"
        POD = "P3"
        THESIS = "rests one post-only YES bid at the best bid of a weekly rung three days from its close. Wrong if it loses."
        PARAMS = {}
        CADENCE = "fast"
        def on_tick(self, ctx):
            SEEN.append((ctx.now, sorted(m.id for m in ctx.markets)))
            for m in ctx.markets:
                tok = m.token("Y")
                if m.id == "K:KXNATGASW-E9-A" and ctx.pos(tok) <= 0 and not list(ctx.resting):
                    ctx.buy(tok, 10, 0.45, limit=0.40, post_only=True, ttl=40, tag="m")
"""


def far_ledger(data, step_rows, step_at=600.0, pv_vol=1000.0, pv_last=0.41):
    """A weekly rung three days from its close, quoted 40/42 with 40 on the bid, in the full frames only; 100
    contracts trade at the bid (0.40) between NOW + step_at - 120 and NOW + step_at. A daily rung B is near its close, so
    there is a fine frame every 120 s. With `step_rows` the fine frame of the step holds the weekly rung's row with
    `pv` (the book of the tick before), as the engine writes it since 2026-12-29."""
    def far(t):
        after = t >= NOW + step_at
        return dict(rung("KXNATGASW-E9-A", 0.40, 0.42, t, series="KXNATGASW", event="KXNATGASW-E9", close=NOW + 3 * 86400.0),
                    vol=1100.0 if after else 1000.0, last=0.40 if after else 0.41)
    for i in range(6):
        t = NOW + i * 1800.0
        full(data, t, [far(t)])
    c = F.conf({})
    for j in range(0, 31):
        t = NOW + j * 120.0
        extra = []
        if step_rows and t == NOW + step_at:
            row = {k: v for k, v in far(t).items() if k in F.M_KEEP}
            extra = [dict(row, pv=[t - 120.0, pv_vol, 0.40, 0.42, 40.0, 30.0, pv_last])]
        F.write_frame(data, F.build_frame(c, {"ts": t, "ok": True, "markets": [rung("KXNATGASD-E1-B", 0.05, 0.07, t)]}, t, extra))
    settled(data, {FAR_ID: (1.0, NOW + 3 * 86400.0 + 300.0), "K:KXNATGASD-E1-B": (0.0, SETTLE)})


def test_a_resting_order_far_from_the_close_is_filled_from_the_two_minute_book_before_the_step(tmp_path, monkeypatch):
    bot = write_strategy(tmp_path, monkeypatch, "bt_fine_far_maker", FAR_MAKER)
    old = tmp_path / "old"
    far_ledger(old, step_rows=False)
    r0 = BT.run_fine(bot, "P3", "fast", old, CFG, prints="volume")
    p0 = r0["fine"]["prints"]
    # 30-minute frames only: the book is too old to name a side, a trade AT the bid is not a trade through it
    assert not r0["errors"] and (p0["n"], p0["long"], p0["pre_book"], p0["maker_fills"]) == (1, 1, 0, 0)
    assert r0["fine"]["step_rows"] == 0

    new = tmp_path / "new"
    far_ledger(new, step_rows=True)
    sys.modules[bot].SEEN.clear()
    r1 = BT.run_fine(bot, "P3", "fast", new, CFG, prints="volume")
    p1 = r1["fine"]["prints"]
    assert not r1["errors"], r1["errors"]
    assert (p1["n"], p1["long"], p1["pre_book"]) == (1, 0, 1) and r1["fine"]["step_rows"] == 1
    assert (p1["maker_fills"], p1["maker_contracts"]) == (1, 10.0)       # half of 100, 40 displayed ahead, 10 left
    assert "1 of markets outside their last hours on the two-minute book" in "\n".join(BT.report_lines("fine", r1))
    # the row fills the resting order but is never shown to the bot: no partial ladder on a fast tick
    seen = dict(sys.modules[bot].SEEN)
    assert seen[NOW + 600.0] == ["K:KXNATGASD-E1-B"] and FAR_ID in seen[NOW] and FAR_ID in seen[NOW + 1800.0]
    # the strict rule still wants a trade through the price; with prints off nothing changes at all
    r2 = BT.run_fine(bot, "P3", "fast", new, CFG, prints="strict")
    assert r2["fine"]["prints"]["maker_fills"] == 0
    r3 = BT.run_fine(bot, "P3", "fast", new, CFG)
    assert r3["all"]["fills"] == 0 and "prints" not in r3["fine"] and r3["fine"]["step_rows"] == 1


def test_volume_the_recorder_missed_before_the_step_book_is_a_print_on_the_old_rule_and_a_slow_tick_keeps_pv(tmp_path):
    far_ledger(tmp_path, step_rows=True, pv_vol=1050.0, pv_last=0.39)    # 50 traded unseen before the book, 50 after
    snaps, info = BT.fine_replay(tmp_path, cfg=CFG, prints="volume")
    by_ts = {s["ts"]: s for s in snaps}
    s = by_ts[NOW + 600.0]
    row = next(m for m in s["markets"] if m["id"] == FAR_ID)
    assert row["stale"] is True and s["clock"] == "fast"
    assert s["trades"][FAR_ID] == [{"ts": NOW + 480.0, "yp": 0.395, "n": 50.0, "side": "no"},     # old book: through only
                                   {"ts": NOW + 600.0, "yp": 0.40, "n": 50.0, "side": "no"}]
    p = info["prints"]
    assert (p["n"], p["long"], p["pre_book"], p["contracts"]) == (2, 1, 1, 100.0)
    assert BT.step_book([1.0, 2.0, None]) is None and BT.step_book("x") is None

    slow = tmp_path / "slow"                                             # the step lands on a slow tick (full + fine)
    far_ledger(slow, step_rows=True, step_at=1800.0)
    fr = next(f for f in F.frames(slow, steps=True) if f["ts"] == NOW + 1800.0)
    twin = dict(next(m for m in fr["markets"] if m["id"] == FAR_ID), id="K:KXNATGASW-E9-B")   # not in the full frame
    F.write_frame(slow, dict(fr, markets=fr["markets"] + [twin]))
    snaps, info = BT.fine_replay(slow, cfg=CFG, prints="volume")
    s = {x["ts"]: x for x in snaps}[NOW + 1800.0]
    row = next(m for m in s["markets"] if m["id"] == FAR_ID)
    assert s["clock"] == "slow" and not row.get("stale") and row["pv"][0] == NOW + 1680.0
    # a step row of a market the full frame does not hold is in the book but hidden from the bots, also on a slow tick
    assert next(m for m in s["markets"] if m["id"] == "K:KXNATGASW-E9-B")["stale"] is True
    assert s["trades"][FAR_ID] == [{"ts": NOW + 1800.0, "yp": 0.40, "n": 100.0, "side": "no"}]
    assert (info["prints"]["long"], info["prints"]["pre_book"]) == (0, 2)             # the rung and its hidden twin


# ------------------------------------------------------------------ taker fills one tick later (late_fills)
def late_ledger(data, rows_at_720):
    """Near-close frames at NOW + 600 (the fill's tick) and NOW + 720 (`rows_at_720`), one full frame at NOW."""
    full(data, NOW, [rung("KXNATGASD-E1-A", 0.20, 0.24, NOW)])
    near(data, NOW + 600.0, [rung("KXNATGASD-E1-A", 0.20, 0.24, NOW + 600.0), rung("KXNATGASD-E1-B", 0.30, 0.34, NOW + 600.0)])
    if rows_at_720:
        near(data, NOW + 720.0, rows_at_720)


def _tk(mid, side, qty, px, kind="buy", ts=NOW + 600.0, fee=0.0, **kw):
    return {"inst": mid + ":" + side, "side": kind, "qty": qty, "px": px, "fee": fee, "ts": ts, **kw}


META = {"K:KXNATGASD-E1-A": ("K:KXNATGASD-E1", "KXNATGASD", CLOSE), "K:KXNATGASD-E1-B": ("K:KXNATGASD-E1", "KXNATGASD", CLOSE)}


def test_one_tick_later_prices_each_side_from_the_next_row_and_counts_same_better_worse(tmp_path):
    t = NOW + 720.0
    late_ledger(tmp_path, [rung("KXNATGASD-E1-A", 0.15, 0.27, t), rung("KXNATGASD-E1-B", 0.30, 0.34, t)])
    fills = [_tk("K:KXNATGASD-E1-A", "N", 10, 0.80),               # NO buy: 1 - yb, 0.80 -> 0.85: 5c dearer
             _tk("K:KXNATGASD-E1-A", "Y", 10, 0.24),               # YES buy: ya, 0.24 -> 0.27: 3c dearer
             _tk("K:KXNATGASD-E1-A", "Y", 4, 0.20, kind="sell"),   # YES sell: yb, 0.20 -> 0.15: 5c worse
             _tk("K:KXNATGASD-E1-A", "N", 4, 0.76, kind="sell"),   # NO sell: 1 - ya, 0.76 -> 0.73: 3c worse
             _tk("K:KXNATGASD-E1-B", "N", 10, 0.70),               # same price a tick later
             _tk("K:KXNATGASD-E1-B", "Y", 10, 0.36),               # the ask is 0.34 now: 2c cheaper
             _tk("K:KXNATGASD-E1-B", "N", 99, 0.70, maker=True),   # a maker fill is not a taker order
             {"inst": "P:KXHHGASFUTURE", "perp": True, "side": "buy", "qty": 5, "px": 3.0, "ts": NOW + 600.0}]
    la = BT.late_fills(tmp_path, fills, META)
    assert (la["fills"], la["seen"], la["unseen"], la["same"], la["better"], la["worse"], la["gone"]) == (6, 6, 0, 1, 1, 4, 0)
    want = 10 * 0.05 + 10 * 0.03 + 4 * 0.05 + 4 * 0.03 - 10 * 0.02
    assert abs(la["slip_usd"] - want) < 1e-9 and la["contracts"] == 48 and la["slip_c"] == round(100 * want / 48, 2)
    assert la["wait_med"] == 120 and abs(la["by_event"]["K:KXNATGASD-E1"] - want) < 1e-9
    assert la["rows"][0] == [NOW + 600.0, "K:KXNATGASD-E1-A:N", "buy", 10, 0.80, 0.85, 120]


def test_one_tick_later_a_quote_that_is_gone_takes_the_buy_out_and_a_stale_or_late_row_is_no_row(tmp_path):
    t = NOW + 720.0
    a = rung("KXNATGASD-E1-A", 0.20, 0.24, t)
    a["yb"] = None                                                  # nobody bids YES: no NO to buy a tick later
    b = rung("KXNATGASD-E1-B", 0.50, 0.60, t)
    b["stale"] = True                                               # a carried-forward quote is not a recorded row
    late_ledger(tmp_path, [a, b])
    near(tmp_path, NOW + 1200.0, [rung("KXNATGASD-E1-B", 0.50, 0.60, NOW + 1200.0)])       # 600 s later: too late
    fills = [_tk("K:KXNATGASD-E1-A", "N", 10, 0.80, fee=0.11), _tk("K:KXNATGASD-E1-A", "N", 10, 1.0, kind="settle", ts=SETTLE),
             _tk("K:KXNATGASD-E1-B", "N", 10, 0.70)]
    la = BT.late_fills(tmp_path, fills, META)
    assert (la["fills"], la["seen"], la["unseen"], la["gone"], la["gone_kept"], la["slip_c"]) == (2, 1, 1, 1, 0, None)
    assert abs(la["by_event"]["K:KXNATGASD-E1"] - (10 * (1.0 - 0.80) - 0.11)) < 1e-9          # its whole P&L leaves
    # a token that was also sold cannot be unwound from the rows: kept as filled, and said so
    fills = [_tk("K:KXNATGASD-E1-A", "N", 10, 0.80), _tk("K:KXNATGASD-E1-A", "N", 10, 0.9, kind="sell", ts=NOW + 4000.0)]
    la = BT.late_fills(tmp_path, fills, META)
    assert la["gone"] == 0 and la["gone_kept"] == 1 and la["by_event"] == {}
    assert BT.late_fills(tmp_path, [], META)["fills"] == 0


def test_one_tick_later_reclusters_the_event_table_and_marks_the_verdict(tmp_path):
    rows = [{"event": f"K:KXNATGASD-D{i}", "series": "KXNATGASD", "close": CLOSE + i * 86400.0, "rungs": 1, "net": 2.0}
            for i in range(3)]
    ev = {"unit": "day", "rows": rows, "days": BT._cluster([2.0] * 3), "times": BT._cluster([2.0] * 3),
          "events": BT._cluster([2.0] * 3), "series": {}, "trades": 3}
    le = BT.late_events(ev, {"K:KXNATGASD-D0": 1.5, "K:KXNATGASD-D2": 5.0})
    assert le["days"]["n"] == 3 and abs(le["days"]["net"] - (-0.5)) < 1e-9 and le["days"]["lost"] == 1
    late = {"fills": 3, "seen": 3, "unseen": 0, "same": 1, "better": 0, "worse": 2, "gone": 0, "gone_kept": 0,
            "contracts": 30.0, "slip_usd": 6.5, "slip_c": 21.67, "wait_med": 120, **le}
    rr = {"by_event": ev, "late": late, "fine": {}, "sizes": {}}
    line = BT.late_line(rr)[0]
    assert "the same 3 taker orders" in line and "1 at the same price, 0 cheaper, 2 dearer" in line
    assert "+21.67c a contract over 30 contracts (-6.50 dollars)" in line and "Bets by close day one tick later: 3" in line
    note = BT.late_note(rr)
    assert note.startswith("  [QUOTE-AGE BOUND:") and "-0.5 over 3 close days" in note and "count nothing" in note
    rr["late"] = {**late, **BT.late_events(ev, {"K:KXNATGASD-D0": 0.5})}
    assert BT.late_note(rr) == "  [one tick later: net 5.5, t " + str(BT._tstat([1.5, 2.0, 2.0])) + " on 3 close days]"
    rr["late"] = {**late, "seen": 0}
    assert BT.late_note(rr) == "" and "no lower bound for the age of the quote" in BT.late_line(rr)[0]
    assert BT.late_line({"late": {"fills": 0}}) == [] and BT.late_note({"by_event": ev}) == ""
    losing = {**ev, "days": BT._cluster([-2.0] * 3)}
    assert BT.late_note({"by_event": losing, "late": late}) == ""             # a losing verdict needs no second bound


def test_fine_mode_reports_the_flicker_fill_one_tick_later_and_the_live_ledger_script_reads_the_same(tmp_path, monkeypatch):
    ledger(tmp_path)                    # A is 20/24 in ONE frame (+600 s) and 40/42 in every other: NO 0.80, then 0.60
    fast = write_strategy(tmp_path, monkeypatch, "bt_fine_late", BOT % "fast")
    r = BT.run_fine(fast, "P3", "fast", tmp_path, CFG)
    la = r["late"]
    assert (la["fills"], la["seen"], la["better"], la["worse"], la["contracts"], la["slip_c"]) == (1, 1, 1, 0, 20.0, -20.0)
    assert abs(la["days"]["net"] - (r["by_event"]["days"]["net"] + 4.0)) < 1e-6 and "by_event" not in la
    lines = "\n".join(BT.report_lines("fine", r))
    assert "one tick later (the same 1 taker orders" in lines and "-20.00c a contract over 20 contracts (+4.00 dollars)" in lines
    assert "[one tick later: net" in lines
    import late as L
    fdir = tmp_path / "fills"
    fdir.mkdir()
    (fdir / "2026-12-29.jsonl").write_text(json.dumps({"ts": NOW + 600.0, "bot": "P3-04", "inst": "K:KXNATGASD-E1-A:N",
                                                       "side": "buy", "qty": 20, "px": 0.80, "fee": 0.2, "maker": False,
                                                       "edge": 0.05}) + "\n")
    out = L.lines(tmp_path)
    assert out[0].startswith("P3-04: 1 taker fills, 1 with a row") and "1 cheaper" in out[0] and "-20.00c a contract" in out[0]
    assert "booked edge at the fill of all its taker fills +1.00 dollars" in out[0] and "at 0.8 -> 0.6 120 s later" in out[1]
    assert L.lines(tmp_path, bot="P9-99") == ["no event-contract taker fill in the window"]
