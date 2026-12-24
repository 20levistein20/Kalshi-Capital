"""P8-835: run the measurement pre-registered in research/ideas/OVERREACT-835.md (volume-conditioned overreaction on the commodity ladders).
Read-only on data/snaps.  Run from the repo root: python3 -I -W ignore research/notes/p8-835-overreact-shadow.py
What the idea pre-registers (copied, not re-chosen):
 * C1: stratum dV>=50 contracts, rung residual move |R|>=3c, mid REVERSION >= 3c with 90% cluster-bootstrap lower bound > 1.5c on >= 25 clusters.
 * C2: perp follows a volume-confirmed ladder move by >= 12 bps over the next frame.
 * Kill part 1 (shadow re-run, NO orders, frames from 2026-12-24 forward, first-run section of overreact-834-zero-volume-dislocation.py, any day after 2027-01-12):
   kill if with >= 60 clusters the touch markout M1b has 90% lower bound < +0.5c or point < +0.8c, or the dV>0 stratum is within 0.3c of dV=0 on shrink
   and the dV=0 touch markout is not above it.  Below 60 clusters the rule cannot be evaluated -> INCONCLUSIVE.
 * Cluster = (event, UTC day).  Events are per series (the event ticker carries the series), so twins are not pooled.
 Look-ahead: the trigger is computed from frames t-1 and t only; t+1 is used only as the outcome.
Variants (max 3, all printed): V1 = pre-registered parameters (trigger 3c, dV cuts 0/50, every frame of the triple at or after 2026-12-24 00:00Z);
 V2 = trigger 2c (everything else as V1); V3 = V1 but only the trigger frame t must be >= 2026-12-24 (the baseline frame t-1 may be the last 12-23 frame).
Also printed, NOT a variant and NOT the verdict: (a) a reproduction of the idea's in-sample numbers on frames <= 2026-12-23 (proves this implementation matches the idea's scripts),
 (b) the pre-registered parameters on ALL frames (in-sample 189 + new).
Fees: event contracts taker 0.07*p*(1-p) per contract (exact, unrounded; 'ceil' column = ceil to the cent per single contract, the idea's convention), maker 0.
"""
import gzip, json, glob, math, random, collections, datetime
from statistics import NormalDist
N = NormalDist()
CUT = datetime.datetime(2026, 12, 24, tzinfo=datetime.timezone.utc).timestamp()
PERPMAP = {'KXGOLD': 'P:KXGOLDPERP', 'KXSILVER': 'P:KXSILVERPERP', 'KXCOPPER': 'P:KXCOPPERPERP', 'KXBRENT': 'P:KXBRENTFUTURE',
           'KXWTI': 'P:KXWTIFUTURE', 'KXNATGAS': 'P:KXHHGASFUTURE'}
def pm(s):
    for k, v in PERPMAP.items():
        if s.startswith(k): return v
