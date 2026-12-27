"""P6 quant 2026-12-27: how much of the 6 h NO-on-upper-tail cell (cell.py KXGOLDD,KXSILVERD 10-25c NO, 5.5-6.5 h) can the
sample's downtrend explain?  Analytic bound, no outcome is re-scored.
For each metal: mean log return per calendar hour over its perp-candle span (engine.panel.perp_candles), the sd of 6 h
log returns, the rung z implied by the cell's mean YES mid under a normal with that sd, and the shift in P(YES) that the
mean 6 h drift alone produces:  dP = phi(z) * (-mu6) / sd6   (buying NO gains dP less nothing else)."""
import math, statistics, sys
sys.path.insert(0, ".")
from engine import panel
cand = panel.perp_candles("data")
cells = {"GOLD": ("KXGOLDPERP", 0.169), "SILVER": ("KXSILVERPERP", 0.164)}   # cell mean YES mid from cell.py
def phi(z): return math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
def Phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
def invPhi(p):
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        (lo, hi) = (mid, hi) if Phi(mid) < p else (lo, mid)
    return (lo + hi) / 2
for name, (tk, mid) in cells.items():
    rows = sorted(cand[tk]) if tk in cand else sorted(cand[tk.replace("PERP", "")])
    ts = [r[0] for r in rows]; c = [r[4] for r in rows]
    # 6 h log returns on a calendar grid: candle ends exactly 6 h apart, both present
    idx = {t: v for t, v in zip(ts, c)}
    r6 = [math.log(idx[t] / idx[t - 6 * 3600]) for t in ts if (t - 6 * 3600) in idx]
    mu6, sd6 = statistics.fmean(r6), statistics.pstdev(r6)
    span_h = (ts[-1] - ts[0]) / 3600
    mu_h = math.log(c[-1] / c[0]) / span_h
    z = invPhi(1 - mid)
    d_cell = phi(z) * (-mu6) / sd6
    d_trend = phi(z) * (-6 * mu_h) / sd6
    print(f"{name}: n6={len(r6)} span={span_h/24:.0f}d total={math.log(c[-1]/c[0])*100:+.1f}% mean6h={mu6*100:+.3f}% (trend {6*mu_h*100:+.3f}%) sd6h={sd6*100:.3f}% "
          f"rung z={z:.2f} -> P(YES) shift from the drift {d_cell*100:.2f}c (trend-only {d_trend*100:.2f}c) per contract")
