# P8 / OVERREACT-828 measurement: AAA print-morning lump. Read-only on data/snaps, data/meta/settled.json and research/notes/p4-aaa-history-2026-12-24/*.csv.
# Run from the repo root:  python3 -I research/notes/p8-828-print-morning-lump.py > research/notes/p8-828-print-morning-lump.out.txt
#
# DEFINITIONS FIXED BEFORE LOOKING AT RESULTS (the three variants; nothing else was tried):
#   V1  pre-registered S1: centre(frame nearest 12:00Z) - centre(frame nearest 07:30Z), regressor x = c_D - A, OLS through the origin.
#   V2  publication-aligned window: centre(first frame >= pub_frame + 90 min) - centre(last frame before pub_frame), regressor x. pub_frame = first frame
#       at which fewer than 40 of 45 state KXAAAGASCD books are still listed, or >= 40 of 45 have a bucket last >= 0.95 (the idea's publication clock).
#   V3  same window as V1, regressor s = print p - leg centre at 07:30Z ("the print vs the ladder centre before it"). p is used ONLY as an ex-post
#       regressor; no trade is built on it (the ledger gets p only after the 15:00Z settlement, so nothing could trade on s).
# Diagnostics that are not variants: control-window noise, percentile of the lump among all windows, wholesale sign check, placebo windows, S2 trades.
# Rule kept: x uses only the PREVIOUS day's print A (settled the previous afternoon, public before 05:00Z); the same-morning print p is ex post only.
import gzip, json, glob, datetime, collections, math, itertools, csv, statistics as S
UTC = datetime.UTC
def dt(day, h, m=0): return datetime.datetime(2026, 12, day, h, m, tzinfo=UTC).timestamp()
def hhmm(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
LAD = ('KXAAAGASD', 'KXDIESELD', 'KXAAAGASW', 'KXDIESELW', 'KXAAAGASM', 'KXDIESELMON')
GAP = {'KXAAAGASD': 0.0101, 'KXDIESELD': 0.0101, 'KXAAAGASW': 0.0201, 'KXDIESELW': 0.0201, 'KXAAAGASM': 0.1001, 'KXDIESELMON': 0.1001}
def strike(m):
    try: return float(m['id'].split('-')[-1].lstrip('T'))
    except Exception: return None
def cross(ms, maxgap):
    pts = []
    for m in ms:
        if m.get('yb') is None or m.get('ya') is None: continue
        k = strike(m)
        if k is None: continue
        pts.append((k, (m['yb'] + m['ya']) / 2))
    pts.sort(); c = None
    for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
        if p1 >= .5 >= p2 and p1 > p2 and k2 - k1 <= maxgap: c = k1 + (p1 - .5) / (p1 - p2) * (k2 - k1)
    return c
# ---------------- load frames
FR = []   # (ts, {(series,eventdate): [markets]}, {(cdseries,eventdate): [last]}, {perp ticker: mid})
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); by = collections.defaultdict(list); cd = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in LAD: by[(m['series'], m['event'].split('-')[-1])].append(m)
        elif m['series'].startswith('KXAAAGASCD'): cd[(m['series'], m['event'].split('-')[-1])].append(m.get('last') or 0)
    per = {}
    for k, p in (d.get('perps') or {}).items():
        if p.get('bid') and p.get('ask'): per[p['ticker']] = (p['bid'] + p['ask']) / 2
    FR.append((d['ts'], by, cd, per))
TS = [f[0] for f in FR]
print('frames', len(FR), hhmm(TS[0]), '..', hhmm(TS[-1]))
cen = collections.defaultdict(dict)
for ts, by, cd, per in FR:
    for key, ms in by.items():
        c = cross(ms, GAP[key[0]])
        if c is not None: cen[key][ts] = c
def nearest(ser, t, tol=25):
    c = [ts for ts in ser if abs(ts - t) <= tol * 60]
    return min(c, key=lambda ts: abs(ts - t)) if c else None
def last_at_or_before(ser, t):
    c = [ts for ts in ser if ts <= t]; return max(c) if c else None
def first_at_or_after(ser, t, tol=45):
    c = [ts for ts in ser if t <= ts <= t + tol * 60]; return min(c) if c else None
