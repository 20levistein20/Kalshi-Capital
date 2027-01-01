"""Perp history SDK: the open / stale flags, open_only, gap-aware realised vol, hourly high / low / open,
next_close / ref_ts on the quote, and the no-look-ahead cut. Requests: ops/requests/P2-perp-bars-open-flag.md,
P3-perp-bars-open-flag.md, P4-perp-closed-guard.md, P3-candles-basis-and-stale-open.md (item 2),
P2-perp-next-close.md, P5-hourly-hilo.md."""
import json
import math
import tempfile

import pytest

from engine import perptape
from engine.adapters import perps as A
from engine.model import Obj
from engine.perptape import PerpHistory, bar_flags
from engine.sdk import Context, gap_returns, realized_vol, realized_vol_bars
from kc_helpers import NOW, cfg, make_root

T = "KXHHGASFUTURE"
H = 1800.0
T0 = 1797800400.0            # an arbitrary slot start (multiple of 1800)


def _ctx(bars=None, tape=None, candles=None, quotes=None, now=NOW, hist_now=None):
    """A Context (the ctx a bot sees) over a PerpHistory built from the given rows."""
    perps = {"P:" + t: Obj(dict(q, ticker=t)) for t, q in (quotes or {}).items()}
    view = {"markets": [], "by_id": {}, "perps": perps,
            "perp_hist": PerpHistory(tape or {}, bars or {}, {"candles": candles} if candles else None, now=hist_now)}
    return Context(now=now, tick=1, bot="B", pod="P3", cfg=cfg(), acct={"mem": {}}, equity=10000.0, view=view, history=None)


# a Friday-to-Sunday style block: 4 open bars, 5 closed bars carrying a WIDE frozen quote, then open again
def _weekend_rows(wide=True):
    rows, t = [], T0
    for mid in (1.000, 1.004, 0.999, 1.002):                              # open, live
        rows.append([t, mid, mid - 0.001, 0.0004, 1]); t += H
    for _ in range(5):                                                    # closed: stale wide-book quote
        rows.append([t, 1.030 if wide else 1.002, 1.002, 0.0100 if wide else 0.0004, 0]); t += H
    for mid in (1.020, 1.021, 1.019, 1.022, 1.020):                       # reopened 1.7% higher
        rows.append([t, mid, mid - 0.001, 0.0004, 1]); t += H
    return rows


# ---- 1. open flag, stale flag, open_only ------------------------------------------------------------------------
def test_bars_expose_open_and_stale_fields():
    rows = [[T0, 1.0, 0.99, 0.01, 1],
            [T0 + H, 1.0, 0.99, 0.01, 1],        # identical quote, flagged open: stale (the HH case)
            [T0 + 2 * H, 1.0, 0.99, 0.01, 1],    # still identical: stale again
            [T0 + 3 * H, 1.1, 0.99, 0.01, 1],    # quote moved: fresh
            [T0 + 4 * H, 1.1, 0.99, 0.01, 0],    # closed (and identical): open 0, never stale
            [T0 + 5 * H, 1.1, 0.99, 0.01, 1]]    # reopens with the frozen quote: stale
    assert bar_flags(rows) == [(1, 0), (1, 1), (1, 1), (1, 0), (0, 0), (1, 1)]
    h = PerpHistory({}, {T: rows})
    assert [v for _, v in h.series(T, "open", "bars")] == [1, 1, 1, 1, 0, 1]
    assert [v for _, v in h.series(T, "stale", "bars")] == [0, 1, 1, 0, 0, 1]
    assert h.series(T, "mid", "bars", open_only=True) == [(T0, 1.0), (T0 + 3 * H, 1.1)]
    assert h.series(T, "mid", "bars", n=1, open_only=True) == [(T0 + 3 * H, 1.1)]      # n applies after the filter
    assert h.series(T, "mid", "bars", n=1) == [(T0 + 5 * H, 1.1)]


