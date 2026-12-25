"""p3-ladder-calibration-A-2026-12-25: is the KXNATGASD ladder's own fitted normal calibrated to the realised settle at fixed lead times?
Measurement only; no bot; no edge claimed.  stdlib only, deterministic, read-only on data/, no network.
Run from the repo root:  python3 -I research/notes/p3-ladder-calibration-A-2026-12-25.py
Everything (leads 24/12/6/3/1 h, 25-min frame window, rung filter, rms<=0.03, z, PIT, z_perp, IV/RV, pooled statistics, power, the one named
EXPLORATORY variant, the defect checklist) is fixed in p3-ladder-calibration-A-2026-12-25.prereg.txt, written before any outcome or statistic existed.
The verified settle brackets are typed in AFTER the frame section is printed; nothing in the frame section depends on them.
"""
import gzip, json, glob, math, os, datetime, collections, statistics as st
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
UTC = datetime.timezone.utc
U = lambda ts: datetime.datetime.fromtimestamp(ts, UTC)
fmt = lambda ts: U(ts).strftime('%m-%d %H:%MZ')
LEADS = [24, 12, 6, 3, 1]
DAYS = ['26DEC2117', '26DEC2217', '26DEC2317', '26DEC2417']
CLOSE = {d: datetime.datetime(2026, 12, int(d[5:7]), 22, 0, tzinfo=UTC).timestamp() for d in DAYS}
WIN = 25 * 60

# ---------- Nelder-Mead normal fit (verbatim from p3-natgas-wing-no-score-2026-12-25.py) ----------
def nm(f, x0, step, it=600):
    n = len(x0); S = [list(x0)] + [[x0[j] + (step[j] if j == i else 0) for j in range(n)] for i in range(n)]
    V = [f(s) for s in S]
    for _ in range(it):
        o = sorted(range(n + 1), key=lambda i: V[i]); S = [S[i] for i in o]; V = [V[i] for i in o]
        c = [sum(S[i][j] for i in range(n)) / n for j in range(n)]
        r = [c[j] + (c[j] - S[-1][j]) for j in range(n)]; fr = f(r)
        if fr < V[0]:
            e = [c[j] + 2 * (c[j] - S[-1][j]) for j in range(n)]; fe = f(e)
            S[-1], V[-1] = (e, fe) if fe < fr else (r, fr)
        elif fr < V[-2]: S[-1], V[-1] = r, fr
        else:
            k = [c[j] + 0.5 * (S[-1][j] - c[j]) for j in range(n)]; fk = f(k)
            if fk < V[-1]: S[-1], V[-1] = k, fk
            else:
                for i in range(1, n + 1):
                    S[i] = [S[0][j] + 0.5 * (S[i][j] - S[0][j]) for j in range(n)]; V[i] = f(S[i])
    i = min(range(n + 1), key=lambda i: V[i]); return S[i], V[i]
def fit(pts):
    pts = sorted(pts); K = [k for k, _ in pts]; P = [p for _, p in pts]
    mu0 = K[0]
    if P[0] >= 0.5 >= P[-1]:
        for i in range(len(K) - 1):
            if P[i] >= 0.5 >= P[i + 1]:
                mu0 = K[i] if P[i] == P[i + 1] else K[i] + (P[i] - 0.5) / (P[i] - P[i + 1]) * (K[i + 1] - K[i]); break
    elif P[0] < 0.5: mu0 = K[0]
    else: mu0 = K[-1]
    sd0 = max((K[-1] - K[0]) / 3, 1e-9); best = None
    for s0 in (sd0 * .3, sd0, sd0 * 3):
        f = lambda x: sum((1 - Phi((k - x[0]) / max(abs(x[1]), 1e-9)) - p) ** 2 for k, p in zip(K, P))
        x, v = nm(f, [mu0, s0], [sd0 * .2, sd0 * .2])
        if best is None or v < best[1]: best = (x, v)
    return best[0][0], abs(best[0][1]), math.sqrt(best[1] / len(K))

# ---------- chi-square (stdlib) ----------
def gser(a, x):
    if x <= 0: return 0.0
    ap = a; s = d = 1.0 / a
    for _ in range(2000):
        ap += 1; d *= x / ap; s += d
        if abs(d) < abs(s) * 1e-15: break
    return s * math.exp(-x + a * math.log(x) - math.lgamma(a))
