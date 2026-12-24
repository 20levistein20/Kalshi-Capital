"""RATIOMR-607 step 4: the one observed gate pass (GOLD/HHGAS, z_in 1.0) decomposed by leg and by side (candle closes, same trades as
ratiomr_607_familywise.out.txt).  Is it a ratio view or a single-leg HH fade?  Also: HH's own median spread and the share of the 24 h tape
where its book is wider than the 6.2 bps median; neighbouring z_in cells.  Run: python3 -I research/notes/ratiomr_607_hhgold_detail.py"""
import os, sys, datetime
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ratiomr_605_screen as R
a, b = "KXGOLDPERP", "KXHHGASFUTURE"
ts, x = R.joint(a, b)
ga = np.array([R.CL[a][int(t)] for t in ts]); hb = np.array([R.CL[b][int(t)] for t in ts])
cost = 48 + R.SP[a] + R.SP[b]
for z in (1.0, 1.5, 2.0):
    tr = R.walk(ts, x, z, cost)
    print("\nGOLD/HHGAS z_in %.1f: n %d" % (z, len(tr)))
    legG = []; legH = []; sides = []
    for e, ex, g, n, why, h in tr:
        pos = -1 if (x[e] - 0) is None else None
    # re-derive side: position = -1 (short ratio) if the entry signal z>0; the ratio fell/rose from entry: gross = pos*(x_exit-x_entry)
    for e, ex, g, n, why, h in tr:
        dx = x[ex] - x[e]
        pos = 1.0 if abs(g - dx * 1e4) < 1e-6 else -1.0         # +1 long ratio (long gold, short HH)
        lg = pos * np.log(ga[ex] / ga[e]) * 1e4              # gold leg contribution
        lh = -pos * np.log(hb[ex] / hb[e]) * 1e4             # HH leg contribution
        legG.append(lg); legH.append(lh); sides.append(pos)
        if z == 1.0:
            print("  %s -> %s side %s  gross %7.1f = gold %7.1f + HH %7.1f  (%s, %.0fh)" % (
                datetime.datetime.fromtimestamp(ts[e], datetime.UTC).strftime("%m-%d %H:%M"), datetime.datetime.fromtimestamp(ts[ex], datetime.UTC).strftime("%m-%d %H:%M"),
                "long gold/short HH" if pos > 0 else "short gold/long HH", g, lg, lh, why, h))
    if tr:
        g = np.array([t[2] for t in tr])
        print("  mean gross %.1f ; gold-leg mean %.1f ; HH-leg mean %.1f ; long-HH (short ratio) trades %d mean %.1f ; short-HH trades %d mean %.1f" % (
            g.mean(), np.mean(legG), np.mean(legH), sum(1 for s in sides if s < 0), np.mean([gg for gg, s in zip(g, sides) if s < 0]) if any(s < 0 for s in sides) else float("nan"),
            sum(1 for s in sides if s > 0), np.mean([gg for gg, s in zip(g, sides) if s > 0]) if any(s > 0 for s in sides) else float("nan")))
print("\nstep sd (bps/h) of the ratio: %.1f ; HH leg alone %.1f ; gold leg alone %.1f" % (np.diff(x).std() * 1e4, np.diff(np.log(hb)).std() * 1e4, np.diff(np.log(ga)).std() * 1e4))
# the HH book on the 24 h tape
import json
tape = json.load(open(os.path.join(R.ROOT, "data/meta/perp_tape.json")))
for t in (b, a):
    v = np.array([(r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 for r in tape[t] if r[1] and r[2] and r[2] < 1e6 and r[2] > r[1]])
    bas = np.array([((r[1] + r[2]) / 2 - r[4]) / r[4] * 1e4 for r in tape[t] if r[1] and r[2] and r[4] and r[2] < 1e6])
    print("%s 24h tape: n %d, spread bps median %.1f p90 %.1f max %.0f ; mid-ref bps median %.1f p10 %.1f p90 %.1f" % (t, len(v), np.median(v), np.percentile(v, 90), v.max(), np.median(bas), np.percentile(bas, 10), np.percentile(bas, 90)))
