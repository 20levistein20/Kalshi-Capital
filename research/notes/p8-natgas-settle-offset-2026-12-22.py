#!/usr/bin/env python3
"""P8 quant, 2026-12-22 (bell C): natgas settlement offset on SETTLED days (desk-book request 3).  Measurement only,
no edge claimed, no bot.  Run: python3 -I research/notes/p8-natgas-settle-offset-2026-12-22.py

Question (written before the numbers were computed): how far is the KXNATGASD settlement (Pyth NATGAS 1-minute close,
17:00 ET = 22:00Z) from the KXHHGASFUTURE perp's hourly-candle close at the same instant, on every settled day I could bracket,
and does yesterday's offset predict today's better than assuming zero?  Pre-declared statistic: RMS error of the predicted
settle level, three predictors (raw perp; perp + previous-trading-day offset midpoint; perp x previous-day ratio), over
consecutive-trading-day pairs only.  No parameter is tuned; the pair count is whatever exists.

Inputs
 * Perp: data/cache/perp_candles.json, KXHHGASFUTURE hourly candles (ts = END of the candle, as in
   settlement-basis-2026-12-22.py), price = close / 0.1 (contract size).
 * Brackets (settle in (lo, hi]; YES iff settle > strike): read from the Kalshi connector's public get_market `result`.
   The 12-21, 12-17(old), 12-10(old), 11-30 rows are the earlier note's.  The tightened/new rows were fetched by four
   subagents on 2026-12-22 12:51-12:52Z; I re-fetched BOTH boundary rungs of every NATGAS D row below myself at
   12:52:38Z (10 of 10 matched).  The two weeklies (12-11, 12-18) are subagent-only, a $0.10 grid, and are shown but
   NOT used in the statistics.
"""
import json, math, os, datetime as dt
from statistics import mean, pstdev

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTC = dt.timezone.utc
CS = 0.1
CM = {int(r[0]): r for r in json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]["KXHHGASFUTURE"]}

# (label, kind, (y,m,d), lo_yes_strike, hi_no_strike, source)
ROWS = [
    ("11-30", "M", (2026, 11, 30), 3.399, 3.499, "earlier note (month-end, $0.10)"),
    ("12-10", "D", (2026, 12, 10), 3.635, 3.640, "tightened; both rungs re-fetched"),
    ("12-11", "W", (2026, 12, 11), 3.499, 3.599, "weekly, subagent only, NOT USED"),
    ("12-14", "D", (2026, 12, 14), 3.335, 3.340, "new; both rungs re-fetched"),
    ("12-15", "D", (2026, 12, 15), 3.350, 3.355, "new; both rungs re-fetched"),
    ("12-16", "D", (2026, 12, 16), 3.325, 3.330, "new; both rungs re-fetched"),
    ("12-17", "D", (2026, 12, 17), 3.155, 3.160, "tightened; both rungs re-fetched"),
    ("12-18", "W", (2026, 12, 18), 3.099, 3.199, "weekly, subagent only, NOT USED"),
    ("12-21", "D", (2026, 12, 21), 3.130, 3.135, "earlier note, re-fetched then"),
]


def perp(y, m, d):
    r = CM.get(int(dt.datetime(y, m, d, 22, 0, tzinfo=UTC).timestamp()))
    return r[4] / CS if r else None


def main():
    print("# p8-natgas-settle-offset (python3 -I). settle in (lo, hi]; basis = settle - perp candle close at 22:00Z")
    print("%-6s %-2s %-7s %-7s %-7s %-8s %-19s %-8s %-7s %s" % ("day", "k", "lo", "hi", "width", "perp", "basis interval", "mid", "pct", "source"))
    use = []
    for lab, k, (y, m, d), lo, hi, src in ROWS:
        p = perp(y, m, d)
        if p is None:
            print(lab, "NO PERP CANDLE"); continue
        a, b = lo - p, hi - p
        mid = (a + b) / 2
        print("%-6s %-2s %-7.3f %-7.3f %-7.3f %-8.4f (%+.4f, %+.4f]  %+.4f %+6.2f%%  %s" % (lab, k, lo, hi, hi - lo, p, a, b, mid, 100 * mid / p, src))
        if k == "D":
            use.append((lab, (y, m, d), lo, hi, p, mid))
    mids = [u[5] for u in use]
    print("\n## D rows used: %d" % len(use))
    print("mean basis mid %+.4f  sd %.4f  min %+.4f  max %+.4f" % (mean(mids), pstdev(mids), min(mids), max(mids)))
    ints = [(u[2] - u[4], u[3] - u[4]) for u in use]
    lo_i, hi_i = max(i[0] for i in ints), min(i[1] for i in ints)
    print("intersection of all daily basis intervals: (%+.4f, %+.4f] -> %s" % (lo_i, hi_i, "NON-EMPTY (a constant offset fits)" if lo_i < hi_i else "EMPTY (no constant offset)"))
    pct = [u[5] / u[4] for u in use]
    print("basis as share of perp: mean %+.2f%% sd %.2f%% (a constant-ratio model: tested below)" % (100 * mean(pct), 100 * pstdev(pct)))
    # consecutive trading-day pairs (Mon-Fri, no weekend between, both D rows)
    print("\n## One-step prediction of the settle level, consecutive trading days only (pre-declared)")
    print("%-14s %-8s %-8s %-8s | err raw  err +off  err ratio" % ("pair", "perp_t", "settle", "prev_off"))
    er = []
    for i in range(1, len(use)):
        a, b = use[i - 1], use[i]
        da, db = dt.date(*a[1]), dt.date(*b[1])
        if (db - da).days != 1 and not (da.weekday() == 4 and (db - da).days == 3):
            continue
        s = (b[2] + b[3]) / 2
        e_raw = b[4] - s
        e_off = (b[4] + a[5]) - s
        e_rat = b[4] * (1 + a[5] / a[4]) - s
        er.append((e_raw, e_off, e_rat))
        print("%-14s %-8.4f %-8.4f %+-8.4f | %+.4f  %+.4f   %+.4f" % (a[0] + ">" + b[0], b[4], s, a[5], e_raw, e_off, e_rat))
    if er:
        rms = lambda xs: math.sqrt(sum(x * x for x in xs) / len(xs))
        print("pairs n=%d  RMS raw %.4f   +prev offset %.4f   x prev ratio %.4f   (bracket half-width is 0.0025)" % (
            len(er), rms([e[0] for e in er]), rms([e[1] for e in er]), rms([e[2] for e in er])))
    # naive 'no offset needed' comparison to the ladder-centre approach is the earlier note; here: how far below the perp
    print("\n## Perp minus settle on the D rows (what a ref-anchored fair overstates, USD/MMBtu and cents of a rung at 0.5c grid)")
    for u in use:
        s = (u[2] + u[3]) / 2
        print("%s  perp %.4f  settle~%.4f  perp-settle %+.4f  (= %.0f rung steps of 0.005)" % (u[0], u[4], s, u[4] - s, (u[4] - s) / 0.005))


if __name__ == "__main__":
    main()
