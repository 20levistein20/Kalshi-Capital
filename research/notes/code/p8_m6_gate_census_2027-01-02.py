#!/usr/bin/env python3
"""P8-08 (m6) GATE CENSUS (Quant P8, 2027-01-02, trader request 13). READ-ONLY on the ledger. Measurement only: no new
bot, no edge claim.

Question (desk log 2027-01-02): P8-08 has posted nothing since 2027-01-01 12:22Z on a 60 h-away gold ladder whose perp moved
0.55%. Which m6 gate skipped each gold rung on the last 24 h of frames, so a fill drought is not read as "no flow"?

Method. Replays m6 ALONE through the real engine exactly as research/notes/code/p8-m4-quote-census-2026-12-31.py does
(bt.run_fine = `--mode fine` equivalent, prints off, perp-lag 0, first frame 2027-01-01 00:00Z, the ledger end is pinned and
printed, live params = roster + overrides clamped to BANDS). At the END of every on_tick (m6 calls ctx.log exactly once, last) a
SHADOW classifier re-derives, from the same ctx and the same m6 methods (perp_state / held / near_reopen, and the
`fl` flat-hold counter the bot itself has just updated in ctx.memory), the FIRST gate that stopped each series and each rung,
in the order the code applies them. It changes nothing the bot does (it only reads ctx). It also records whether the bot
itself wanted a quote for that rung (the replay's own orders), so the classifier can be checked against the bot: a rung the
classifier calls "QUOTED" must be a rung the bot quoted, and the reverse.

Series-level gates, in code order: not_in_mandate, longshut (perp shut and ref age None or > 4 h), blocked (risk gate / size_mult),
moving / unknown (perp state), reopen (inside 20:00-23:30Z), flat_hold (flat but fewer than 5 consecutive flat rows).
Rung-level gates, in code order: no_two_sided_book (yb/ya/nb missing), inside_12h (close within 12 h), spread_lt_4t (fewer than
4 ticks), mid_outside (mid not in [0.05, 0.95]), spread_gt_10c (MAX_SPREAD), not_nearest2 (not one of the 2 rungs nearest 50c
per event), room_or_budget (ladder_cap 50 or the 24-order budget), touch (a side's price would touch the other ask), QUOTED.

Counting unit: one (tick, rung) row. The replay sees the 30-minute full frames (slow ticks) for a market more than 3 h from its
close and the near-close frames only for markets within 3 h, so a FAST tick of the replay sees a rung 12+ h from its close only
when it is in the tick's partial frame: the counts are slow-tick counts for far rungs and are NOT the live order rate (live
fast ticks re-quote every two minutes). Usage: python3 -I research/notes/code/p8_m6_gate_census_2027-01-02.py [--hours 24]
"""
import sys

sys.dont_write_bytecode = True

import argparse
import collections
import datetime
import json
import pathlib
import time
import types

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import backtest as bt                      # noqa: E402  (reused, not copied, not edited)
from engine import panel, sdk              # noqa: E402