def test_stale_replay_of_the_p3_henry_hub_rows():
    """12-21 21:30Z, 22:00Z, 22:30Z: open = 1 with mid, ref and spread equal to the previous bar's (ops/requests/
    P3-candles-basis-and-stale-open.md item 2): stale = 1, and open_only drops them."""
    rows = [[1797888600.0, 0.3201, 0.3210, 0.0004, 1],       # 21:00Z real quote
            [1797890400.0, 0.3208, 0.3217, 0.0004, 1],       # 21:30Z... the file labels slots by start
            [1797892200.0, 0.3208, 0.3217, 0.0004, 1],
            [1797894000.0, 0.3208, 0.3217, 0.0004, 1],
            [1797895800.0, 0.3230, 0.3225, 0.0006, 1]]
    h = PerpHistory({}, {T: rows})
    assert [v for _, v in h.series(T, "stale", "bars")] == [0, 0, 1, 1, 0]
    assert [t for t, _ in h.series(T, "mid", "bars", open_only=True)] == [1797888600.0, 1797890400.0, 1797895800.0]


def test_closed_flag_alone_does_not_drop_in_default_and_stored_format_is_unchanged():
    rows = _weekend_rows()
    h = PerpHistory({}, {T: rows})
    assert len(h.series(T, "mid", "bars")) == len(rows)                       # default: everything, as before
    assert len(h.series(T, "mid", "bars", open_only=True)) == 9
    # rows with no open column (older data) count as open, as they always did
    old = [[T0, 1.0, 0.99, 0.01], [T0 + H, 1.2, 0.99, 0.01]]
    assert PerpHistory({}, {T: old}).series(T, "mid", "bars", open_only=True) == [(T0, 1.0), (T0 + H, 1.2)]


def _legacy_series(tape, bars, candles, ticker, field="mid", res="tape", n=None):
    """The accessor exactly as it was before the open / stale / high / low work (kept as the regression oracle)."""
    out = []
    if res == "tape":
        for ts, b, a, last, ref in tape.get(ticker, []):
            if field == "mid":
                v = (b + a) / 2.0 if (b and a) else last
            elif field == "bid":
                v = b
            elif field == "ask":
                v = a
            elif field == "ref":
                v = ref
            elif field == "basis":
                v = (((b + a) / 2.0) - ref) / ref if (b and a and ref) else None
            else:
                v = last
            if v is not None:
                out.append((ts, v))
    elif res == "bars":
        for row in bars.get(ticker, []):
            ts, mid, ref = row[0], row[1], row[2]
            v = {"mid": mid, "ref": ref, "basis": ((mid - ref) / ref) if (mid and ref) else None,
                 "spread": row[3] if len(row) > 3 else None}.get(field, mid)
            if v is not None:
                out.append((ts, v))
    elif res == "hourly":
        for row in candles.get(ticker, []):
            if row[4] is not None:
                out.append((row[0], row[4]))
        last = out[-1][0] if out else 0
        for row in bars.get(ticker, []):
            if row[0] > last + 3500 and row[1] is not None and int(row[0]) % 3600 == 0:
                out.append((row[0], row[1]))
    return out[-n:] if n else out


def test_default_calls_return_exactly_what_they_returned_before():
    bars = _weekend_rows()
    for i, r in enumerate(bars):                       # a few None refs / spreads and an unusual stale run
        if i % 7 == 3:
            r[2] = None
        if i % 5 == 4:
            r[3] = None
    tape = [[T0 + 120 * i, 1.0 + 0.001 * (i % 5), 1.002 + 0.001 * (i % 5), 1.001, 1.0005] for i in range(40)]
    tape[3][1] = tape[3][2] = None
    candles = [[T0 - 3600 * k, 1.0, 1.01, 0.99, 1.005 if k % 3 else None, 5.0] for k in range(30, 0, -1)]
    h = PerpHistory({T: tape}, {T: bars}, {"candles": {T: candles}})
    for res, fields in (("tape", ("mid", "bid", "ask", "last", "ref", "basis", "weird")),
                        ("bars", ("mid", "ref", "basis", "spread", "weird")),
                        ("hourly", ("mid", "ref", "basis", "high_ish"))):
        for f in fields:
            for n in (None, 1, 7):
                assert h.series(T, f, res, n) == _legacy_series({T: tape}, {T: bars}, {T: candles}, T, f, res, n), (res, f, n)
    assert h.series("NOPE", "mid", "bars") == [] and h.series("NOPE", "mid", "hourly") == []