def gcf(a, x):
    tiny = 1e-300; b = x + 1 - a; c = 1 / tiny; d = 1 / b; h = d
    for i in range(1, 2000):
        an = -i * (i - a); b += 2; d = an * d + b; d = tiny if abs(d) < tiny else d
        c = b + an / c; c = tiny if abs(c) < tiny else c
        d = 1 / d; de = d * c; h *= de
        if abs(de - 1) < 1e-15: break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h
def chi2cdf(x, n):
    if x <= 0: return 0.0
    a = n / 2.0; y = x / 2.0
    return gser(a, y) if y < a + 1 else 1.0 - gcf(a, y)
def chi2q(p, n):
    lo, hi = 0.0, 10.0 * n + 100
    for _ in range(200):
        mid = (lo + hi) / 2
        if chi2cdf(mid, n) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2
def min_days(r, tail):
    """smallest n with power>=0.8 to detect rms z = r at one-sided 5% (exact chi-square, H0 variance 1, mean known 0)"""
    for n in range(1, 2000):
        if tail == 'low':   # reject if sum z^2 <= chi2_{n,0.05}; under H1 sum z^2 = r^2 * chi2_n
            pw = chi2cdf(chi2q(0.05, n) / (r * r), n)
        else:               # reject if sum z^2 >= chi2_{n,0.95}
            pw = 1 - chi2cdf(chi2q(0.95, n) / (r * r), n)
        if pw >= 0.80: return n, pw
    return None, None

# ---------- load frames ----------
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
FR = []
for fp in files:
    d = json.load(gzip.open(fp)); d['_fp'] = fp; FR.append(d)
FR.sort(key=lambda d: d['ts'])
print('p3-ladder-calibration-A-2026-12-25  (python3 -I; stdlib; read-only)')
print('frames: %d files, first %s (%s), last %s (%s)' % (len(FR), fmt(FR[0]['ts']), FR[0]['_fp'], fmt(FR[-1]['ts']), FR[-1]['_fp']))
CAND = {int(r[0]): r for r in json.load(open('data/cache/perp_candles.json'))['candles']['KXHHGASFUTURE']}

def ladder(d, day):
    return [m for m in d['markets'] if m.get('series') == 'KXNATGASD' and m.get('event') == 'K:KXNATGASD-' + day]

