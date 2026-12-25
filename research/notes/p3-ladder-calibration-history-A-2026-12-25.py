"""p3-ladder-calibration-history-A-2026-12-25: is the KXNATGASD ladder's own fitted normal calibrated to the Pyth settle, on Kalshi's own history
(hourly candle closes, engine.panel.history_frames) plus the four recorded days?  Measurement only; no bot; no edge claimed.
stdlib only, deterministic, read-only on data/, no network.   Run from the repo root:  python3 -I research/notes/p3-ladder-calibration-history-A-2026-12-25.py
Every rule (event set, leads, rung filter, fit, statistics, halves, the one exploratory variant) is fixed in
p3-ladder-calibration-history-A-2026-12-25.prereg.txt, written before any fit or statistic existed.  The frame section is printed first and
uses no outcome; the settlement prints are joined afterwards.
"""
import sys, json, math, datetime, collections, statistics as st
sys.path.insert(0, '.')
from engine import panel

DATA = 'data'
UTC = datetime.timezone.utc
U = lambda ts: datetime.datetime.fromtimestamp(ts, UTC)
fmt = lambda ts: U(ts).strftime('%m-%d %H:%MZ')
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
LEADS = [24, 12, 6, 3, 1]
WIN = 25 * 60            # recorded-frame window (earlier A rule)
SPREAD, MINR, RMSCAP = 0.10, 5, 0.03
SPREAD_EXPL = 0.04

# ---------- Nelder-Mead normal fit (verbatim from p3-ladder-calibration-A-2026-12-25.py) ----------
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

# ---------- chi-square and Student t (stdlib) ----------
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
def betacf(a, b, x):
    tiny = 1e-300; qab = a + b; qap = a + 1; qam = a - 1
    c = 1.0; d = 1 - qab * x / qap; d = tiny if abs(d) < tiny else d; d = 1 / d; h = d
    for m in range(1, 2000):
        m2 = 2 * m; aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = tiny if abs(d) < tiny else d; c = 1 + aa / c; c = tiny if abs(c) < tiny else c; d = 1 / d; h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = tiny if abs(d) < tiny else d; c = 1 + aa / c; c = tiny if abs(c) < tiny else c; d = 1 / d; de = d * c; h *= de
        if abs(de - 1) < 1e-15: break
    return h