def test_ctx_perp_hist_passes_open_only_through_and_does_not_scale_flags():
    rows = _weekend_rows()
    ctx = _ctx(bars={T: rows}, quotes={T: {"cs": 0.1, "open": 1}})
    assert len(ctx.perp_hist(T, "mid", "bars")) == len(rows)
    assert len(ctx.perp_hist(T, "mid", "bars", open_only=True)) == 9
    assert [v for _, v in ctx.perp_hist(T, "open", "bars", und=True)][4] == 0            # a flag, not divided by cs
    assert ctx.perp_hist(T, "stale", "bars", und=True)[0][1] == 0
    assert abs(ctx.perp_hist(T, "mid", "bars", n=1, und=True, open_only=True)[0][1] - 10.2) < 1e-9
    assert ctx.perp_hist(T, "mid", "bars", n=2, open_only=True) == ctx.perp_hist(T, "mid", "bars", open_only=True)[-2:]


def test_tape_open_only_uses_the_slot_bar_flags():
    bars = [[T0, 1.0, 1.0, 0.01, 1], [T0 + H, 1.0, 1.0, 0.01, 0], [T0 + 2 * H, 1.1, 1.0, 0.01, 1]]
    tape = [[T0 + 60, 0.99, 1.01, 1.0, 1.0], [T0 + H + 60, 0.99, 1.01, 1.0, 1.0], [T0 + 2 * H + 60, 1.09, 1.11, 1.1, 1.0],
            [T0 + 3 * H + 60, 1.09, 1.11, 1.1, 1.0]]          # last row: slot with no bar -> kept (nothing says closed)
    h = PerpHistory({T: tape}, {T: bars})
    assert [t for t, _ in h.series(T, "mid", "tape", open_only=True)] == [T0 + 60, T0 + 2 * H + 60, T0 + 3 * H + 60]
    assert [v for _, v in h.series(T, "open", "tape")] == [1, 0, 1]                         # unknown slot: no value
    assert len(h.series(T, "mid", "tape")) == 4                                             # default unchanged


# ---- 2. realised vol that skips closed / stale bars and prices the reopen gap once -------------------------------
def _ctx_vol(rows, **kw):
    return _ctx(bars={T: rows}, quotes={T: {"cs": 0.1, "open": 1}}, **kw)


def test_flat_closed_block_gives_the_same_vol_as_the_open_bars_alone():
    rows = _weekend_rows(wide=False)             # closed bars repeat the last open quote (flat, same spread)
    for r in rows[4:9]:
        r[1], r[2], r[3] = rows[3][1], rows[3][2], rows[3][3]
    ctx = _ctx_vol(rows)
    open_only = [(r[0], r[1]) for r in rows if r[4]]
    base = realized_vol(open_only)
    assert base is not None
    assert abs(ctx.perp_realized_vol(T, n=100) - base) < 1e-12
    assert abs(ctx.perp_realized_vol(T, n=100, gap="time") - base) < 1e-12
    # and nothing leaks in from the closed rows
    rows2 = _weekend_rows(wide=True)
    assert abs(_ctx_vol(rows2).perp_realized_vol(T, n=100) - base) < 1e-12


def test_wide_closed_book_inflates_the_naive_estimate_but_not_the_helper():
    rows = _weekend_rows(wide=True)
    naive = realized_vol([(r[0], r[1]) for r in rows])
    ctx = _ctx_vol(rows)
    helper = ctx.perp_realized_vol(T, n=100)
    assert naive > 1.5 * helper
    # the stale-wide mid (1.03 vs 1.002 open) is never an input
    assert ctx.perp_hist(T, "mid", "bars", open_only=True)[3][1] == 1.002


