"""OVERREACT-819 measurement script. stdlib only, read-only on data/. Run: python3 -I research/notes/overreact-819-final-hour-2026-12-22.py
Parts
 A  P8 desk P&L attribution: ledger P&L vs the same entries held to settlement (outcomes: settled.json + public get_market results
    read 2026-12-22 08:25Z: KXGOLDD-26DEC2117-T3628 = no, T3648 = no; monotone strikes imply T3638, T3678 = no).
 B  Final-hours structure of the six 12-21 daily ladders (frames inside settle-150min): live two-sided mid-zone rungs, spreads, prints.
 C  Pass-through test: rung mid change between consecutive 30-min frames vs (model-free rung slope x perp ref change),
    last 150 min before the settle vs earlier on the same day; excess reversion; fade economics; power.
Settle clock: close for Pyth ladders, close-4h (19:30Z) for KXWTI (LADDERFAIR-104 assumption, unverified).
"""
import gzip, glob, json, math, os, datetime, random, statistics, collections
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def fee_c(p, C=100):  # cents per contract, engine/fees.py rule: ceil to the cent of 0.07*C*p*(1-p) dollars
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C
SER = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE',
       'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
EV = {'KXGOLDD': 'K:KXGOLDD-26DEC2117', 'KXSILVERD': 'K:KXSILVERD-26DEC2117', 'KXWTI': 'K:KXWTI-26DEC2118',
      'KXBRENTD': 'K:KXBRENTD-26DEC2117', 'KXCOPPERD': 'K:KXCOPPERD-26DEC2117', 'KXNATGASD': 'K:KXNATGASD-26DEC2117'}
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
STEPS = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): STEPS.append(json.loads(l))
STEPS.sort(key=lambda s: float(s['ts']))

# ------------------------------------------------------------------ A
print('## A. P8 desk: ledger P&L vs the same entries held to settlement')
settled = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
OUT = {k.replace('K:', ''): v[0] for k, v in settled.items()}
OUT.update({'KXGOLDD-26DEC2117-T3628': 0.0, 'KXGOLDD-26DEC2117-T3648': 0.0,   # connector get_market 2026-12-22T08:25Z, result no
            'KXGOLDD-26DEC2117-T3638': 0.0, 'KXGOLDD-26DEC2117-T3678': 0.0})   # implied by T3628 = no (strictly-above ladder is monotone)
fills = []
for f in sorted(glob.glob(os.path.join(R, 'data', 'fills', '*.jsonl'))):
    for l in open(f):
        r = json.loads(l)
        if r.get('pod') == 'P8': fills.append(r)
by = collections.defaultdict(list)
for r in fills: by[r['bot']].append(r)
tot_led = tot_hold = 0.0
for bot in sorted(by):
    led = 0.0; pos = collections.defaultdict(float); cost = collections.defaultdict(float); fees = 0.0
    for r in by[bot]:
        inst = r['inst']; fees += r.get('fee', 0)
        if r['side'] == 'buy': led -= r['px'] * r['qty'] + r.get('fee', 0); pos[inst] += r['qty']; cost[inst] += r['px'] * r['qty']
        elif r['side'] == 'sell': led += r['px'] * r['qty'] - r.get('fee', 0); pos[inst] -= r['qty']; cost[inst] -= r['px'] * r['qty']
        elif r['side'] == 'settle': led += r['px'] * r['qty']; pos[inst] -= r['qty']
    # hold-to-settle counterfactual: every entry (buy) kept to its result, exits ignored, entry fees paid, no exit fee
    hold = 0.0; ok = True
    for r in by[bot]:
        if r['side'] != 'buy': continue
        base = r['inst'].replace('K:', '').rsplit(':', 1)
        tk, sd = base[0], base[1]
        res = OUT.get(tk)
        if res is None: ok = False; continue
        win = res if sd == 'Y' else 1 - res
        hold += (win - r['px']) * r['qty'] - r.get('fee', 0)
    print(f'{bot}: ledger net {led:+9.2f} (fees {fees:6.2f}) | same entries held to settlement {hold:+9.2f}' + ('' if ok else '  [some outcome unknown]'))
    tot_led += led; tot_hold += hold
print(f'P8 desk: ledger {tot_led:+.2f}, hold-to-settle {tot_hold:+.2f}  (equity file POD:P8 minus base: +381.61 at 08:12Z)')
print('independent settled subjects behind P8 ledger P&L: Brent 12-21 (P8-02, +128.14), gold 12-21 (P8-01 and P8-03 are exits, not settlements), WTI (-1.05)')