DATA = ROOT / "data"
M6 = ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m6.py"
START = datetime.datetime(2027, 1, 1, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
LAST_FILL = datetime.datetime(2027, 1, 1, 12, 22, tzinfo=datetime.timezone.utc).timestamp()   # the desk log's "last order"

STATE = {"shadow": None, "rows": [], "ticks": [], "bot_quotes": set(), "cur": None}


def fmt(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def classify(obj, ctx):
    """Return (series_rows, rung_rows) for this tick; reads ctx and the bot's own memory only."""
    p = obj.p
    lim = ctx.limits
    mult = lim.get("size_mult")
    mult = 1.0 if mult is None else float(mult)
    blocked = bool(lim.get("blocked")) or mult <= 0
    reopen = obj.near_reopen(ctx)
    fl = ctx.memory.get("fl", {})
    out_s, out_r = {}, []
    budget = int(p.max_orders)
    used = 0                                     # wants the bot would have queued so far this tick (2 per rung)
    for ser, perp in p.series.items():
        if ser not in obj.MANDATE:
            out_s[ser] = ("not_in_mandate", "-", None)
            continue
        st = obj.perp_state(ctx, perp)
        age = ctx.perp_ref_age(perp)
        if st == "shut" and (age is None or age > float(obj.SHUT_MAX_H) * 3600.0):
            out_s[ser] = ("longshut", st, age)
            continue
        if blocked:
            out_s[ser] = ("blocked", st, age)
            continue
        if st in ("moving", "unknown"):
            out_s[ser] = (st, st, age)
            continue
        if reopen:
            out_s[ser] = ("reopen", st, age)
            continue
        if st == "flat" and fl.get(perp, 0) < int(p.flat_hold):
            out_s[ser] = ("flat_hold", st, age)
            continue
        out_s[ser] = ("pass", st, age)
        held = obj.held(ctx, ser)
        room = float(p.ladder_cap) - held
        # rung-level, code order
        cand = {}
        for m in ctx.markets:
            if m.series != ser:
                continue
            if m.yb is None or m.ya is None or m.nb is None or not m.close:
                out_r.append((ser, m, "no_two_sided_book"))
                continue
            if (m.close - ctx.now) <= float(p.min_hours) * 3600.0:
                out_r.append((ser, m, "inside_12h"))
                continue
            tk = float(m.tick or 0.01)
            mid = (m.yb + m.ya) / 2.0
            if round((m.ya - m.yb) / tk) < int(p.min_spread_ticks):
                out_r.append((ser, m, "spread_lt_4t"))
                continue
            if not (p.p_lo <= mid <= p.p_hi):
                out_r.append((ser, m, "mid_outside"))
                continue
            if (m.ya - m.yb) > float(obj.MAX_SPREAD) + 1e-9:
                out_r.append((ser, m, "spread_gt_10c"))
                continue
            cand.setdefault(m.event, []).append(m)
        for ev, lst in cand.items():
            lst.sort(key=lambda m: abs((m.yb + m.ya) / 2.0 - 0.5))
            for i, m in enumerate(lst):
                if i >= int(p.rungs):
                    out_r.append((ser, m, "not_nearest2"))
                    continue
                qty = int(round(float(p.lots)))
                if qty < 1 or 2 * qty > room or used + 2 > budget:
                    out_r.append((ser, m, "room_or_budget"))
                    continue
                room -= 2 * qty
                sides = 0
                tk = float(m.tick or 0.01)
                for bid, oa in ((m.yb, m.ya), (m.nb, m.na)):
                    px = round(bid + tk, 4)
                    if oa is not None and px <= oa - tk + 1e-9:
                        sides += 1
                used += 2 * (1 if sides else 0)
                out_r.append((ser, m, "QUOTED" if sides else "touch"))
    return out_s, out_r


def install_patches(cls, params):
    obj = cls.__new__(cls)
    merged = dict(cls.PARAMS)
    merged.update(params or {})
    obj.p = types.SimpleNamespace(**merged)
    STATE["shadow"] = obj
    o_init, o_buy, o_log = sdk.Context.__init__, sdk.Context.buy, sdk.Context.log

    def init(self, *a, **k):
        o_init(self, *a, **k)
        STATE["cur"] = {"now": self.now, "bot": set()}

    def buy(self, tok, qty, fair, limit=None, post_only=False, ttl=None, tag=""):
        o_buy(self, tok, qty, fair, limit=limit, post_only=post_only, ttl=ttl, tag=tag)
        cur = STATE["cur"]
        if cur is not None:
            cur["bot"].add(tok.rsplit(":", 1)[0] if tok.count(":") >= 2 else tok)

    def log(self, msg):
        o_log(self, msg)
        cur = STATE["cur"]
        if cur is None or not str(msg).startswith("perp "):
            return
        s, r = classify(STATE["shadow"], self)
        STATE["ticks"].append((self.now, s))
        for ser, m, why in r:
            STATE["rows"].append((self.now, ser, m.id, why, (m.ya - m.yb) if (m.ya is not None and m.yb is not None) else None,
                                  (m.close - self.now) / 3600.0 if m.close else None, m.event,
                                  any(m.id in b or b.endswith(m.id) or m.id.split(":", 1)[-1] in b for b in cur["bot"])))

    sdk.Context.__init__, sdk.Context.buy, sdk.Context.log = init, buy, log


def pin_end():
    last, n = None, 0
    for fr in panel.frames(DATA, start=START, fine=True, steps=True):
        last, n = fr["ts"], n + 1
    return last, n


def replay(end_ts, cfg, params):
    modname, cls = bt._load(M6)
    orig = bt.fine_replay

    def cut(gen):
        for s in gen:
            if s["ts"] > end_ts:
                break
            yield s

    def wrapped(*a, **k):
        fs, info = orig(*a, **k)
        return (None if fs is None else cut(fs)), info

    bt.fine_replay = wrapped
    try:
        return bt.run_fine(modname, cls.POD, cls.CADENCE, DATA, cfg, days=bt.FINE_DAYS, series=None, clock=None, params=params,
                           split=0.5, perp_lag=0, prints="off")
    finally:
        bt.fine_replay = orig


def table(title, counter, cols):
    print(f"\n{title}")
    w = max([len(str(k)) for k in counter] + [10])
    print(f"  {'':{w}s} " + " ".join(f"{c:>12s}" for c in cols))
    for k in sorted(counter):
        print(f"  {str(k):{w}s} " + " ".join(f"{counter[k].get(c, 0):12d}" for c in cols))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=24.0)
    args = ap.parse_args()
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    modname, cls = bt._load(M6)
    params, note = bt.seated_params(modname, cls)
    print("P8-08 (m6) GATE CENSUS   (paper only; reads data/ only; measurement, no edge claim)")
    end_ts, nfr = pin_end()
    print(f"LEDGER END PINNED: ts {end_ts:.0f} = {fmt(end_ts)} ({nfr} frames from {fmt(START)}); window = last {args.hours:g} h "
          f"= {fmt(end_ts - args.hours * 3600)} .. {fmt(end_ts)}")
    print(f"params: {params or 'file defaults'} [{note}]   file {M6.relative_to(ROOT)}   replay: run_fine, prints off, perp-lag 0")
    install_patches(cls, params)
    t0 = time.time()
    r = replay(end_ts, cfg, params)
    print(f"replay done in {time.time() - t0:.0f}s; ticks classified {len(STATE['ticks'])}, rung rows {len(STATE['rows'])}")
    lo = end_ts - args.hours * 3600.0

    # series-level
    sc = collections.defaultdict(collections.Counter)
    for now, s in STATE["ticks"]:
        if now < lo:
            continue
        for ser, (why, st, age) in s.items():
            sc[ser][why] += 1
    cols = ["pass", "longshut", "blocked", "moving", "unknown", "reopen", "flat_hold", "not_in_mandate"]
    table(f"SERIES-LEVEL gate, ticks in the window (a tick is one replayed on_tick; a series counts once a tick)", sc, cols)

    # rung-level (only ticks where the series passed the series gate)
    rc = collections.defaultdict(collections.Counter)
    rcg = collections.defaultdict(collections.Counter)
    bot_vs_shadow = collections.Counter()
    for now, ser, mid, why, spr, hrs, ev, botq in STATE["rows"]:
        if now < lo:
            continue
        rc[ser][why] += 1
        bot_vs_shadow[(why == "QUOTED", bool(botq))] += 1
    rcols = ["QUOTED", "touch", "room_or_budget", "not_nearest2", "spread_gt_10c", "mid_outside", "spread_lt_4t", "inside_12h",
             "no_two_sided_book"]
    table("RUNG-LEVEL gate, (tick, rung) rows in the window, only ticks where the series gate PASSED", rc, rcols)
    print("\nCHECK classifier vs the bot's own orders (rows): (classifier QUOTED, bot placed/kept an order for the rung) -> count")
    for k in sorted(bot_vs_shadow):
        print(f"  {k}: {bot_vs_shadow[k]}")

    # gold timeline by 2 h bucket
    print("\nGOLD (KXGOLDD) by 2 h UTC bucket in the window: series-gate reason counts, then rung-gate counts")
    gb = collections.defaultdict(collections.Counter)
    gr = collections.defaultdict(collections.Counter)
    for now, s in STATE["ticks"]:
        if now < lo:
            continue
        b = int(now // 7200) * 7200
        gb[b][s["KXGOLDD"][0]] += 1
    for now, ser, mid, why, spr, hrs, ev, botq in STATE["rows"]:
        if now < lo or ser != "KXGOLDD":
            continue
        gr[int(now // 7200) * 7200][why] += 1
    for b in sorted(gb):
        a = ",".join(f"{k}:{v}" for k, v in gb[b].most_common())
        c = ",".join(f"{k}:{v}" for k, v in gr[b].most_common())
        print(f"  {fmt(b)}  series[{a}]  rungs[{c}]")

    # the since-12:22Z comparison
    since = collections.Counter()
    before = collections.Counter()
    for now, ser, mid, why, spr, hrs, ev, botq in STATE["rows"]:
        if ser != "KXGOLDD" or now < lo:
            continue
        (since if now > LAST_FILL else before)[why] += 1
    print(f"\nGOLD rung rows in the window after {fmt(LAST_FILL)} (the last order): {dict(since)}")
    print(f"GOLD rung rows in the window before it:                        {dict(before)}")

    # what the gold ladder looks like now: the rungs of the latest passing tick, with spread and hours
    last_now = max((t for t, _ in STATE["ticks"]), default=None)
    print(f"\nLast classified tick {fmt(last_now) if last_now else None}: KXGOLDD rungs (strike id, spread cents, hours to close, gate)")
    lastrows = [x for x in STATE["rows"] if x[0] == last_now and x[1] == "KXGOLDD"]
    for now, ser, mid, why, spr, hrs, ev, botq in sorted(lastrows, key=lambda x: (x[6] or "", x[2])):
        print(f"  {mid:38s} spread {100 * spr:5.1f}c  {hrs:6.1f} h  {why}")
    print("\nNo edge is claimed: this counts gates, not P&L; nothing is filled (prints off).")


if __name__ == "__main__":
    main()