def test_reopen_gap_is_one_return_over_its_elapsed_time_not_a_30_minute_move():
    rows = _weekend_rows()
    ser = [(r[0], r[1]) for r in rows if r[4]]
    gap_t0, gap_t1 = ser[3][0], ser[4][0]
    assert gap_t1 - gap_t0 == 6 * H                                    # 5 closed bars + the step itself
    r_gap = math.log(ser[4][1] / ser[3][1])
    steps = [(a, b) for a, b in zip(ser, ser[1:])]
    rs = [(b[0] - a[0], math.log(b[1] / a[1])) for a, b in steps]
    # time mode: every step, the gap included, over its true elapsed time
    exp_time = math.sqrt(sum(r * r for _, r in rs) / sum(dt for dt, _ in rs) * 365 * 86400)
    ctx = _ctx_vol(rows)
    assert abs(ctx.perp_realized_vol(T, n=100) - exp_time) < 1e-9
    # exclude mode: diffusive vol only, the gap return is left out entirely
    ex = [(dt, r) for dt, r in rs if dt <= 2 * H]
    exp_ex = math.sqrt(sum(r * r for _, r in ex) / sum(dt for dt, _ in ex) * 365 * 86400)
    assert abs(ctx.perp_realized_vol(T, n=100, gap="exclude") - exp_ex) < 1e-9
    assert exp_ex < exp_time
    # the mistake being fixed: treating the gap as a 30-minute move
    as_30min = math.sqrt((sum(r * r for _, r in rs)) / (sum(dt for dt, _ in ex) + H) * 365 * 86400)
    assert as_30min > 1.2 * exp_time                                   # same data, the gap squeezed into 30 min
    # the gap is available on its own
    g = gap_returns(ser)
    assert len(g) == 1 and g[0][:2] == (gap_t0, gap_t1) and abs(g[0][2] - r_gap) < 1e-12


def test_perp_realized_vol_window_counts_usable_bars_and_degrades_to_none():
    rows = _weekend_rows()
    ctx = _ctx_vol(rows)
    assert ctx.perp_realized_vol(T, n=3) is None                       # 3 bars = 2 returns
    assert ctx.perp_realized_vol(T, n=4) is not None
    assert ctx.perp_realized_vol("NOPE", n=96) is None
    assert ctx.perp_realized_vol(T, n=100, field="ref") is not None
    with pytest.raises(ValueError):
        ctx.perp_realized_vol(T, n=100, gap="wat")
    # und is accepted and changes nothing
    assert abs(ctx.perp_realized_vol(T, n=100, und=True) - ctx.perp_realized_vol(T, n=100, und=False)) < 1e-9
    # default realized_vol(series) is untouched for the old call pattern
    s = [(r[0], r[1]) for r in rows]
    assert realized_vol(s) == realized_vol_bars(s, gap="time", gap_bars=1e9)


# ---- 3. next_close, halt_sources, ref_ts on the quote -------------------------------------------------------------
RAW = {"ticker": "KXWTIFUTURE", "title": "WTI Crude Oil", "asset_class": "Energy", "bid": "0.8100", "ask": "0.8110",
       "price": "0.8105", "contract_size": "0.010000",
       "reference_price": {"price": "0.8111", "ts_ms": 1798137899950}, "settlement_mark_price": {"price": "0.8111"},
       "schedule": {"is_open": True, "next_open_ts": None, "next_close_ts": 1798137900}, "halt_sources": [],
       "tick_size": "0.0001", "minimum_quantity": "0.01", "status": "active"}


def test_normalise_keeps_next_close_ref_ts_and_halt_sources():
    n = A.normalise(RAW, {"grp": "CRUDE", "und": "WTI"})
    assert n["next_close"] == 1798137900.0 and n["next_open"] is None and abs(n["ref_ts"] - 1798137899.95) < 1e-6
    assert "halt_sources" not in n                                     # empty list: not carried
    h = A.normalise(dict(RAW, halt_sources=["circuit_breaker", {"src": "x"}]), {})
    assert h["halt_sources"][0] == "circuit_breaker" and isinstance(h["halt_sources"][1], str)
    nested = A.normalise(dict(RAW, halt_sources=None, schedule=dict(RAW["schedule"], halt_sources=["a"])), {})
    assert nested["halt_sources"] == ["a"]
    closed = A.normalise(dict(RAW, schedule={"is_open": False, "next_open_ts": 1798412400, "next_close_ts": None}), {})
    assert closed["open"] == 0 and closed["next_close"] is None and closed["next_open"] == 1798412400.0
    bare = A.normalise({k: v for k, v in RAW.items() if k != "schedule"}, {})
    assert bare["next_close"] is None