def cl(p): return min(max(p, 1e-4), 1 - 1e-4)
def fee_exact(p): return 0.07 * p * (1 - p)
def fee_ceil(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100   # 1 contract, rounded up to the cent
def day(t): return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%m-%d')

frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if not d.get('ok', True): continue
    ev = collections.defaultdict(list)
    for m in d['markets']:
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None or pm(m['series']) is None or not (m['ya'] > m['yb'] > 0): continue
        ev[m['event']].append(dict(id=m['id'], k=st['floor'], b=m['yb'], a=m['ya'], mid=(m['yb'] + m['ya']) / 2, vol=m.get('vol') or 0,
                                   pk=pm(m['series']), series=m['series'], close=m.get('close')))
    for e in ev: ev[e].sort(key=lambda r: r['k'])
    S = {k: v['ref'] for k, v in d['perps'].items() if v.get('open', 1) and v.get('ref')}
    frames.append((d['ts'], ev, S))
print('frames %d  %s .. %s ; frames >= 2026-12-24 00:00Z: %d' % (len(frames), datetime.datetime.fromtimestamp(frames[0][0], datetime.timezone.utc).strftime('%F %H:%MZ'),
      datetime.datetime.fromtimestamp(frames[-1][0], datetime.timezone.utc).strftime('%F %H:%MZ'), sum(1 for f in frames if f[0] >= CUT)))

def loo(rs):
    ks = sorted(set(r['k'] for r in rs)); gaps = [b - a for a, b in zip(ks, ks[1:])]
    if not gaps: return {}
    st = min(gaps); out = {}
    for i in range(1, len(rs) - 1):
        lo, hi, r = rs[i - 1], rs[i + 1], rs[i]
        if hi['k'] - r['k'] > 3.01 * st or r['k'] - lo['k'] > 3.01 * st: continue
        if (lo['a'] - lo['b']) > 0.04 or (hi['a'] - hi['b']) > 0.04: continue
        z1, z2 = N.inv_cdf(cl(lo['mid'])), N.inv_cdf(cl(hi['mid'])); w = (r['k'] - lo['k']) / (hi['k'] - lo['k'])
        out[r['id']] = (r, N.cdf(z1 + w * (z2 - z1)), i)
    return out

def collect(mode, thr, tmin, tmax=None):
    """returns (shape_rows, vol_rows, perp_rows, ntriples). mode irrelevant; tmin = min ts of frame t0 (V1) or t1 (V3) handled by caller via tmin_on."""
    shape, volr, perp = [], [], collections.defaultdict(list)
    ntr = 0
    for (t0, e0, S0), (t1, e1, S1), (t2, e2, S2) in zip(frames, frames[1:], frames[2:]):
        if not (20 <= (t1 - t0) / 60 <= 45 and 20 <= (t2 - t1) / 60 <= 45): continue
        first = t0 if mode == 'all3' else t1
        if first < tmin or (tmax is not None and t2 >= tmax): continue
        ntr += 1
        for e, rs in e0.items():
            if e not in e1 or e not in e2: continue
            L0, L1, L2 = loo(rs), loo(e1[e]), loo(e2[e])
            byk1 = {r['k']: r for r in e1[e]}; byk2 = {r['k']: r for r in e2[e]}
            for rid, (r0, f0, i0) in L0.items():
                # ---- shape residual (zero-volume dislocation script) ----
                if rid in L1 and rid in L2:
                    r1, f1, _ = L1[rid]; r2, f2, _ = L2[rid]
                    if max(r0['a'] - r0['b'], r1['a'] - r1['b'], r2['a'] - r2['b']) <= 0.03 + 1e-9 and 0.05 <= r1['mid'] <= 0.95:
                        x0, x1, x2 = r0['mid'] - f0, r1['mid'] - f1, r2['mid'] - f2; jump = x1 - x0
                        if abs(jump) >= thr:
                            buy = jump < 0
                            M1b = (r2['b'] - r1['b']) if buy else (r1['a'] - r2['a'])
                            M1 = (r2['mid'] - r1['b']) if buy else (r1['a'] - r2['mid'])
                            exitp = r2['b'] if buy else 1 - r2['a']        # price of the instrument sold at the next frame's touch
                            shape.append(dict(e=e, day=day(t1), dV=r1['vol'] - r0['vol'], dV2=r2['vol'] - r1['vol'], shrink=-math.copysign(1, jump) * (x2 - x1),
                                              M1=M1, M1b=M1b, M1b_net=M1b - fee_exact(exitp), hs=(r1['a'] - r1['b']) / 2, series=r1['series'], id=rid, jump=jump))
            # ---- volume reversal on the perp-explained residual (C1) and perp follow (C2) ----
            ks = [r['k'] for r in rs]; rs0 = {r['k']: r for r in rs}
            for i in range(1, len(rs) - 1):
                r0 = rs[i]; k = r0['k']; r1 = byk1.get(k); r2 = byk2.get(k)
                if not r1 or not r2: continue
                if max(r0['a'] - r0['b'], r1['a'] - r1['b'], r2['a'] - r2['b']) > 0.03 + 1e-9 or not (0.05 <= r1['mid'] <= 0.95): continue
                lo, hi = rs[i - 1], rs[i + 1]
                if (lo['a'] - lo['b']) > 0.04 or (hi['a'] - hi['b']) > 0.04: continue
                pk = r0['pk']
                if S0.get(pk) is None or S1.get(pk) is None: continue
                slope = (hi['mid'] - lo['mid']) / (hi['k'] - lo['k'])
                R = (r1['mid'] - r0['mid']) - (-slope * (S1[pk] - S0[pk]))
                if abs(R) < thr: continue
                dV = r1['vol'] - r0['vol']
                Q = -math.copysign(1, R) * (r2['mid'] - r1['mid'])
                if R > 0: gross = r1['b'] - r2['a']; pin, pout = r1['b'], r2['a']
                else:     gross = r2['b'] - r1['a']; pin, pout = r1['a'], r2['b']
                volr.append(dict(e=e, day=day(t1), dV=dV, Q=Q, net=gross - fee_exact(pin) - fee_exact(pout), net_c=gross - fee_ceil(pin) - fee_ceil(pout),
                                 hs=(r1['a'] - r1['b']) / 2, R=R))
                if slope < 0 and S2.get(pk) is not None:
                    perp[(e, t1)].append((math.copysign(1, R) * 1e4 * math.log(S2[pk] / S1[pk]), dV))
    prow = [dict(e=e, day=day(t), y=sum(v[0] for v in vs) / len(vs), dV=max(v[1] for v in vs)) for (e, t), vs in perp.items()]
    return shape, volr, prow, ntr

def boot(rs, fld, seed=7, B=4000):
    c = collections.defaultdict(list)
    for r in rs: c[(r['e'], r['day'])].append(r[fld])
    keys = list(c); rnd = random.Random(seed); bs = []
    for _ in range(B):
        v = [x for kk in (rnd.choice(keys) for _ in keys) for x in c[kk]]; bs.append(sum(v) / len(v))
    bs.sort(); return bs[int(.05 * B)], bs[int(.95 * B) - 1], len(keys)
def rep(nm, rs, fld, scale=100, unit='c', extra=None):
    if not rs: print('  %-46s n=0' % nm); return None
    lo, hi, nc = boot(rs, fld); m = scale * sum(r[fld] for r in rs) / len(rs)
    s = '  %-46s n %4d cl %3d | %s %+.2f%s 90%% [%+.2f,%+.2f]' % (nm, len(rs), nc, fld, m, unit, scale * lo, scale * hi)
    if extra: s += ' | ' + extra(rs)
    print(s); return (len(rs), nc, m, scale * lo, scale * hi)

def run(label, mode, thr, tmin, tmax=None, verdict=True):
    shape, volr, prow, ntr = collect(mode, thr, tmin, tmax)
    print('\n=== %s | trigger %.0fc | triples scored %d | shape triggers %d | C1 triggers %d | perp event-frames %d ===' % (label, 100 * thr, ntr, len(shape), len(volr), len(prow)))
    print(' -- kill part 1: zero-volume dislocation cell (idea: touch markout M1b, dV=0 vs dV>0)')
    Z = [r for r in shape if r['dV'] <= 0]; V = [r for r in shape if r['dV'] > 0]
    z_sh = rep('dV==0 shrink (mid)', Z, 'shrink'); v_sh = rep('dV>0  shrink (mid)', V, 'shrink')
    z_m = rep('dV==0 M1b touch markout (maker, fee 0)', Z, 'M1b', extra=lambda rs: 'mean half-spread %.2fc' % (100 * sum(r['hs'] for r in rs) / len(rs)))
    rep('dV==0 M1b less taker exit fee (0.07p(1-p))', Z, 'M1b_net')
    rep('dV==0 M1 mid markout', Z, 'M1'); rep('dV>0  M1b touch markout', V, 'M1b')
    if Z: print('   distinct rungs %d, events %d, series %d, UTC days %d' % (len(set(r['id'] for r in Z)), len(set(r['e'] for r in Z)), len(set(r['series'] for r in Z)), len(set(r['day'] for r in Z))))
    nclZ = len(set((r['e'], r['day']) for r in Z))
    if verdict:
        if nclZ < 60: print('   VERDICT (kill part 1): INCONCLUSIVE - %d dV=0 clusters < 60 required (and the idea dates the re-run to after 2027-01-12)' % nclZ)
        else:
            kill = (z_m[3] < 0.5 or z_m[2] < 0.8)
            print('   VERDICT (kill part 1): %s' % ('KILL' if kill else 'PASS (releases next step only)'))
    print(' -- C1: volume-conditioned reversion of the perp-residual move (idea strata dV==0 | 0<dV<50 | dV>=50)')
    ex = lambda rs: 'taker net %+.2fc (ceil-fee %+.2fc) | half-spread %.2fc | share reverting %.0f%%' % (100 * sum(r['net'] for r in rs) / len(rs), 100 * sum(r['net_c'] for r in rs) / len(rs), 100 * sum(r['hs'] for r in rs) / len(rs), 100 * sum(1 for r in rs if r['Q'] > 0) / len(rs))
    rep('ALL', volr, 'Q', extra=ex); rep('dV==0', [r for r in volr if r['dV'] <= 0], 'Q', extra=ex); rep('0<dV<50', [r for r in volr if 0 < r['dV'] < 50], 'Q', extra=ex)
    hv = [r for r in volr if r['dV'] >= 50]; c1 = rep('dV>=50  (C1 stratum)', hv, 'Q', extra=ex)
    nch = len(set((r['e'], r['day']) for r in hv))
    if verdict:
        if nch < 25: print('   C1 verdict: INCONCLUSIVE - %d clusters in the dV>=50 stratum < 25 required (claim needs reversion >= 3c with LB > 1.5c)' % nch)
        else: print('   C1 verdict: %s' % ('TRUE' if (c1[2] >= 3 and c1[3] > 1.5) else 'FALSE'))
    print(' -- C2: perp follows the ladder move (bps over next frame; claim needs >= 12 bps)')
    rep('ALL', prow, 'y', 1, ' bps'); c2 = rep('dV>=50', [r for r in prow if r['dV'] >= 50], 'y', 1, ' bps')
    if verdict:
        nc2 = len(set((r['e'], r['day']) for r in prow if r['dV'] >= 50))
        print('   C2 verdict: %s' % ('INCONCLUSIVE - %d clusters in dV>=50' % nc2 if nc2 < 25 else ('TRUE' if c2[3] >= 12 else 'FALSE')))
    return shape, volr, prow

# (a) reproduction on the idea's in-sample frames (not a variant, not the verdict)
run('REPRODUCTION in-sample frames <= 2026-12-23 (idea reports: shape dV==0 shrink +1.86c n117 cl34; M1b +1.15c; C1 dV>=50 -1.02c n742 cl41; C2 ALL +1.28 bps)', 'all3', 0.03, 0, CUT, verdict=False)
# the three registered variants on frames from 2026-12-24
run('V1 PRE-REGISTERED (all three frames >= 12-24 00:00Z)', 'all3', 0.03, CUT)
run('V2 trigger 2c (all three frames >= 12-24)', 'all3', 0.02, CUT)
run('V3 trigger frame >= 12-24, baseline frame may be 12-23 23:54Z', 'trig', 0.03, CUT)
# (b) everything, in-sample + new, pre-registered parameters, descriptive only
run('ALL frames, pre-registered parameters (in-sample + new; descriptive, not the verdict)', 'all3', 0.03, 0, verdict=False)