# ------------------------------------------------------------------ B / C setup
def settle_ts(ser, close): return close - 4 * 3600 if ser == 'KXWTI' else close
FR = []   # per frame, per series: dict
for i, s in enumerate(SN):
    for ser, perp in SER.items():
        rows = [m for m in s['markets'] if m['event'] == EV[ser] and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None]
        pp = s['perps'].get('P:' + perp) or {}
        if not rows or not pp.get('open') or not pp.get('ref'): continue
        close = rows[0]['close']; st = settle_ts(ser, close)
        if s['ts'] >= st: continue
        rr = {}
        for m in rows:
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None or ya <= yb: continue
            rr[float(m['strike']['floor'])] = (yb, ya)
        FR.append(dict(i=i, ts=s['ts'], ser=ser, mins=(st - s['ts']) / 60, S=pp['ref'] / (pp.get('cs') or 1), rr=rr))
print('\n## B. live two-sided rungs by minutes to settle (12-21 events)')
print('ser       frame        mins  S        n_2sided  n_mid10-90  spread_of_mid_zone  nearest-ATM rung (K, bid/ask)')
for ser in SER:
    for f in [x for x in FR if x['ser'] == ser and x['mins'] <= 150]:
        mz = [(K, b, a) for K, (b, a) in f['rr'].items() if 0.10 <= (b + a) / 2 <= 0.90]
        atm = min(f['rr'].items(), key=lambda kv: abs((kv[1][0] + kv[1][1]) / 2 - 0.5)) if f['rr'] else None
        sp = statistics.mean(a - b for _, b, a in mz) if mz else float('nan')
        print(f"{ser:9s} {iso(f['ts'])} {f['mins']:6.1f} {f['S']:9.3f} {len(f['rr']):5d} {len(mz):6d}   {sp:7.3f}   " + (f'{atm[0]} {atm[1][0]:.2f}/{atm[1][1]:.2f}' if atm else '-'))

# prints by minutes to settle (unique)
close_of = {}
for s in SN:
    for m in s['markets']:
        if m['series'] in SER: close_of[m['id'].replace('K:', '')] = (m['series'], m['close'])
seen = set(); pc = collections.defaultdict(lambda: [0, 0.0])
for st in STEPS:
    for t in st.get('trades') or []:
        k = (t['t'], t['ts'], t['yp'], t['n'], t['side'])
        if k in seen or t['t'] not in close_of: continue
        seen.add(k); ser, c = close_of[t['t']]
        if not t['t'].startswith(EV[ser].replace('K:', '')): continue
        m = (settle_ts(ser, c) - t['ts']) / 60
        b = 'post-settle' if m < 0 else '0-15' if m < 15 else '15-40' if m < 40 else '40-60' if m < 60 else '60-150' if m < 150 else '>150'
        pc[(ser, b)][0] += 1; pc[(ser, b)][1] += t['n']
print('\nprints (12-21 events only), count / contracts by minutes to settle')
for ser in SER:
    print(ser, {b: (pc[(ser, b)][0], round(pc[(ser, b)][1])) for b in ['>150', '60-150', '40-60', '15-40', '0-15', 'post-settle']})

# ------------------------------------------------------------------ C
print('\n## C. pass-through and reversion, consecutive-frame transitions')
def slope(rr, K):
    ks = sorted(rr); j = ks.index(K)
    if j == 0 or j == len(ks) - 1: return None
    lo, hi = ks[j - 1], ks[j + 1]
    return (sum(rr[hi]) / 2 - sum(rr[lo]) / 2) / (hi - lo)       # model-free secant d mid / d K over the two neighbouring rungs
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
                               yb2=yb2, ya2=ya2, mb=mb, K_=K))
    return TR
def clmeans(rows):
    cl = collections.defaultdict(list)
    for r in rows: cl[(r['ser'], r['a'])].append(r)
    return [(statistics.mean(x['pred'] for x in v), statistics.mean(x['dm'] for x in v), statistics.mean(x['ex'] for x in v)) for v in cl.values()]
def beta_of(rows):
    cm = clmeans(rows); sxx = sum(p * p for p, _, _ in cm)
    return (sum(p * d for p, d, _ in cm) / sxx if sxx > 0 else float('nan')), len(cm)