def test_compact_snapshot_keeps_the_new_fields_and_old_snapshots_read_none():
    from engine.runner import _compact
    q = A.normalise(dict(RAW, halt_sources=["x"]), {"grp": "CRUDE"})
    snap = {"ts": NOW, "ok": True, "markets": [], "perps": {q["id"]: q}}
    kept = _compact(snap)["perps"][q["id"]]
    assert kept["next_close"] == 1798137900.0 and abs(kept["ref_ts"] - 1798137899.95) < 1e-6
    assert kept["halt_sources"] == ["x"] and "next_open" not in kept        # None values are not written
    old = {k: v for k, v in kept.items() if k not in ("next_close", "ref_ts", "halt_sources", "next_open")}
    ctx = _ctx(quotes={"KXWTIFUTURE": old})
    q = ctx.perp("KXWTIFUTURE")
    assert q.next_close is None and q.ref_ts is None and q.halt_sources is None and q.next_open is None
    assert ctx.perp_ref_age("KXWTIFUTURE") is None and ctx.perp_ref_age("NOPE") is None
    new = _ctx(quotes={"KXWTIFUTURE": kept}, now=1798137899.95 + 3600 * 6)
    assert new.perp("KXWTIFUTURE").next_close == 1798137900.0
    assert abs(new.perp_ref_age("KXWTIFUTURE") - 6 * 3600) < 1e-6


# ---- 4. hourly high / low / open ---------------------------------------------------------------------------------
def test_hourly_high_low_open_and_default():
    t = 1797800400.0
    c = {T: [[t, 1, 1.2, 0.9, 1.1, 10]]}        # wicks inside the 30% glitch tolerance (clean_candles)
    h = PerpHistory({}, {}, {"candles": c})
    assert h.series(T, "high", "hourly") == [(t, 1.2)]
    assert h.series(T, "low", "hourly") == [(t, 0.9)]
    assert h.series(T, "open", "hourly") == [(t, 1)]
    assert h.series(T, "mid", "hourly") == [(t, 1.1)] and h.series(T, res="hourly") == [(t, 1.1)]
    ctx = _ctx(candles=c, quotes={T: {"cs": 0.1}})
    assert ctx.perp_hist(T, "high", "hourly", und=True) == [(t, pytest.approx(12.0))]
    assert ctx.perp_hist(T, "low", "hourly", und=True) == [(t, pytest.approx(9.0))]
    assert ctx.perp_hist(T, "open", "hourly", und=True) == [(t, 10.0)]            # the candle open is a price
    assert ctx.perp_hist(T, "open", "hourly") == [(t, 1)]


def test_hourly_stitched_bars_use_max_min_of_mid_and_ref_and_mid_for_open():
    t = 1797800400.0
    c = {T: [[t, 1, 1.2, 0.9, 1.1, 10]]}
    bars = [[t + 1800, 2.0, 2.0, 0.01, 1],                  # not on the hour: never stitched
            [t + 3600, 2.1, 2.3, 0.01, 1],                  # on the hour, ref above mid
            [t + 7200, 2.4, 2.2, 0.01, 1],                  # ref below mid
            [t + 10800, 2.5, None, 0.01, 1],                # no ref: the mid
            [t + 14400, 2.5, 2.5, 0.01, 0],                 # closed
            [t + 18000, 2.5, 2.5, 0.01, 1]]                 # open but the quote is identical to the closed bar: stale
    h = PerpHistory({}, {T: bars}, {"candles": c})
    assert h.series(T, "high", "hourly") == [(t, 1.2), (t + 3600, 2.3), (t + 7200, 2.4), (t + 10800, 2.5), (t + 14400, 2.5), (t + 18000, 2.5)]
    assert h.series(T, "low", "hourly")[1:3] == [(t + 3600, 2.1), (t + 7200, 2.2)]
    assert h.series(T, "open", "hourly")[1:] == h.series(T, "mid", "hourly")[1:]
    assert [x for x, _ in h.series(T, "mid", "hourly", open_only=True)] == [t, t + 3600, t + 7200, t + 10800]
    assert h.series(T, "low", "hourly", n=2) == h.series(T, "low", "hourly")[-2:]
    cand = [(t, 1.2)]                                       # candles themselves are never dropped by open_only
    assert h.series(T, "high", "hourly", open_only=True)[0] in cand