# ---------------- prints (A uses the previous day's print; p is ex post only)
settled = json.load(open('data/meta/settled.json'))
def bracket_from_settled(prefix, evdate):
    yes = []; no = []
    for k, v in settled.items():
        if k.startswith(f'K:{prefix}-{evdate}-'):
            s = float(k.split('-')[-1].lstrip('T')); (yes if v[0] == 1.0 else no).append(s)
    return (max(yes), min(no)) if yes and no else None
GAS_BR = {}; DSL_BR = {}
for day in (22, 23):
    GAS_BR[day] = bracket_from_settled('KXAAAGASD', f'26DEC{day}'); DSL_BR[day] = bracket_from_settled('KXDIESELD', f'26DEC{day}')
GAS_PT = {19: 3.3491, 20: 3.3424, 21: 3.3403}   # AAA page values quoted in OVERREACT-826/828 (second-hand; not re-opened)
DSL_CSV = {}
for r in csv.DictReader(open('research/notes/p4-aaa-history-2026-12-24/diesel_prints.csv')):
    DSL_CSV[int(r['date'][-2:])] = (float(r['lo']), float(r['hi'])) if r['date'].startswith('2026-12') else None
for day in (19, 20, 21): DSL_BR[day] = DSL_CSV[day]
PRINT = {'gas': {}, 'dsl': {}}  # day -> (mid, halfwidth)  dollars
for day in (19, 20, 21): PRINT['gas'][day] = (GAS_PT[day], 0.0)
for day in (22, 23): lo, hi = GAS_BR[day]; PRINT['gas'][day] = ((lo + hi) / 2, (hi - lo) / 2)
for day in (19, 20, 21, 22, 23): lo, hi = DSL_BR[day]; PRINT['dsl'][day] = ((lo + hi) / 2, (hi - lo) / 2)
print('\n== A. prints used (dollars; mid, half-width). 12-19..21 gas = second-hand AAA page values; all other = ledger settled.json bracket midpoints / p4 csv')
for fu in ('gas', 'dsl'):
    for day in sorted(PRINT[fu]): print(' ', fu, f'12-{day}', 'mid %.4f hw %.4f' % PRINT[fu][day])
print('  settled.json brackets (lo,hi]: gas 22', GAS_BR[22], 'gas 23', GAS_BR[23], '| dsl 22', DSL_BR[22], 'dsl 23', DSL_BR[23])
# ---------------- publication clock (state books)
def pubframe(day):
    key = f'26DEC{day}'; rows = []
    for ts, by, cd, per in FR:
        if not (dt(day, 6, 0) <= ts <= dt(day, 11, 0)): continue
        st = {k: v for k, v in cd.items() if k[1] == key}
        dec = sum(1 for v in st.values() if v and max(v) >= .95)
        rows.append((ts, len(st), dec))
    pf = next((ts for ts, n, dec in rows if n < 40 or dec >= 40), None)
    return pf, rows
PUB = {}
print('\n== B. publication clock from the 45 state KXAAAGASCD books (30-min grid: publication is known only to the frame)')
for day in (20, 21, 22, 23, 24):
    pf, rows = pubframe(day); PUB[day] = pf
    print(f'  12-{day}: pub_frame =', hhmm(pf) if pf else 'NOT YET (frames end %s)' % hhmm(TS[-1]),
          '| (frame, books listed, decided>=.95):', [(hhmm(t)[6:], n, d) for t, n, d in rows if dt(day, 7, 0) <= t <= dt(day, 9, 30)])
# ---------------- legs and morning table
LEGS = {  # name: (series, eventdate, fuel)
    'gasW': ('KXAAAGASW', '26DEC28', 'gas'), 'gasM': ('KXAAAGASM', '26DEC31', 'gas'),
    'dslW': ('KXDIESELW', '26DEC28', 'dsl'), 'dslM': ('KXDIESELMON', '26DEC31', 'dsl')}