def corr(x, y):
    if len(x) < 3: return float('nan')
    mx, my = statistics.mean(x), statistics.mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x)); sy = math.sqrt(sum((a - my) ** 2 for a in y))
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx > 0 and sy > 0 else float('nan')
def pairs_of(TR):
    nxt = {(r['ser'], r['K'], r['a']): r for r in TR}
    return [(r, nxt[(r['ser'], r['K'], r['b'])]) for r in TR if (r['ser'], r['K'], r['b']) in nxt]
BR = {'KXGOLDD': (3618.0, 3628.0), 'KXSILVERD': (42.0, 42.25), 'KXWTI': (81.49, 81.99), 'KXBRENTD': (88.5, 89.0),
      'KXCOPPERD': (5.48, 5.50), 'KXNATGASD': (3.130, 3.135)}   # (highest YES strike, lowest NO strike] of the 12-21 settles; gold re-read by me via get_market, others from p8-settled-brackets-2026-12-22.md
def fade_net(pairs, E0, mode='mid'):
    cl = collections.defaultdict(list)
    for r, q in pairs:
        if abs(r['ex']) < E0: continue
        entry, sign = (r['yb2'], -1) if r['ex'] > 0 else (r['ya2'], +1)
        if mode == 'mid': mark = q['mb']
        elif mode == 'exit':                      # liquidate at the next frame's touch: long sells at the bid, short buys back at the ask
            mark = q['yb2'] if sign > 0 else q['ya2']
        else:                                     # hold to the 12-21 settle (real outcome; only meaningful for REAL data)
            lo, hi = BR[r['ser']]
            mark = 1.0 if r['K'] <= lo else 0.0
        cl[(r['ser'], r['b'])].append(sign * (mark - entry) * 100 - fee_c(entry))
    cm = [statistics.mean(v) for v in cl.values()]
    return (statistics.mean(cm) if cm else float('nan')), sum(len(v) for v in cl.values()), len(cl)
def report(label, FRL, verbose=True):
    TR = transitions(FRL)
    out = {}
    for name, flt in (('late', lambda r: r['mins'] <= 150), ('earlier', lambda r: 150 < r['mins'] <= 1440)):
        rows = [r for r in TR if flt(r)]
        b, n = beta_of(rows); pp = pairs_of([r for r in TR if flt(r)])
        c = corr([r['ex'] for r, _ in pp], [q['ex'] for _, q in pp])
        f2 = fade_net(pp, 2.0); f4 = fade_net(pp, 4.0); fx = fade_net(pp, 2.0, 'exit'); fs = fade_net(pp, 2.0, 'settle') if label.startswith('REAL') else (float('nan'), 0, 0)
        out[name] = dict(n=len(rows), cl=n, beta=b, corr=c, pairs=len(pp), f2=f2, f4=f4, fx=fx, fs=fs,
                         sd=statistics.pstdev([r['ex'] for r in rows]) if rows else float('nan'))
        if verbose:
            print(f"{label} {name:7s}: rung-transitions {len(rows)}, clusters {n}, beta {b:.2f}, excess->next-excess corr {c:+.2f} (pairs {len(pp)}), "
                  f"fade E0=2c net {f2[0]:+.2f}c (entries {f2[1]}, clusters {f2[2]}), E0=4c net {f4[0]:+.2f}c (entries {f4[1]}, clusters {f4[2]}); "
                  f"E0=2c marked at next-frame touch {fx[0]:+.2f}c; E0=2c held to the real settle {fs[0]:+.2f}c ({fs[1]} entries, {fs[2]} clusters)")
    return out
REAL = report('REAL 12-21 ladders', FR)
for ser in SER:
    TRs = [r for r in transitions([f for f in FR if f['ser'] == ser]) if r['mins'] <= 150]
    b, n = beta_of(TRs); print(f'  late {ser}: rung-transitions {len(TRs)}, clusters {n}, beta {b:.2f}')