def betainc(a, b, x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    return bt * betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - bt * betacf(b, a, 1 - x) / b
def tcdf(t, nu):
    p = 0.5 * betainc(nu / 2.0, 0.5, nu / (nu + t * t))
    return 1 - p if t > 0 else p
def tq(p, nu):
    lo, hi = -50.0, 50.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if tcdf(mid, nu) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2
def min_days(r, tail):
    for n in range(1, 2000):
        pw = chi2cdf(chi2q(0.05, n) / (r * r), n) if tail == 'low' else 1 - chi2cdf(chi2q(0.95, n) / (r * r), n)
        if pw >= 0.80: return n, pw
    return None, None
def power(n, r, tail):
    return chi2cdf(chi2q(0.05, n) / (r * r), n) if tail == 'low' else 1 - chi2cdf(chi2q(0.95, n) / (r * r), n)

# ---------- load (read-only) ----------
hm = panel.history_markets(DATA)
PR = panel.prints(DATA)
HIST_EV = {}        # event -> close (from static market records)
for mid, r in hm.items():
    m = r['m']
    if m.get('series') == 'KXNATGASD': HIST_EV.setdefault(m['event'], m['close'])
HF = collections.defaultdict(dict)     # event -> {int(ts): [market rows]}
for fr in panel.history_frames(DATA):
    for m in fr['markets']:
        if m.get('series') == 'KXNATGASD':
            HF[m['event']].setdefault(int(round(fr['ts'])), []).append(m)
RF = collections.defaultdict(list)     # event -> [(ts, ok, [rows])]   (recorded frames)
REC_CLOSE = {}
NREC = 0
for fr in panel.frames(DATA):
    NREC += 1
    byev = collections.defaultdict(list)
    for m in fr['markets']:
        if m.get('series') == 'KXNATGASD':
            byev[m['event']].append(m); REC_CLOSE[m['event']] = m['close']
    for e, rows in byev.items(): RF[e].append((fr['ts'], fr.get('ok'), rows))
CLOSE = dict(HIST_EV); CLOSE.update({e: c for e, c in REC_CLOSE.items() if e not in CLOSE})
# event set: print AND at least one quote frame
quoted = {e for e in CLOSE if HF.get(e) or RF.get(e)}
E = sorted([e for e in quoted if e in PR], key=lambda e: CLOSE[e])
SRC = {e: ('hist' if HF.get(e) else 'rec') for e in E}
NOQ = sorted([e for e in CLOSE if e in PR and e not in quoted], key=lambda e: CLOSE[e])
NOPRINT = sorted([e for e in quoted if e not in PR], key=lambda e: CLOSE[e])

print('p3-ladder-calibration-history-A-2026-12-25  (python3 -I; stdlib; read-only)')
print('history markets %d; history candle frames with KXNATGASD rows over %d events; recorded frames read %d (events with rows: %d)' % (
    len(hm), len(HF), NREC, len(RF)))
print('HISTORY-FRAME DIFFERENCES (stated, as roles/_COMMON.md requires): (1) yb/ya are the CLOSING best bid/ask of the hour ending at ts, one quote an hour; '
      '(2) sizes are 0 (depth unknown, nothing can be filled on them); (3) no perps in these frames.')
try:
    stt = json.load(open('data/meta/panel/history/state.json'))
    td = [k for k, v in stt['todo'].items() if v[0] == 'KXNATGASD']
    print('candle queue (engine/history state.json): %d KXNATGASD rungs still queued over %d events; counters %s' % (
        len(td), len({k.rsplit('-', 1)[0] for k in td}), stt.get('n')))
except Exception as ex:
    print('candle queue: unreadable (%s)' % ex)

def kept_rows(rows, spread_cap):
    """filter one frame's rows of one event; returns (pts, counts)"""
    c = collections.Counter(); pts = []
    for m in rows:
        stk = m.get('strike') or {}
        if stk.get('type') != 'greater' or stk.get('floor') is None: c['not_greater'] += 1; continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None: c['one_sided'] += 1; continue
        if not (0 <= yb < ya <= 1): c['locked_crossed_or_range'] += 1; continue
        if ya - yb > spread_cap + 1e-9: c['spread'] += 1; continue
        mid = (yb + ya) / 2
        if not (0.03 < mid < 0.97): c['mid_band'] += 1; continue
        pts.append((stk['floor'], mid)); c['kept'] += 1
    return pts, c

def cell(e, L, spread_cap):
    close = CLOSE[e]; tgt = close - L * 3600
    out = dict(e=e, L=L, src=SRC[e])
    if SRC[e] == 'hist':
        rows = HF[e].get(int(round(tgt)))
        if rows is None: out['status'] = 'MISSING: no candle frame at close-%dh' % L; return out
        out['ts'] = tgt; out['lag'] = 0.0
    else:
        c = [(ts, ok, rs) for ts, ok, rs in RF[e] if tgt - WIN <= ts <= tgt]
        if not c: out['status'] = 'MISSING: no recorded frame within 25 min before close-%dh' % L; return out
        ts, ok, rows = max(c, key=lambda x: x[0]); out['ts'] = ts; out['lag'] = (tgt - ts) / 60.0
        if not ok: out['status'] = 'MISSING: recorded frame ok flag false'; return out
    pts, cnt = kept_rows(rows, spread_cap); out['rows'] = len(rows); out['cnt'] = cnt; out['kept'] = len(pts); out['pts'] = pts
    if len(pts) < MINR: out['status'] = 'MISSING: %d rungs kept (< %d)' % (len(pts), MINR); return out
    if not (any(p < 0.5 for _, p in pts) and any(p >= 0.5 for _, p in pts)): out['status'] = 'MISSING: kept mids do not straddle 0.5'; return out
    mu, sd, rms = fit(pts); out.update(mu=mu, sd=sd, rms=rms)
    if rms > RMSCAP: out['status'] = 'MISSING: fit rms %.4f > %.2f' % (rms, RMSCAP); return out
    srt = sorted(pts); out['nonmono'] = sum(1 for a, b in zip(srt, srt[1:]) if b[1] > a[1] + 1e-12)
    out['status'] = 'OK'; return out

def build(spread_cap):
    return {(e, L): cell(e, L, spread_cap) for e in E for L in LEADS}

def frame_section(label, cells):
    print('\n' + '=' * 118 + '\nFRAME SECTION (no outcomes): %s' % label)
    print('%-24s %-4s %3s %-3s %-12s %4s %4s %4s %9s %8s %7s  %s' % ('event', 'src', 'L', 'dow', 'frame', 'lag', 'rows', 'kept', 'mu', 'sd', 'rms', 'status'))
    for e in E:
        for L in LEADS:
            c = cells[(e, L)]
            dow = U(CLOSE[e]).strftime('%a')
            if c['status'] == 'OK':
                print('%-24s %-4s %3d %-3s %-12s %4.0f %4d %4d %9.4f %8.4f %7.4f  OK' % (e, c['src'], L, dow, fmt(c['ts']), c['lag'], c['rows'], c['kept'], c['mu'], c['sd'], c['rms']))
            else:
                print('%-24s %-4s %3d %-3s %-12s %4s %4s %4s %s' % (e, c['src'], L, dow, fmt(c['ts']) if 'ts' in c else '-', '%.0f' % c['lag'] if 'lag' in c else '-', c.get('rows', '-'), c.get('kept', '-'), c['status']))

CP = build(SPREAD)
CE = build(SPREAD_EXPL)
frame_section('PRIMARY (spread<=0.10, mid in (0.03,0.97), >=5 two-sided rungs straddling 0.5, fit rms<=0.03)', CP)

print('\n' + '=' * 118 + '\nDATA-DEFECT FACTS (frames only, no outcomes)')
print('events in the set E (print AND quote frames): %d  (history candles: %d, recorded: %d); first close %s, last close %s' % (
    len(E), sum(1 for e in E if SRC[e] == 'hist'), sum(1 for e in E if SRC[e] == 'rec'), fmt(CLOSE[E[0]]), fmt(CLOSE[E[-1]])))
print('events with a print but NO quote frames (candle queue not yet filed): %d  [%s .. %s]' % (len(NOQ), fmt(CLOSE[NOQ[0]]) if NOQ else '-', fmt(CLOSE[NOQ[-1]]) if NOQ else '-'))
print('events with quote frames but no print (excluded): %s' % (NOPRINT or 'none'))
cl = collections.Counter(U(CLOSE[e]).strftime('%H:%MZ') for e in E); print('close time-of-day counts over E:', dict(cl))
print('weekday of close over E:', dict(collections.Counter(U(CLOSE[e]).strftime('%a') for e in E)))
bad = [e for e in E if SRC[e] == 'hist' and max(HF[e]) != int(round(CLOSE[e]))]
print('candle ts convention check: history events whose last candle ts != close: %d of %d  %s' % (len(bad), sum(1 for e in E if SRC[e] == 'hist'), bad[:5]))
nfr = [len(HF[e]) for e in E if SRC[e] == 'hist']; print('candle frames per history event: min %d median %d max %d' % (min(nfr), st.median(nfr), max(nfr)))
print('\nPer-lead cell status (primary, %d events):' % len(E))
for L in LEADS:
    cnt = collections.Counter(CP[(e, L)]['status'].split(':')[0] if CP[(e, L)]['status'] == 'OK' else CP[(e, L)]['status'] for e in E)
    # collapse the numeric part of messages
    cc = collections.Counter()
    for k, v in cnt.items():
        k2 = 'MISSING: rungs kept < %d' % MINR if k.startswith('MISSING:') and 'rungs kept' in k else ('MISSING: fit rms > %.2f' % RMSCAP if 'fit rms' in k else k)
        cc[k2] += v
    print('  L=%2d: %s' % (L, dict(cc)))
print('\nRung drop reasons summed over every primary cell that had a frame (rows of the event in the frame):')
for L in LEADS:
    tot = collections.Counter()
    for e in E:
        c = CP[(e, L)]
        if 'cnt' in c: tot.update(c['cnt'])
    print('  L=%2d: %s' % (L, dict(tot)))
print('\nKept-rung counts in OK primary cells (min / median / max) and non-monotone adjacent pairs (sum / pairs):')
for L in LEADS:
    ok = [CP[(e, L)] for e in E if CP[(e, L)]['status'] == 'OK']
    if ok: print('  L=%2d: n=%d  kept %d / %.1f / %d   non-monotone pairs %d / %d' % (L, len(ok), min(c['kept'] for c in ok), st.median(c['kept'] for c in ok), max(c['kept'] for c in ok),
                                                                                  sum(c['nonmono'] for c in ok), sum(c['kept'] - 1 for c in ok)))
print('Monday events (24h cell falls on the Sunday before the weekly open): %d' % sum(1 for e in E if U(CLOSE[e]).strftime('%a') == 'Mon'))

# ============ OUTCOME JOIN (after the frame section) ============
OC = panel.outcomes(DATA)
print('\n' + '=' * 118 + '\nSETTLE CROSS-CHECK: settle = print v; rung results from panel.outcomes (res 1 iff print > floor)')
rungs = collections.defaultdict(dict)       # event -> {floor: market id}
for mid, r in hm.items():
    m = r['m']
    if m.get('series') == 'KXNATGASD' and (m.get('strike') or {}).get('floor') is not None: rungs[m['event']][m['strike']['floor']] = mid
for e in E:
    if SRC[e] == 'rec':
        for ts, ok, rows in RF[e]:
            for m in rows:
                if (m.get('strike') or {}).get('floor') is not None: rungs[e][m['strike']['floor']] = m['id']
S = {}; DISAGREE = {}; NOSPAN = {}
print('%-24s %-4s %-3s %8s %5s %6s %-22s %s' % ('event', 'src', 'dow', 'print', 'rungs', 'w/res', 'bracket (hi-res1, lo-res0)', 'disagreements'))
for e in E:
    v = PR[e]['v']; S[e] = v
    fl = sorted(rungs[e]); res = {k: OC.get(rungs[e][k]) for k in fl}
    have = {k: r[0] for k, r in res.items() if r is not None and r[0] is not None}
    dis = [(k, have[k]) for k in have if (have[k] >= 0.5) != (v > k + 1e-9)]
    y = [k for k in have if have[k] >= 0.5]; n_ = [k for k in have if have[k] < 0.5]
    br = '(%.3f, %.3f]' % (max(y), min(n_)) if y and n_ else 'n/a'
    inside = bool(y and n_ and max(y) < v <= min(n_) + 1e-9)
    if dis or (y and n_ and not inside): DISAGREE[e] = dis
    if not (y and n_): NOSPAN[e] = (min(fl), max(fl), 'all YES' if y else 'all NO')
    print('%-24s %-4s %-3s %8.3f %5d %6d %-22s %s' % (e, SRC[e], U(CLOSE[e]).strftime('%a'), v, len(fl), len(have), br, ('%d rung(s): %s' % (len(dis), dis[:4])) if dis else (('no bracket: listed strikes %.3f..%.3f all resolved %s, none contradicts the print' % (min(fl), max(fl), 'YES' if y else 'NO')) if not (y and n_) else ('none' if inside else 'bracket does not contain print'))))
print('events where a rung result DISAGREES with the print (or a formed bracket excludes it): %d %s   (these would be EXCLUDED from pooled statistics)' % (len(DISAGREE), sorted(DISAGREE) or ''))
print('events whose LISTED ladder does not span the print (every rung resolved the same way, so no bracket can be formed; no rung contradicts the print): %d %s' % (len(NOSPAN), sorted(NOSPAN)))
print('  of these, events with at least one usable primary cell: %s' % ([e for e in NOSPAN if any(CP[(e, L)]['status'] == 'OK' for L in LEADS)] or 'none'))
USE = [e for e in E if e not in DISAGREE]
print('events with print but no quote frames (listed, not usable): %s' % ([e for e in NOQ][:3] + ['...'] if NOQ else 'none'), len(NOQ))
print('print values of recorded events (src rec): %s' % {e: PR[e]['v'] for e in E if SRC[e] == 'rec'})

# ---------- halves ----------
nE = len(E); h1n = (nE + 1) // 2
H1 = set(E[:h1n]); H2 = set(E[h1n:])
print('\nSTABILITY SPLIT over the %d events of E ordered by close: first half = %d events (%s .. %s), second half = %d events (%s .. %s)' % (
    nE, len(H1), fmt(CLOSE[E[0]]), fmt(CLOSE[E[h1n - 1]]), len(H2), fmt(CLOSE[E[h1n]]), fmt(CLOSE[E[-1]])))

def zrows(cells, evs):
    Z = collections.defaultdict(list)
    for e in E:
        if e not in evs or e in DISAGREE: continue
        for L in LEADS:
            c = cells[(e, L)]
            if c['status'] == 'OK': Z[L].append(dict(e=e, z=(S[e] - c['mu']) / c['sd'], err=100 * (S[e] - c['mu']), sd=c['sd'], mu=c['mu']))
    return Z

def summ(v):
    n = len(v)
    if n == 0: return None
    zs = [x['z'] for x in v]; es = [x['err'] for x in v]; r = {'n': n}
    r['mean'] = st.mean(zs); r['sumsq'] = sum(z * z for z in zs); r['rms'] = math.sqrt(r['sumsq'] / n)
    r['med_abs'] = st.median([abs(z) for z in zs]); r['max_abs'] = max(abs(z) for z in zs)
    if n >= 3:
        s = st.stdev(zs); r['se'] = s / math.sqrt(n); t = tq(0.95, n - 1); r['ci'] = (r['mean'] - t * r['se'], r['mean'] + t * r['se'])
        r['pt'] = 2 * (1 - tcdf(abs(r['mean'] / r['se']), n - 1)) if r['se'] > 0 else float('nan')
        r['emean'] = st.mean(es); r['ese'] = st.stdev(es) / math.sqrt(n); r['eci'] = (r['emean'] - t * r['ese'], r['emean'] + t * r['ese'])
        m = r['mean']; den = sum((z - m) ** 2 for z in zs)
        r['ac1'] = sum((zs[i] - m) * (zs[i + 1] - m) for i in range(n - 1)) / den if den > 0 else float('nan')
    r['rci'] = (math.sqrt(r['sumsq'] / chi2q(0.95, n)), math.sqrt(r['sumsq'] / chi2q(0.05, n)))
    r['plow'] = chi2cdf(r['sumsq'], n); r['phigh'] = 1 - r['plow']; r['p2'] = min(1.0, 2 * min(r['plow'], r['phigh']))
    r['pit'] = [0] * 5
    for z in zs: r['pit'][min(4, int(Phi(z) * 5))] += 1
    return r

def table(label, Z):
    print('\n' + '-' * 118 + '\n%s' % label)
    print('%2s %3s | %7s %6s %17s %7s | %8s %6s %19s | %6s %15s %7s %7s %7s | %6s %6s %6s  %s' % (
        'L', 'n', 'mean z', 'SE', '90% t interval', 'p(t)', 'err c', 'SE c', '90% t interval c', 'rms z', '90% chi2 int', 'p_low', 'p_high', 'p_2sd', 'med|z|', 'max|z|', 'ac1', 'PIT quintiles'))
    out = {}
    for L in LEADS:
        r = summ(Z.get(L, [])); out[L] = r
        if r is None: print('%2d %3d  no cells' % (L, 0)); continue
        if 'se' not in r: print('%2d %3d | mean z %+.3f rms z %.3f (n<3: nothing more computed)' % (L, r['n'], r['mean'], r['rms'])); continue
        print('%2d %3d | %+7.3f %6.3f [%+6.3f,%+6.3f] %7.4f | %+8.3f %6.3f [%+7.3f,%+7.3f] | %6.3f [%5.3f,%6.3f] %7.4f %7.4f %7.4f | %6.3f %6.2f %+6.2f  %s' % (
            L, r['n'], r['mean'], r['se'], r['ci'][0], r['ci'][1], r['pt'], r['emean'], r['ese'], r['eci'][0], r['eci'][1], r['rms'], r['rci'][0], r['rci'][1], r['plow'], r['phigh'], r['p2'], r['med_abs'], r['max_abs'], r['ac1'], r['pit']))
    return out

# per-day z listing (primary)
ZP = zrows(CP, set(E))
print('\n' + '=' * 118 + '\nPER-DAY z (primary; z=(print - ladder mu)/ladder sd; -- = missing cell; * = excluded for result/print disagreement)')
print('%-24s %-4s %-3s %-5s %8s |' % ('event', 'src', 'dow', 'half', 'print') + ''.join('%9s' % ('%dh' % L) for L in LEADS) + ' | sd(3h)  err(3h) cents')
for e in E:
    row = []
    for L in LEADS:
        c = CP[(e, L)]
        row.append('%+9.2f' % ((S[e] - c['mu']) / c['sd']) if c['status'] == 'OK' else '%9s' % '--')
    c3 = CP[(e, 3)]
    print('%-24s %-4s %-3s %-5s %8.3f |%s | %s%s' % (e, SRC[e], U(CLOSE[e]).strftime('%a'), 'H1' if e in H1 else 'H2', S[e], ''.join(row),
                                              ('%.4f %+7.2f' % (c3['sd'], 100 * (S[e] - c3['mu']))) if c3['status'] == 'OK' else '--', ' *' if e in DISAGREE else ''))

print('\n' + '=' * 118 + '\nPRIMARY RESULT.  H0: z ~ N(0,1) (mean 0, rms 1).  rms < 1: ladder too wide; rms > 1: too narrow.  err c = 100 (print - mu), cents of the underlying.')
T_all = table('PRIMARY: all usable days (history candle days + 4 recorded days)', ZP)
T_h1 = table('PRIMARY, first half (%s .. %s)' % (fmt(CLOSE[E[0]]), fmt(CLOSE[E[h1n - 1]])), zrows(CP, H1))
T_h2 = table('PRIMARY, second half (%s .. %s)' % (fmt(CLOSE[E[h1n]]), fmt(CLOSE[E[-1]])), zrows(CP, H2))
T_hist = table('SOURCE SPLIT (descriptive): history candle days only (fresh data)', zrows(CP, {e for e in E if SRC[e] == 'hist'}))
T_rec = table('SOURCE SPLIT (descriptive): the 4 recorded days only (already seen in the earlier notes)', zrows(CP, {e for e in E if SRC[e] == 'rec'}))
print('\n' + '=' * 118 + '\nEXPLORATORY VARIANT (named in the prereg; reported separately; NOT the result): TIGHT BOOKS, spread cap %.2f instead of %.2f, all else identical' % (SPREAD_EXPL, SPREAD))
ZE = zrows(CE, set(E))
T_ex = table('EXPLORATORY tight books, all usable days', ZE)

# ---------- rules ----------
print('\n' + '=' * 118 + '\nRULE EVALUATION (prereg s7)')
for L in LEADS:
    a, b, c = T_all[L], T_h1[L], T_h2[L]
    if a is None or 'se' not in a: print('  L=%2d: no statistic' % L); continue
    side = 'wide' if a['rms'] < 1 else 'narrow'
    ci_ex = a['rci'][1] < 1 if a['rms'] < 1 else a['rci'][0] > 1
    halves_same = (b is not None and c is not None and ((b['rms'] < 1) == (a['rms'] < 1)) and ((c['rms'] < 1) == (a['rms'] < 1)))
    claim = a['n'] >= 20 and ci_ex and a['p2'] < 0.005 and halves_same
    inband = a['rci'][0] >= 0.8 and a['rci'][1] <= 1.25
    cclaim = a['pt'] < 0.005 and b is not None and c is not None and 'mean' in b and 'mean' in c and (b['mean'] > 0) == (a['mean'] > 0) == (c['mean'] > 0)
    print('  L=%2d: n=%d rms %.3f (ladder too %s if real); 90%% interval excludes 1 on that side: %s; p_2sd %.4f (<0.005: %s); same side in both halves: %s (H1 %.3f, H2 %.3f)  => width claim: %s; '
          'whole interval inside [0.8,1.25] ("about right"): %s; centre-bias claim (p(t) %.4f <0.005 and same sign in halves): %s' % (
              L, a['n'], a['rms'], side, ci_ex, a['p2'], a['p2'] < 0.005, halves_same, b['rms'] if b else float('nan'), c['rms'] if c else float('nan'),
              'YES' if claim else 'not established', inband, a['pt'], cclaim))
r3, r1 = T_all[3], T_all[1]
print('\nLADDERFAIR-318 PROMOTE (literal): n>=60 days at 3h AND 1h: %s (n3=%s, n1=%s); rms z outside [0.8,1.25] at 3h AND 1h (point estimates): 3h %.3f -> %s, 1h %.3f -> %s; post-fee wing edge > 1c: NOT TESTED (candle quotes carry no size, nothing can be filled).  => promote condition met: NO (n and edge)' % (
    'yes' if (r3 and r1 and r3['n'] >= 60 and r1['n'] >= 60) else 'NO', r3['n'] if r3 else None, r1['n'] if r1 else None,
    r3['rms'], 'outside' if (r3['rms'] < 0.8 or r3['rms'] > 1.25) else 'inside', r1['rms'], 'outside' if (r1['rms'] < 0.8 or r1['rms'] > 1.25) else 'inside'))
print('LADDERFAIR-318 KILL (idea text, at 30 independent days; n at 3h here = %d): rms z at 3h in [0.9,1.1]: %s (rms %.3f); 90%% interval [%.3f, %.3f] contains 1: %s.  (a fact, not a decision; this sample uses a different, stricter prereg than the one the idea cites)' % (
    r3['n'], 'yes' if 0.9 <= r3['rms'] <= 1.1 else 'no', r3['rms'], r3['rci'][0], r3['rci'][1], 'yes' if r3['rci'][0] <= 1 <= r3['rci'][1] else 'no'))

print('\nMINIMUM INDEPENDENT DAYS (exact chi-square; H0 var 1; one-sided 5%, 80% power; mean known 0)')
for r_, t_ in ((0.8, 'low'), (1.25, 'high')):
    n_, pw = min_days(r_, t_); print('  rms %.2f: n_days >= %d (power %.3f)' % (r_, n_, pw))
for L in LEADS:
    a = T_all[L]
    if a: print('  L=%2d achieved n=%d: power to detect rms 0.80: %.3f, rms 1.25: %.3f' % (L, a['n'], power(a['n'], 0.8, 'low'), power(a['n'], 1.25, 'high')))
print('  centre: mean z of 0.5 sd detected with 80%% power at one-sided 5%% needs n = %.1f days' % (((1.645 + 0.84) / 0.5) ** 2))
print('\nCOUNTS: primary tests 10 (5 leads x mean z, rms z); descriptive intervals: halves 20, source split 20, exploratory 10.')
