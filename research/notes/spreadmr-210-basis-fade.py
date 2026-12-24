"""SPREADMR-210 step 2: single-leg index-anchored basis fade on every perp (mid vs its reference index).
Causal: the signal at frame i uses only frame i and earlier frames (expanding mean/sd over prior OPEN frames of that perp,
>= 48 prior frames). Entry crosses the spread (long at ask, short at bid); exit at frame i+h on the opposite side;
fees 12 bps of notional per fill (config perps.fees.taker_bps; the paper broker is taker-only) => 24 bps round trip.
PRE-DECLARED PRIMARY CELL (fixed before the grid was run): z >= 2.0, h = 4 frames (2 h), pooled over the 10 non-HH perps.
All 18 grid cells (z in 1.5/2/3 x h in 2/4/8 x {mean-anchored, index-anchored}) are printed; HH is shown separately
(its persistent -49 bp level is BASISMR-303..305 territory). Clusters = UTC day of the entry frame.
Run from the repo root: python3 -I research/notes/spreadmr-210-basis-fade.py"""
import gzip, json, math, random, statistics as st, datetime, collections
P = json.load(gzip.open('research/notes/spreadmr-210-perp-panel-20261224.json.gz', 'rt'))
F = P['frames']; COL = {c: i for i, c in enumerate(P['cols'])}
FEE = 12.0; RT = 2 * FEE; MINPRIOR = 48; DT = 1800.0
tick = sorted({k for r in F for k in r['p']})
def day(ts): return datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%m-%d')
# per perp series of (frame index, ts, bid, ask, ref) for open frames with sane two-sided quotes
S = {}
for k in tick:
    rows = []
    for i, r in enumerate(F):
        q = r['p'].get(k)
        if not q or not q[COL['open']] or not q[COL['ref']] or not q[COL['bid']] or not q[COL['ask']]: continue
        b, a, ref = q[0], q[1], q[2]
        mid = (a + b) / 2
        if (a - b) / mid * 1e4 > 30: continue          # open-book filter, as the desk bots use
        rows.append((i, r['ts'], b, a, ref))
    S[k] = rows
def trades(k, zmin, h, anchored):
    rows = S[k]; out = []; hist = []; skip_until = -1
    byi = {r[0]: r for r in rows}
    for n, (i, ts, b, a, ref) in enumerate(rows):
        mid = (a + b) / 2; g = (mid - ref) / ref * 1e4
        if anchored:
            m, s = 0.0, None
        else:
            m, s = (st.mean(hist), st.pstdev(hist)) if len(hist) >= MINPRIOR else (None, None)
        hist.append(g)                                   # appended AFTER computing the signal: no look-ahead
        if i <= skip_until: continue
        if anchored:
            if abs(g) < zmin: continue                   # zmin is a threshold in bp here
            sig = g
        else:
            if m is None or s < 0.5: continue
            z = (g - m) / s
            if abs(z) < zmin: continue
            sig = z
        # exit frame: i+h with elapsed time within tolerance
        j = i + h; ex = byi.get(j)
        if ex is None or not (h * DT - 600 <= ex[1] - ts <= h * DT + 900): continue
        d = -1 if sig > 0 else 1                        # fade
        gross = d * (((ex[2] + ex[3]) / 2) / mid - 1) * 1e4
        if d > 0: net = (ex[2] / a - 1) * 1e4 - RT       # long: buy ask, sell bid
        else:     net = (b / ex[3] - 1) * 1e4 - RT       # short: sell bid, buy ask
        out.append((day(ts), gross, net, k)); skip_until = j
    return out
def boot(tr, B=4000, seed=7):
    cl = collections.defaultdict(list)
    for d, g, n, k in tr: cl[d].append(n)
    ds = list(cl); rnd = random.Random(seed); ms = []
    for _ in range(B):
        pick = [rnd.choice(ds) for _ in ds]
        tot = sum(sum(cl[d]) for d in pick); cnt = sum(len(cl[d]) for d in pick)
        if cnt: ms.append(tot / cnt)
    ms.sort()
    return ms[int(.05 * len(ms))], ms[int(.95 * len(ms)) - 1], len(ds)
def report(label, tr):
    if not tr: print(f'{label:46s} n 0'); return
    g = st.mean(t[1] for t in tr); n = st.mean(t[2] for t in tr)
    lo, hi, nd = boot(tr)
    print(f'{label:46s} n {len(tr):3d} days {nd}  gross@mid {g:+7.1f}  net {n:+7.1f} bp  90% day-boot [{lo:+7.1f},{hi:+7.1f}]  win {sum(t[2] > 0 for t in tr)/len(tr):.2f}')
nonhh = [k for k in tick if k != 'KXHHGASFUTURE']
print('frames', len(F), 'wall = 2 x 12 bp fees + quoted spread (entered and left through the quotes); funding NOT included')
print('open-book frames per perp:', {k[2:] if False else k: len(S[k]) for k in tick})
print('\n=== PRIMARY (pre-declared): causal z>=2.0, h=4 (2h), 10 non-HH perps pooled')
prim = [t for k in nonhh for t in trades(k, 2.0, 4, False)]
report('PRIMARY mean-anchored z2 h4 nonHH', prim)
print('\n=== grid, pooled non-HH (mean-anchored z; index-anchored threshold bp)')
for anch, zs in ((False, (1.5, 2.0, 3.0)), (True, (10.0, 15.0, 25.0))):
    for z in zs:
        for h in (2, 4, 8):
            tr = [t for k in nonhh for t in trades(k, z, h, anch)]
            report(f'{"index-anch" if anch else "mean-anch"} thr {z:g} h{h}', tr)
print('\n=== per perp, primary cell')
for k in tick:
    report(k, trades(k, 2.0, 4, False))
print('\n=== HH only (sensitivity; level -49 bp is BASISMR-303..305)')
for h in (2, 4, 8): report(f'HH mean-anch z2 h{h}', trades('KXHHGASFUTURE', 2.0, h, False))
# ceiling: how often does the deviation from the causal mean even exceed the wall at mid?
print('\n=== ceiling: share of open frames whose |gap - prior mean| exceeds 24 bp + quoted spread (could pay even with a perfect exit at the ref)')
for k in tick:
    rows = S[k]; hist = []; hit = 0; tot = 0
    for (i, ts, b, a, ref) in rows:
        mid = (a + b) / 2; g = (mid - ref) / ref * 1e4; sp = (a - b) / mid * 1e4
        if len(hist) >= MINPRIOR:
            tot += 1; hit += abs(g - st.mean(hist)) > RT + sp
        hist.append(g)
    print(f'{k:16s} frames {tot:3d}  exceed {hit:3d}  ({hit/max(tot,1):.1%})')