# ---- null simulation: a ladder priced EXACTLY as a driftless lognormal digital on the perp, same strikes grid, same frame clock, 1c wide quotes
print('\n## C2. same estimator on a SIMULATED correctly-priced ladder (null: no overreaction by construction)')
GRID = {'KXGOLDD': (3618.0, 10.0, 0.20), 'KXSILVERD': (42.0, 0.25, 0.38), 'KXWTI': (81.49, 0.5, 0.32), 'KXBRENTD': (88.5, 0.5, 0.30),
        'KXCOPPERD': (5.48, 0.02, 0.24), 'KXNATGASD': (3.13, 0.005, 0.55)}
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def sim_day(rng, offs):
    FRL = []; idx = 0
    for ser, (K0, step, sig) in GRID.items():
        S0 = K0 * (1 + rng.gauss(0, 0.003)); S = S0
        mins_list = [1440 - 30 * k for k in range(0, 45)]          # 24 h before settle down to 30 min, 30-min frames
        mins_list = [m + offs for m in mins_list if m - 1 + offs > 12]
        mins_list = sorted(set([14 * 60 + 40 - 30 * k for k in range(0, 30)] + [12.8, 43.9, 75.1, 105.9, 136.6]), reverse=True)
        mins_list = [m for m in mins_list if m >= 12.8]
        prev = mins_list[0]
        for m in mins_list:
            if m != mins_list[0]:
                dt = (prev - m) / 60.0
                S *= math.exp(sig * math.sqrt(dt / 8760.0) * rng.gauss(0, 1) * math.sqrt(8760.0 / 8760.0))
            prev = m
            w = S * sig * math.sqrt(max(m, 1.0) / 60.0 / 8760.0)
            rr = {}
            for j in range(-14, 15):
                K = K0 + j * step
                mid = ncdf((S - K) / w)
                yb = round(mid - 0.005, 2); ya = round(yb + 0.01, 2)
                if yb < 0.01 or ya > 0.99: continue
                rr[round(K, 6)] = (yb, ya)
            idx += 1
            FRL.append(dict(i=idx, ts=(1000 - m) * 60.0 + 0, ser=ser, mins=m, S=S, rr=rr))
    return FRL
rng = random.Random(818)
agg = collections.defaultdict(list)
for d in range(300):
    o = report('', sim_day(rng, 0), verbose=False)
    for nm in ('late', 'earlier'):
        for k in ('beta', 'corr'): agg[(nm, k)].append(o[nm][k])
        agg[(nm, 'f2')].append(o[nm]['f2'][0]); agg[(nm, 'f4')].append(o[nm]['f4'][0]); agg[(nm, 'fx')].append(o[nm]['fx'][0]); agg[(nm, 'cl')].append(o[nm]['cl'])
def q(v, p):
    v = sorted(x for x in v if x == x); return v[int(p * (len(v) - 1))] if v else float('nan')
for nm in ('late', 'earlier'):
    print(f'NULL sim {nm:7s} (300 days): clusters/day median {q(agg[(nm,"cl")],.5):.0f}; beta median {q(agg[(nm,"beta")],.5):.2f} [5%,95%] [{q(agg[(nm,"beta")],.05):.2f}, {q(agg[(nm,"beta")],.95):.2f}]; '
          f'corr median {q(agg[(nm,"corr")],.5):+.2f} [{q(agg[(nm,"corr")],.05):+.2f}, {q(agg[(nm,"corr")],.95):+.2f}]; fade2 net median {q(agg[(nm,"f2")],.5):+.2f}c [{q(agg[(nm,"f2")],.05):+.2f}, {q(agg[(nm,"f2")],.95):+.2f}]; fade4 median {q(agg[(nm,"f4")],.5):+.2f}c [{q(agg[(nm,"f4")],.05):+.2f}, {q(agg[(nm,"f4")],.95):+.2f}]')
r_l = REAL['late']
print(f"REAL late: beta {r_l['beta']:.2f}, corr {r_l['corr']:+.2f}, fade2 {r_l['f2'][0]:+.2f}c, fade4 {r_l['f4'][0]:+.2f}c")
for k, lab in (('beta', 'beta'), ('corr', 'corr'), ('f2', 'fade2'), ('f4', 'fade4')):
    v = [x for x in agg[('late', k)] if x == x]; rv = r_l[k] if k in ('beta', 'corr') else r_l[k][0]
    hi = sum(1 for x in v if x >= rv) / len(v)
    print(f'  share of null days with late {lab} >= real value ({rv:+.2f}): {hi:.2f}')


print('\n## C3. every REAL late fade entry (E0 = 2c), so concentration is visible')
TRr = transitions(FR); ppr = [p for p in pairs_of(TRr) if p[0]['mins'] <= 150 and abs(p[0]['ex']) >= 2.0]
print('ser       entry-frame     K        mins2settle  excess(c)  entry(yes px)  side  next-mid  net_mid(c)  net_touch(c)  rung_outcome')
for r, q in sorted(ppr, key=lambda x: (x[0]['ser'], x[0]['b'])):
    sign = -1 if r['ex'] > 0 else 1; entry = r['yb2'] if sign < 0 else r['ya2']
    lo, hi = BR[r['ser']]; outc = 1 if r['K'] <= lo else 0
    mark_t = q['yb2'] if sign > 0 else q['ya2']
    print(f"{r['ser']:9s} {iso(SN[r['b']]['ts'])}  {r['K']:<8} {r['mins']-30:6.1f}   {r['ex']:+7.2f}   {entry:.2f}   {'buyYES' if sign>0 else 'sellYES'}  {q['mb']:.3f}  {sign*(q['mb']-entry)*100-fee_c(entry):+7.2f}  {sign*(mark_t-entry)*100-fee_c(entry):+7.2f}   {outc}")
