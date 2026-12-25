"""PART 2 (and part 1 support). Did the perps' own series print at or beyond the race barriers, and when, and how often
do their extremes sit within 1% of a barrier? Read-only on data/.

Sources, all from the synced ledger:
  data/cache/perp_candles.json  hourly Kalshi candles [period_END_ts, open, high, low, close, vol], 30 days (11-25 ..)
  data/meta/perp_bars.json      30-min engine bars [ts, mid, ref, spread, open]  (since the relaunch 12-19 23:30Z)
  data/meta/perp_tape.json + perp_tape_archive/*  2-min rows [ts, bid, ask, last, ref]  (from 12-24 10:07Z)
Prices are per contract; underlying = price / contract size (gold 0.001, silver 0.1, WTI 0.01).

SESSION CLASSIFICATION IS A PROXY, NOT FROM THE RULE TEXT. The rule text (rules_secondary, read through the public
connector) says "within scheduled trading hours ... on CME Globex ... Apply CME's holiday and early-close schedules.
Exclude weekends, daily breaks ... CME sets the hours only." It gives no clock hours. The proxy used here is the usual
CME Globex metals/energy week (my background knowledge, NOT verified in this repo): open Sun 18:00 ET to Fri 17:00 ET with a
daily break 17:00-18:00 ET, i.e. in winter (EST = UTC-5) closed Fri 22:00Z -> Sun 23:00Z and 22:00-23:00Z every day;
Dec 25 (CME holiday) treated as closed; early closes on Dec 24 are NOT modelled (unknown), so Dec 24 is labelled as such.
"""
import datetime as dt
import gzip
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import ROOT, DATA, jl, utc   # noqa

CS = {"KXGOLDPERP": 0.001, "KXSILVERPERP": 0.1, "KXWTIFUTURE": 0.01}
RELAUNCH = 1797723000.0            # first bar 12-19 23:30Z (data/meta/relaunch.json ts 1797723380)
LISTING = 1797274800.0             # 12-14 19:00Z, 'open' field of the KXWTIHIT record; the gold/silver HIT rules say "from listing"
BARR = {"KXGOLDPERP": (3500.0, 3850.0), "KXSILVERPERP": (40.0, 45.0), "KXWTIFUTURE": (73.0, 81.0)}


def session(ts):
    """proxy class of the UTC instant ts: 'open', 'break' (daily 22:00-23:00Z), 'weekend', 'holiday' (Dec 25 UTC date)."""
    d = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    wd, h = d.weekday(), d.hour + d.minute / 60.0
    if (d.month, d.day) == (12, 25):
        return "holiday"
    if (wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 23):
        return "weekend"
    if 22 <= h < 23:
        return "break"
    return "open"


def cls_period(t0, t1):
    """class of a candle period [t0,t1]: 'open' only if both ends are open and the period does not span a boundary."""
    a, b = session(t0 + 1), session(t1 - 1)
    return a if a == b else "mixed(%s/%s)" % (a, b)


def tape_rows(k):
    rows = {}
    for p in sorted(glob.glob(str(DATA / "meta" / "perp_tape_archive" / "*"))):
        if p.endswith("_last.json"):
            continue
        op = gzip.open(p, "rt") if p.endswith(".gz") else open(p)
        for line in op:
            try:
                ts, d = json.loads(line)
            except Exception:
                continue
            v = d.get(k)
            if v:
                rows[ts] = v
    for r in (jl(DATA / "meta" / "perp_tape.json", {}).get(k) or []):
        rows[r[0]] = r[1:]
    return [[t] + rows[t] for t in sorted(rows)]


