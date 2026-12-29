"""P5 quant 2026-12-29 (bell C): do touch-race quotes converge on the log-martingale fair? Read-only on data/.
Run from repo root: python3 -I research/notes/code/p5_race_convergence_2026_12_29.py [staleproxy]
Pre-registered (before any number): rungs KXGOLDHIT 3500V3850 and KXSILVERHIT 40V45 (YES = lower barrier first).
F = ln(U/S)/ln(U/L), S = PREVIOUS frame's perp ref/cs (perp-clock rule). Drop: S outside [L,U]; previous perp
ts-ref_ts > 3h (when ref_ts exists); no two-sided quote; spread > 0.15. M = (yb+ya)/2. R = M-F.
Beta through the origin of dM on dF over non-overlapping h-grids (2,6,24 h); day-clustered bootstrap 90% (2000, seed 1).
staleproxy (sensitivity, NOT pre-registered): also drop frames whose previous perp ref equals the one before it."""
import sys, math, time, random
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
SENS = 'staleproxy' in sys.argv
RUNGS = {'gold': ('K:KXGOLDHIT-30DEC272359-3500V3850-YES', 'P:KXGOLDPERP', 3500., 3850.),
         'silver': ('K:KXSILVERHIT-30DEC272359-40V45-YES', 'P:KXSILVERPERP', 40., 45.)}
iso = lambda t: time.strftime('%m-%d %H:%MZ', time.gmtime(t))
fr = list(panel.frames(Path('data')))
rows = {k: [] for k in RUNGS}
for k, (mid, pid, L, U) in RUNGS.items():
    prev = prev2 = None
    for f in fr:
        m = next((x for x in f['markets'] if x['id'] == mid), None)
        p = (f.get('perps') or {}).get(pid)
        if prev is not None and m and prev.get('ref'):
            ok = True
            if prev.get('ref_ts') and f['ts'] - prev['ref_ts'] > 3 * 3600: ok = False
            if SENS and prev2 is not None and prev2.get('ref') == prev.get('ref'): ok = False
            S = prev['ref'] / (prev.get('cs') or 1.0)
            yb, ya = m.get('yb'), m.get('ya')
            if ok and L < S < U and yb and ya and ya - yb <= 0.15:
                F = math.log(U / S) / math.log(U / L); M = (yb + ya) / 2
                rows[k].append((f['ts'], S, F, M, M - F, yb, ya))
        if p: prev2, prev = prev, p
def mean(a): return sum(a) / len(a) if a else float('nan')
print('SENSITIVITY (staleproxy)' if SENS else 'AS REGISTERED')
for k, r in rows.items():
    R = [x[4] for x in r]
    sd = (sum((x - mean(R)) ** 2 for x in R) / (len(R) - 1)) ** .5
    print(f'{k}: n {len(r)} {iso(r[0][0])}..{iso(r[-1][0])} meanR {mean(R):+.4f} sdR {sd:.4f}')
def grid(r, h):
    t = r[0][0]; out = []; i = 0
    while t <= r[-1][0]:
        while i + 1 < len(r) and r[i + 1][0] <= t: i += 1
        out.append((t, r[i])); t += h * 3600
    return out
def betas(pairs):
    num = sum(a * b for a, b, d in pairs); den = sum(b * b for a, b, d in pairs)
    return num / den if den else float('nan')
def boot(pairs):
    days = sorted(set(d for a, b, d in pairs)); by = {d: [p for p in pairs if p[2] == d] for d in days}
    rnd = random.Random(1); bs = []
    for _ in range(2000):
        s = []
        for _ in days: s += by[rnd.choice(days)]
        b = betas(s)
        if b == b: bs.append(b)
    bs.sort(); return bs[int(.05 * len(bs))], bs[int(.95 * len(bs)) - 1]
print('\nbeta of dM on dF (through origin); same-frame windows excluded; day = UTC day of window end')
for h in (2, 6, 24):
    allp = []
    for k, r in rows.items():
        g = grid(r, h); pr = []
        for (t0, a), (t1, b) in zip(g, g[1:]):
            if a[0] == b[0]: continue
            pr.append((b[3] - a[3], b[2] - a[2], int(t1 // 86400)))
        allp += pr
        big = [p for p in pr if abs(p[1]) >= .03]
        lo, hi = boot(pr)
        print(f' h{h:>2} {k:6} n {len(pr):3} beta {betas(pr):+.3f} [{lo:+.3f},{hi:+.3f}]  |dF|>=.03: n {len(big)} beta {betas(big):+.3f}  sum dF^2 {sum(p[1]**2 for p in pr):.3f}')
    lo, hi = boot(allp); big = [p for p in allp if abs(p[1]) >= .03]
    print(f' h{h:>2} pooled n {len(allp)} beta {betas(allp):+.3f} [{lo:+.3f},{hi:+.3f}]  |dF|>=.03: n {len(big)} beta {betas(big):+.3f}')
print('\nepisodes |R|>=0.10 (no |R|>=.10 in previous 6h of kept frames); R at +6/+24/+72h')
for k, r in rows.items():
    last = -1e12
    for i, x in enumerate(r):
        if abs(x[4]) >= .10:
            if x[0] - last >= 6 * 3600:
                def at(h):
                    tt = x[0] + h * 3600
                    if r[-1][0] < tt: return None
                    c = [y for y in r if y[0] <= tt][-1]
                    return c[4] if tt - c[0] <= 5400 else None
                v = [at(h) for h in (6, 24, 72)]
                print(f' {k} {iso(x[0])} R0 {x[4]:+.3f} M0 {x[3]:.3f} F0 {x[2]:.3f}  R6 {v[0]}  R24 {v[1]}  R72 {v[2]}')
            last = x[0]
print('\nsilver hourly from 12-29 15:00Z')
seen = set()
for x in rows['silver']:
    if x[0] >= 1798556400 - 0:  # 12-29 15:00Z
        h = int(x[0] // 3600)
        if h in seen: continue
        seen.add(h); print(f' {iso(x[0])} S {x[1]:.3f} F {x[2]:.4f} yb {x[5]:.2f} ya {x[6]:.2f} M {x[3]:.3f} R {x[4]:+.4f}')