# ---- 5. no look-ahead ------------------------------------------------------------------------------------------
def test_history_never_shows_rows_after_now():
    t = 1797800400.0
    candles = {T: [[t, 1, 1.3, 0.9, 1.2, 1], [t + 3600, 1.2, 1.4, 1.1, 1.3, 1], [t + 7200, 1.3, 1.5, 1.2, 1.4, 1]]}
    bars = {T: [[t + 1800 * i, 1.0 + i, 1.0, 0.01, 1] for i in range(8)]}
    tape = {T: [[t + 120 * i, 1.0, 1.1, 1.05, 1.0] for i in range(60)]}
    now = t + 3600
    h = PerpHistory(tape, bars, {"candles": candles}, now=now)
    assert [x for x, _ in h.series(T, "mid", "hourly")][:2] == [t, t + 3600]            # ts is the period END: <= now
    assert max(x for x, _ in h.series(T, "high", "hourly")) <= now
    assert max(x for x, _ in h.series(T, "mid", "bars")) <= now
    assert max(x for x, _ in h.series(T, "mid", "tape")) <= round(now)
    assert all(x <= now for x, _ in h.series(T, "mid", "hourly"))
    assert len(PerpHistory(tape, bars, {"candles": candles}).series(T, "mid", "hourly")) > 3   # no now: no cut


def test_candle_ts_is_the_period_end_against_the_ledger_bars():
    """The cut above is `ts <= now` because a candle's ts is the END of its hour. Evidence kept as data: the 2026-12
    candle close sits next to the engine's bar for the slot that ENDS at ts (the bar labelled ts - 1800 holds the
    last tick of that slot), not the slot that starts at ts. Skipped when the ledger is not synced."""
    import pathlib
    data = pathlib.Path(__file__).resolve().parent.parent / "data"
    cp, bp = data / "cache" / "perp_candles.json", data / "meta" / "perp_bars.json"
    if not (cp.exists() and bp.exists()):
        pytest.skip("ledger not synced")
    c, b = json.load(open(cp)).get("candles", {}), json.load(open(bp))
    errs = {0: [], -1800: [], 1800: []}
    for tk in ("KXWTIFUTURE", "KXGOLDPERP"):
        bm = {r[0]: r for r in b.get(tk, [])}
        for r in c.get(tk, []):
            for off in errs:
                x = bm.get(r[0] + off)
                if x and x[4] and x[1] and r[4]:
                    errs[off].append(abs(x[1] - r[4]) / r[4])
    if min(len(v) for v in errs.values()) < 10:
        pytest.skip("not enough overlapping rows")
    mean = {k: sum(v) / len(v) for k, v in errs.items()}
    assert mean[-1800] < mean[0] and mean[-1800] < mean[1800]


def test_runner_builds_the_history_at_the_frame_time(monkeypatch):
    """run_tick hands PerpHistory the frame's own clock, so a replay frame cannot read candles from its future even
    when the data directory holds a longer cache (scripts/backtest.py's sandbox is empty today; if it is seeded the
    cut is already in place)."""
    from engine.runner import run_tick
    from engine.sim import SimWorld
    seen = []
    orig = perptape.PerpHistory.__init__

    def spy(self, *a, **k):
        orig(self, *a, **k)
        seen.append(self)
    monkeypatch.setattr(perptape.PerpHistory, "__init__", spy)
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, [{"id": "P2-01", "pod": "P2", "name": "demo", "module": "strategies._test.perp_demo", "alloc": 10000}])
        data = root.parent / "data"
        w = SimWorld(seed=5, step_s=1800)
        s = w.step()
        (data / "cache").mkdir(parents=True)
        t = "KXWTIFUTURE"
        json.dump({"ts": w.now, "candles": {t: [[w.now - 7200, 1, 2, 0.5, 1.5, 1], [w.now + 3600, 1, 2, 0.5, 1.6, 1]]}},
                  open(data / "cache" / "perp_candles.json", "w"))
        out = run_tick(root, data, now=w.now, snapshot=s, build_site=False, record=False)
        assert not out["errors"], out["errors"]
    assert seen and seen[-1].now == w.now and seen[-1].bar_s == 1800.0
    assert [x for x, _ in seen[-1].series(t, "mid", "hourly") if x > w.now] == []
    assert (w.now - 7200, 1.5) in seen[-1].series(t, "mid", "hourly")