def main():
    cand = jl(DATA / "cache" / "perp_candles.json", {})["candles"]
    bars = jl(DATA / "meta" / "perp_bars.json", {})
    out = {}
    for k in ("KXGOLDPERP", "KXSILVERPERP"):
        cs = CS[k]
        L, U = BARR[k]
        lo1, hi1 = L * 1.01, U * 0.99
        cc = cand[k]
        print("=" * 100)
        print("%s  barriers %.0f / %.0f   1%%-zones: <= %.2f  or  >= %.2f" % (k, L, U, lo1, hi1))
        for name, t0 in (("since relaunch (12-19 23:30Z)", RELAUNCH), ("since listing (12-14 19:00Z)", LISTING), ("all 30d cache (from %s)" % utc(cc[0][0]), 0)):
            rows = [r for r in cc if r[0] >= t0 and r[2] is not None]
            if not rows:
                continue
            hi = max(rows, key=lambda r: r[2])
            lo = min(rows, key=lambda r: r[3])
            n_cross_u = [r for r in rows if r[2] / cs >= U]
            n_cross_l = [r for r in rows if r[3] / cs <= L]
            n_near_u = [r for r in rows if r[2] / cs >= hi1]
            n_near_l = [r for r in rows if r[3] / cs <= lo1]
            print("\n  hourly candles %s: n=%d" % (name, len(rows)))
            print("    max high %.2f at candle ending %s (%s)  -> %.2f%% %s the upper barrier" % (
                hi[2] / cs, utc(hi[0]), cls_period(hi[0] - 3600, hi[0]), abs(hi[2] / cs / U - 1) * 100, "ABOVE" if hi[2] / cs >= U else "below"))
            print("    min low  %.2f at candle ending %s (%s)  -> %.2f%% %s the lower barrier" % (
                lo[3] / cs, utc(lo[0]), cls_period(lo[0] - 3600, lo[0]), abs(lo[3] / cs / L - 1) * 100, "BELOW" if lo[3] / cs <= L else "above"))
            print("    candles with high >= upper barrier: %d ; low <= lower barrier: %d" % (len(n_cross_u), len(n_cross_l)))
            for r in (n_cross_u + n_cross_l if t0 >= LISTING else []):
                print("       CROSS candle ending %s high %.2f low %.2f close %.2f class %s" % (utc(r[0]), r[2] / cs, r[3] / cs, r[4] / cs, cls_period(r[0] - 3600, r[0])))
            print("    candles within 1%% below the upper barrier (high >= %.2f): %d (%.1f%%)  by class: %s" % (
                hi1, len(n_near_u), 100.0 * len(n_near_u) / len(rows), count_cls(n_near_u)))
            print("    candles within 1%% above the lower barrier (low <= %.2f): %d (%.1f%%)  by class: %s" % (
                lo1, len(n_near_l), 100.0 * len(n_near_l) / len(rows), count_cls(n_near_l)))
            for r in n_near_l + n_near_u:
                if t0 == RELAUNCH:
                    print("       near-barrier candle ending %s %s H %.2f L %.2f C %.2f  class %s" % (
                        utc(r[0]), "(upper)" if r in n_near_u else "(lower)", r[2] / cs, r[3] / cs, r[4] / cs, cls_period(r[0] - 3600, r[0])))
        # weekend / break coverage of the perp itself
        rel = [r for r in cc if r[0] >= RELAUNCH]
        cl = {}
        for r in rel:
            c_ = cls_period(r[0] - 3600, r[0])
            cl[c_] = cl.get(c_, 0) + 1
        print("\n  perp candles since relaunch by proxy session class (the perp trades through weekends/breaks): %s" % cl)
        bb = [r for r in bars[k] if r[0] >= RELAUNCH]
        print("  30-min bars since relaunch: %d, open flag=1 on %d (perp never closed)" % (len(bb), sum(1 for r in bb if r[4])))
        refs = [(r[0], r[2] / cs) for r in bb if r[2]]
        mids = [(r[0], r[1] / cs) for r in bb if r[1]]
        for nm, ser in (("bar ref", refs), ("bar mid", mids)):
            mx = max(ser, key=lambda x: x[1]); mn = min(ser, key=lambda x: x[1])
            print("  %s: max %.2f (%s), min %.2f (%s); bars within 1%% of a barrier: upper %d, lower %d of %d" % (
                nm, mx[1], utc(mx[0]), mn[1], utc(mn[0]), sum(1 for _, v in ser if v >= hi1), sum(1 for _, v in ser if v <= lo1), len(ser)))
        tp = tape_rows(k)
        if tp:
            for nm, idx in (("tape ref", 4), ("tape last", 3)):
                ser = [(r[0], r[idx] / cs) for r in tp if r[idx]]
                mx = max(ser, key=lambda x: x[1]); mn = min(ser, key=lambda x: x[1])
                print("  %s (%d rows %s .. %s): max %.2f (%s), min %.2f (%s); rows within 1%%: upper %d, lower %d" % (
                    nm, len(ser), utc(ser[0][0]), utc(ser[-1][0]), mx[1], utc(mx[0]), mn[1], utc(mn[0]),
                    sum(1 for _, v in ser if v >= hi1), sum(1 for _, v in ser if v <= lo1)))
    print()
    # last values (the live state the bot sees)
    for k in ("KXGOLDPERP", "KXSILVERPERP"):
        tp = tape_rows(k)
        r = tp[-1]
        print("%s last tape row %s: bid %.4f ask %.4f last %.4f ref %.4f -> ref $%.2f" % (k, utc(r[0]), r[1], r[2], r[3], r[4], r[4] / CS[k]))


def count_cls(rs):
    d = {}
    for r in rs:
        c_ = cls_period(r[0] - 3600, r[0])
        d[c_] = d.get(c_, 0) + 1
    return d or "none"


if __name__ == "__main__":
    main()