DAYS = (20, 21, 22, 23)
X = {}
print('\n== C. x = c_D - A (cents). c_D = 0.5 crossing of the D ladder in the last frame <= 04:59Z; A = previous day print (public before 05:00Z). 12-24 is PENDING: its print and post-publication frames do not exist yet')
for fu, ds in (('gas', 'KXAAAGASD'), ('dsl', 'KXDIESELD')):
    for day in DAYS + (24,):
        ser = cen.get((ds, f'26DEC{day}'), {})
        tl = last_at_or_before(ser, dt(day, 4, 59))
        if tl is None: print(' ', fu, day, 'no D centre'); continue
        cD = ser[tl]; A, ahw = PRINT[fu][day - 1]
        X[(fu, day)] = dict(x=100 * (cD - A), cD=cD, frame=tl, A=A, ahw=ahw)
        print(f'  {fu} 12-{day}: A={A:.4f} (+-{100*ahw:.2f}c) c_D={cD:.4f} (frame {hhmm(tl)[6:]}) x={100*(cD-A):+.2f}c  trigger |x|>=0.8c: {abs(100*(cD-A))>=0.8}')
PR = {(fu, d): PRINT[fu][d][0] for fu in ('gas', 'dsl') for d in DAYS if d in PRINT[fu]}   # same-morning print, EX POST ONLY
# ---------------- centre paths
PATH_T = [(6, 30), (7, 30), (8, 32), (9, 32), (10, 4), (12, 0), (14, 0), (16, 0)]
print('\n== D. centre paths (cents relative to the 07:30Z-frame centre) at clock frames; "--" = no two-sided crossing/frame. M centres carry ~0.1c interpolation error (rungs 10c apart)')
MV = {}
for name, (sr, ev, fu) in LEGS.items():
    ser = cen.get((sr, ev), {})
    for day in DAYS + (24,):
        t0 = nearest(ser, dt(day, 7, 30), 25)
        if t0 is None: continue
        row = []
        for h, m in PATH_T:
            t = nearest(ser, dt(day, h, m), 25 if h < 12 else 40)
            row.append(None if t is None or dt(day, h, m) > TS[-1] else 100 * (ser[t] - ser[t0]))
        print(f'  {name} 12-{day} 07:30 centre {ser[t0]:.4f} (frame {hhmm(t0)[6:]}):', ['--' if v is None else round(v, 2) for v in row], '(' + ' '.join('%02d%02d' % p for p in PATH_T) + ')')
        rec = dict(c0=ser[t0], t0=t0)
        t12 = nearest(ser, dt(day, 12, 0), 40)
        if t12 is not None and dt(day, 12, 0) <= TS[-1]: rec['v1'] = 100 * (ser[t12] - ser[t0])
        pf = PUB.get(day)
        if pf is not None:
            tpre = last_at_or_before(ser, pf - 1); tpost = first_at_or_after(ser, pf + 90 * 60, 60)
            if tpre is not None and tpost is not None: rec['v2'] = 100 * (ser[tpost] - ser[tpre]); rec['tpre'] = hhmm(tpre); rec['tpost'] = hhmm(tpost)
        for nm, a, b in (('pre', (4, 59), (7, 30)), ('post', (12, 0), (16, 0))):
            ta = last_at_or_before(ser, dt(day, *a)); tb = nearest(ser, dt(day, *b), 40)
            if ta is not None and tb is not None and dt(day, *b) <= TS[-1] and tb > ta: rec['pl_' + nm] = 100 * (ser[tb] - ser[ta])
        if (fu, day) in PR: rec['s'] = 100 * (PR[(fu, day)] - rec['c0'])
        MV[(name, day)] = rec
print('  V2 frames used (pre -> post):', {f'{k[0]} {k[1]}': (v['tpre'][6:], v['tpost'][6:]) for k, v in MV.items() if 'v2' in v})
# ---------------- control windows / noise floor
def windows(ser, hours):
    out = []
    for t in sorted(ser):
        te = nearest(ser, t + hours * 3600, 15)
        if te is None or te <= t: continue
        d0 = datetime.datetime.fromtimestamp(t, UTC); ov = False
        for off in (-1, 0, 1):
            base = datetime.datetime(d0.year, d0.month, d0.day, tzinfo=UTC) + datetime.timedelta(days=off)
            a = (base + datetime.timedelta(hours=7, minutes=30)).timestamp(); b = (base + datetime.timedelta(hours=10)).timestamp()
            if t < b and te > a: ov = True
        out.append((t, 100 * (ser[te] - ser[t]), ov))
    return out
