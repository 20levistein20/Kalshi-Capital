"""P8 MAKER-819 natgas lead: frozen forward scorer, written 2026-12-25 BEFORE any recorded natgas close was scored.
Rule (frozen, from MAKER-819 'Wrong if'): at horizon h in {1,2,4} h before an event's close, take the last recorded frame
at or before close-h. Fit the event's ladder: interior two-sided rungs (0.03<mid<0.97, yb>0, ya>0), need >=4, mid=(yb+ya)/2,
P(YES)=1-Phi((K-c)/s), least squares on mids (grid search, no scipy). Trade: buy NO at 1-yb on every YES-wing rung with
(K-c)/s >= 1.5 and mid < 0.15, size min(100, 0.5*ybs) lots (the NO ask size is the YES-bid size), taker fee ceil-cents
0.07*q*p*(1-p). Settle with the print: YES iff print > K (panel.prints). One event = one bet; verdict needs >=12 recorded
events; reopen only if losing events <=1 of 12 and net per event > 0. No parameter is tuned. Reads only panel + prints."""
import math, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import panel
DATA = Path(__file__).resolve().parents[2] / "data"
SER = "KXNATGASD"
HS = (1, 2, 4)
def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def fit(rungs):
    ks = [r["K"] for r in rungs]; mids = [r["mid"] for r in rungs]
    lo, hi = min(ks), max(ks); best = None
    c0 = None
    for i in range(121):
        c = lo - 0.5 * (hi - lo + 0.05) + i * (hi - lo + 0.05) * 2 / 120 * 0.5 + 0 if False else (lo - (hi - lo)) + i * (hi - lo) * 2 / 120
        for j in range(1, 121):
            s = 0.005 + j * (hi - lo + 0.05) * 3 / 120
            err = sum((1 - Phi((k - c) / s) - m) ** 2 for k, m in zip(ks, mids))
            if best is None or err < best[0]: best = (err, c, s)
    # refine
    err, c, s = best; step_c = (hi - lo) * 2 / 120; step_s = s * 0.1
    for _ in range(40):
        imp = False
        for dc, ds in ((step_c, 0), (-step_c, 0), (0, step_s), (0, -step_s)):
            c2, s2 = c + dc, s + ds
            if s2 <= 0: continue
            e2 = sum((1 - Phi((k - c2) / s2) - m) ** 2 for k, m in zip(ks, mids))
            if e2 < err: err, c, s, imp = e2, c2, s2, True
        if not imp: step_c *= 0.5; step_s *= 0.5
    return c, s
def fee(q, p): return math.ceil(0.07 * q * p * (1 - p) * 100 - 1e-9) / 100
def main():
    prints = panel.prints(DATA)
    frames = list(panel.frames(DATA))
    ev = {}
    for fr in frames:
        for m in fr["markets"]:
            if m.get("series") == SER:
                ev.setdefault(m["event"], []).append((fr["ts"], m))
    rows = []; out = []
    for e, lst in sorted(ev.items(), key=lambda x: x[1][0][1]["close"]):
        close = lst[0][1]["close"]
        if e not in prints: continue
        pv = prints[e]["v"]
        byts = {}
        for ts, m in lst: byts.setdefault(ts, []).append(m)
        for h in HS:
            cand = [t for t in byts if t <= close - h * 3600]
            if not cand: out.append(f"{e} h{h}: no frame"); continue
            t = max(cand)
            if close - h * 3600 - t > 1800: out.append(f"{e} h{h}: frame {(close-h*3600-t)/60:.0f} min stale, skipped"); continue
            ms = byts[t]
            rungs = []
            for m in ms:
                yb, ya = m.get("yb"), m.get("ya")
                if not yb or not ya: continue
                mid = (yb + ya) / 2
                if 0.03 < mid < 0.97 and m["strike"].get("floor") is not None:
                    rungs.append({"K": m["strike"]["floor"], "mid": mid})
            if len(rungs) < 4: out.append(f"{e} h{h}: only {len(rungs)} interior rungs"); continue
            c, s = fit(rungs)
            pnl = 0.0; n = 0; cost = 0.0
            for m in ms:
                yb, ya = m.get("yb"), m.get("ya")
                if not yb or not ya or m["strike"].get("floor") is None: continue
                K = m["strike"]["floor"]; mid = (yb + ya) / 2
                if (K - c) / s >= 1.5 and mid < 0.15:
                    q = min(100, int(0.5 * (m.get("ybs") or 0)))
                    if q < 1: continue
                    p = 1 - yb; yes = prints[e]["v"] > K
                    pay = 0.0 if yes else 1.0
                    pnl += q * (pay - p) - fee(q, p); cost += q * p; n += 1
            rows.append((e, h, n, round(c, 3), round(s, 3), round(pnl, 2), round(cost, 2)))
    print("event h n_rungs c s net_pnl cost")
    for r in rows: print(*r)
    for o in out: print("#", o)
    for h in HS:
        r = [x for x in rows if x[1] == h and x[2] > 0]
        print(f"h={h}: traded events {len(r)}, losing {sum(1 for x in r if x[5] < 0)}, net {sum(x[5] for x in r):.2f}")
    allev = {x[0] for x in rows if x[2] > 0}
    print(f"distinct recorded events with a trade: {len(allev)} (verdict needs >= 12)")
main()