# ---- Thursday maintenance window: books frozen WIDE with open = 1 while ref keeps ticking (P2 request, 12-25)
def _rows_with_freeze(n_before=20, base_sp=0.05, wide_sp=5.0, n_wide=4, n_after=6):
    rows, ts = [], 1_798_000_000.0
    for i in range(n_before):                              # normal open bars: mid, ref and spread all move
        rows.append([ts, 100.0 + 0.01 * i, 100.0 + 0.012 * i, base_sp * (1 + 0.1 * (i % 3)), 1]); ts += 1800
    for i in range(n_wide):                                # frozen wide template, ref still ticks, open = 1
        rows.append([ts, 103.14, 100.2 + 0.001 * i, wide_sp, 1]); ts += 1800
    for i in range(n_after):
        rows.append([ts, 100.3 + 0.01 * i, 100.3 + 0.011 * i, base_sp, 1]); ts += 1800
    return rows


def test_wide_frozen_window_bars_are_unusable_though_the_tuple_changes_every_bar():
    rows = _rows_with_freeze()
    fl = bar_flags(rows)
    assert all(st == 0 for _, st in fl[:20])                       # the normal bars are never flagged
    assert [st for _, st in fl[20:24]] == [1, 1, 1, 1]            # every window bar is unusable
    assert all(st == 0 for _, st in fl[24:])                       # and the reopen bars are clean
    assert len({(r[1], r[2], r[3]) for r in rows[20:24]}) == 4     # the old identical-tuple test would have missed them


def test_wide_test_uses_only_earlier_bars_and_a_wide_run_does_not_widen_the_median():
    rows = _rows_with_freeze(n_wide=30)                             # a long freeze must not become the new normal
    fl = bar_flags(rows)
    assert all(st == 1 for _, st in fl[20:50]) and all(st == 0 for _, st in fl[50:])
    assert bar_flags(rows[:25]) == fl[:25]                          # a bar's flag never depends on later bars
    short = _rows_with_freeze(n_before=5)                           # fewer than WIDE_MIN_HIST usable bars: no test yet
    assert all(st == 0 for _, st in bar_flags(short)[:5 + 3])      # cold start: not enough history to judge yet


def test_isolated_wide_blip_under_k_and_closed_bars_are_not_flagged_and_open_only_drops_window():
    rows = _rows_with_freeze(n_wide=0)
    rows[12][3] = rows[12][3] * 6                                   # a 6x blip stays below WIDE_K
    rows[15][4] = 0                                                  # a closed bar is simply closed, never stale
    fl = bar_flags(rows)
    assert fl[12] == (1, 0) and fl[15] == (0, 0)
    full = _rows_with_freeze()
    h = PerpHistory({}, {"X": full})
    assert len(h.series("X", "mid", res="bars", open_only=True)) == len(full) - 4
    assert len(h.series("X", "mid", res="bars")) == len(full)       # default behaviour unchanged
    assert len(h.series("X", "mid", res="hourly", open_only=True)) <= len(h.series("X", "mid", res="hourly"))


def test_ledger_replay_of_thursday_12_24_flags_all_window_bars_on_every_perp():
    import pathlib
    p = pathlib.Path(__file__).resolve().parent.parent / "data" / "meta" / "perp_bars.json"
    if not p.exists():
        pytest.skip("no synced ledger")
    bars = json.loads(p.read_text())
    lo, hi = 1_798_099_200.0, 1_798_104_600.0                       # 2026-12-24 08:00Z .. 09:30Z
    checked = 0
    for t, rows in bars.items():
        if t.startswith("_") or not any(r[0] == lo for r in rows):
            continue
        for r, (op, st) in zip(rows, bar_flags(rows)):
            if lo <= r[0] <= hi and op:
                assert st == 1, (t, r)
                checked += 1
    assert checked >= 40
