"""P2 Brent-WTI reversion harness (2026-12-26, quant bell C). Frozen from p2-maker-wall-2026-12-25.prereg.txt: same signal
(168-bar trailing z, >=72... here >=168 bars), same spike/weekend drops, same k x h grid, same decision cell (k=2,h=8).
CHANGE vs 12-25: reads the permanent archive (engine.panel.perp_candles) instead of the 30-day cache, so Brent from 11-16.
Run from repo root: python3 -I research/notes/p2_spread_wall_harness_2026_12_26.py   (prints; deterministic; no network)
Leak-free signal (bars <= t only); outcome = s[t+h]-s[t] sign-adjusted. Spike MAD is full-sample (as 12-25), drops only."""
import sys, math, statistics as st, collections, random
sys.path.insert(0, '.')
from engine import panel
cd = panel.perp_candles('data')
b = {int(r[0]): r[4] for r in cd['KXBRENTFUTURE']}; w = {int(r[0]): r[4] for r in cd['KXWTIFUTURE']}
ts = sorted(set(b) & set(w)); s = [1e4*math.log(b[t]/w[t]) for t in ts]
gap = [i > 0 and (ts[i]-ts[i-1]) >= 24*3600 for i in range(len(ts))]
ds = [None]+[s[i]-s[i-1] for i in range(1, len(s))]
vals = [x for i, x in enumerate(ds) if x is not None and not gap[i]]
med = st.median(vals); mad = st.median(abs(x-med) for x in vals)
spike = [x is not None and not gap[i] and abs(x-med) > 6*mad for i, x in enumerate(ds)]
bad = [False]*len(ts)
for i, sp in enumerate(spike):
    if sp:
        for j in range(i, min(i+4, len(ts))): bad[j] = True
for i, g in enumerate(gap):
    if g:
        for j in range(max(0, i-3), min(i+3, len(ts))): bad[j] = True
idx = {t: i for i, t in enumerate(ts)}
def run(k, h, lo=167, clean=False):
    rows = []
    for i in range(lo, len(ts)):
        if bad[i]: continue
        win = [s[q] for q in range(i-167, i+1) if not (clean and spike[q])]
        if len(win) < 120: continue
        m = sum(win)/len(win); sd = st.stdev(win); dev = s[i]-m
        if abs(dev) < k*sd: continue
        j = idx.get(ts[i]+h*3600)
        if j is None or any(gap[i+1:j+1]): continue
        rows.append((ts[i], -math.copysign(1, dev)*(s[j]-s[i])))
    return rows
def clus(rows):
    g = collections.defaultdict(list)
    for t, c in rows: g[t//86400].append(c)
    n = len(rows); mu = sum(c for _, c in rows)/n
    G = len(g)
    se = math.sqrt(sum(sum(x-mu for x in v)**2 for v in g.values()) * (G/(G-1) if G > 1 else 1))/n  # CR1 small-sample factor (audit fix)
    return n, G, mu, se, g
if __name__ == '__main__':
    import datetime as dt
    f = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%m-%d')
    print(f"joint bars {len(ts)} {f(ts[0])}..{f(ts[-1])}; MAD {mad:.2f} thr {6*mad:.1f} bp; spikes {sum(spike)}; weekend gaps {sum(gap)}")
    mid = (ts[167]+ts[-1])/2
    for k in (1, 1.5, 2):
        for h in (4, 8, 24):
            r = run(k, h)
            if not r: print(k, h, 'none'); continue
            n, nc, mu, se, g = clus(r)
            h1 = [c for t, c in r if t < mid]; h2 = [c for t, c in r if t >= mid]
            ff = lambda x: f"{sum(x)/len(x):.1f}({len(x)})" if x else "-"
            print(f"k={k} h={h:2d} n={n:3d} days={nc:2d} c={mu:6.1f} se={se:5.1f} lo80={mu-1.28*se:6.1f} h1={ff(h1)} h2={ff(h2)}")
    print("\nCLEAN-WINDOW GRID (spike bars excluded from the trailing mean/sd; audit fix; SE has G/(G-1)):")
    for k in (1, 1.5, 2):
        for h in (4, 8, 24):
            r = run(k, h, clean=True)
            if not r: print(k, h, 'none'); continue
            n, nc, mu, se, g = clus(r)
            print(f"k={k} h={h:2d} n={n:3d} days={nc:2d} c={mu:6.1f} se={se:5.1f} lo80={mu-1.28*se:6.1f}")
    # decision cell k=2,h=8 + power: how large must the TRUE mean be for lo80>=30 to be reachable at 8 and 12 clusters?
    r = run(2, 8); n, nc, mu, se, g = clus(r)
    dayc = [(sum(v)/len(v), len(v)) for v in g.values()]
    print(f"\nDECISION CELL k=2 h=8: n={n} clusters={nc} mean={mu:.1f} se={se:.1f} lo80={mu-1.28*se:.1f}  (rule: lo80>=30, >=8 clusters, both halves>0)")
    random.seed(1)
    keys = list(g)
    for C in (8, 12, 20):
        hits = 0; N = 4000; means = []
        for _ in range(N):
            samp = [random.choice(keys) for _ in range(C)]
            obs = [x for kk in samp for x in g[kk]]
            m = sum(obs)/len(obs)
            sese = math.sqrt(sum(sum(x-m for x in g[kk])**2 for kk in samp))/len(obs)
            means.append(m)
            if m-1.28*sese >= 30: hits += 1
        print(f"  cluster bootstrap of the observed day-clusters, C={C}: P(lo80>=30 bp) = {hits/N:.3f}; mean of means {sum(means)/N:.1f}")
    print("  taker wall 48 bp + spreads; maker-in/taker-out 34 bp; maker both ways 20 bp (12-25 prereg)")
