"""RATIOMR-607 step 7: the paper engine's funding line on a dollar-neutral pair hold, from the engine's own functions (read-only import).
Source rows: data/meta/perp_bars.json [ts, mid, ref, spread, open] (30-min, since 2026-12-19 23:30Z).  A leg's quote is rebuilt as bid/ask = mid -/+ spread/2
(spread there is in price units; the bar stores its own ratio field, verified below) with ref; rate = engine.perps.funding_rate (full (mid-ref)/ref beyond the
1 bp deadband, 2% cap), instants = engine.perps.funding_instants (0/8/16 ET = 05/13/21Z in EST).  For each pair, a long-A/short-B (and the reverse) hold of
H hours starting at every bar: funding P&L in bps of $1/leg = -(rate_A - rate_B) summed over instants in the hold; reported separately for instants where either
leg's bar was open and closed (the engine charges both).  This is a size-of-effect measurement over about 5 days, not a model.
Run: python3 -I research/notes/ratiomr_607_funding.py"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
from engine import perps as P
cfg = json.load(open(os.path.join(ROOT, "config/fund.json"))); pc = cfg["perps"]
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
def rows(t): return {int(r[0]): r for r in bars[t]}
print("bars rows per leg:", {t.replace("KX", ""): len(v) for t, v in bars.items()}, "first", min(int(v[0][0]) for v in bars.values()), "last", max(int(v[-1][0]) for v in bars.values()))
def rate_at(t, inst):
    R = rows(t); k = min(R, key=lambda s: abs(s - inst))
    if abs(k - inst) > 1800: return None, None
    r = R[k]; mid, ref, sp, op = r[1], r[2], r[3], r[4]
    h = sp / 2 if sp < 0.5 * mid else 0
    qt = {"bid": mid - h, "ask": mid + h, "ref": ref}
    return P.funding_rate(qt, pc) * 1e4, op          # bps
pairs = [("KXGOLDPERP", "KXSILVERPERP"), ("KXCOPPERPERP", "KXGOLDPERP"), ("KXALUMINUMPERP", "KXCOPPERPERP"), ("KXPLATINUMPERP", "KXPALLADIUMPERP"), ("KXBRENTFUTURE", "KXWTIFUTURE"), ("KXGOLDPERP", "KXHHGASFUTURE")]
t0 = min(int(v[0][0]) for v in bars.values()); t1 = max(int(v[-1][0]) for v in bars.values())
inst = P.funding_instants(float(t0), float(t1), pc)
print("funding instants in the bar window: %d" % len(inst))
print("\\nper-leg engine rate (bps of notional per instant), all instants: median / mean / min / max / share nonzero ; open-bar instants only: mean")
LR = {}
for t in sorted({x for p in pairs for x in p}):
    v = [rate_at(t, s) for s in inst]; v = [x for x in v if x[0] is not None]
    r = np.array([x[0] for x in v]); o = np.array([x[1] for x in v])
    LR[t] = {s: rate_at(t, s) for s in inst}
    print("  %-16s n %2d  median %7.1f  mean %7.1f  min %8.1f  max %8.1f  nonzero %.2f | open-only mean %7.1f (n %d)" % (t.replace("KX", ""), len(r), np.median(r), r.mean(), r.min(), r.max(), (r != 0).mean(), r[o == 1].mean() if (o == 1).any() else float("nan"), (o == 1).sum()))
print("\\npair holds: funding P&L bps of $1/leg for a long-A/short-B hold of H hours from every instant-aligned start (start = each bar), engine rule")
for a, b in pairs:
    for H in (12, 24, 48):
        vals = []; vals_open = []
        for s in sorted(rows(a)):
            if s + H * 3600 > t1: break
            ins = [i for i in inst if s < i <= s + H * 3600]
            tot = 0.0; ok = True; allopen = True
            for i in ins:
                ra, oa = LR[a][i]; rb, ob = LR[b][i]
                if ra is None or rb is None: ok = False; break
                tot += -(ra - rb)
                allopen = allopen and bool(oa) and bool(ob)
            if ok:
                vals.append(tot)
                if allopen: vals_open.append(tot)
        v = np.array(vals); vo = np.array(vals_open)
        print("  %-9s/%-9s H %2dh: n %3d  mean %7.1f  mean|.| %6.1f  p90|.| %6.1f  max|.| %6.1f | all-instants-open holds n %3d mean|.| %6.1f max|.| %6.1f" % (
            a[2:8], b[2:8], H, len(v), v.mean(), np.abs(v).mean(), np.percentile(np.abs(v), 90), np.abs(v).max(), len(vo), np.abs(vo).mean() if len(vo) else float("nan"), np.abs(vo).max() if len(vo) else float("nan")))
