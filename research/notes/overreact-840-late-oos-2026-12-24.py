"""OVERREACT-840: out-of-sample replication of OVERREACT-819's late-zone (last 150 min) pass-through / fade signature
on the daily ladders of 12-22 and 12-23 (12-21 is 819's own day and is shown only as the reference column).

stdlib only, read-only on data/, deterministic (seeded). Run: python3 -I research/notes/overreact-840-late-oos-2026-12-24.py
Optional: --days=26DEC22,26DEC23 (default) ; any later normal day can be appended for the forward re-run, never 26DEC24 or 26DEC31
(early-close days are excluded by the pre-declared rule below).

PRE-DECLARED BEFORE ANY 12-22 / 12-23 LATE-ZONE NUMBER WAS READ (the estimator is 819's, copied unchanged; only the day list and
the null's frame clock / strike grid, which are taken from each day's own frames, differ):
  R1  late-zone beta of EACH test day is above the 95th percentile of its own 300-draw null (a correctly priced driftless
      lognormal ladder on that day's own frame clock and strike grid, 1c quotes);
  R2  pooled test-day late corr(excess, next excess) <= -0.20;
  R3  pooled test-day late fade (E0 = 2c, entry at the touch of the frame after the excess, exit at the next frame's touch,
      entry taker fee, no exit fee) has cluster mean >= +1.0c AND day-level (cluster bootstrap) 90% lower bound > 0 AND
      leave-gold-out cluster mean >= +1.0c.
  Verdict: all of R1-R3 -> REPLICATES (status stays open for 819's 12-day re-open rule); otherwise -> DOES NOT REPLICATE (rejected).
"""
import gzip, glob, json, math, os, sys, datetime, random, statistics, collections, re
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def fee_c(p, C=100):
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C
SER = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE',
       'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
SIG = {'KXGOLDD': 0.20, 'KXSILVERD': 0.38, 'KXWTI': 0.32, 'KXBRENTD': 0.30, 'KXCOPPERD': 0.24, 'KXNATGASD': 0.55}  # 819's null vols
REF_DAY = '26DEC21'
days = ['26DEC22', '26DEC23']
for a in sys.argv[1:]:
    if a.startswith('--days='): days = a.split('=', 1)[1].split(',')
for d in days:
    assert d not in ('26DEC24', '26DEC31', '26DEC25'), 'early-close / closed days are excluded by the pre-declared rule'
NSIM = 300

SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
print(f'frames {len(SN)}  {iso(SN[0]["ts"])} .. {iso(SN[-1]["ts"])}')
def settle_ts(ser, close): return close - 4 * 3600 if ser == 'KXWTI' else close

def build_frames(day):
    FRL = []
    for i, s in enumerate(SN):
        for ser, perp in SER.items():
            ev = [m for m in s['markets'] if m['series'] == ser and re.match(r'^K:%s-%s\d\d$' % (ser, day), m['event'])]
            rows = [m for m in ev if m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None]
            pp = s['perps'].get('P:' + perp) or {}
            if not rows or not pp.get('open') or not pp.get('ref'): continue
            close = rows[0]['close']; st = settle_ts(ser, close)
            if s['ts'] >= st: continue
            rr = {}
            for m in rows:
                yb, ya = m.get('yb'), m.get('ya')
                if yb is None or ya is None or ya <= yb: continue
                rr[float(m['strike']['floor'])] = (yb, ya)
            allk = sorted(float(m['strike']['floor']) for m in rows)
            FRL.append(dict(i=i, ts=s['ts'], ser=ser, mins=(st - s['ts']) / 60, S=pp['ref'] / (pp.get('cs') or 1), rr=rr, allk=allk))
    return FRL

def slope(rr, K):
    ks = sorted(rr); j = ks.index(K)
    if j == 0 or j == len(ks) - 1: return None
    lo, hi = ks[j - 1], ks[j + 1]
    return (sum(rr[hi]) / 2 - sum(rr[lo]) / 2) / (hi - lo)
def transitions(FRL):
    byser = collections.defaultdict(list)
    for f in FRL: byser[f['ser']].append(f)
    TR = []
    for ser, fl in byser.items():
        fl.sort(key=lambda f: f['ts'])
        for a, b in zip(fl, fl[1:]):
            if b['ts'] - a['ts'] > 45 * 60: continue
            for K, (yb, ya) in a['rr'].items():
                ma = (yb + ya) / 2
                if not (0.15 <= ma <= 0.85) or ya - yb > 0.05 or K not in b['rr']: continue
                sl = slope(a['rr'], K)
                if sl is None: continue
                yb2, ya2 = b['rr'][K]; mb = (yb2 + ya2) / 2
                pred = -sl * (b['S'] - a['S'])
                TR.append(dict(ser=ser, a=a['i'], b=b['i'], K=K, mins=a['mins'], dm=100 * (mb - ma), pred=100 * pred, ex=100 * (mb - ma - pred),
                               yb2=yb2, ya2=ya2, mb=mb))
    return TR
