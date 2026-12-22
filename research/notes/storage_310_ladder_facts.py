"""STORAGE-310 step 1: what the engine's AAA ladders look like (centre, sd, sensitivity, spread, depth, fee) and how noisy
the ladder centre is frame to frame.  Read-only; stdlib only.  Run from the repo root:  python3 -I research/notes/storage_310_ladder_facts.py <repo>
Frames: data/snaps/*/*.json.gz (30-min slow-tick recorder, 2026-12-19 23:36Z .. latest).
Ladder centre: least-squares normal fit of P(above K) on rung mids (rungs with both sides quoted, mid in [0.03,0.97]); sd free.
Fee: engine formula ceil(0.07*C*P*(1-P)) per 100 lots, expressed in cents per contract.
"""
import sys, json, glob, gzip, math, statistics as st, datetime as dt
root = sys.argv[1] if len(sys.argv) > 1 else '.'
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
phi = lambda z: math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
def fee_c(p, C=100):  # cents per contract on a 100-lot, taker, engine/fees.py formula: round_up_to_cent(0.07*C*P*(1-P)) dollars
    return math.ceil(0.07 * C * p * (1 - p) * 100.0 - 1e-9) / 100.0 / C * 100
def fit(rungs):
    """rungs: [(K, mid)] -> (mu, sd) by grid LS; None if fewer than 4 rungs"""
    pts = [(k, m) for k, m in rungs if 0.03 <= m <= 0.97]
    if len(pts) < 4: return None
    ks = [k for k, _ in pts]; lo, hi = min(ks), max(ks)
    best = None
    for i in range(0, 401):
        mu = lo - (hi - lo) * 0.5 + (hi - lo) * 2.0 * i / 400
        for sd in [0.002 * 1.07 ** j for j in range(0, 80)]:
            e = sum((1 - Phi((k - mu) / sd) - m) ** 2 for k, m in pts)
            if best is None or e < best[0]: best = (e, mu, sd)
    # refine
    e0, mu0, sd0 = best
    for step in (0.2, 0.05, 0.01):
        for _ in range(60):
            moved = False
            for dm, ds in ((step * sd0, 0), (-step * sd0, 0), (0, step * sd0), (0, -step * sd0)):
                mu, sd = mu0 + dm, max(sd0 + ds, 1e-4)
                e = sum((1 - Phi((k - mu) / sd) - m) ** 2 for k, m in pts)
                if e < e0 - 1e-12: e0, mu0, sd0, moved = e, mu, sd, True
            if not moved: break
    return mu0, sd0, math.sqrt(e0 / len(pts)), len(pts)
fs = sorted(glob.glob(root + '/data/snaps/*/*.json.gz'))
EV = ('KXAAAGASW-26DEC28', 'KXDIESELW-26DEC28', 'KXAAAGASD-26DEC22', 'KXDIESELD-26DEC22', 'KXAAAGASM-26DEC31', 'KXDIESELMON-26DEC31')
series = {e: [] for e in EV}
rb = []
last = None
for f in fs:
    d = json.load(gzip.open(f, 'rt'))
    ts = d['ts']; P = d['perps']
    rb.append((ts, P['P:KXRBOBFUTURE']['ref'], P['P:KXDIESELFUTURE']['ref']))
    by = {}
    for m in d['markets']:
        ev = m['event'].split(':', 1)[1]
        if ev in series: by.setdefault(ev, []).append(m)
    for ev, ms in by.items():
        rungs, sp = [], []
        for m in ms:
            if m.get('yb') is None or m.get('ya') is None or m['strike'].get('floor') is None: continue
            if m['ya'] < m['yb']: continue
            rungs.append((m['strike']['floor'], (m['yb'] + m['ya']) / 2)); sp.append((m['ya'] - m['yb'], m['strike']['floor'], m))
        r = fit(rungs)
        series[ev].append((ts, r, sp))
    last = d
print('frames', len(fs), 'first', dt.datetime.fromtimestamp(rb[0][0], dt.UTC).strftime('%m-%d %H:%MZ'), 'last', dt.datetime.fromtimestamp(rb[-1][0], dt.UTC).strftime('%m-%d %H:%MZ'))
print('\n== latest-frame ladder facts (cents; centre/sd in $ per gallon) ==')
for ev in EV:
    s = [x for x in series[ev] if x[1] is not None]
    if not s: print(ev, 'no fit frames'); continue
    ts, r, sp = s[-1]
    mu, sd, rms, n = r
    # ATM rung: mid closest to 0.5
    atm = min(sp, key=lambda t: abs((t[2]['yb'] + t[2]['ya']) / 2 - 0.5))
    m = atm[2]; mid = (m['yb'] + m['ya']) / 2
    print('%-20s frame %s fit centre %.4f sd %.2fc rms %.1fc n=%d | dP/dcentre at 0.5 = %.1fc per 1c | ATM rung K=%.4f bid %.2f ask %.2f spread %.0fc sizes bid %.0f ask %.0f | taker fee at ask %.2fc' % (
        ev, dt.datetime.fromtimestamp(ts, dt.UTC).strftime('%m-%d %H:%MZ'), mu, sd * 100, rms * 100, n, 0.3989 / (sd * 100) * 100, atm[1], m['yb'], m['ya'], atm[0] * 100, m.get('ybs') or 0, m.get('yas') or 0, fee_c(min(m['ya'], 0.99))))
    print('      all frames with a fit: %d of %d; sd of fitted sd over frames %.2fc' % (len(s), len(series[ev]), st.pstdev([x[1][1] for x in s]) * 100))
print('\n== centre noise: |delta centre| between consecutive frames of the same event, split by RBOB move (c/gal) ==')
rbd = {ts: (r, u) for ts, r, u in rb}
for ev in ('KXAAAGASW-26DEC28', 'KXDIESELW-26DEC28', 'KXAAAGASD-26DEC22', 'KXDIESELD-26DEC22'):
    s = [x for x in series[ev] if x[1] is not None]
    dc, drb, dul = [], [], []
    for a, b in zip(s, s[1:]):
        if b[0] - a[0] > 3600: continue
        dc.append((b[1][0] - a[1][0]) * 100); drb.append((rbd[b[0]][0] - rbd[a[0]][0]) * 100); dul.append((rbd[b[0]][1] - rbd[a[0]][1]) * 100)
    if len(dc) < 5: print(ev, 'too few'); continue
    quiet = [c for c, r, u in zip(dc, drb, dul) if abs(r) < 0.1 and abs(u) < 0.1]
    print('%-20s pairs %3d  sd(delta centre) all %.2fc  quiet-wholesale pairs %3d sd %.2fc | sd(delta RBOB) %.2fc sd(delta ULSD) %.2fc' % (
        ev, len(dc), st.pstdev(dc), len(quiet), st.pstdev(quiet) if len(quiet) > 2 else float('nan'), st.pstdev(drb), st.pstdev(dul)))
print('\n== wholesale move available in the engine window ==')
r0, r1 = rb[0], rb[-1]
print('RBOB ref %.4f -> %.4f (%+.2fc); ULSD ref %.4f -> %.4f (%+.2fc); max 30-min |dRBOB| %.2fc, max |dULSD| %.2fc' % (
    r0[1], r1[1], (r1[1] - r0[1]) * 100, r0[2], r1[2], (r1[2] - r0[2]) * 100,
    max(abs(b[1] - a[1]) for a, b in zip(rb, rb[1:])) * 100, max(abs(b[2] - a[2]) for a, b in zip(rb, rb[1:])) * 100))
