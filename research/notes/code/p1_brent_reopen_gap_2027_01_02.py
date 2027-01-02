"""P1 Crude: what the Brent perp (KXBRENTFUTURE) did across every earlier shutdown in the ledger, and where the next
KXBRENTD settlement print landed against it. Read-only; ledger data only (panel.perp_candles, panel.prints, and for one
cross-check panel.perp_prints). No hold-out reader is used (default `holdout`, which hides markets closing before 2026-08-22).

Conventions (stated, not assumed silently):
 * candle ts is the period END (engine/panel.py perp_candles docstring). "Last candle before the gap" ends at the shutdown
   start; reopen = ts_end of the first candle after the gap minus 3600 s (the open of that candle).
 * perp price is in units of $100: 0.9007 = $90.07. All dollar figures below are price * 100.
 * a shutdown = two consecutive candles whose ts_end differ by >= 4 h, i.e. 3 or more hourly candles missing.
 * the next KXBRENTD event = the earliest event in panel.prints whose `close` is after the reopen (and has a print).
"""
import pathlib
import statistics
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
TICKER = "KXBRENTFUTURE"
MIN_MISSING = 3
# my calendar (US holidays, CME-style), used only to label shutdowns; it is not a ledger field
HOLIDAYS = {"2026-11-26": "Thanksgiving", "2026-12-25": "Christmas", "2027-01-01": "New Year"}

z = timezone.utc
fmt = lambda t: datetime.fromtimestamp(t, z).strftime("%a %Y-%m-%d %H:%MZ")
d100 = lambda x: x * 100.0

cand = panel.perp_candles(DATA)[TICKER]
pr = panel.prints(DATA)
ev = {k: v for k, v in pr.items() if v.get("series") == "KXBRENTD" or k.startswith("K:KXBRENTD-")}
ev = {k: v for k, v in ev.items() if v.get("close") and v.get("v") is not None}
ev_sorted = sorted(ev.items(), key=lambda kv: kv[1]["close"])

print(f"{TICKER}: {len(cand)} hourly candles, first ts_end {fmt(cand[0][0])}, last ts_end {fmt(cand[-1][0])}")
print(f"KXBRENTD events with a print: {len(ev_sorted)}, closes {fmt(ev_sorted[0][1]['close'])} .. {fmt(ev_sorted[-1][1]['close'])}")

rows = []
short_gaps = {}
for a, b in zip(cand, cand[1:]):
    missing = round((b[0] - a[0]) / 3600) - 1
    if missing >= MIN_MISSING:
        start, reopen = a[0], b[0] - 3600
        nxt = next(((k, v) for k, v in ev_sorted if v["close"] > reopen), None)
        days = [datetime.fromtimestamp(start + 3600 * i, z).strftime("%Y-%m-%d") for i in range(0, round((reopen - start) / 3600) + 1)]
        hol = sorted({HOLIDAYS[x] for x in days if x in HOLIDAYS})
        kind = "holiday (" + "/".join(hol) + ")" if hol else "weekend"
        rows.append(dict(start=start, reopen=reopen, missing=missing, hours_shut=(reopen - start) / 3600, last_close=a[4],
                         o1=b[1], c1=b[4], v1=b[5], ev=nxt[0] if nxt else None, close=nxt[1]["close"] if nxt else None,
                         pr=nxt[1]["v"] if nxt else None, kind=kind))
    elif missing >= 2:
        short_gaps[fmt(a[0])] = missing

# weekends that also start early / holidays adjacent: label by hand where my calendar says so
for r in rows:
    if r["kind"] == "weekend" and datetime.fromtimestamp(r["start"], z).hour != 22:
        r["kind"] = "weekend (early Friday close, day after Thanksgiving)"

print("\nEach row: shutdown start = ts_end of last candle before the gap; reopen = start of first candle after it. $ = price*100.")
hdr = ("#", "shut start", "reopen", "hrs", "kind", "last close $", "first open $", "first close $", "gap $", "gap %",
       "event (next KXBRENTD)", "event close", "print $", "open->print $", "lastclose->print $")
print(" | ".join(hdr))
for i, r in enumerate(rows, 1):
    lc, o1 = d100(r["last_close"]), d100(r["o1"])
    r["gap"] = o1 - lc
    r["gap_pct"] = 100 * (o1 / lc - 1) if lc else float("nan")
    r["gap_c1"] = d100(r["c1"]) - lc
    r["o2p"] = r["pr"] - o1
    r["l2p"] = r["pr"] - lc
    print(" | ".join([str(i), fmt(r["start"]), fmt(r["reopen"]), f"{r['hours_shut']:.0f}", r["kind"], f"{lc:.2f}", f"{o1:.2f}",
                      f"{d100(r['c1']):.2f}", f"{r['gap']:+.2f}", f"{r['gap_pct']:+.2f}%", str(r["ev"]), fmt(r["close"]),
                      f"{r['pr']:.2f}", f"{r['o2p']:+.2f}", f"{r['l2p']:+.2f}"]))

n = len(rows)
absgap = [abs(r["gap"]) for r in rows]
print(f"\nSUMMARY (n = {n} shutdowns; {len([r for r in rows if r['kind'].startswith('weekend')])} weekend-type, "
      f"{len([r for r in rows if r['kind'].startswith('holiday')])} holiday-type)")
