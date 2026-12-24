"""RATIOMR-607 step 5: what the PAPER engine's funding rule would have credited/charged the 12 GOLD/HHGAS (z_in 1.0) trades.
Uses engine.perps.funding_instants (read-only import) for the instants inside each hold (closed-book instants included: apply_funding never
tests `open`, ops/requests/ENG-perp-funding-rule.md) and a constant per-instant premium per leg (the engine charges (mid-ref)/ref beyond 1 bp,
full amount): HH -75.5 bps (24 h tape median, ratiomr_607_hhgold_detail.out.txt) or -40.8 bps (BASISMR-304's pooled paper -122.5 bps/day / 3);
gold +4.4 bps (tape median).  A constant premium over 30 days is an ASSUMPTION (only about 5 days of bars hold mid and ref); this is a bound
on the size of the artifact, not a measurement.  Run: python3 -I research/notes/ratiomr_607_hhgold_funding.py"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
import ratiomr_605_screen as R
from engine import perps as P
cfg = json.load(open(os.path.join(R.ROOT, "config/fund.json")))
a, b = "KXGOLDPERP", "KXHHGASFUTURE"
ts, x = R.joint(a, b)
tr = R.walk(ts, x, 1.0, 48 + R.SP[a] + R.SP[b])
print("trade  n_instants  funding(bps of $1/leg) for HH premium -75.5 | -40.8   (gold +4.4)   gross  net_taker  net_taker+fund(-40.8)")
tot = {75.5: [], 40.8: []}
for e, ex, g, n, why, h in tr:
    dx = x[ex] - x[e]; pos = 1.0 if abs(g - dx * 1e4) < 1e-6 else -1.0     # +1 = long gold / short HH
    ins = P.funding_instants(float(ts[e]), float(ts[ex]), cfg["perps"])
    out = []
    for hh in (75.5, 40.8):
        # engine: position pays q*px*rate per instant, rate>0 -> longs pay. HH rate = -hh bps, gold rate = +4.4 bps. pos>0: long gold (pays +4.4), short HH (pays -(-hh)... short receives rate => pays -rate*(-1)).
        pay_gold = pos * (+4.4) * len(ins)                 # long gold pays 4.4 per instant; short gold receives
        pay_hh = (-pos) * (-hh) * len(ins)                 # long HH (pos<0) pays rate = -hh (i.e. receives hh); short HH pays +hh*... sign handled by (-pos)*rate
        out.append(-(pay_gold + pay_hh))                   # P&L = minus what the positions pay
        tot[hh].append(-(pay_gold + pay_hh))
    print("  %2d inst  fund %7.1f | %7.1f   gross %7.1f  net %7.1f  net+fund %7.1f   %s" % (len(ins), out[0], out[1], g, n, n + out[1], "long gold/short HH" if pos > 0 else "short gold/long HH"))
g = np.array([t[2] for t in tr]); nn = np.array([t[3] for t in tr])
for hh in (75.5, 40.8):
    f = np.array(tot[hh])
    print("HH premium %.1f bps/instant: mean funding %+.1f bps per trade; mean net(taker) %.1f -> %.1f; with funding cut to one third (the order of the real once-a-day rule) %.1f" % (hh, f.mean(), nn.mean(), (nn + f).mean(), (nn + f / 3).mean()))
long_hh = [i for i, t in enumerate(tr) if abs(t[2] - (x[t[1]] - x[t[0]]) * 1e4) > 1e-6]
print("long-HH trades %d of %d; the engine rule pays a long HH ~40-75 bps per instant while HH sits ~75 bps under ref." % (len(long_hh), len(tr)))