bys = collections.Counter(r['ser'] for r, _ in ppr); print('entries by series', dict(bys))


print('\n## C4. cluster bootstrap of the REAL late fade (E0 = 2c, marked at the next-frame touch), seeded; and leave-one-series-out')
def cluster_nets(excl=None):
    cl = collections.defaultdict(list)
    for r, q in ppr:
        if r['ser'] == excl: continue
        sign = -1 if r['ex'] > 0 else 1; entry = r['yb2'] if sign < 0 else r['ya2']
        mark_t = q['yb2'] if sign > 0 else q['ya2']
        cl[(r['ser'], r['b'])].append(sign * (mark_t - entry) * 100 - fee_c(entry))
    return [statistics.mean(v) for v in cl.values()]
cn = cluster_nets(); rg = random.Random(7); bs = sorted(statistics.mean(rg.choice(cn) for _ in cn) for _ in range(4000))
print(f'clusters {len(cn)}, mean {statistics.mean(cn):+.2f}c, sd {statistics.pstdev(cn):.2f}c, SE {statistics.pstdev(cn)/math.sqrt(len(cn)):.2f}c, bootstrap 90% [{bs[200]:+.2f}, {bs[3800]:+.2f}], share of clusters > 0: {sum(1 for x in cn if x>0)}/{len(cn)}')
for ex in SER:
    c2 = cluster_nets(ex)
    if c2: print(f'  without {ex}: clusters {len(c2)}, mean {statistics.mean(c2):+.2f}c')
print('independent subject-days behind these clusters: 1 (Mon 12-21). Day-level bootstrap is degenerate; the block structure is ONE day.')


sd_n = statistics.pstdev(cn)
print(f'\n## power on the FADE NET itself (cluster sd {sd_n:.2f}c from C4; one-sided 5%, 80%)')
print(f'  MDE with the 14 clusters in hand: {(1.645+0.842)*sd_n/math.sqrt(len(cn)):.1f}c')
for need in (3.0, 2.0, 1.0):
    nn = ((1.645 + 0.842) * sd_n / need) ** 2
    print(f'  clusters needed to detect +{need:.0f}c net: {nn:.0f}  (= {nn/len(cn):.0f} days at the 12-21 yield of {len(cn)} clusters/day; independent days are the real unit: 3-4 independent clusters per day at best => {nn/3.5:.0f} days)')

# ---- power and sizing
print('\n## power on the single-rung EXCESS (diagnostic only: it UNDERSTATES the noise of a trade; use the fade-net block above for any claim)')
def mde(sd, n): return (1.645 + 0.842) * sd / math.sqrt(n)
sd_e = REAL['earlier']['sd']; sd_l = REAL['late']['sd']
print(f'sd of single-rung excess: earlier {sd_e:.2f}c, late {sd_l:.2f}c (late is 4x larger: the rung-level noise is the whole signal and the cost)')
cl_day = REAL['late']['cl']
for n in (10, 21, 60, 150, 300):
    print(f'  n clusters {n:4d}: MDE net edge, late sd {mde(sd_l, n):.2f}c')
for need in (3.0, 2.0, 1.0):
    nn = ((1.645 + 0.842) * sd_l / need) ** 2
    print(f'  clusters needed for +{need:.0f}c at late sd: {nn:.0f} = {nn/max(cl_day,1):.0f} full days at the 12-21 yield of {cl_day} clusters/day (metals and crude clusters are correlated, so days are the safer unit: 3-4 independent per day at best)')
print('\n## sizing / fee arithmetic (fund cap: worst-case loss <= 0.5% of a $100k desk = $500 per market)')
for p in (0.30, 0.50, 0.70):
    lots = int(500 / p)
    print(f'entry at {p:.2f}: max lots {lots}, taker fee {fee_c(p, lots):.2f}c/ct; +3c net edge = ${0.03*lots:.0f}')
print('P8-03 reference: 1,071 lots NO at avg 0.257 = $275 at risk; one $3 gold move is about 21c of rung = $225, i.e. 18% of the $1,250 slot')
