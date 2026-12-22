"""OVERREACT-825: does a shock in the last 2 hours raise the realised variance to the 22:00Z daily settle enough to make a LONG wide
bracket pay against a sticky ladder sd?  30 days of hourly perp candles (data/cache/perp_candles.json), 11 perps. Read-only.
PRE-DECLARED before the run (written here first): entry hours E in {10,12,14,16,18} UTC (T = 12,10,8,6,4 h to the 22:00Z settle);
sigma = std of hourly log returns of the prior 7 calendar days using OPEN bars only (open = not flat: not (o==h==l==c)); shock = max |r| of the
last 2 completed bars >= 2 sigma, calm = both < 1 sigma; Q = sum r^2 over bars E..21 (open bars only) / (sigma^2 * n_bars);
the ladder's sticky implied sd is proxied as k*sigma with k = 1.13 (LADDERFAIR-108: mean ex-ante implied/V7, one date) -> R = Q / k^2;
break-even R* = 1.114 for a long +/-1 sd wide bracket (overreact_2026_12_22c_ivshock_decay.py, wall 2.6c). Weekdays Mon-Fri only (settle days).
Clusters = (UTC date) blocks; 11 perps on one day share the macro factor, so day is the cluster."""
import sys, os, json, math, statistics as st, random, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overreact_2026_12_22c_lib as L
D = json.load(open(f'{L.ROOT}/data/cache/perp_candles.json'))['candles']
K = 1.13; RSTAR = 1.114
ENTRIES = (10, 12, 14, 16, 18); SH, CA = 2.0, 1.0
def day_of(ts): return dt.datetime.fromtimestamp(ts, dt.UTC).date()
res = []
audit = collections.Counter()
for perp, rows in D.items():
    bars = []
    for ts, o, h, l, c, v in rows:
        flat = (o == h == l == c)
        bars.append((ts, math.log(c / o) if o > 0 and c > 0 else 0.0, flat, math.log(c / o)))
    # use close-to-close of consecutive bars? candles are o->c within the hour; use o->c log return of the bar
    by_day = collections.defaultdict(dict)
    for ts, r, flat, _ in bars:
        t = dt.datetime.fromtimestamp(ts, dt.UTC); by_day[t.date()][t.hour] = (r, flat)
    days = sorted(by_day)
    for d in days:
        if d.weekday() > 4: continue
        prior = [by_day[x] for x in days if d - dt.timedelta(days=7) <= x < d]
        rs = [r for dd in prior for (r, flat) in dd.values() if not flat]
        if len(rs) < 40: audit['skip_short_history'] += 1; continue
        sig = st.pstdev(rs)
        if sig <= 0: continue
        for E in ENTRIES:
            last2 = [by_day[d].get(E - 1), by_day[d].get(E - 2)]
            if any(x is None or x[1] for x in last2): audit['skip_flat_or_missing_pre'] += 1; continue
            m = max(abs(x[0]) for x in last2) / sig
            fwd = [by_day[d].get(h) for h in range(E, 22)]
            fwd = [x for x in fwd if x is not None and not x[1]]
            if len(fwd) < (22 - E) - 1: audit['skip_fwd_incomplete'] += 1; continue
            Q = sum(x[0] ** 2 for x in fwd) / (sig ** 2 * len(fwd))
            tot = sum(x[0] for x in fwd)
            res.append(dict(perp=perp, d=d, E=E, m=m, Q=Q, n=len(fwd), out=1 if abs(tot) > K * sig * math.sqrt(len(fwd)) else 0))
print('perps', len(D), 'candle rows each', {k: len(v) for k, v in list(D.items())[:3]}, 'range', day_of(D['KXWTIFUTURE'][0][0]), '->', day_of(D['KXWTIFUTURE'][-1][0]))
print('entry cells', len(res), 'days', len(set(r['d'] for r in res)), 'skips', dict(audit))
def summ(lab, rs):
    if not rs: print(lab, 'none'); return
    q = [r['Q'] for r in rs]
    print(f'{lab:28s} n={len(rs):4d} day-clusters={len(set(r["d"] for r in rs)):2d} mean Q {st.mean(q):5.2f} median {st.median(q):5.2f} | R=Q/k^2 mean {st.mean(q)/K**2:5.2f}')
summ('ALL cells', res)
shock = [r for r in res if r['m'] >= SH]; calm = [r for r in res if r['m'] < CA]; mid = [r for r in res if CA <= r['m'] < SH]
summ('shock (max|r|>=2 sigma)', shock); summ('mid (1-2 sigma)', mid); summ('calm (<1 sigma)', calm)
for E in ENTRIES:
    summ(f'  E={E}Z T={22-E}h shock', [r for r in shock if r['E'] == E]); summ(f'  E={E}Z T={22-E}h calm', [r for r in calm if r['E'] == E])