NOISE = {}
print('\n== E. noise floor: sd of centre changes over windows that do not touch 07:30-10:00Z (overlapping windows, effective n much smaller; they contain real wholesale moves)')
for name, (sr, ev, fu) in LEGS.items():
    ser = cen.get((sr, ev), {})
    for hrs in (4.5, 2.5):
        w = windows(ser, hrs); ctl = [v for t, v, ov in w if not ov]
        NOISE[(name, hrs)] = S.stdev(ctl)
        print(f'  {name} {hrs}h windows: control n={len(ctl)} sd={S.stdev(ctl):.2f}c mean|chg|={S.mean(abs(v) for v in ctl):.2f}c')
print('\n== F. is there a lump? publication-window move vs the control-window |move| distribution (same leg, same window length)')
for name, (sr, ev, fu) in LEGS.items():
    ser = cen.get((sr, ev), {})
    for key, hrs in (('v1', 4.5), ('v2', 2.5)):
        ctl = [abs(v) for t, v, ov in windows(ser, hrs) if not ov]
        for day in DAYS:
            r = MV.get((name, day), {})
            if key in r:
                pct = 100 * sum(1 for c in ctl if c < abs(r[key])) / len(ctl)
                print(f'  {name} {key} 12-{day}: move {r[key]:+.2f}c  |move| percentile among {len(ctl)} control windows: {pct:.0f}  (noise sd {NOISE[(name,hrs)]:.2f}c)')
# ---------------- slope machinery
T95 = {1: 6.314, 2: 2.920, 3: 2.353, 4: 2.132, 5: 2.015}
def slope(pts):
    sxx = sum(x * x for x, y in pts); sxy = sum(x * y for x, y in pts)
    return sxy / sxx if sxx > 0 else None
def boot(pts):
    n = len(pts); bs = []
    for idx in itertools.product(range(n), repeat=n):
        b = slope([pts[i] for i in idx])
        if b is not None: bs.append(b)
    bs.sort(); q = lambda p: bs[min(len(bs) - 1, int(p * len(bs)))]
    return q(0.05), q(0.95), len(bs)
def report(label, pts, noise_sd):
    n = len(pts)
    if n == 0: print(' ', label, 'n=0'); return None
    b = slope(pts); sxx = sum(x * x for x, y in pts); agree = sum(1 for x, y in pts if x * y > 0)
    se_n = noise_sd / math.sqrt(sxx)
    if n >= 2:
        se_r = math.sqrt(sum((y - b * x) ** 2 for x, y in pts) / (n - 1) / sxx); t = T95.get(n - 1, 1.645); lo, hi, nb = boot(pts)
        tail = f'b+t*SE_res {b+t*se_r:+.2f}'
    else: se_r = lo = hi = nb = float('nan'); tail = 'SE_res n/a'
    print(f'  {label}: n={n} b={b:+.3f} sign-agree {agree}/{n} | SE_noise {se_n:.2f} SE_res {se_r:.2f} | 1-sided 95% upper: b+1.645*SE_noise {b+1.645*se_n:+.2f}, {tail} | SUPPORT test b-1.645*SE_noise {b-1.645*se_n:+.2f} (needs >= +0.33) | exact boot 5/95% {lo:+.2f}/{hi:+.2f} ({nb}) | pts', [(round(x, 2), round(y, 2)) for x, y in pts])
    return b
print('\n== G. S1 slopes (cents of centre move per cent of x), OLS through the origin; cluster = morning')
for var, key, hrs in (('V1', 'v1', 4.5), ('V2', 'v2', 2.5)):
    print(f' {var}: window key {key}')
    for name, (sr, ev, fu) in LEGS.items():
        pts = [(X[(fu, d)]['x'], MV[(name, d)][key]) for d in DAYS if (name, d) in MV and key in MV[(name, d)] and (fu, d) in X]
        report(f'{var} {name}', pts, NOISE[(name, hrs)])
    byday = {}
    for d in DAYS:
        for name, (sr, ev, fu) in LEGS.items():
            if (name, d) in MV and key in MV[(name, d)] and (fu, d) in X: byday.setdefault(d, []).append((X[(fu, d)]['x'], MV[(name, d)][key]))
    ds_ = sorted(byday); allpts = [p for d in ds_ for p in byday[d]]; bs = []
    for idx in itertools.product(range(len(ds_)), repeat=len(ds_)):
        bb = slope([p for i in idx for p in byday[ds_[i]]])
        if bb is not None: bs.append(bb)
    bs.sort()
    print(f'  {var} POOLED all legs (leg-mornings={len(allpts)}, clusters=mornings {len(ds_)}): b={slope(allpts):+.3f}; exact boot over mornings 5/95% {bs[int(.05*len(bs))]:+.2f}/{bs[min(len(bs)-1,int(.95*len(bs)))]:+.2f} ({len(bs)} resamples)')