def clmeans(rows):
    cl = collections.defaultdict(list)
    for r in rows: cl[(r['ser'], r['a'])].append(r)
    return [(statistics.mean(x['pred'] for x in v), statistics.mean(x['dm'] for x in v)) for v in cl.values()]
def beta_of(rows):
    cm = clmeans(rows); sxx = sum(p * p for p, _ in cm)
    return (sum(p * d for p, d in cm) / sxx if sxx > 0 else float('nan')), len(cm)
def corr(x, y):
    if len(x) < 3: return float('nan')
    mx, my = statistics.mean(x), statistics.mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x)); sy = math.sqrt(sum((a - my) ** 2 for a in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx > 0 and sy > 0 else float('nan')
def pairs_of(TR):
    nxt = {(r['ser'], r['K'], r['a']): r for r in TR}
    return [(r, nxt[(r['ser'], r['K'], r['b'])]) for r in TR if (r['ser'], r['K'], r['b']) in nxt]
def fade_clusters(pairs, E0, mode, excl=None):
    cl = collections.defaultdict(list)
    for r, q in pairs:
        if abs(r['ex']) < E0 or r['ser'] == excl: continue
        entry, sign = (r['yb2'], -1) if r['ex'] > 0 else (r['ya2'], +1)
        mark = q['mb'] if mode == 'mid' else (q['yb2'] if sign > 0 else q['ya2'])
        cl[(r['ser'], r['b'])].append(sign * (mark - entry) * 100 - fee_c(entry))
    return [statistics.mean(v) for v in cl.values()], sum(len(v) for v in cl.values())
def stats(FRL):
    TR = transitions(FRL); out = {}
    for name, flt in (('late', lambda r: r['mins'] <= 150), ('earlier', lambda r: 150 < r['mins'] <= 1440)):
        rows = [r for r in TR if flt(r)]; b, n = beta_of(rows); pp = pairs_of(rows)
        c = corr([r['ex'] for r, _ in pp], [q['ex'] for _, q in pp])
        f2m, n2 = fade_clusters(pp, 2.0, 'mid'); f2t, _ = fade_clusters(pp, 2.0, 'touch'); f4t, n4 = fade_clusters(pp, 4.0, 'touch')
        m = lambda v: statistics.mean(v) if v else float('nan')
        out[name] = dict(n=len(rows), cl=n, beta=b, corr=c, pairs=len(pp), f2m=m(f2m), f2t=m(f2t), f4t=m(f4t), ncl2=len(f2t), nent2=n2, ncl4=len(f4t), pp=pp)
    return out
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def sim_frames(FRL, rng):
    """correctly priced driftless lognormal ladder on the day's OWN frame clock, strike grid and perp-open frames; 1c quotes."""
    out = []; byser = collections.defaultdict(list)
    for f in FRL: byser[f['ser']].append(f)
    for ser, fl in byser.items():
        fl.sort(key=lambda f: f['ts']); sig = SIG[ser]; S = fl[0]['S']; prev = fl[0]
        for f in fl:
            if f is not fl[0]:
                dt = max(f['ts'] - prev['ts'], 1) / 3600.0
                S *= math.exp(sig * math.sqrt(dt / 8760.0) * rng.gauss(0, 1))
            prev = f
            w = S * sig * math.sqrt(max(f['mins'], 1.0) / 60.0 / 8760.0)
            rr = {}
            for K in f['allk']:
                mid = ncdf((S - K) / w); yb = round(mid - 0.005, 2); ya = round(yb + 0.01, 2)
                if yb < 0.01 or ya > 0.99: continue
                rr[K] = (yb, ya)
            out.append(dict(i=f['i'], ts=f['ts'], ser=ser, mins=f['mins'], S=S, rr=rr, allk=f['allk']))
    return out
def q(v, p):
    v = sorted(x for x in v if x == x); return v[int(p * (len(v) - 1))] if v else float('nan')

print('\nPRE-DECLARED: R1 each test day late beta > its own null 95th pct; R2 pooled late corr <= -0.20; '
      'R3 pooled late fade (E0 2c, touch exit, entry fee) cluster mean >= +1.0c, 90% bootstrap lower bound > 0, leave-gold-out >= +1.0c.')
res = {}; POOL = []
for d in [REF_DAY] + days:
    FRL = build_frames(d)
    if not FRL: print(f'\n== {d}: no frames'); continue
    st = stats(FRL)
    L, E = st['late'], st['earlier']
    rng = random.Random(840 + sum(ord(c) for c in d)); agg = collections.defaultdict(list)
    for k in range(NSIM):
        s2 = stats(sim_frames(FRL, rng))['late']
        agg['beta'].append(s2['beta']); agg['corr'].append(s2['corr']); agg['f2t'].append(s2['f2t']); agg['cl'].append(s2['cl'])
    nb95 = q(agg['beta'], .95)
    print(f'\n== {d}{" (819 reference day, NOT a test)" if d == REF_DAY else ""}: frames {len(FRL)}')
    print(f"  LATE   (<=150 min): rung-transitions {L['n']}, clusters {L['cl']}, beta {L['beta']:.2f}, corr {L['corr']:+.2f} (pairs {L['pairs']}), "
          f"fade2 mid-exit {L['f2m']:+.2f}c, fade2 touch-exit {L['f2t']:+.2f}c ({L['nent2']} entries, {L['ncl2']} clusters), fade4 touch {L['f4t']:+.2f}c ({L['ncl4']} clusters)")
    print(f"  EARLIER(150-1440):  rung-transitions {E['n']}, clusters {E['cl']}, beta {E['beta']:.2f}, corr {E['corr']:+.2f}, fade2 touch {E['f2t']:+.2f}c ({E['ncl2']} clusters)")
    print(f"  NULL late ({NSIM} draws on this day's own clock/grid): beta median {q(agg['beta'],.5):.2f} [5%,95%] [{q(agg['beta'],.05):.2f}, {nb95:.2f}]; "
          f"corr median {q(agg['corr'],.5):+.2f} [{q(agg['corr'],.05):+.2f}, {q(agg['corr'],.95):+.2f}]; fade2 touch median {q(agg['f2t'],.5):+.2f}c [{q(agg['f2t'],.05):+.2f}, {q(agg['f2t'],.95):+.2f}]; clusters/day median {q(agg['cl'],.5):.0f}")
    bl = [x for x in agg['beta'] if x == x]
    print(f"  share of null draws with late beta >= real: {sum(1 for x in bl if x >= L['beta'])/len(bl):.3f};  R1 for this day (beta > null 95th): {'PASS' if L['beta'] > nb95 else 'FAIL'}")
    for ser in SER:
        sub = [f for f in FRL if f['ser'] == ser]; TRs = [r for r in transitions(sub) if r['mins'] <= 150]
        b, n = beta_of(TRs); print(f'    late {ser:9s}: rung-transitions {len(TRs):3d}, clusters {n:2d}, beta {b:.2f}')
    res[d] = dict(late=L, nb95=nb95)
    if d != REF_DAY:
        POOL += [(d, r, qq) for r, qq in L['pp']]

print('\n== POOLED TEST DAYS', days)
pp = [(r, qq) for _, r, qq in POOL]
rows_late = []
for d in days:
    rows_late += [r for r, _ in res[d]['late']['pp']]
# pooled corr over pairs, pooled beta recomputed on pooled transitions of the test days (same estimator)
TRp = []
for d in days:
    TRp += [r for r in transitions(build_frames(d)) if r['mins'] <= 150]
bp, npc = beta_of(TRp); ppp = pairs_of(TRp)
cp = corr([r['ex'] for r, _ in ppp], [qq['ex'] for _, qq in ppp])
cn, nent = fade_clusters(ppp, 2.0, 'touch'); cmid, _ = fade_clusters(ppp, 2.0, 'mid')
cn_ng, _ = fade_clusters(ppp, 2.0, 'touch', excl='KXGOLDD')
rg = random.Random(7)
def boot(cn):
    if not cn: return (float('nan'), float('nan'))
    bs = sorted(statistics.mean(rg.choice(cn) for _ in cn) for _ in range(4000)); return bs[200], bs[3800]
lo, hi = boot(cn)
mean = lambda v: statistics.mean(v) if v else float('nan')
print(f'pooled late: clusters {npc}, beta {bp:.2f}, corr {cp:+.2f} ({len(ppp)} pairs)')
print(f'pooled late fade E0=2c: touch-exit cluster mean {mean(cn):+.2f}c over {len(cn)} clusters ({nent} entries), sd {statistics.pstdev(cn) if cn else float("nan"):.2f}c, '
      f'bootstrap 90% [{lo:+.2f}, {hi:+.2f}], positive clusters {sum(1 for x in cn if x>0)}/{len(cn)}; mid-exit {mean(cmid):+.2f}c; without gold {mean(cn_ng):+.2f}c ({len(cn_ng)} clusters)')
for ex in SER:
    c2, _ = fade_clusters(ppp, 2.0, 'touch', excl=ex)
    if c2: print(f'   without {ex:9s}: clusters {len(c2)}, mean {mean(c2):+.2f}c')
print('\nentries (pooled test days, E0=2c):')
print('day      ser       entry-frame    K         mins2settle excess(c) entry  side    next-mid net_touch(c)')
for d, r, qq in sorted(POOL, key=lambda x: (x[0], x[1]['ser'], x[1]['b'])):
    if abs(r['ex']) < 2.0 or r['mins'] > 150: continue
    sign = -1 if r['ex'] > 0 else 1; entry = r['yb2'] if sign < 0 else r['ya2']; mk = qq['yb2'] if sign > 0 else qq['ya2']
    print(f"{d} {r['ser']:9s} {iso(SN[r['b']]['ts'])}  {r['K']:<9} {r['mins']-30:6.1f}   {r['ex']:+7.2f}  {entry:.2f}  {'buyYES ' if sign>0 else 'sellYES'} {qq['mb']:.3f}  {sign*(mk-entry)*100-fee_c(entry):+7.2f}")
sdn = statistics.pstdev(cn) if len(cn) > 1 else float('nan')
r1 = all(res[d]['late']['beta'] > res[d]['nb95'] for d in days)
r2 = cp <= -0.20
r3 = (mean(cn) >= 1.0) and (lo > 0) and (mean(cn_ng) >= 1.0)
print(f'\nR1 (both test days beta > own null 95th): {"PASS" if r1 else "FAIL"}  ' + ', '.join(f"{d}: {res[d]['late']['beta']:.2f} vs {res[d]['nb95']:.2f}" for d in days))
print(f'R2 (pooled corr <= -0.20): {"PASS" if r2 else "FAIL"}  ({cp:+.2f})')
print(f'R3 (cluster mean >= +1.0c, 90% lower bound > 0, leave-gold-out >= +1.0c): {"PASS" if r3 else "FAIL"}  ({mean(cn):+.2f}c, lower {lo:+.2f}c, no-gold {mean(cn_ng):+.2f}c)')
print('VERDICT:', 'REPLICATES' if (r1 and r2 and r3) else 'DOES NOT REPLICATE')
print(f'\npower: pooled cluster sd {sdn:.2f}c on {len(cn)} clusters -> MDE (one-sided 5%, 80%) {(1.645+0.842)*sdn/math.sqrt(max(len(cn),1)):.1f}c; '
      f'clusters needed for +1c / +2c / +3c: ' + ' / '.join(f'{((1.645+0.842)*sdn/x)**2:.0f}' for x in (1, 2, 3)))

# ---- day-level view over every normal day in hand (819 reference day included) and 819's own re-open count (criterion c)
print('\n== DAY-LEVEL TABLE (one row per independent day; 819 re-open criterion (c): late beta > 1.40 AND late corr < -0.20 on >= 8 of 12 normal days)')
alld = [REF_DAY] + days; passes = 0; day_f2 = []
for d in alld:
    L = res[d]['late']; ok = (L['beta'] > 1.40) and (L['corr'] < -0.20); passes += ok; day_f2.append(L['f2t'])
    print(f"{d}: late beta {L['beta']:.2f}, corr {L['corr']:+.2f}, fade2 touch {L['f2t']:+.2f}c ({L['ncl2']} clusters) -> criterion (c) day {'PASS' if ok else 'fail'}")
nd = len(alld)
print(f'days in hand {nd}, passes {passes}; days still needed to reach 12: {max(0, 12 - nd)}; passes still needed for 8: {max(0, 8 - passes)}; '
      f'(c) still reachable: {"yes" if passes + max(0, 12 - nd) >= 8 else "NO - arithmetically dead"}')
m = statistics.mean(day_f2); s = statistics.stdev(day_f2) if nd > 1 else float('nan')
print(f'equal-day-weight mean of the day fade means {m:+.2f}c, sd across days {s:.2f}c, se {s/math.sqrt(nd):.2f}c (n = {nd} days: a day-level t of {m/(s/math.sqrt(nd)):+.2f}, df {nd-1})')