print('-- by perp (shock cells only)')
for p in D:
    summ('  ' + p, [r for r in shock if r['perp'] == p])
# day-block bootstrap of mean Q(shock) and the gap
random.seed(3)
days = sorted(set(r['d'] for r in res)); blk = collections.defaultdict(list)
for r in res: blk[r['d']].append(r)
B1, B2 = [], []
for _ in range(4000):
    ps = [x for d in [random.choice(days) for _ in days] for x in blk[d]]
    s = [x['Q'] for x in ps if x['m'] >= SH]; c = [x['Q'] for x in ps if x['m'] < CA]
    if len(s) >= 5 and c: B1.append(st.mean(s) / K ** 2); B2.append(st.mean(s) - st.mean(c))
B1.sort(); B2.sort()
print(f'R(shock) point {st.mean([r["Q"] for r in shock])/K**2:.2f}; day-block bootstrap 90% CI [{B1[int(.05*len(B1))]:.2f}, {B1[int(.95*len(B1))]:.2f}]; share of draws >= R* {RSTAR}: {sum(1 for x in B1 if x>=RSTAR)/len(B1):.3f}')
print(f'gap Q(shock)-Q(calm) point {st.mean([r["Q"] for r in shock])-st.mean([r["Q"] for r in calm]):+.2f}; 90% CI [{B2[int(.05*len(B2))]:+.2f}, {B2[int(.95*len(B2))]:+.2f}]; share <=0: {sum(1 for x in B2 if x<=0)/len(B2):.3f}')
# sensitivity to k: break-even Q for the long bracket = RSTAR*k^2
print('break-even Q (realised / V7 variance) for a long wide bracket at k = 1.0 / 1.13 / 1.3:', ', '.join(f'{RSTAR*k*k:.2f}' for k in (1.0, 1.13, 1.3)))
s = [r['Q'] for r in shock]
print('share of shock cells with Q above break-even at k=1.13:', f'{sum(1 for q in s if q >= RSTAR*K*K)/len(s):.2f}', ' at k=1.0:', f'{sum(1 for q in s if q >= RSTAR)/len(s):.2f}')

# direct hit rate of a long +/-1 implied-sd wide bracket: P(|total move to 22Z| > k*sigma*sqrt(n)); a normal ladder prices 0.317
print('\n-- DIRECT HIT RATE (no variance approximation): P(|move to settle| > 1 implied sd), implied sd = 1.13*sigma*sqrt(n); ladder prices 0.317; long bracket gross = hit - 0.317, wall 2.6c')
for lab, rs in (('ALL', res), ('shock', shock), ('mid', mid), ('calm', calm)):
    h = st.mean(r['out'] for r in rs); print(f'{lab:6s} n={len(rs):4d} hit {h:.3f}  long-bracket gross {100*(h-0.317):+5.1f}c  net {100*(h-0.317)-2.6:+5.1f}c   (short-bracket net {100*(0.317-h)-2.6:+5.1f}c)')
random.seed(9); H1, H2 = [], []
for _ in range(4000):
    ps = [x for d in [random.choice(days) for _ in days] for x in blk[d]]
    a = [x['out'] for x in ps if x['m'] >= SH]; c = [x['out'] for x in ps if x['m'] < CA]
    if len(a) >= 5 and c: H1.append(st.mean(a)); H2.append(st.mean(a) - st.mean(c))
H1.sort(); H2.sort()
print(f'shock hit 90% day-block CI [{H1[int(.05*len(H1))]:.3f}, {H1[int(.95*len(H1))]:.3f}]; needed for long net>0: >= {0.317+0.026:.3f}; share of draws >= that: {sum(1 for x in H1 if x>=0.343)/len(H1):.3f}')
print(f'gap hit(shock)-hit(calm) {st.mean(r["out"] for r in shock)-st.mean(r["out"] for r in calm):+.3f}; 90% CI [{H2[int(.05*len(H2))]:+.3f}, {H2[int(.95*len(H2))]:+.3f}]')
# MDE for hit-rate difference with the observed day-cluster structure: SE from the bootstrap
se = (H2[int(.95*len(H2))] - H2[int(.05*len(H2))]) / (2 * 1.645)
print(f'SE of the hit gap {se:.3f} with {len(days)} day clusters; MDE (80% power, 5% two-sided) {2.8*se:.3f}; day clusters needed for MDE 0.10: {math.ceil(len(days)*(2.8*se/0.10)**2)}')