print(' V3: regressor s = print - leg centre at 07:30Z (EX POST; descriptive), window = V1 window')
for name, (sr, ev, fu) in LEGS.items():
    pts = [(MV[(name, d)]['s'], MV[(name, d)]['v1']) for d in DAYS if (name, d) in MV and 's' in MV[(name, d)] and 'v1' in MV[(name, d)]]
    print(f'  V3 {name}: (s, move) points', [(round(a, 2), round(b_, 2)) for a, b_ in pts], '| slope through origin %+.3f' % slope(pts) if pts else '')
    if len(pts) >= 3:
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; mx = S.mean(xs); my = S.mean(ys)
        print(f'      with intercept: slope {sum((a-mx)*(b_-my) for a,b_ in pts)/sum((a-mx)**2 for a in xs):+.3f}, corr {S.correlation(xs, ys):+.2f} (n={len(pts)})')
print(' Placebo windows (not variants): slope of the 04:59->07:30 and 12:00->16:00 centre changes on x')
for pl in ('pl_pre', 'pl_post'):
    for name, (sr, ev, fu) in LEGS.items():
        pts = [(X[(fu, d)]['x'], MV[(name, d)][pl]) for d in DAYS if (name, d) in MV and pl in MV[(name, d)] and (fu, d) in X]
        if pts: print(f'  {pl} {name}: n={len(pts)} b={slope(pts):+.3f}', [(round(a, 2), round(b_, 2)) for a, b_ in pts])
print('\n== H. minimum detectable slope, idea formula 2.49*s_e/(s_x*sqrt(n)), s_e = control noise floor (4.5h), s_x = rms of observed x')
xs = [X[(fu, d)]['x'] for fu in ('gas', 'dsl') for d in DAYS if (fu, d) in X]; sx = math.sqrt(sum(v * v for v in xs) / len(xs))
print(f'  rms x over {len(xs)} fuel-mornings = {sx:.2f}c (the idea assumed 0.7c)')
for name in LEGS:
    se_ = NOISE[(name, 4.5)]
    print(f'  {name}: s_e={se_:.2f}c  MDE n=4: {2.49*se_/(sx*math.sqrt(4)):.2f}  n=14: {2.49*se_/(sx*math.sqrt(14)):.2f}  n=24: {2.49*se_/(sx*math.sqrt(24)):.2f}   (break-even slope ~0.33; idea assumed s_e 0.2c)')
# ---------------- wholesale control
print('\n== I. wholesale control: RBOB / ULSD perp mid change (cents/gal) over the V1 window vs the leg move (sign check, descriptive)')
def perp_chg(tick, day, a, b):
    ser = {ts: per[tick] for ts, by, cd, per in FR if tick in per}
    ta = nearest(ser, dt(day, *a), 25); tb = nearest(ser, dt(day, *b), 40)
    return None if ta is None or tb is None else 100 * (ser[tb] - ser[ta])
WH = {}
for name, (sr, ev, fu) in LEGS.items():
    tick = 'KXRBOBFUTURE' if fu == 'gas' else 'KXDIESELFUTURE'
    for d in DAYS:
        if (name, d) in MV and 'v1' in MV[(name, d)]:
            w = perp_chg(tick, d, (7, 30), (12, 0)); WH[(name, d)] = w; xx = X[(fu, d)]['x']
            print(f'  {name} 12-{d}: leg move {MV[(name,d)]["v1"]:+.2f}c | wholesale {tick} {None if w is None else round(w,2)} | x {xx:+.2f} | sign(move)=sign(wholesale): {None if w is None else (MV[(name,d)]["v1"]*w>0)} | sign(move)=sign(x): {MV[(name,d)]["v1"]*xx>0}')
