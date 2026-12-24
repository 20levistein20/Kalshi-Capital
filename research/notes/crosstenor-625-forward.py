#!/usr/bin/env python3
"""CROSSTENOR-625 forward scorer (pre-registered). Scores the Dec 24 -> Dec 28 WTI bridge once the Dec 24 ICE settle is public.
Inputs (all public connector reads, saved as JSON in the same shape as research/notes/crosstenor-625-conn-KXWTI-26DEC2818.json):
  --conn28 <file>        get_event_odds KXWTI-26DEC2818 (limit 50) read AFTER the Dec 24 settle (18:30Z) is public; fetched_at is printed
  --s24lo A --s24hi B    the Dec 24 settle bracket: A = highest KXWTI-26DEC2418 rung with result yes, B = lowest rung with result no (get_market results)
  --ref R                (optional) WTI perp reference_price*100 at its last open instant (perp closes 18:45Z)
  --selftest             uses the saved 12:57Z snapshot with the bracket set to its own fitted centre, to prove the code path; prints SELFTEST, never a result
Rules frozen BEFORE any read (see the idea):
  R1 (recentre, vol-free):  e = c28 - (A+B)/2, c28 = least-squares normal centre of the Dec 28 ladder (>= 8 two-sided anchors, spread <= 5c, mid .03-.97).
       'recentred like an ordinary night' if |e| <= 0.35 (largest single-frame |e| in the three ordinary nights, crosstenor-625-recentre.out.txt).
       'candidate gap' only if |e| > 0.35 on at least 2 of 3 reads (reads: first after 19:15Z Dec 24; ~23:00Z Dec 24; ~22:30Z Dec 27).
  R2 (one-session sd): s28 is the whole Dec 28 sd once the Dec 24 settle is known. Ordinary nights: 1.08, 1.28, 1.61 (mean 1.32). 'no holiday premium' if s28 <= 1.61 on every read; 'premium' if s28 >= 1.90 on >= 2 reads.
  R3 (cost wall): per-rung net EV (cents/contract) for buying the side the centre favours with fair = N((A+B)/2, s28) at the ladder's own sd, taker fee ceil(0.07*C*P*(1-P)), C = min(displayed size, 500); a read counts only if the best net >= +1.0c at size >= 100.
"""
import json, math, sys, os
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
a = sys.argv[1:]
def arg(name, cast=float, default=None):
    return cast(a[a.index(name) + 1]) if name in a else default
def fee(p, c): return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100
conn = arg("--conn28", str, "research/notes/crosstenor-625-conn-KXWTI-26DEC2818.json" if "--selftest" in a else None)
lo, hi, ref = arg("--s24lo"), arg("--s24hi"), arg("--ref")
if conn is None or ("--selftest" not in a and (lo is None or hi is None)):
    print("NOT YET: need --conn28 <connector json read after the Dec 24 settle> and --s24lo/--s24hi (the Dec 24 settle bracket). Nothing is scored."); sys.exit(0)
d = json.load(open(conn)); print("connector read fetched_at", d.get("fetched_at"))
book = {}
for m in d["markets"]:
    K = float(m["ticker"].split("-T")[1]); yb = float(m["yes_bid_dollars"]) if m.get("yes_bid_dollars") else None; ya = float(m["yes_ask_dollars"]) if m.get("yes_ask_dollars") else None
    book[K] = (yb, ya, float(m.get("yes_bid_size_fp") or 0), float(m.get("yes_ask_size_fp") or 0))
rr = sorted((K, (b[0] + b[1]) / 2) for K, b in book.items() if b[0] is not None and b[1] is not None and b[1] - b[0] <= 0.05 + 1e-9 and 0.03 <= (b[0] + b[1]) / 2 <= 0.97)
if len(rr) < 8: print("NOT SCORED: fewer than 8 anchors (%d)" % len(rr)); sys.exit(0)
K = np.array([x[0] for x in rr]); m = np.array([x[1] for x in rr]); best = None
for s0 in (.5, 1., 2., 3.):
    q = least_squares(lambda p: norm.cdf((p[0] - K) / abs(p[1])) - m, [float(K[np.argmin(abs(m - .5))]), s0], bounds=([K.min() - 10, .05], [K.max() + 10, 20]))
    if best is None or q.cost < best.cost: best = q
c28, s28 = float(best.x[0]), float(abs(best.x[1]))
if "--selftest" in a: lo = hi = c28
mid = (lo + hi) / 2; e = c28 - mid
print(f"anchors {len(rr)}  c28={c28:.3f}  s28={s28:.3f}  S24 bracket ({lo},{hi}] mid {mid:.3f}  e={e:+.3f}" + (f"  c28-ref={c28-ref:+.3f}" if ref is not None else ""))
print("R1:", "recentred like an ordinary night (|e|<=0.35)" if abs(e) <= 0.35 else "|e|>0.35: one read toward 'candidate gap' (needs 2 of 3)")
print("R2:", "s28<=1.61 (no premium vs ordinary nights)" if s28 <= 1.61 else ("s28>=1.90 (premium read)" if s28 >= 1.90 else "1.61<s28<1.90 (between; no call)"))
bestn = []
for k, (yb, ya, sb, sa) in sorted(book.items()):
    p = 1 - norm.cdf((k - mid) / s28)
    if ya is not None and sa >= 100:
        C = int(min(sa, 500)); bestn.append(((p - ya - fee(ya, C) / C) * 100, "buyYES", k, ya, C))
    if yb is not None and sb >= 100:
        C = int(min(sb, 500)); bestn.append((((1 - p) - (1 - yb) - fee(1 - yb, C) / C) * 100, "buyNO", k, 1 - yb, C))
bestn.sort(reverse=True)
print("R3 best 3 single-leg nets (cents/contract, side, strike, price, C):", [(round(x[0], 2), x[1], x[2], x[3], x[4]) for x in bestn[:3]])
print("R3:", "read counts (best net >= +1.0c at size >= 100)" if bestn and bestn[0][0] >= 1.0 else "read does not count")
if "--selftest" in a: print("SELFTEST ONLY: bracket was set to the fitted centre, e=0 by construction; no result")
