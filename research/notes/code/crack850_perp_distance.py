#!/usr/bin/env python3
"""CRACK-850 part A: the perp-distance split of the AAA / diesel last-hour cell, and the premise check.
Read-only. Run: python3 -I research/notes/code/crack850_perp_distance.py

Every perp number is the close of an hourly candle that ENDED at least 1 hour before the entry quote (older than the
quote, the perp-clock rule); the 24 h change pairs it with the candle that ended 24 h earlier. RBOB perp for KXAAAGASD,
DIESEL perp for KXDIESELD (candles exist from 2026-12-10). Reports n at each step, never a t on n < 6.
"""
import math
import statistics
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import crack850_lib as L  # noqa: E402

ev = L.collect_events()
pcl = L.perp_closes()
ends = pcl["KXRBOBFUTURE"][0]
print(f"RBOB/DIESEL perp candles: first end {ends[0]:.0f}, last end {ends[-1]:.0f} "
      f"({(ends[-1]-ends[0])/86400:.1f} days, {len(ends)} candles)")
beta = 0.085  # cents of retail per cent/gal of wholesale, the midpoint of CRACK-212's same-step 0.06-0.11
rows = []
for (s, evn), e in sorted(ev.items(), key=lambda kv: kv[1]["close"]):
    w1, t1 = L.perp_at(pcl, L.PERP[s], e["ts"] - 3600)
    w0, t0 = L.perp_at(pcl, L.PERP[s], e["ts"] - 3600 - 86400)
    if w1 is None or w0 is None or e["ts"] - 3600 - t1 > 6 * 3600 or t0 is None:
        continue
    rows.append({"s": s, "day": e["day"], "src": e["src"], "dw": (w1 - w0) * 100, "C": e["C"], "sig": e["sig"],
                 "print": e["print"], "band": e["band"], "e": e})
print(f"\nSTEP 1  events (both ladders) in the window 0.5-1.5 h with a perp candle 24 h back: {len(rows)} "
      f"({sum(r['src']=='hist' for r in rows)} hourly-candle, {sum(r['src']=='rec' for r in rows)} recorded), "
      f"{len({r['day'] for r in rows})} close days")
b = [r for r in rows if r["band"]]
print(f"STEP 2  of them with a rung in the cell (NO, YES mid 10-25c, spread <= 5c): {len(b)} events, "
      f"{len({r['day'] for r in b})} close days")
for r in b:
    print(f"   {r['day']} {r['s']} {r['src']} strike {r['band'][0]['strike']:.3f} mid {r['band'][0]['mid']:.1f}c "
          f"net {statistics.fmean(x['net'] for x in r['band']):+.1f}c  wholesale 24h {r['dw']:+.1f} c/gal -> implied retail shift {beta*r['dw']:+.2f}c; "
          f"print {r['print']}")
# premise: does wholesale move up to the quote say anything about print - C?  (events with C)
pc = [r for r in rows if r["C"] is not None and r["print"] is not None]
print(f"\nSTEP 3  premise check. Events with a 50% crossing C of the last-hour ladder (two bracketing rungs) AND a perp candle: {len(pc)}")
# centre-free version: e = mean over the event's two-sided rungs of (outcome - YES mid) (>0: the print came in above the ladder)
for r in rows:
    r["e_sign"] = statistics.fmean(x["pay"] - (x["yb"] + x["ya"]) / 2 for x in r["e"]["rows"])
xs = [beta * r["dw"] for r in rows]
ys = [r["e_sign"] * 100 for r in rows]
mx, my = statistics.fmean(xs), statistics.fmean(ys)
sxx = sum((a - mx) ** 2 for a in xs)
sl = sum((a - mx) * (c - my) for a, c in zip(xs, ys)) / sxx
res = [c - my - sl * (a - mx) for a, c in zip(xs, ys)]
se = math.sqrt(sum(q * q for q in res) / (len(xs) - 2) / sxx)
print(f"   centre-free: e = mean(outcome - YES mid) in points on beta*dW24h in cents: n {len(xs)} events, slope {sl:+.2f} (se {se:.2f}), "
      f"sd of the implied shift {statistics.pstdev(xs):.2f}c, mean e {my:+.2f} points")
if len(pc) >= 6:
    x = [beta * r["dw"] for r in pc]
    y = [(r["print"] - r["C"]) * 100 for r in pc]
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    slope = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    resid = [c - my - slope * (a - mx) for a, c in zip(x, y)]
    se = math.sqrt(sum(rr * rr for rr in resid) / (len(x) - 2) / sxx)
    print(f"   print - C (c) on beta*dW24h (c): slope {slope:+.2f} (1.0 = the perp-implied shift is all still to come), "
          f"se {se:.2f}, n {len(x)}; sd of the implied shift {statistics.pstdev(x):.2f}c, sd of print-C {statistics.pstdev(y):.2f}c, "
          f"mean |print-C| {statistics.fmean(abs(v) for v in y):.2f}c")
# power: what n would a far-vs-near split need?
H = [e for e in ev.values() if e["band"]]
nets = [statistics.fmean(b["net"] for b in e["band"]) for e in H]
days = {}
for e in H:
    days.setdefault(e["day"], []).append(statistics.fmean(b["net"] for b in e["band"]))
dn = [statistics.fmean(v) for v in days.values()]
sd = statistics.stdev(dn)
print(f"\nSTEP 4  power. The cell by close day, both ladders, in sample: {len(dn)} days, mean {statistics.fmean(dn):+.2f}c, sd of a day {sd:.1f}c")
first, last = min(e["close"] for e in H), max(e["close"] for e in H)
rec = [e for e in H if e["src"] == "rec"]
rec_days = {e["day"] for e in ev.values() if e["src"] == "rec"}
print(f"   band events per close day: history {len([e for e in H if e['src']=='hist'])} events / "
      f"{len({e['day'] for e in ev.values() if e['src']=='hist'})} ladder-days; recorded {len(rec)} events / {len(rec_days)} ladder-days")
z = 3.02 + 0.84     # the vault's t bar plus 80% power
for delta in (8.45, 5.0, 3.0):
    n_per = 2 * (z * sd / delta) ** 2
    hist_rate = len([e for e in H if e['src'] == 'hist']) / len({e['day'] for e in ev.values() if e['src'] == 'hist'})
    for rate in (len(rec) / len(rec_days), hist_rate):
        print(f"   to tell a far-minus-near difference of {delta:.2f}c at t 3.02 with 80% power: {n_per:.0f} events per group "
              f"= {2*n_per:.0f} close days; at {rate:.2f} cell events per close day that is "
              f"{2*n_per/rate/365.25:.1f} years")