aw = [(MV[k]['v1'] * WH[k] > 0) for k in WH if WH[k] is not None]; ax = [(MV[(n, d)]['v1'] * X[(LEGS[n][2], d)]['x'] > 0) for (n, d) in WH]
print(f'  sign agreement with wholesale {sum(aw)}/{len(aw)} leg-mornings; with x {sum(ax)}/{len(ax)} leg-mornings (legs of one morning are not independent; independent mornings: 4 for M, 2 for W)')
# ---------------- S2 taker trades
print('\n== J. S2 taker markout: entry = first frame >= 05:00Z (<=45 min later), rung of the leg nearest 50c by mid (two-sided), direction sign(x), buy at the ask (YES at ya, NO at 1-yb);')
print('      exit = first frame >= 10:00Z on the same rung at the bid (YES at yb, NO at 1-ya). Taker fee per leg = ceil(0.07*C*P*(1-P)) at C=100 lots, in cents per contract. triggered = |x| >= 0.8c')
def fee(C, P): return math.ceil(round(0.07 * C * P * (1 - P) * 100, 9))   # cents for C contracts
TR = []
for name, (sr, ev, fu) in LEGS.items():
    for d in DAYS:
        if (fu, d) not in X: continue
        x = X[(fu, d)]['x']; key = (sr, ev)
        fe = [f for f in FR if dt(d, 5, 0) <= f[0] <= dt(d, 5, 0) + 45 * 60 and key in f[1]]
        fx = [f for f in FR if dt(d, 10, 0) <= f[0] <= dt(d, 10, 0) + 45 * 60 and key in f[1]]
        if not fe or not fx: continue
        fe = fe[0]; fx = fx[0]; best = None
        for m in fe[1][key]:
            if m.get('yb') is None or m.get('ya') is None: continue
            mid = (m['yb'] + m['ya']) / 2
            if best is None or abs(mid - .5) < abs(best[0] - .5): best = (mid, m)
        if best is None: continue
        m0 = best[1]; mx_ = next((m for m in fx[1][key] if m['id'] == m0['id']), None); side = 'YES' if x > 0 else 'NO'
        pe = m0['ya'] if side == 'YES' else 1 - m0['yb']; sz = m0.get('yas') if side == 'YES' else m0.get('ybs')
        row = dict(leg=name, day=d, x=x, trig=abs(x) >= 0.8, rung=m0['id'].split('-')[-1], side=side, entry=hhmm(fe[0])[6:], exit=hhmm(fx[0])[6:], pe=pe, depth=sz)
        if mx_ is None or mx_.get('yb') is None or mx_.get('ya') is None:
            row['note'] = 'no two-sided exit quote on that rung'; TR.append(row); continue
        px = mx_['yb'] if side == 'YES' else 1 - mx_['ya']
        mid_e = (m0['yb'] + m0['ya']) / 2 if side == 'YES' else 1 - (m0['yb'] + m0['ya']) / 2
        mid_x = (mx_['yb'] + mx_['ya']) / 2 if side == 'YES' else 1 - (mx_['yb'] + mx_['ya']) / 2
        gross = 100 * (px - pe); mid_gross = 100 * (mid_x - mid_e); fc = (fee(100, pe) + fee(100, px)) / 100
        row.update(px=px, gross=gross, mid_gross=mid_gross, hs_cost=mid_gross - gross, fee=fc, net=gross - fc); TR.append(row)
for r in TR:
    if 'net' in r:
        print(f"  {r['leg']} 12-{r['day']} x={r['x']:+.2f} trig={str(r['trig']):5} rung {r['rung']:>6} {r['side']:3} {r['entry']}->{r['exit']} pay {r['pe']:.2f} sell {r['px']:.2f} depth_in {r['depth']} | mid-to-mid {r['mid_gross']:+.1f}c, half-spreads -{r['hs_cost']:.1f}c, fees -{r['fee']:.2f}c, NET {r['net']:+.2f}c")
    else: print('  ', r['leg'], r['day'], r['note'])
def summarize(rows, label):
    rows = [r for r in rows if 'net' in r]
    if not rows: print(' ', label, ': no rows'); return
    byd = collections.defaultdict(list)
    for r in rows: byd[r['day']].append(r['net'])
    cl = [S.mean(v) for v in byd.values()]
    s = f'  {label}: rows {len(rows)}, clusters (mornings) {len(cl)}, mean of morning-means {S.mean(cl):+.2f}c'
    if len(cl) >= 3:
        sd = S.stdev(cl); t = T95[len(cl) - 1]; s += f', sd {sd:.1f}, one-sided 95% upper bound {S.mean(cl)+t*sd/math.sqrt(len(cl)):+.2f}c, lower {S.mean(cl)-t*sd/math.sqrt(len(cl)):+.2f}c'
    else: s += f' (clusters < 3: no interval; range {min(cl):+.1f}..{max(cl):+.1f})'
    print(s)