def cell(day, L, spread_cap, rms_cap):
    close = CLOSE[day]; tgt = close - L * 3600
    cands = [d for d in FR if d['ts'] <= tgt]
    if not cands: return dict(day=day, L=L, status='MISSING: no frame at or before target')
    d = cands[-1]
    out = dict(day=day, L=L, tgt=tgt, ts=d['ts'], lag=(tgt - d['ts']) / 60.0, fp=d['_fp'], ok=d.get('ok'))
    if tgt - d['ts'] > WIN: out['status'] = 'MISSING: latest frame %.1f min before target (>25)' % out['lag']; return out
    if not d.get('ok'): out['status'] = 'MISSING: frame ok flag false'; return out
    M = [m for m in ladder(d, day) if m.get('yb') is not None and m.get('ya') is not None and (m.get('strike') or {}).get('floor') is not None]
    out['nquoted'] = len(M)
    if not M: out['status'] = 'MISSING: no rungs of the event with both quotes'; return out
    pts = [(m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in M if m['ya'] - m['yb'] <= spread_cap and 0.03 < (m['yb'] + m['ya']) / 2 < 0.97]
    out['npts'] = len(pts)
    if len(pts) < 3: out['status'] = 'MISSING: only %d rungs pass spread/mid filter' % len(pts); return out
    mm, ss, rms = fit(pts); out.update(m=mm, s=ss, rms=rms)
    if rms > rms_cap: out['status'] = 'MISSING: fit rms %.4f > %.2f' % (rms, rms_cap); return out
    out['status'] = 'OK'
    p = d['perps'].get('P:KXHHGASFUTURE')
    if p:
        out['perp_open'] = p.get('open'); out['perp_ref'] = p['ref'] / p['cs'] if p.get('ref') is not None else None
        out['perp_last'] = p['last'] / p['cs'] if p.get('last') is not None else None
    out['iv'] = ss / (mm * math.sqrt(L / 8760.0))
    # realised vol of the perp hourly candles over the same L hours (ts = candle END, P8 convention)
    cl = [CAND.get(int(close - h * 3600)) for h in range(L, -1, -1)]
    if any(c is None for c in cl): out['rv'] = None; out['rvnote'] = 'candle missing'
    elif L < 3: out['rv'] = None; out['rvnote'] = 'n<3 returns'
    else:
        r = [math.log(cl[i + 1][4] / cl[i][4]) for i in range(L)]
        z0 = sum(1 for x in r if x == 0.0)
        out['nzero'] = z0
        if z0 > L / 2: out['rv'] = None; out['rvnote'] = 'perp stale/closed (%d of %d returns exactly 0)' % (z0, L)
        else: out['rv'] = math.sqrt(8760.0 * sum(x * x for x in r) / L); out['rvnote'] = 'ok (%d zero returns of %d)' % (z0, L)
    return out

def frame_section(label, spread_cap, rms_cap):
    print('\n' + '=' * 110 + '\nFRAME SECTION (no outcomes): %s  [spread<=%.2f, mid in (0.03,0.97), >=3 rungs, rms<=%.2f]' % (label, spread_cap, rms_cap))
    cells = {}
    print('%-10s %2s %-12s %5s %4s %4s %9s %8s %7s %6s %6s %9s %9s %8s %8s  %s' % ('day', 'L', 'frame', 'lag', 'nq', 'npt', 'median', 'sd', 'rms', 'open', 'ok', 'perp_ref', 'perp_last', 'IV', 'RV', 'status/rv'))
    for day in DAYS:
        for L in LEADS:
            c = cell(day, L, spread_cap, rms_cap); cells[(day, L)] = c
            if c['status'] == 'OK':
                print('%-10s %2d %-12s %5.1f %4d %4d %9.4f %8.4f %7.4f %6s %6s %9s %9s %8.3f %8s  %s' % (
                    day, L, fmt(c['ts']), c['lag'], c['nquoted'], c['npts'], c['m'], c['s'], c['rms'], c.get('perp_open'), c['ok'],
                    '%.4f' % c['perp_ref'] if c.get('perp_ref') is not None else '-', '%.4f' % c['perp_last'] if c.get('perp_last') is not None else '-',
                    c['iv'], '%.3f' % c['rv'] if c.get('rv') is not None else '-', c.get('rvnote')))
            else:
                print('%-10s %2d %-12s %5s %4s %4s %s' % (day, L, fmt(c['ts']) if 'ts' in c else '-', '%.1f' % c['lag'] if 'lag' in c else '-', c.get('nquoted', '-'), c.get('npts', '-'), c['status']))
    return cells

CP = frame_section('PRIMARY (pre-registered)', 0.10, 0.03)
CE = frame_section('EXPLORATORY variant (pre-named: spread<=0.20, rms<=0.05)', 0.20, 0.05)

# ---------- defect checklist (facts) ----------
print('\n' + '=' * 110 + '\nDATA-DEFECT CHECKLIST (facts from frames; no outcomes)')
print('frames ok=False: %d of %d' % (sum(1 for d in FR if not d.get('ok')), len(FR)))
ts = [d['ts'] for d in FR]
print('non-increasing/duplicate ts in sorted order: %d' % sum(1 for a, b in zip(ts, ts[1:]) if b <= a))
gaps = [(a, b) for a, b in zip(ts, ts[1:]) if b - a > 45 * 60]
print('gaps > 45 min between consecutive frames: %d' % len(gaps)); [print('   %s -> %s (%.0f min)' % (fmt(a), fmt(b), (b - a) / 60)) for a, b in gaps]
dg = [b - a for a, b in zip(ts, ts[1:])]; print('frame spacing (min): median %.1f, min %.1f, max %.1f' % (st.median(dg) / 60, min(dg) / 60, max(dg) / 60))
mis = 0
for d in FR:
    hh = os.path.basename(d['_fp'])[:4]; fdate = os.path.basename(os.path.dirname(d['_fp']))
    fts = datetime.datetime.strptime(fdate + ' ' + hh, '%Y-%m-%d %H%M').replace(tzinfo=UTC).timestamp()
    if abs(fts - d['ts']) > 600: mis += 1
print('frames whose ts differs from the filename date/HHMM by > 10 min: %d' % mis)
nd = sum(1 for d in FR for m in d['markets'] if m.get('series') == 'KXNATGASD')
print('KXNATGASD market-rows across all frames: %d' % nd)
cross = 0; badp = 0; badclose = collections.Counter(); types = collections.Counter(); mono = collections.Counter(); monoframes = collections.defaultdict(list)
for d in FR:
    for day in DAYS:
        L_ = [m for m in ladder(d, day)]
        for m in L_:
            types[(m.get('strike') or {}).get('type')] += 1
            if m.get('yb') is not None and m.get('ya') is not None:
                if m['yb'] > m['ya']: cross += 1
                if not (0 <= m['yb'] <= 1 and 0 <= m['ya'] <= 1): badp += 1
            if m.get('close') != CLOSE[day]: badclose[day] += 1
        q = sorted([(m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in L_ if m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.10 and 0.03 < (m['yb'] + m['ya']) / 2 < 0.97])
        v = sum(1 for a, b in zip(q, q[1:]) if b[1] > a[1] + 1e-12)
        if v: mono[day] += 1; monoframes[day].append(fmt(d['ts']))
print('crossed quotes (yb>ya) on target ladders: %d ; quotes outside [0,1]: %d' % (cross, badp))
print('strike types seen on target events:', dict(types))
print("market 'close' field != 22:00Z of ticker date (rows):", dict(badclose) or 'none')
print('frames (per day) where filtered-rung mids are NON-monotone in strike:', {k: '%d frames (e.g. %s)' % (v, monoframes[k][:3]) for k, v in mono.items()} or 'none')
# perp: open flag by weekday, stale ref
op = collections.defaultdict(lambda: [0, 0]); stale = 0; prev = None; nref = 0
for d in FR:
    p = d['perps'].get('P:KXHHGASFUTURE')
    if not p: continue
    wd = U(d['ts']).strftime('%a'); op[wd][0] += 1; op[wd][1] += 1 if p.get('open') else 0
    if prev is not None and not p.get('open') and not prev.get('open') and p.get('ref') == prev.get('ref'): stale += 1
    prev = p
print('HH perp frames by weekday (frames, open): ' + ', '.join('%s %d/%d' % (k, v[0], v[1]) for k, v in sorted(op.items())))
print('HH perp: consecutive closed frames with identical ref (stale ref): %d' % stale)
print('frames lacking P:KXHHGASFUTURE: %d' % sum(1 for d in FR if 'P:KXHHGASFUTURE' not in d['perps']))
# candle alignment check: which convention does ts follow?
a_end = []; a_start = []
for d in FR:
    p = d['perps'].get('P:KXHHGASFUTURE'); h = int(d['ts']) // 3600 * 3600
    if p and p.get('open') and 0 <= d['ts'] - h <= 180 and p.get('last'):
        e = CAND.get(h); s_ = CAND.get(h + 3600)
        if e and s_: a_end.append(abs(p['last'] - e[4])); a_start.append(abs(p['last'] - s_[4]))
if a_end: print('candle ts alignment (n=%d frames within 3 min after the hour, perp open): median |frame last - close[ts=h]| = %.5f (END convention) vs |frame last - close[ts=h+1h]| = %.5f (START convention)' % (len(a_end), st.median(a_end), st.median(a_start)))
hh = [r for r in CAND.values()]; print('HH candles: %d, from %s to %s; hourly spacing breaks: %d' % (len(CAND), fmt(min(CAND)), fmt(max(CAND)), sum(1 for a, b in zip(sorted(CAND), sorted(CAND)[1:]) if b - a != 3600)))
print('primary-cell failures by reason:', dict(collections.Counter(c['status'].split(':')[0] + ':' + c['status'].split(':')[1].split(' ')[1] if c['status'] != 'OK' else 'OK' for c in CP.values())))


# cell-level defect facts (frame-only)
print('\ncell-level facts (primary cells): filtered-rung mid non-monotone pairs / pairs, and rungs dropped by the spread cap among quoted rungs with 0.03<mid<0.97')
for (day, L), c in sorted(CP.items()):
    if 'ts' not in c or 'nquoted' not in c: continue
    d = [f for f in FR if f['ts'] == c['ts']][0]
    M = [m for m in ladder(d, day) if m.get('yb') is not None and m.get('ya') is not None]
    inband = [m for m in M if 0.03 < (m['yb'] + m['ya']) / 2 < 0.97]
    q = sorted((m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in inband if m['ya'] - m['yb'] <= 0.10)
    nm_ = sum(1 for a, b in zip(q, q[1:]) if b[1] > a[1] + 1e-12)
    print('  %s L=%2d %s: quoted %d, in-band %d, pass spread %d, non-monotone pairs %d/%d%s' % (day, L, fmt(c['ts']), len(M), len(inband), len(q), nm_, max(len(q) - 1, 0),
          ('; in-band spreads: ' + ', '.join('%.3f:%.2f' % (m['strike']['floor'], m['ya'] - m['yb']) for m in sorted(inband, key=lambda m: m['strike']['floor']))) if c['status'] != 'OK' and c['status'].startswith('MISSING: only') else ''))
    if c['status'].startswith('MISSING: only'):
        print('     all quoted rungs (strike yb/ya): ' + ', '.join('%.3f %.2f/%.2f' % (m['strike']['floor'], m['yb'], m['ya']) for m in sorted(M, key=lambda m: m['strike']['floor'])))

# ============ OUTCOME JOIN (after the frame section) ============
# Source: Kalshi connector get_market, fetched 2026-12-25T04:00:32Z, all status=finalized.  lower rung result=yes, upper rung result=no.
BR = {'26DEC2117': (3.130, 3.135), '26DEC2217': (3.160, 3.165), '26DEC2317': (3.175, 3.180), '26DEC2417': (3.100, 3.105)}
VERIFIED = {d: True for d in DAYS}
NOTE_BR = {'26DEC2117': (3.130, 3.135), '26DEC2217': (3.160, 3.165), '26DEC2317': (3.175, 3.180), '26DEC2417': (3.100, 3.105)}
print('\n' + '=' * 110 + '\nSETTLEMENT (connector get_market, finalized): bracket (lo, hi]: YES at lo, NO at hi')
for d in DAYS:
    lo, hi = BR[d]
    # adjacency: are there ladder strikes strictly between lo and hi in any frame?
    ks = set()
    for fr in FR:
        for m in ladder(fr, d):
            if m.get('strike') and m['strike'].get('floor') is not None: ks.add(round(m['strike']['floor'], 4))
    between = sorted(k for k in ks if lo + 1e-9 < k < hi - 1e-9)
    print('%s  (%.3f, %.3f]  mid %.4f  verified=%s  matches note=%s  rungs listed in frames strictly between lo and hi: %s  lo/hi seen as rungs: %s/%s' % (
        d, lo, hi, (lo + hi) / 2, VERIFIED[d], BR[d] == NOTE_BR[d], between or 'none', round(lo, 4) in ks, round(hi, 4) in ks))

def table(label, cells):
    print('\n' + '-' * 110 + '\nPER-DAY PER-LEAD (%s): z = (bracket mid - ladder median)/ladder sd ; PIT = Phi(z); z_perp uses perp ref/cs of the same frame if open' % label)
    print('%-10s %2s %9s %8s %8s %8s %7s %9s %9s %8s %8s' % ('day', 'L', 'median', 'sd', 'mid', 'z', 'PIT', 'z_perp', 'perp_ref', 'IV', 'RV'))
    Z = collections.defaultdict(list)
    for day in DAYS:
        mid = sum(BR[day]) / 2
        for L in LEADS:
            c = cells[(day, L)]
            if c['status'] != 'OK' or not VERIFIED[day]:
                print('%-10s %2d   %s' % (day, L, c['status'] if VERIFIED[day] else 'UNVERIFIED day')); continue
            z = (mid - c['m']) / c['s']
            zp = None
            if c.get('perp_open') == 1 and c.get('perp_ref') is not None: zp = (mid - c['perp_ref']) / c['s']
            print('%-10s %2d %9.4f %8.4f %8.4f %+8.3f %7.3f %9s %9s %8.3f %8s' % (day, L, c['m'], c['s'], mid, z, Phi(z), '%+.2f' % zp if zp is not None else 'closed', '%.4f' % c['perp_ref'] if c.get('perp_ref') is not None else '-', c['iv'], '%.3f' % c['rv'] if c.get('rv') is not None else '-'))
            Z[L].append(dict(day=day, z=z, zp=zp, iv=c['iv'], rv=c.get('rv')))
    print('\nPOOLED PER LEAD (%s).  H0: z~N(0,1).  rms<1 = ladder too wide.  p_low=P(chi2_n<=n rms^2), p_high=P(chi2_n>=n rms^2); mean-z stat = mean*sqrt(n) ~ N(0,1) under H0' % label)
    print('%2s %3s %8s %8s %8s %8s %8s %8s | %3s %9s %8s | %8s %8s %8s %4s' % ('L', 'n', 'mean z', 'rms z', 'p_low', 'p_high', 'mean*rt(n)', '', 'n_p', 'mean zp', 'rms zp', 'IVpool', 'RVpool', 'IV/RV', 'nRV'))
    for L in LEADS:
        v = Z[L]; n = len(v)
        if n == 0: print('%2d %3d  no cells' % (L, 0)); continue
        zs = [x['z'] for x in v]; mz = st.mean(zs); rz = math.sqrt(sum(x * x for x in zs) / n)
        pl = chi2cdf(n * rz * rz, n); ph = 1 - pl
        zp = [x['zp'] for x in v if x['zp'] is not None]
        zpm = '%+.2f' % st.mean(zp) if zp else '-'; zpr = '%.2f' % math.sqrt(sum(x * x for x in zp) / len(zp)) if zp else '-'
        both = [x for x in v if x['rv'] is not None]
        if both:
            ivp = math.sqrt(sum(x['iv'] ** 2 for x in both) / len(both)); rvp = math.sqrt(sum(x['rv'] ** 2 for x in both) / len(both))
            vs = '%8.3f %8.3f %8.2f %4d' % (ivp, rvp, ivp / rvp, len(both))
        else:
            vs = '%8s %8s %8s %4d' % ('-', '-', '-', 0)
        print('%2d %3d %+8.3f %8.3f %8.3f %8.3f %8.2f %8s | %3d %9s %8s | %s' % (L, n, mz, rz, pl, ph, mz * math.sqrt(n), '', len(zp), zpm, zpr, vs))
    return Z
Z1 = table('PRIMARY', CP)
Z2 = table('EXPLORATORY variant, reported separately, NOT the result', CE)

print('\n' + '=' * 110 + '\nCLAIM RULE (pre-registered): a calibration / miscalibration claim needs n>=10 independent days AND p<0.05 in the stated direction.')
mx = max([len(v) for v in Z1.values()] or [0]); print('max n_days in any primary lead = %d  ->  %s' % (mx, 'claim allowed only if p<0.05' if mx >= 10 else 'DESCRIPTIVE ONLY: no calibration or miscalibration claim is allowed'))

print('\nMINIMUM INDEPENDENT DAYS (exact chi-square; H0 var 1, z_i iid N(0, r^2), mean known 0; one-sided 5%, 80% power)')
print('  rms 0.8 (ladder too wide): reject if sum z^2 <= chi2_{n,0.05}; power(n)=P(chi2_n <= chi2_{n,0.05}/0.64)')
print('  rms 1.25 (ladder too narrow): reject if sum z^2 >= chi2_{n,0.95}; power(n)=P(chi2_n >= chi2_{n,0.95}/1.5625)')
for r, t in ((0.8, 'low'), (1.25, 'high')):
    n, pw = min_days(r, t); print('  rms %.2f : n_days >= %d (power %.3f)' % (r, n, pw))
for n in (4,):
    for r, t in ((0.8, 'low'), (1.25, 'high')):
        pw = chi2cdf(chi2q(0.05, n) / (r * r), n) if t == 'low' else 1 - chi2cdf(chi2q(0.95, n) / (r * r), n)
        print('  power with n=%d days to detect rms %.2f: %.3f' % (n, r, pw))
print('  size check: P(reject | rms=1), n=4: low %.3f, high %.3f' % (chi2cdf(chi2q(0.05, 4), 4), 1 - chi2cdf(chi2q(0.95, 4), 4)))
print('  centre: detect |mean z| = 0.5 sd (one-sided 5%%, 80%% power): n = ((1.645+0.84)/0.5)^2 = %.1f days; with n=4 the 90%% CI half-width for mean z is 1.645/sqrt(4) = %.2f sd' % (((1.645 + 0.84) / 0.5) ** 2, 1.645 / 2))
print('  rms-z 90%% interval under H0 at n=4: [%.2f, %.2f]' % (math.sqrt(chi2q(0.05, 4) / 4), math.sqrt(chi2q(0.95, 4) / 4)))