print(f"|reopen gap| $: mean {statistics.mean(absgap):.3f}, sd {statistics.stdev(absgap):.3f} (sample sd, n-1), median {statistics.median(absgap):.3f}, max {max(absgap):.2f}")
print(f"signed reopen gap $: mean {statistics.mean(r['gap'] for r in rows):+.3f}, sd {statistics.stdev(r['gap'] for r in rows):.3f}")
print(f"|gap| > $1: {sum(a > 1 for a in absgap)} of {n}; |gap| > $2: {sum(a > 2 for a in absgap)} of {n}")
l2p = [abs(r["l2p"]) for r in rows]
o2p = [abs(r["o2p"]) for r in rows]
print(f"|print - last pre-shutdown close| > $2: {sum(a > 2 for a in l2p)} of {n}; > $4: {sum(a > 4 for a in l2p)} of {n}; "
      f"mean {statistics.mean(l2p):.2f}, sd {statistics.stdev(l2p):.2f}, median {statistics.median(l2p):.2f}")
print(f"|print - first reopen open| mean {statistics.mean(o2p):.2f}, sd {statistics.stdev(o2p):.2f}; > $2: {sum(a > 2 for a in o2p)} of {n}; > $4: {sum(a > 4 for a in o2p)} of {n}")
print(f"signed (print - last close) $: mean {statistics.mean(r['l2p'] for r in rows):+.2f}; signed (print - first open) $: mean {statistics.mean(r['o2p'] for r in rows):+.2f}")
# is the matched event the FIRST KXBRENTD close after the reopen? (any event, printed or not, between reopen and it?)
allev = sorted(v["close"] for k, v in pr.items() if k.startswith("K:KXBRENTD-") and v.get("close"))
firsts = 0
for r in rows:
    earlier = [c for c in allev if r["reopen"] < c < r["close"]]
    r["first"] = not earlier
    firsts += r["first"]
wd = lambda t: datetime.fromtimestamp(t, z).strftime("%a")
print(f"matched print is the first KXBRENTD close after the reopen: {firsts} of {n} (later day: {n - firsts}); "
      f"of the matches, Monday closes {sum(wd(r['close']) == 'Mon' for r in rows)}, other weekday {sum(wd(r['close']) != 'Mon' for r in rows)} "
      f"({', '.join(wd(r['close']) for r in rows)})")
# weekdays (Mon-Fri) between the reopen and the matched close that have NO KXBRENTD event with a print in the ledger
for i, r in enumerate(rows, 1):
    have = {datetime.fromtimestamp(c, z).strftime("%Y-%m-%d") for c in allev}
    d0 = datetime.fromtimestamp(r["reopen"], z).date()
    d1 = datetime.fromtimestamp(r["close"], z).date()
    miss = [str(d0.fromordinal(o)) for o in range(d0.toordinal(), d1.toordinal()) if d0.fromordinal(o).weekday() < 5 and str(d0.fromordinal(o)) not in have]
    r["skipped"] = miss
    if miss:
        print(f"row {i}: weekdays with no KXBRENTD print in the ledger before the matched close {fmt(r['close'])}: {', '.join(miss)} (the matched event is not the next CALENDAR weekday)")
shared = {}
for i, r in enumerate(rows, 1):
    shared.setdefault(r["ev"], []).append(i)
print("events used more than once: " + (", ".join(f"{k} by rows {v}" for k, v in shared.items() if len(v) > 1) or "none"))
sub = [r for r in rows if not r["skipped"]]
sl = [abs(r["l2p"]) for r in sub]
print(f"SENSITIVITY without rows whose event is not the next weekday (n = {len(sub)}): |print - last close| mean {statistics.mean(sl):.2f}, sd {statistics.stdev(sl):.2f}, > $2: {sum(a > 2 for a in sl)}, > $4: {sum(a > 4 for a in sl)}")
print(f"first-candle close vs last close (gap through the first hour) $: " + ", ".join(f"{r['gap_c1']:+.2f}" for r in rows))
print(f"first candle open EXACTLY equal to last pre-shutdown close: {sum(abs(r['o1'] - r['last_close']) < 1e-9 for r in rows)} of {n}")
print("first-candle volumes: " + ", ".join(f"{r['v1']:.0f}" for r in rows))
print("shorter gaps NOT counted (2 missing candles, threshold is 3): " + (", ".join(f"{k}" for k in short_gaps) or "none"))

# cross-check of the reopen open against the first public perp print, where the tape exists (recorded from 12-27)
try:
    for r in rows:
        tp = panel.perp_prints(DATA, r["reopen"] - 1800, r["reopen"] + 3600, [TICKER])
        if tp:
            f = tp[0]
            print(f"tape cross-check {fmt(r['reopen'])}: first print {datetime.fromtimestamp(f['ts'], z).strftime('%H:%M:%S')}Z at ${d100(f['px']):.2f} "
                  f"vs first candle open ${d100(r['o1']):.2f}, {len(tp)} prints in first 1.5 h")
except Exception as e:  # noqa: BLE001
    print("tape cross-check unavailable:", type(e).__name__)