print(' S2 as defined by the idea = W rung, triggered mornings:')
summarize([r for r in TR if r['trig'] and r['leg'].endswith('W')], 'W triggered')
summarize([r for r in TR if r['leg'].endswith('W')], 'W all mornings (untriggered included)')
summarize([r for r in TR if r['trig']], 'all legs triggered')
summarize(TR, 'all legs all rows')
# centre move in direction of x vs break-even
print('\n== K. centre move in the direction of x (V1 window) per leg-morning, cents; positive = followed x. Break-even on W about 0.3-0.5c')
for name, (sr, ev, fu) in LEGS.items():
    print(' ', name, [(d, round(math.copysign(1, X[(fu, d)]['x']) * MV[(name, d)]['v1'], 2)) for d in DAYS if (name, d) in MV and 'v1' in MV[(name, d)]])
# ---------------- extra descriptive blocks
print('\n== L. pooled lump size: mean percentile of the publication-window |move| among control windows (null = 50; legs of one morning are correlated, so the sampling sd of the mean is wider than 29/sqrt(12) = 8.4)')
for key, hrs in (('v1', 4.5), ('v2', 2.5)):
    pcs = []
    for name, (sr, ev, fu) in LEGS.items():
        ctl = [abs(v) for t, v, ov in windows(cen.get((sr, ev), {}), hrs) if not ov]
        for day in DAYS:
            r = MV.get((name, day), {})
            if key in r: pcs.append(100 * sum(1 for c in ctl if c < abs(r[key])) / len(ctl))
    print(f'  {key}: {len(pcs)} leg-mornings (4 mornings), mean percentile {S.mean(pcs):.0f}, median {S.median(pcs):.0f}, share above 90th: {sum(1 for p_ in pcs if p_>90)}/{len(pcs)}')
print('\n== M. print vs the D ladder it was predicted by (ex post, cents): p - c_D and p - A')
for fu in ('gas', 'dsl'):
    for d in DAYS:
        if (fu, d) in PR: print(f'  {fu} 12-{d}: p-c_D {100*(PR[(fu,d)]-X[(fu,d)]["cD"]):+.2f}  p-A {100*(PR[(fu,d)]-X[(fu,d)]["A"]):+.2f}  x {X[(fu,d)]["x"]:+.2f}')
print('\n== N. implied net edge of the pre-registered W trade at the trigger size from the slope (gas W, wall measured on the 12-22 entry: spread 1.0c + fees 3.39c = 4.39c; rung slope 0.110 prob per 1c of centre, i.e. 11c of price per 1c)')
wall = 1.0 + 3.39; rs = 11.0; be = wall / rs
print(f'  break-even centre move {be:.2f}c; at |x|=1.22c that is a slope of {be/1.22:.2f}')
b_ = slope([(X[("gas", d)]["x"], MV[("gasW", d)]["v1"]) for d in (22, 23)]); sxx = sum(X[("gas", d)]["x"] ** 2 for d in (22, 23)); se_ = NOISE[("gasW", 4.5)] / math.sqrt(sxx)
for lab, bb in (('central', b_), ('1-sided 95% upper (noise-floor SE)', b_ + 1.645 * se_), ('lower', b_ - 1.645 * se_)):
    print(f'  gasW V1 b {lab}: {bb:+.2f} -> expected centre move at |x|=1.22c {bb*1.22:+.2f}c -> net edge {(bb*1.22-be)*rs:+.1f}c per contract (before wholesale noise of +-{NOISE[("gasW",4.5)]*rs:.0f}c per contract per morning)')
json.dump(dict(MV={f'{k[0]}|{k[1]}': v for k, v in MV.items()}, X={f'{k[0]}|{k[1]}': v for k, v in X.items()}, TR=TR, PUB={str(k): v for k, v in PUB.items()}),
          open('research/notes/p8-828-print-morning-lump.json', 'w'), indent=1, default=str)
