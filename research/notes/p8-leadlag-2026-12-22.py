"""P8 lead-lag: does the perp lead the daily commodity ladders by 30 minutes or more?  (read-only research)

Question: if the ladder centre moves AFTER a perp move (dc_{t+1} on dS_t > 0), a maker is adversely selected by perp
moves and a taker who follows the perp on the ladder could earn the catch-up.  If the ladder is contemporaneous or
leads, nothing here is tradeable.

Reads only data/snaps/*/*.json.gz and data/meta/perp_tape.json.  No network, no writes, no credentials, nothing in
data/ is touched.  Every number in research/notes/p8-leadlag-2026-12-22.md is printed by this script.
Run (from anywhere):  python3 -I research/notes/p8-leadlag-2026-12-22.py        (about 10 seconds, deterministic: seeded bootstraps)

No look-ahead: a signal at frame t (dS_t, the 1-sd threshold, the rung chosen, the entry ask) uses frames <= t only;
outcomes (dc_{t+1}, exit bids and mids at t+1, t+2) are measured at later frames.  Two places deliberately read later
data and are labelled: the 'full-sample sd' threshold variant, and the tape timing / lead-profile check (S read at
ts+48 s, i.e. when the ladder was actually fetched) - both are diagnostics, not signals.

Samples (every table is printed for all three):
  BASE  spec literal: perp 'open' flag set at the frames used (gold and silver flags never flip, so BASE keeps their weekend frames)
  LIVE  venue live: both frames after the 12-20 22:59Z reopen and outside the 22:00-23:00Z daily break (WTI and Brent flags both open)
  CLEAN item (4): LIVE minus frames within 90 min of a perp close/reopen and within 2 h of the ladder close
Sections: 0 data audit | 1 ladder-centre fits | 2 regressions (R1 lead, R2 error-correction, R3 contemporaneous, extras, distributed lag,
randomisation) | 3 sign agreement | 4 rung-level trades (4c: the CLEAN trades one by one) | 6 tape timing and lead profile | 7 power | 8 headlines.
(There is no section 5: item (4) is the CLEAN sample run through sections 2-4.)
Standard errors: clustered by UTC day as asked AND by 4-hour block; one trading day exists in the ledger, so the day SE has G<=2 and is not inference.
"""
import gzip, glob, json, math, os, sys, bisect, datetime
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm, t as tdist, binomtest

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
if not os.path.isdir(os.path.join(R, 'data', 'snaps')):
    sys.exit('data/snaps not found under ' + R)

SERIES = [('KXGOLDD', 'KXGOLDPERP'), ('KXWTI', 'KXWTIFUTURE'), ('KXBRENTD', 'KXBRENTFUTURE'),
          ('KXSILVERD', 'KXSILVERPERP'), ('KXNATGASD', 'KXHHGASFUTURE'), ('KXCOPPERD', 'KXCOPPERPERP')]
SER = [s for s, _ in SERIES]
PERP = dict(SERIES)
MAXGAP = 35 * 60          # consecutive frames: spacing <= 35 min (frames are 30-32 min apart; one 47-min gap exists)
ZONE = 90 * 60            # (4) exclude frames within 90 min of a perp close or reopen
CLOSE_EXCL = 2 * 3600     # (4) exclude frames within 2 h of the ladder close
YEAR = 365.25 * 86400
SPREAD_MAX = 0.05
SD_MIN_OBS = 12           # expanding-sd threshold needs this many earlier pairs
BOOT_B = 5000
TIERS = ['BASE', 'LIVE', 'CLEAN']
np.set_printoptions(linewidth=200)


def out(*a):
    print(*a)
    sys.stdout.flush()


def fee(p):               # taker fee per contract in dollars, spec formula without rounding
    return 0.07 * p * (1.0 - p)


# ---------------------------------------------------------------- 0. load + audit
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))),
            key=lambda s: s['ts'])
N = len(SN)
TS = [s['ts'] for s in SN]
UTC = datetime.timezone.utc
def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
DAY = [datetime.datetime.fromtimestamp(t, UTC).strftime('%Y-%m-%d') for t in TS]
BLK = [int(t // (4 * 3600)) for t in TS]                    # 4-hour block label
BLKNAME = {b: iso(b * 4 * 3600) for b in set(BLK)}

out('=' * 100)
out('0. DATA AUDIT')
out('frames: %d, from %s to %s; all ok=True: %s' % (N, iso(TS[0]), iso(TS[-1]), all(s.get('ok') for s in SN)))
byday = {}
for d in DAY: byday[d] = byday.get(d, 0) + 1
out('frames per UTC day: ' + ', '.join('%s: %d' % kv for kv in sorted(byday.items())))
gaps = [(TS[i] - TS[i - 1]) / 60 for i in range(1, N)]
out('spacing minutes: min %.1f median %.1f max %.1f; spacings > %d min: %s' % (min(gaps), float(np.median(gaps)), max(gaps), MAXGAP // 60,
    [(i, iso(TS[i - 1]), iso(TS[i]), round(g, 1)) for i, g in enumerate(gaps, 1) if g > MAXGAP / 60]))

# perps: S = ref / cs, open flag
OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for _, p in SERIES}
CS = {}
SS = {}
for _, p in SERIES:
    css = set(); arr = []
    for s in SN:
        q = s['perps'].get('P:' + p)
        if q and q.get('ref') and q.get('cs'):
            css.add(q['cs']); arr.append(q['ref'] / q['cs'])
        else:
            arr.append(None)
    CS[p] = css; SS[p] = arr
out('perp cs read from the snaps: ' + ', '.join('%s %s' % (p, sorted(CS[p])) for _, p in SERIES))
out('perp open flag, 1 char per frame (frame 0 first):')
for _, p in SERIES:
    out('  %-14s %s' % (p, ''.join('1' if o else '0' for o in OPEN[p])))
# silver ref frozen on the weekend although its flag says open
for _, p in SERIES:
    run = 0; best = (0, 0); start = 0
    for i in range(1, N):
        if SS[p][i] == SS[p][i - 1]:
            if run == 0: start = i - 1
            run += 1
            if run > best[0]: best = (run, start)
        else:
            run = 0
    out('  longest run of exactly unchanged ref, %-14s: %d consecutive frame pairs starting at frame %d (%s)' % (p, best[0], best[1], iso(TS[best[1]])))

# venue calendar from the flags: WTI and Brent perps have the daily 22:00-23:00Z break and the weekend close
LIVE = [OPEN['KXWTIFUTURE'][i] and OPEN['KXBRENTFUTURE'][i] for i in range(N)]
EVENTS = []                                                 # (frame_before, frame_after, perp) flag flips
for _, p in SERIES:
    for i in range(1, N):
        if OPEN[p][i] != OPEN[p][i - 1]:
            EVENTS.append((i - 1, i, p, 'reopen' if OPEN[p][i] else 'close'))
brackets = sorted(set((a, b) for a, b, _, _ in EVENTS))
out('perp flag flips (frame before -> after): ' + '; '.join('%s %s->%s %s' % (p, iso(TS[a]), iso(TS[b]), k) for a, b, p, k in EVENTS))
out('venue-live frames (WTI and Brent flags both open): %d of %d; first live frame %d (%s)' % (sum(LIVE), N, LIVE.index(True), iso(TS[LIVE.index(True)])))
ZN = [any(TS[a] - ZONE <= TS[i] <= TS[b] + ZONE for a, b in brackets) for i in range(N)]
out('close/reopen brackets used (frames a,b): ' + ', '.join('(%s, %s)' % (iso(TS[a]), iso(TS[b])) for a, b in brackets)
    + ';  frames inside the +-90 min zone: %d of %d' % (sum(ZN), N))
out('perp ref/cs around the 22:00-23:00Z break (frames 90-93, %s .. %s): ' % (iso(TS[90]), iso(TS[93])) + '; '.join('%s %s' % (p, ' '.join('%.4f' % SS[p][j] for j in range(90, 94))) for _, p in SERIES))
out('assumption: gold/silver flags never flip, but silver ref is exactly frozen through the weekend and for the 22:00-23:00Z break; the venue calendar from the')
out('  energy flags is applied to ALL six perps for LIVE and CLEAN (conservative; gold actually kept ticking in the break).')

# tape column order check
TAPE = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
tape_ok = 0; tape_n = 0; bad = []
for i in range(N):
    for _, p in SERIES:
        rows = TAPE.get(p)
        if not rows: continue
        xs = [r[0] for r in rows]
        j = bisect.bisect_left(xs, TS[i] - 3)
        if j < len(rows) and abs(rows[j][0] - TS[i]) <= 3:
            q = SN[i]['perps']['P:' + p]; tape_n += 1
            if abs(rows[j][4] - q['ref']) < 1e-9 and abs(rows[j][1] - q['bid']) < 1e-9 and abs(rows[j][2] - q['ask']) < 1e-9 and abs(rows[j][3] - q['last']) < 1e-9: tape_ok += 1
            else: bad.append((i, p))
out('tape columns [ts,bid,ask,last,ref]: %d of %d tape rows within 3 s of a frame match that frame\'s perp bid/ask/last/ref exactly; mismatches %s' % (tape_ok, tape_n, bad[:5]))
tape_lo = min(TAPE['KXGOLDPERP'][0][0], TAPE['KXWTIFUTURE'][0][0]); tape_hi = max(r[0] for r in TAPE['KXGOLDPERP'])
out('tape coverage: %s to %s (%d gold rows, median spacing %.0f s)' % (iso(tape_lo), iso(tape_hi), len(TAPE['KXGOLDPERP']),
    float(np.median(np.diff([r[0] for r in TAPE['KXGOLDPERP']])))))

# ladders: nearest-close event per series per frame
MK = []                                                     # per frame: id -> market, for the six series
LAD = {s: [None] * N for s in SER}                          # series -> frame -> dict(ev, close, rungs)
na_mis = 0; na_n = 0
for i, s in enumerate(SN):
    d = {}
    byser = {x: [] for x in SER}
    for m in s['markets']:
        if m['series'] in byser:
            d[m['id']] = m; byser[m['series']].append(m)
            if m.get('yb') is not None and m.get('na') is not None:
                na_n += 1; na_mis += abs(m['na'] - (1 - m['yb'])) > 1e-9
            if m.get('ya') is not None and m.get('nb') is not None:
                na_n += 1; na_mis += abs(m['nb'] - (1 - m['ya'])) > 1e-9
    MK.append(d)
    for ser in SER:
        evc = {}
        for m in byser[ser]:
            evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        cand = [(c, e) for e, c in evc.items() if c > s['ts']]
        if not cand: continue
        c, e = min(cand)
        rungs = []
        for m in byser[ser]:
            if m['event'] != e or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None: continue
            rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya')))
        LAD[ser][i] = dict(ev=e, close=c, rungs=rungs)
out('NO-side quotes (nb, na) vs 1 - ya / 1 - yb: %d checked, %d mismatches -> NO ask = 1 - yb is exact in the snaps' % (na_n, na_mis))
out('series matched exactly on m[\'series\']: %s' % ', '.join(SER))
for ser in SER:
    evs = sorted(set(x['ev'] for x in LAD[ser] if x))
    nfr = sum(1 for x in LAD[ser] if x)
    out('  %-10s frames with a nearest event %d; events: %s' % (ser, nfr, ', '.join(e.split('K:')[1] for e in evs)))


# ---------------------------------------------------------------- 1. ladder centre fits
def anchors(rungs):
    A = []
    for r in rungs:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb): continue
        if ya - yb > SPREAD_MAX + 1e-9: continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97: A.append((r['K'], mid))
    A.sort()
    return A


def fit_norm(A):
    """least squares of rung mids on Phi((c-K)/w), free c, w (price units)."""
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng = K[-1] - K[0]
    if rng <= 0: return None
    o = np.argsort(P)
    c0 = float(np.interp(0.5, P[o], K[o]))
    pad = max(rng, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]
    best = None
    for wd in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng / wd, 2e-4 * abs(c0)), hi[1] * 0.99)
        try:
            r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, w = best.x
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))


def fit_logn(A, tau):
    """sensitivity: lognormal digital  Phi((ln(c/K) - 0.5 s^2 tau) / (s sqrt(tau)))."""
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng = K[-1] - K[0]
    o = np.argsort(P); c0 = float(np.interp(0.5, P[o], K[o]))
    lo = [K[0] * 0.5, 0.02]; hi = [K[-1] * 1.5, 3.0]
    best = None
    for s0 in (0.2, 0.5, 1.0):
        try:
            r = least_squares(lambda x: norm.cdf((np.log(x[0] / K) - 0.5 * x[1] ** 2 * tau) / (x[1] * math.sqrt(tau))) - P,
                              [min(max(c0, lo[0] * 1.0001), hi[0] * 0.9999), s0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, s = best.x
    onb = (abs(c - lo[0]) < 1e-6 * lo[0]) or (abs(c - hi[0]) < 1e-6 * hi[0]) or s <= lo[1] * 1.0001 or s >= hi[1] * 0.9999
    return dict(c=float(c), w=float(s), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))


FIT = {v: {s: [None] * N for s in SER} for v in ('norm', 'strict', 'logn', 'splitA', 'splitB')}
fitstat = {s: dict(tried=0, openn=0, enough=0, fitted=0, fail=0) for s in SER}
for ser in SER:
    p = PERP[ser]
    for i in range(N):
        L = LAD[ser][i]
        if not L: continue
        fitstat[ser]['tried'] += 1
        if not OPEN[p][i] or SS[p][i] is None: continue
        fitstat[ser]['openn'] += 1
        A = anchors(L['rungs'])
        if len(A) < 5: continue
        fitstat[ser]['enough'] += 1
        f = fit_norm(A)
        if f is None or f['bound'] or not f['ok']:
            fitstat[ser]['fail'] += 1; continue
        fitstat[ser]['fitted'] += 1
        mids = [a[1] for a in A]
        f.update(ev=L['ev'], close=L['close'], i=i, S=SS[p][i], bracket=(min(mids) < 0.5 <= max(mids)))
        FIT['norm'][ser][i] = f
        if f['bracket'] and f['rms'] <= 0.03: FIT['strict'][ser][i] = f
        tau = max(L['close'] - TS[i], 60.0) / YEAR
        g = fit_logn(A, tau)
        if g is not None and not g['bound'] and g['ok']:
            g.update(ev=L['ev'], close=L['close'], i=i, S=SS[p][i], bracket=f['bracket']); FIT['logn'][ser][i] = g
        if len(A) >= 10:
            fa = fit_norm(A[0::2]) if len(A[0::2]) >= 5 else None
            fb = fit_norm(A[1::2]) if len(A[1::2]) >= 5 else None
            for key, ff in (('splitA', fa), ('splitB', fb)):
                if ff is not None and not ff['bound'] and ff['ok']:
                    ff.update(ev=L['ev'], close=L['close'], i=i, S=SS[p][i]); FIT[key][ser][i] = ff

out('=' * 100)
out('1. LADDER-CENTRE FITS  c_t from least squares of anchor mids on Phi((c-K)/w); anchors = two-sided greater rungs, mid .03-.97, spread <= 5c, >=5 anchors, perp open')
out('%-10s %7s %7s %9s %7s %8s | fit rms (cents): median  p90  max | median anchors' % ('series', 'frames', 'perp-open', '>=5 anch', 'fitted', 'rejected'))
for ser in SER:
    fs = fitstat[ser]; rec = [f for f in FIT['norm'][ser] if f]
    rms = [100 * f['rms'] for f in rec]
    out('%-10s %7d %9d %9d %7d %8d | %24.2f %5.2f %5.2f | %d' % (ser, fs['tried'], fs['openn'], fs['enough'], fs['fitted'], fs['fail'],
        np.median(rms), np.percentile(rms, 90), max(rms), int(np.median([f['n'] for f in rec]))))
out('(rejected = optimiser failure or centre/width on a bound; every other fit is used, no rms filter in the primary run)')
out('example fits at frame 77 (%s): ' % iso(TS[77]) + '; '.join('%s S=%.4g c=%.4g w=%.3g (w/S %.2f%%) c/S-1 %+.3f%% rms %.2fc n=%d' % (
    s_, FIT['norm'][s_][77]['S'], FIT['norm'][s_][77]['c'], FIT['norm'][s_][77]['w'], 100 * FIT['norm'][s_][77]['w'] / FIT['norm'][s_][77]['S'],
    100 * (FIT['norm'][s_][77]['c'] / FIT['norm'][s_][77]['S'] - 1), 100 * FIT['norm'][s_][77]['rms'], FIT['norm'][s_][77]['n']) for s_ in SER if FIT['norm'][s_][77]))
for v, nm in (('strict', 'bracketed and rms <= 3c'), ('logn', 'lognormal digital'), ('splitA', 'odd anchors only (>=10 anchors)'), ('splitB', 'even anchors only')):
    out('variant %-7s (%s): fits per series %s' % (v, nm, {s: sum(1 for f in FIT[v][s] if f) for s in SER}))


# ---------------------------------------------------------------- helpers: pairs, tiers, thresholds
def consec(i): return i >= 1 and TS[i] - TS[i - 1] <= MAXGAP
def live2(i): return LIVE[i] and LIVE[i - 1]
def pair_perp_ok(p, i, tier):                              # pair (i-1, i) for the perp only
    if not consec(i) or not (OPEN[p][i] and OPEN[p][i - 1]) or SS[p][i] is None or SS[p][i - 1] is None: return False
    if tier in ('LIVE', 'CLEAN') and not live2(i): return False
    if tier == 'CLEAN' and (ZN[i] or ZN[i - 1]): return False
    return True
def close_ok(ser, i):                                      # >= 2 h from the ladder close at frame i
    L = LAD[ser][i]
    return L is not None and L['close'] - TS[i] >= CLOSE_EXCL
def dS(ser, i):
    p = PERP[ser]
    return math.log(SS[p][i] / SS[p][i - 1])

SDSET = {}
for ser in SER:                                            # perp-only pairs used for the sd, by sd-set
    for tset in ('BASE', 'LIVE'):
        SDSET[(ser, tset)] = [(i, dS(ser, i)) for i in range(1, N) if pair_perp_ok(PERP[ser], i, tset)]
def thr(ser, tier, i, mode):
    """1-sd threshold of dS for the series.  'exp': std of dS over earlier pairs only (frames < i), >= 12 of them.
    'full': std over the whole sample (uses later frames: look-ahead, a sensitivity only)."""
    pairs = SDSET[(ser, 'BASE' if tier == 'BASE' else 'LIVE')]
    if mode == 'full': return float(np.std([d for _, d in pairs], ddof=1))
    prev = [d for j, d in pairs if j < i]
    if len(prev) < SD_MIN_OBS: return None
    return float(np.std(prev, ddof=1))

out('=' * 100)
out('series sd of dS (30-min log perp-ref change), pairs available: BASE (flag open) | LIVE (venue live):')
for ser in SER:
    a = [d for _, d in SDSET[(ser, 'BASE')]]; b = [d for _, d in SDSET[(ser, 'LIVE')]]
    out('  %-10s BASE n=%3d sd=%.4f%% (nonzero dS %d) | LIVE n=%3d sd=%.4f%%' % (ser, len(a), 100 * np.std(a, ddof=1), sum(1 for x in a if x != 0), len(b), 100 * np.std(b, ddof=1)))


# ---------------------------------------------------------------- 2. observations
def build(var, tier):
    """regression observations for fit variant var and sample tier. returns (triples, pairs)"""
    F = FIT[var]; FA = FIT['splitA']; FB = FIT['splitB']
    trip = []; pairs = []
    for ser in SER:
        p = PERP[ser]
        for i in range(1, N):
            a, b = F[ser][i - 1], F[ser][i]
            if not a or not b or a['ev'] != b['ev'] or not pair_perp_ok(p, i, tier): continue
            if tier == 'CLEAN' and not close_ok(ser, i): continue
            dc = math.log(b['c'] / a['c']); ds = dS(ser, i)
            pairs.append(dict(ser=ser, i=i, day=DAY[i], blk=BLK[i], dS=ds, dc=dc))
            if i + 1 >= N: continue
            c2 = F[ser][i + 1]
            if not c2 or c2['ev'] != b['ev'] or not pair_perp_ok(p, i + 1, tier): continue
            if tier == 'CLEAN' and not close_ok(ser, i + 1): continue
            o = dict(ser=ser, i=i, day=DAY[i], blk=BLK[i], dS=ds, dc=dc, dcn=math.log(c2['c'] / b['c']), dSn=dS(ser, i + 1))
            sa0, sa1, sb1, sb0 = FA[ser][i - 1], FA[ser][i], FB[ser][i + 1], FB[ser][i]
            sa2, sb2 = FA[ser][i + 1], FB[ser][i + 1]
            if sa0 and sa1 and sb1 and sb0 and FA[ser][i + 1] and FB[ser][i - 1]:
                o['dcA'] = math.log(sa1['c'] / sa0['c'])
                o['dcBn'] = math.log(sb1['c'] / sb0['c'])
            trip.append(o)
    return trip, pairs


def fe_ols(y, X, g, cl):
    """OLS of y on columns X with group (series) fixed effects by within-demeaning; cluster-robust (CR1) SE.
    returns dict(beta, se, r2, n, G, K)"""
    y = np.asarray(y, float); X = np.asarray(X, float).reshape(len(y), -1)
    g = np.asarray(g); cl = np.asarray(cl)
    yd = y.copy(); Xd = X.copy()
    for u in np.unique(g):
        m = g == u
        yd[m] -= y[m].mean(); Xd[m] -= X[m].mean(axis=0)
    n, k = Xd.shape; nfe = len(np.unique(g))
    XtX = Xd.T @ Xd
    if np.linalg.matrix_rank(XtX) < k or n <= k + nfe: return dict(beta=np.full(k, np.nan), se=np.full(k, np.nan), r2=np.nan, n=n, G=len(np.unique(cl)), p=np.full(k, np.nan))
    inv = np.linalg.inv(XtX)
    beta = inv @ (Xd.T @ yd); u = yd - Xd @ beta
    ucl = np.unique(cl); G = len(ucl)
    if G < 2: se = np.full(k, np.nan); pv = np.full(k, np.nan)
    else:
        meat = np.zeros((k, k))
        for c in ucl:
            m = cl == c; s = Xd[m].T @ u[m]; meat += np.outer(s, s)
        V = inv @ meat @ inv * (G / (G - 1)) * ((n - 1) / (n - k - nfe))
        se = np.sqrt(np.diag(V)); pv = 2 * tdist.sf(np.abs(beta / se), G - 1)
    r2 = 1 - float(u @ u) / float(yd @ yd) if float(yd @ yd) > 0 else np.nan
    return dict(beta=beta, se=se, r2=r2, n=n, G=G, p=pv)


def reg_rows(obs, ycol, xfun, label, per_series=True):
    """prints per-series and pooled slope for y ~ x with day-clustered and 4h-block-clustered SE"""
    rows = []
    groups = [(s, [o for o in obs if o['ser'] == s]) for s in SER] if per_series else []
    groups.append(('POOLED FE', list(obs)))
    for name, ob in groups:
        ob = [o for o in ob if ycol in o and all(k in o for k in ('dS',)) and (xfun(o) is not None)]
        if len(ob) < 8:
            out('  %-10s n=%d (too few)' % (name, len(ob))); continue
        y = [o[ycol] for o in ob]; x = [xfun(o) for o in ob]; g = [o['ser'] for o in ob]
        rd = fe_ols(y, x, g, [o['day'] for o in ob]); rb = fe_ols(y, x, g, [o['blk'] for o in ob])
        rows.append((name, rd, rb))
        out('  %-10s n=%4d slope %+8.4f | SE day %7.4f (G=%d, p=%.3f) | SE 4h-block %7.4f (G=%2d, p=%.3f) | R2 %6.4f' % (
            name, rd['n'], rd['beta'][0], rd['se'][0], rd['G'], rd['p'][0], rb['se'][0], rb['G'], rb['p'][0], rd['r2']))
    return rows


def regressions(var, tier, show=True):
    trip, pairs = build(var, tier)
    if show:
        out('--- fit variant %s, sample %s: %d triples (t-1,t,t+1), %d consecutive pairs; days in triples %s, 4h blocks %d, distinct frames %d' % (
            var, tier, len(trip), len(pairs), sorted(set(o['day'] for o in trip)), len(set(o['blk'] for o in trip)), len(set(o['i'] for o in trip))))
        out('  per-series triples: ' + ', '.join('%s %d' % (s, sum(1 for o in trip if o['ser'] == s)) for s in SER))
        out(' (R1) dc_{t+1} on dS_t   [perp LEADS if slope > 0]')
    r1 = reg_rows(trip, 'dcn', lambda o: o['dS'], 'R1') if show else None
    if show:
        out(' (R2) dc_{t+1} on (dS_t - dc_t)   [error-correction form; positive slope is mechanically induced by noise in c_t, see R2s]')
        r2 = reg_rows(trip, 'dcn', lambda o: o['dS'] - o['dc'], 'R2')
        out(' (R3) dc_t on dS_t, contemporaneous, on all consecutive pairs (n above) then on the triple sample')
        r3 = reg_rows(pairs, 'dc', lambda o: o['dS'], 'R3')
        out('  [triple sample]')
        r3b = reg_rows(trip, 'dc', lambda o: o['dS'], 'R3b', per_series=False)
        pooled = dict(R1=r1[-1], R2=r2[-1], R3=r3[-1], R3b=r3b[-1])
    else:
        pooled = None
    return trip, pairs, pooled


# regression runs ---------------------------------------------------------
out('=' * 100)
out('2. REGRESSIONS (slope, SE clustered by UTC day as asked, plus SE clustered by 4-hour block; R2 is within-series R2; pooled = series fixed effects)')
out('   caution: day-clustered SE with G <= 4 clusters is not a usable inference (t has G-1 df, one day holds almost all data).  Block SE is the working yardstick.')
RES = {}
for tier in TIERS:
    out('')
    out('#' * 20 + ' sample %s ' % tier + {'BASE': '(spec literal: perp flag open; includes the weekend gold/silver frames)',
                                          'LIVE': '(venue live: after the 12-20 22:59Z reopen, outside the 22-23Z break)',
                                          'CLEAN': '(item 4: LIVE minus frames within 90 min of a perp close/reopen and within 2 h of the ladder close)'}[tier])
    RES[tier] = regressions('norm', tier)

# extras on the pooled sample: VAR-style, reverse direction, split-sample IV for R2, fit-variant sensitivity
out('')
out('2b. EXTRAS, pooled with series FE (triples; slope, SE day / SE 4h-block)')
def pooled_multi(obs, ycol, xcols, label):
    ob = [o for o in obs if ycol in o and all(c(o) is not None for c in xcols)]
    if len(ob) < 20:
        out('  %-60s n=%d too few' % (label, len(ob))); return
    y = [o[ycol] for o in ob]; X = [[c(o) for c in xcols] for o in ob]; g = [o['ser'] for o in ob]
    rd = fe_ols(y, X, g, [o['day'] for o in ob]); rb = fe_ols(y, X, g, [o['blk'] for o in ob])
    out('  %-44s n=%4d  ' % (label, rd['n']) + ' | '.join('b%d %+8.4f (SEday %.4f, SEblk %.4f)' % (k + 1, rd['beta'][k], rd['se'][k], rb['se'][k]) for k in range(len(xcols))) + ' | R2 %.4f' % rd['r2'])
for tier in ('LIVE', 'CLEAN'):
    trip = RES[tier][0]
    out(' sample %s' % tier)
    pooled_multi(trip, 'dcn', [lambda o: o['dS'], lambda o: o['dc']], 'dc_{t+1} ~ b1 dS_t + b2 dc_t   (VAR own-lag control)')
    pooled_multi(trip, 'dSn', [lambda o: o['dc'], lambda o: o['dS']], 'dS_{t+1} ~ b1 dc_t + b2 dS_t   (ladder leads perp?)')
    pooled_multi(trip, 'dSn', [lambda o: o['dS']], 'dS_{t+1} ~ dS_t   (perp own autocorrelation)')
    pooled_multi(trip, 'dcn', [lambda o: o['dc']], 'dc_{t+1} ~ dc_t   (ladder-centre autocorrelation: noise gives negative)')
    pooled_multi(trip, 'dcBn', [lambda o: (o['dS'] - o['dcA']) if 'dcA' in o else None], 'R2s split-sample IV: dcB_{t+1} ~ (dS_t - dcA_t)')
    pooled_multi(trip, 'dcn', [lambda o: o['dS'] - o['dc']], 'R2 on the same obs as R2s' if False else 'R2 naive (all triples, for comparison)')
    sub = [o for o in trip if 'dcA' in o]
    pooled_multi(sub, 'dcn', [lambda o: o['dS'] - o['dc']], 'R2 naive on the split-sample obs only')
    pooled_multi(sub, 'dcBn', [lambda o: o['dS']], 'dcB_{t+1} ~ dS_t on the split-sample obs')
out(' fit-variant sensitivity (pooled, SE day / SE 4h-block): R1 dc_{t+1}~dS_t, R2, R3 contemporaneous on pairs')
for var in ('strict', 'logn'):
    for tier in ('LIVE', 'CLEAN'):
        trip, pairs = build(var, tier)
        out('  variant %-6s %-5s triples %3d pairs %3d' % (var, tier, len(trip), len(pairs)))
        pooled_multi(trip, 'dcn', [lambda o: o['dS']], '    R1')
        pooled_multi(trip, 'dcn', [lambda o: o['dS'] - o['dc']], '    R2')
        pooled_multi(pairs, 'dc', [lambda o: o['dS']], '    R3 (pairs)')


# ---------------------------------------------------------------- bootstrap + stats helpers
def boot_ci(vals, cl, B=BOOT_B, seed=1, level=0.90):
    """cluster bootstrap of the mean: resample whole clusters with replacement. returns (lo, hi, G)."""
    vals = np.asarray(vals, float); cl = np.asarray(cl)
    u = np.unique(cl); G = len(u)
    if len(vals) == 0: return (np.nan, np.nan, 0)
    s = np.array([vals[cl == c].sum() for c in u]); n = np.array([(cl == c).sum() for c in u], float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    m = s[idx].sum(axis=1) / n[idx].sum(axis=1)
    a = (1 - level) / 2
    return (float(np.quantile(m, a)), float(np.quantile(m, 1 - a)), G)


def fmt_ci(ci, scale=100.0, nd=2):
    lo, hi, G = ci
    if G == 0: return '      n/a'
    tag = '' if G >= 2 else ' (G=1 degenerate)'
    return '[%+.*f, %+.*f] G=%d%s' % (nd, lo * scale, nd, hi * scale, G, tag)


def ols_cl(y, X, cl):
    """OLS with constant, CR1 cluster SE.  returns beta, se (constant first)"""
    y = np.asarray(y, float); X = np.column_stack([np.ones(len(y)), np.asarray(X, float).reshape(len(y), -1)]); cl = np.asarray(cl)
    n, k = X.shape; inv = np.linalg.inv(X.T @ X); b = inv @ X.T @ y; u = y - X @ b
    ucl = np.unique(cl); G = len(ucl)
    if G < 2: return b, np.full(k, np.nan), G
    meat = np.zeros((k, k))
    for c in ucl:
        m = cl == c; sc = X[m].T @ u[m]; meat += np.outer(sc, sc)
    V = inv @ meat @ inv * (G / (G - 1)) * ((n - 1) / (n - k))
    return b, np.sqrt(np.diag(V)), G


# ---------------------------------------------------------------- 3. sign agreement
out('')
out('=' * 100)
out('3. SIGN AGREEMENT of dc_{t+1} with dS_t when |dS_t| > 1 sd of the series  (dc_{t+1} = 0 counts as no agreement and is counted)')
out('   threshold modes: exp = sd of the earlier pairs only (frames < t, >= %d of them: no look-ahead); full = sd of the whole tier sample (look-ahead; sensitivity)' % SD_MIN_OBS)
SIGN = {}
for tier in TIERS:
    trip = RES[tier][0]
    for mode in ('exp', 'full'):
        rows = []
        for o in trip:
            th = thr(o['ser'], tier, o['i'], mode)
            if th is None: continue
            big = abs(o['dS']) > th
            rows.append((o, big))
        big = [o for o, b in rows if b]; small = [o for o, b in rows if not b]
        def rate(L):
            nz = [o for o in L if o['dcn'] != 0]
            ag = [1.0 if np.sign(o['dcn']) == np.sign(o['dS']) else 0.0 for o in L]
            return len(L), len(nz), (float(np.mean(ag)) if ag else float('nan')), ag
        n, nnz, r, ag = rate(big)
        n0, nnz0, r0, _ = rate(small)
        out('--- %-5s thr=%-4s  big moves: n=%3d (dc_{t+1}==0 in %d)  agreement %.1f%%   | small moves: n=%3d agreement %.1f%%' % (tier, mode, n, n - nnz, 100 * r if ag else float('nan'), n0, 100 * r0 if n0 else float('nan')))
        if n >= 5:
            k = int(round(sum(ag))); bt = binomtest(k, n, 0.5)
            ci = bt.proportion_ci(confidence_level=0.90)
            out('      naive exact binomial vs 50%%: %d/%d p=%.3f (90%% CI %.1f-%.1f%%, treats obs as independent)' % (k, n, bt.pvalue, 100 * ci.low, 100 * ci.high))
            out('      cluster bootstrap 90%% of agreement: by day %s | by 4h block %s' % (fmt_ci(boot_ci(ag, [o['day'] for o in big]), 100, 1), fmt_ci(boot_ci(ag, [o['blk'] for o in big]), 100, 1)))
            per = []
            for s in SER:
                a = [1.0 if np.sign(o['dcn']) == np.sign(o['dS']) else 0.0 for o in big if o['ser'] == s]
                per.append('%s %d/%d' % (s, int(sum(a)), len(a)))
            out('      per series: ' + ', '.join(per) + '   | distinct frames %d' % len(set(o['i'] for o in big)))
        SIGN[(tier, mode)] = (n, ag)
    pairs = RES[tier][1]
    cg = []
    for o in pairs:
        th = thr(o['ser'], tier, o['i'], 'exp')
        if th is not None and abs(o['dS']) > th: cg.append(1.0 if np.sign(o['dc']) == np.sign(o['dS']) else 0.0)
    out('    reference, contemporaneous: sign(dc_t) == sign(dS_t) when |dS_t| > 1 sd (exp): %d/%d = %.1f%%' % (int(sum(cg)), len(cg), 100 * np.mean(cg) if cg else float('nan')))


# ---------------------------------------------------------------- 4. rung-level trades
def pick_rung(ser, i):
    best = None
    for r in LAD[ser][i]['rungs']:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb) or ya - yb > SPREAD_MAX + 1e-9: continue
        mid = (yb + ya) / 2
        if not (0.03 <= mid <= 0.97): continue
        key = (abs(mid - 0.5), r['K'])
        if best is None or key < best[0]: best = (key, r)
    return None if best is None else best[1]


def build_trades(tier, mode, h):
    ev = []; info = dict(trig=0, nolad=0, norung=0, noexit=0, gap=0, oneside=0, lock=0)
    for ser in SER:
        p = PERP[ser]; free = 0
        for i in range(1, N):
            if not pair_perp_ok(p, i, tier): continue
            th = thr(ser, tier, i, mode)
            if th is None: continue
            d = dS(ser, i)
            if not (abs(d) > th): continue
            info['trig'] += 1
            if i + h >= N or any(not consec(j) for j in range(i + 1, i + h + 1)): info['gap'] += 1; continue
            if tier in ('LIVE', 'CLEAN') and not all(LIVE[j] for j in range(i - 1, i + h + 1)): info['gap'] += 1; continue
            if tier == 'CLEAN' and any(ZN[j] for j in range(i - 1, i + h + 1)): info['gap'] += 1; continue
            if LAD[ser][i] is None: info['nolad'] += 1; continue
            if tier == 'CLEAN' and LAD[ser][i]['close'] - TS[i + h] < CLOSE_EXCL: info['gap'] += 1; continue
            rg = pick_rung(ser, i)
            if rg is None: info['norung'] += 1; continue
            mx = MK[i + h].get(rg['id'])
            if mx is None: info['noexit'] += 1; continue
            if i < free: info['lock'] += 1; continue
            yb, ya = rg['yb'], rg['ya']
            xb, xa = mx.get('yb'), mx.get('ya')
            if d > 0:
                side = 'YES'; ask = ya; mid0 = (yb + ya) / 2
                bidx = 0.0 if xb is None else xb                                 # no YES bid = nothing to hit
                midx = None if (xb is None or xa is None) else (xb + xa) / 2
            else:
                side = 'NO'; ask = 1 - yb; mid0 = 1 - (yb + ya) / 2
                bidx = 0.0 if xa is None else 1 - xa
                midx = None if (xb is None or xa is None) else 1 - (xb + xa) / 2
            if midx is None: info['oneside'] += 1
            mp = MK[i - 1].get(rg['id']); cont = None                             # rung's own move over (t-1, t), side terms
            if mp is not None and mp.get('yb') is not None and mp.get('ya') is not None:
                mm = (mp['yb'] + mp['ya']) / 2
                cont = ((yb + ya) / 2 - mm) * (1 if side == 'YES' else -1)
            e = dict(ser=ser, i=i, day=DAY[i], blk=BLK[i], side=side, ask=ask, mid0=mid0, bidx=bidx, midx=midx, rung=rg['id'], cont=cont,
                     spread=ya - yb, dS=d, thr=th)
            sg = 1.0 if d > 0 else -1.0
            e['pc'] = sg * math.log(SS[p][i + h] / SS[p][i])                      # perp continuation after the signal, signed, frames t -> t+h
            e['g_mid'] = None if midx is None else midx - mid0
            e['n_mid'] = None if midx is None else midx - mid0 - fee(mid0) - fee(midx)
            e['g_bid'] = bidx - ask
            e['n_bid_entry'] = bidx - ask - fee(ask)
            e['n_bid_both'] = bidx - ask - fee(ask) - fee(bidx)
            ev.append(e); free = i + h + 1                                       # next entry only after one flat frame
    return ev, info


MEAS = [('g_mid', 'mid-to-mid, gross (no spread, no fee)'), ('n_mid', 'mid-to-mid, net of fee on both sides (fee at mids)'),
        ('g_bid', 'bid-mark: exit bid - entry ask, before fees'), ('n_bid_entry', 'bid-mark net of the entry fee only (engine mark, position kept)'),
        ('n_bid_both', 'bid-mark net of entry fee AND exit fee (taker round trip)')]


def trade_table(ev):
    for key, name in MEAS:
        L = [e for e in ev if e[key] is not None]
        if not L:
            out('    %-62s n=0' % name); continue
        v = np.array([e[key] for e in L])
        out('    %-62s n=%3d mean %+6.2fc median %+6.2fc positive %4.1f%% | day-boot90 %s | 4h-block-boot90 %s | event-boot90 %s (iid t=%.2f)' % (
            name, len(L), 100 * v.mean(), 100 * np.median(v), 100 * np.mean(v > 0),
            fmt_ci(boot_ci(v, [e['day'] for e in L], seed=3)), fmt_ci(boot_ci(v, [e['blk'] for e in L], seed=4)),
            fmt_ci(boot_ci(v, np.arange(len(L)), seed=5)), v.mean() / (v.std(ddof=1) / math.sqrt(len(L))) if len(L) > 2 and v.std() > 0 else float('nan')))


out('')
out('=' * 100)
out('4. RUNG-LEVEL TAKER TRADES  |dS_t| > 1 sd: buy at the frame-t ASK the YES rung nearest 50c (dS>0) or its NO side (dS<0, NO ask = 1 - yb); exit marked at frame t+h (h = 1, 2)')
out('   rung = two-sided greater rung of the nearest event with mid .03-.97, spread <= 5c, mid nearest 50c; fee = 0.07 p (1-p) per side; one open position per series (next entry only after a flat frame);')
out('   n = trades (events), not rung observations; "frames" = distinct signal frames (cross-series trades on one frame are correlated, which the clustering handles)')
TRADES = {}
for tier in TIERS:
    for mode in ('exp', 'full'):
        for h in (1, 2):
            ev, info = build_trades(tier, mode, h)
            TRADES[(tier, mode, h)] = ev
            out('--- %-5s thr=%-4s h=%d: raw triggers %3d | dropped: window/zone/gap %d, no ladder %d, no rung %d, rung absent at exit %d, lockout %d | trades %3d, frames %2d, days %s, 4h-blocks %d, one-sided exit book %d' % (
                tier, mode, h, info['trig'], info['gap'], info['nolad'], info['norung'], info['noexit'], info['lock'], len(ev),
                len(set(e['i'] for e in ev)), sorted(set(e['day'] for e in ev)), len(set(e['blk'] for e in ev)), sum(1 for e in ev if e['midx'] is None)))
            if ev:
                cs_ = [e['cont'] for e in ev if e['cont'] is not None]
                out('    entry cost anatomy (cents/contract, means): spread %.2f, entry fee %.2f, exit fee (at bid) %.2f; mean ask %.3f; YES %d NO %d; rung moved with the perp over (t-1,t) by %+.2fc on average (n=%d)' % (
                    100 * np.mean([e['spread'] for e in ev]), 100 * np.mean([fee(e['ask']) for e in ev]), 100 * np.mean([fee(e['bidx']) for e in ev]), np.mean([e['ask'] for e in ev]),
                    sum(1 for e in ev if e['side'] == 'YES'), sum(1 for e in ev if e['side'] == 'NO'), 100 * np.mean(cs_), len(cs_)))
                out('    perp after the signal (signed by the trade direction, mean): |dS_t| trigger %.3f%%, continuation t->t+%d %+.3f%% (n=%d; positive = momentum, which the ladder would follow contemporaneously)' % (
                    100 * np.mean([abs(e['dS']) for e in ev]), h, 100 * np.mean([e['pc'] for e in ev]), len(ev)))
                trade_table(ev)
                L = [e for e in ev if e['g_mid'] is not None]
                if len(L) >= 10:
                    b, se, G = ols_cl([100 * e['g_mid'] for e in L], [100 * e['pc'] for e in L], [e['blk'] for e in L])
                    out('    decomposition of the gross mid-to-mid gain (cents) on the perp continuation (%%): gain = a + b*pc:  a = %+.2fc (SE 4h-block %.2f)  b = %+.2fc per 1%% (SE %.2f)  [a = what is left when the perp does not move on]' % (b[0], se[0], b[1], se[1]))
                if mode == 'exp':
                    parts = []
                    for s in SER:
                        vs = np.array([e['n_bid_both'] for e in ev if e['ser'] == s]); rest = np.array([e['n_bid_both'] for e in ev if e['ser'] != s])
                        parts.append('%s n=%d %+.2fc (without it %+.2fc)' % (s, len(vs), 100 * vs.mean() if len(vs) else float('nan'), 100 * rest.mean() if len(rest) else float('nan')))
                    out('    taker-round-trip net by series, and mean without that series: ' + '; '.join(parts))


# ---------------------------------------------------------------- 2c. distributed lag, randomisation test
out('')
out('=' * 100)
out('2c. DISTRIBUTED LAG  dc_t = a + b0 dS_t + b1 dS_{t-1} + b2 dS_{t-2}  (pairs with frames t-3..t consecutive; b1 = ladder still absorbing the perp move of 30 min ago, b2 = 60 min ago)')
def build_dl(tier):
    ob = []
    for ser in SER:
        p = PERP[ser]
        for i in range(3, N):
            a, b = FIT['norm'][ser][i - 1], FIT['norm'][ser][i]
            if not a or not b or a['ev'] != b['ev']: continue
            if not all(pair_perp_ok(p, j, tier) for j in (i - 2, i - 1, i)): continue
            if tier == 'CLEAN' and not close_ok(ser, i): continue
            ob.append(dict(ser=ser, i=i, day=DAY[i], blk=BLK[i], dc=math.log(b['c'] / a['c']), d0=dS(ser, i), d1=dS(ser, i - 1), d2=dS(ser, i - 2)))
    return ob
DL = {}
for tier in TIERS:
    ob = build_dl(tier); DL[tier] = ob
    if len(ob) < 30:
        out('  %-5s n=%d too few' % (tier, len(ob))); continue
    y = [o['dc'] for o in ob]; X = [[o['d0'], o['d1'], o['d2']] for o in ob]; g = [o['ser'] for o in ob]
    rd = fe_ols(y, X, g, [o['day'] for o in ob]); rb = fe_ols(y, X, g, [o['blk'] for o in ob])
    out('  %-5s n=%3d frames %2d | ' % (tier, rd['n'], len(set(o['i'] for o in ob))) + ' | '.join('b%d %+7.4f (SEday %.4f, SEblk %.4f)' % (k, rd['beta'][k], rd['se'][k], rb['se'][k]) for k in range(3)) + ' | R2 %.4f' % rd['r2'])
    rd = fe_ols(y, [[o['d1']] for o in ob], g, [o['day'] for o in ob]); rb = fe_ols(y, [[o['d1']] for o in ob], g, [o['blk'] for o in ob])
    out('        b1 alone (dc_t on dS_{t-1}, = R1 shifted one frame): %+7.4f (SEday %.4f, SEblk %.4f)' % (rd['beta'][0], rd['se'][0], rb['se'][0]))

out('  per series (LIVE): ' )
for ser in SER:
    ob = [o for o in DL['LIVE'] if o['ser'] == ser]
    if len(ob) < 15: out('    %-10s n=%d too few' % (ser, len(ob))); continue
    y = [o['dc'] for o in ob]; X = [[o['d0'], o['d1'], o['d2']] for o in ob]
    rb = fe_ols(y, X, [ser] * len(ob), [o['blk'] for o in ob])
    out('    %-10s n=%3d | ' % (ser, rb['n']) + ' | '.join('b%d %+7.4f (SEblk %.4f)' % (k, rb['beta'][k], rb['se'][k]) for k in range(3)))

out('')
out('2c-big. same distributed lag on the subsample where the signal move dS_{t-1} was above 1 sd (thr exp at frame t-1): b1 = catch-up one frame after a big perp move, b2 = two frames after')
for tier in TIERS:
    ob = [o for o in DL[tier] if (thr(o['ser'], tier, o['i'] - 1, 'exp') is not None and abs(o['d1']) > thr(o['ser'], tier, o['i'] - 1, 'exp'))]
    if len(ob) < 20:
        out('  %-5s n=%d too few' % (tier, len(ob))); continue
    y = [o['dc'] for o in ob]; X = [[o['d0'], o['d1'], o['d2']] for o in ob]; g = [o['ser'] for o in ob]
    rd = fe_ols(y, X, g, [o['day'] for o in ob]); rb = fe_ols(y, X, g, [o['blk'] for o in ob])
    out('  %-5s n=%3d frames %2d blocks %d | ' % (tier, rd['n'], len(set(o['i'] for o in ob)), rb['G']) + ' | '.join('b%d %+7.4f (SEday %.4f, SEblk %.4f)' % (k, rd['beta'][k], rd['se'][k], rb['se'][k]) for k in range(3)) + ' | R2 %.4f' % rd['r2'])
    oc = [o for o in DL[tier] if o not in ob]
    out('        complement (dS_{t-1} not big) n=%d: ' % len(oc) + ' | '.join('b%d %+7.4f (SEblk %.4f)' % (k, fe_ols([o['dc'] for o in oc], [[q['d0'], q['d1'], q['d2']] for q in oc], [o['ser'] for o in oc], [o['blk'] for o in oc])['beta'][k], fe_ols([o['dc'] for o in oc], [[q['d0'], q['d1'], q['d2']] for q in oc], [o['ser'] for o in oc], [o['blk'] for o in oc])['se'][k]) for k in (1, 2)))

out('')
out('2d. CIRCULAR-SHIFT RANDOMISATION of R1 (pooled FE slope of dc_{t+1} on dS_t): dS of the same series is taken from frame shifted by k places inside the sample, which keeps')
out('    the cross-series and serial structure of dS and breaks any link with dc_{t+1}; p = share of shifts with |slope| >= |observed|')
def shift_test(tier):
    trip = RES[tier][0]
    frames = sorted(set(o['i'] for o in trip)); pos = {f: k for k, f in enumerate(frames)}
    dmap = {(o['ser'], o['i']): o['dS'] for o in trip}
    def slope(shift):
        y, x, g = [], [], []
        for o in trip:
            j = frames[(pos[o['i']] + shift) % len(frames)]
            v = dmap.get((o['ser'], j))
            if v is None: continue
            y.append(o['dcn']); x.append(v); g.append(o['ser'])
        r = fe_ols(y, x, g, np.arange(len(y)))
        return r['beta'][0], len(y)
    b0, n0 = slope(0)
    nulls = [slope(k)[0] for k in range(3, len(frames) - 2)]
    nulls = [b for b in nulls if not np.isnan(b)]
    p = (1 + sum(1 for b in nulls if abs(b) >= abs(b0))) / (1 + len(nulls))
    return b0, n0, len(nulls), p, float(np.std(nulls)), float(np.quantile(nulls, 0.05)), float(np.quantile(nulls, 0.95))
SHIFT = {}
for tier in ('LIVE', 'CLEAN'):
    b0, n0, ns, p, sdn, q05, q95 = shift_test(tier)
    SHIFT[tier] = (b0, ns, p)
    out('  %-5s observed slope %+.4f (n=%d); %d shifts: null sd %.4f, 5-95%% band [%+.4f, %+.4f]; two-sided p = %.3f' % (tier, b0, n0, ns, sdn, q05, q95, p))


out('')
out('4c. THE CLEAN, thr=exp TRADES ONE BY ONE (time, series, side, rung, entry ask, exit bid at t+h, net of both fees, signed perp continuation)')
for h in (1, 2):
    out('  h=%d' % h)
    for e in TRADES[('CLEAN', 'exp', h)]:
        out('    %s %-10s %-3s %-26s ask %.2f exit-bid %.2f net %+6.2fc  gross-mid %s  perp-cont %+.3f%%  |dS| %.3f%% (thr %.3f%%)' % (
            iso(TS[e['i']]), e['ser'], e['side'], e['rung'].split('K:')[1], e['ask'], e['bidx'], 100 * e['n_bid_both'],
            ('%+6.2fc' % (100 * e['g_mid'])) if e['g_mid'] is not None else '   n/a', 100 * e['pc'], 100 * abs(e['dS']), 100 * e['thr']))


# ---------------------------------------------------------------- 6. tape timing and lead profile
out('')
out('=' * 100)
out('6. PERP TAPE (2-minute rows, last 24 h only: %s to %s): timing of the perp read versus the ladder read, and a finer lead profile' % (iso(tape_lo), iso(tape_hi)))
TAPEX = {p: [r[0] for r in TAPE[p]] for _, p in SERIES}
def Sat(p, t):
    xs = TAPEX[p]; j = bisect.bisect_right(xs, t) - 1
    if j < 0 or j + 1 >= len(xs) or xs[j + 1] - xs[j] > 400: return None
    f = (t - xs[j]) / (xs[j + 1] - xs[j])
    return ((1 - f) * TAPE[p][j][4] + f * TAPE[p][j + 1][4]) / min(CS[p])
TP = {}; TP6 = {}; TPR1 = {}
for tier in ('LIVE', 'CLEAN'):
    pairs = RES[tier][1]; trip = RES[tier][0]
    ob = []
    for o in pairs:
        p = PERP[o['ser']]; t = TS[o['i']]; t0 = TS[o['i'] - 1]
        a, b, c = Sat(p, t), Sat(p, t + 96), Sat(p, t + 48); d0 = Sat(p, t0 + 48)
        if None in (a, b, c, d0): continue
        o2 = dict(o); o2['r96'] = math.log(b / a); o2['dSs'] = math.log(c / d0)
        ob.append(o2)
    out('--- %s pairs with tape coverage: %d (frames %d)' % (tier, len(ob), len(set(o['i'] for o in ob))))
    if len(ob) >= 30:
        r96 = np.array([o['r96'] for o in ob]); dsv = np.array([o['dS'] for o in ob])
        out('    perp move between the frame stamp and +96 s (the ladder fetch window): sd %.4f%% against sd of the 30-min dS %.4f%% -> %.1f%% of the variance of one frame step' % (100 * r96.std(), 100 * dsv.std(), 100 * r96.var() / dsv.var()))
        g = [o['ser'] for o in ob]
        for lab, cols in (('dc_t ~ dS_t (stamp)', [lambda o: o['dS']]), ('dc_t ~ dS*_t (S read at stamp+48 s)', [lambda o: o['dSs']]), ('dc_t ~ dS_t + r96_t', [lambda o: o['dS'], lambda o: o['r96']])):
            y = [o['dc'] for o in ob]; X = [[c(o) for c in cols] for o in ob]
            rb = fe_ols(y, X, g, [o['blk'] for o in ob])
            out('    %-40s ' % lab + ' | '.join('b%d %+.4f (SEblk %.4f)' % (k, rb['beta'][k], rb['se'][k]) for k in range(len(cols))) + ' | R2 %.4f n=%d' % (rb['r2'], rb['n']))
    # R1 with the tape-timed S
    ob2 = []
    for o in trip:
        p = PERP[o['ser']]; i = o['i']
        s0, s1 = Sat(p, TS[i - 1] + 48), Sat(p, TS[i] + 48)
        if s0 is None or s1 is None: continue
        o2 = dict(o); o2['dSs'] = math.log(s1 / s0); ob2.append(o2)
    if len(ob2) >= 30:
        g = [o['ser'] for o in ob2]; y = [o['dcn'] for o in ob2]
        for lab, key in (('R1 dc_{t+1} ~ dS_t (stamp)', 'dS'), ('R1 dc_{t+1} ~ dS*_t (stamp+48 s)', 'dSs')):
            rb = fe_ols(y, [[o[key]] for o in ob2], g, [o['blk'] for o in ob2])
            TPR1[(tier, key)] = (rb['beta'][0], rb['se'][0], rb['n'])
            out('    %-40s b %+.4f (SEblk %.4f, G=%d) n=%d' % (lab, rb['beta'][0], rb['se'][0], rb['G'], rb['n']))
    # lead profile: the ladder interval [stamp_{t-1}+48 s, stamp_t+48 s] is cut into three equal windows (k0 newest..k2) and the three
    # ten-minute windows just before it (k3 nearest..k5); aligning to the ladder interval keeps a 31-minute frame step from leaking into k3
    prof = []
    for o in pairs:
        p = PERP[o['ser']]; a_ = TS[o['i'] - 1] + 48; b_ = TS[o['i']] + 48
        cuts = [b_, a_ + (b_ - a_) * 2 / 3, a_ + (b_ - a_) / 3, a_, a_ - 600, a_ - 1200, a_ - 1800]
        pts = [Sat(p, c) for c in cuts]
        if None in pts: continue
        o2 = dict(o); o2['w'] = [math.log(pts[k] / pts[k + 1]) for k in range(6)]; prof.append(o2)
    out('    lead profile (dc_t on perp returns: k0-k2 = thirds of the ladder interval, newest first; k3-k5 = ten-minute windows before the interval): n=%d, frames %d' % (len(prof), len(set(o['i'] for o in prof))))
    if len(prof) >= 40:
        g = [o['ser'] for o in prof]; y = [o['dc'] for o in prof]
        rb = fe_ols(y, [o['w'] for o in prof], g, [o['blk'] for o in prof])
        TP6[tier] = (list(rb['beta']), list(rb['se']))
        out('      6 windows: ' + ' '.join('k%d %+.3f(%.3f)' % (k, rb['beta'][k], rb['se'][k]) for k in range(6)) + ' | R2 %.4f' % rb['r2'])
        rb = fe_ols(y, [[sum(o['w'][:3]), sum(o['w'][3:])] for o in prof], g, [o['blk'] for o in prof])
        out('      2 windows: perp return over the ladder interval b %+.4f (SEblk %.4f) | over the 30 min before it b %+.4f (SEblk %.4f) [lead >= 30 min if the second is positive]' % (rb['beta'][0], rb['se'][0], rb['beta'][1], rb['se'][1]))
        TP[tier] = (rb['beta'][0], rb['se'][0], rb['beta'][1], rb['se'][1], len(prof))


# ---------------------------------------------------------------- 7. power
out('')
out('=' * 100)
out('7. POWER (rough).  Frames per full trading day ~ 47 (30-min frames); SE is assumed to scale as 1/sqrt(days); 80% power at two-sided 5% = 2.8 SE')
FPD = 47.0
for tier in ('LIVE', 'CLEAN'):
    r = RES[tier][2]['R1']; name, rd, rb = r
    trip = RES[tier][0]; fr = len(set(o['i'] for o in trip)); Dn = fr / FPD
    gam, se = rd['beta'][0], rb['se'][0]
    ev1 = TRADES[(tier, 'exp', 1)]
    cost = np.mean([e['spread'] + fee(e['ask']) + fee(e['bidx']) for e in ev1]); move = np.mean([e['cont'] for e in ev1 if e['cont'] is not None])
    phi = cost / move
    out('--- %s: R1 pooled gamma = %+.4f, SE(4h-block) %.4f, from %d distinct frames = %.2f full-day equivalents' % (tier, gam, se, fr, Dn))
    dlob = DL[tier]; rdl = fe_ols([o['dc'] for o in dlob], [[o['d0'], o['d1'], o['d2']] for o in dlob], [o['ser'] for o in dlob], [o['blk'] for o in dlob])
    b1, se1 = rdl['beta'][1], rdl['se'][1]; Dd = len(set(o['i'] for o in dlob)) / FPD
    out('    distributed-lag version (contemporaneous perp move controlled, tighter): b1 = %+.4f, SE(4h-block) %.4f, %d frames = %.2f days; MDE at 80%% power %.3f; days to confirm b1 at 80%% power %.1f; gain at b1 = %.1fc vs cost %.1fc' % (
        b1, se1, len(set(o['i'] for o in dlob)), Dd, 2.8 * se1, Dd * (2.8 * se1 / b1) ** 2 if b1 > 0 else float('nan'), 100 * b1 * move, 100 * cost))
    out('    minimum detectable lag at 80%% power now: %.3f (in units of the contemporaneous pass-through ~ %.2f)' % (2.8 * se, RES[tier][2]['R3'][1]['beta'][0]))
    out('    trade arithmetic (h=1, thr exp): round-trip cost = spread %.2fc + fees %.2fc = %.2fc per contract; ATM rung moves %.2fc contemporaneously with a 1-sd perp move -> break-even catch-up fraction phi* = %.2f' % (
        100 * np.mean([e['spread'] for e in ev1]), 100 * np.mean([fee(e['ask']) + fee(e['bidx']) for e in ev1]), 100 * cost, 100 * move, phi))
    out('    distance of the estimate from phi*: (phi* - gamma)/SE = %.1f standard errors; 90%% interval of gamma (4h-block, t with G-1 df) [%+.3f, %+.3f]' % (
        (phi - gam) / se, gam - tdist.ppf(0.95, rb['G'] - 1) * se, gam + tdist.ppf(0.95, rb['G'] - 1) * se))
    if gam > 0:
        out('    full-day equivalents needed to confirm gamma = %+.3f at 80%% power: %.1f  (i.e. %.1f more beyond the %.2f held)  -- but at that size the trade nets about %+.1fc per contract (gamma x move - cost)' % (
            gam, Dn * (2.8 * se / gam) ** 2, Dn * (2.8 * se / gam) ** 2 - Dn, Dn, 100 * (gam * move - cost)))
    out('    full-day equivalents needed to detect a lag as big as phi* = %.2f: %.2f' % (phi, Dn * (2.8 * se / phi) ** 2))
    for h in (1, 2):
        ev = TRADES[(tier, 'exp', h)]
        v = np.array([e['n_bid_both'] for e in ev]); n = len(v)
        ci = boot_ci(v, [e['blk'] for e in ev], seed=4)
        se_b = (ci[1] - ci[0]) / (2 * 1.645); se_i = v.std(ddof=1) / math.sqrt(n); deff = max(1.0, (se_b / se_i) ** 2)
        frs = len(set(e['i'] for e in ev)); epd = n / (frs / FPD) if frs else float('nan')
        out('    trades h=%d (taker round trip, net): n=%d mean %+.2fc sd %.2fc; design effect from the 4h-block bootstrap %.2f; events per full day about %.0f' % (h, n, 100 * v.mean(), 100 * v.std(ddof=1), deff, epd))
        for eff in (v.mean(), 0.01):
            if eff <= 0: out('      effect %+.2fc: not positive, no sample size makes it an edge' % (100 * eff)); continue
            nn = ((1.645 + 0.84) * v.std(ddof=1) / eff) ** 2 * deff
            out('      to show a 90%% interval above zero at 80%% power for an effect of %+.2fc: n = %.0f trades = about %.0f full trading days (%.0f more)' % (100 * eff, nn, nn / epd, max(0.0, nn / epd - frs / FPD)))


# ---------------------------------------------------------------- 8. headlines
out('=' * 100)
out('8. HEADLINES (every number below was printed above; boot seeds as in section 4)')
def tr(tier, h, key='n_bid_both', mode='exp'):
    ev = [e for e in TRADES[(tier, mode, h)] if e[key] is not None]; v = np.array([e[key] for e in ev])
    return len(ev), 100 * v.mean(), boot_ci(v, [e['day'] for e in ev], seed=3), boot_ci(v, [e['blk'] for e in ev], seed=4), boot_ci(v, np.arange(len(ev)), seed=5)
for tier in ('BASE', 'LIVE', 'CLEAN'):
    P_ = RES[tier][2]; r1, r2_, r3_ = P_['R1'], P_['R2'], P_['R3']
    out('[%s] R1 dc_{t+1}~dS_t pooled %+.3f (SE day %s, SE 4h-block %.3f, R2 %.4f, n=%d) | R2 %+.3f (SEblk %.3f) | R3 contemporaneous %+.3f (SEblk %.3f, R2 %.3f, n=%d)' % (
        tier, r1[1]['beta'][0], ('%.3f' % r1[1]['se'][0]) if not np.isnan(r1[1]['se'][0]) else 'nan', r1[2]['se'][0], r1[1]['r2'], r1[1]['n'],
        r2_[1]['beta'][0], r2_[2]['se'][0], r3_[1]['beta'][0], r3_[2]['se'][0], r3_[1]['r2'], r3_[1]['n']))
    ob = DL[tier]; rb = fe_ols([o['dc'] for o in ob], [[o['d0'], o['d1'], o['d2']] for o in ob], [o['ser'] for o in ob], [o['blk'] for o in ob])
    n, ag = SIGN[(tier, 'exp')]
    out('      DL b1 %+.3f (SEblk %.3f) b2 %+.3f (SEblk %.3f), n=%d | sign agreement %d/%d = %.1f%% | R1 shift-test p %s' % (
        rb['beta'][1], rb['se'][1], rb['beta'][2], rb['se'][2], rb['n'], int(sum(ag)), n, 100 * np.mean(ag), ('%.3f' % SHIFT[tier][2]) if tier in SHIFT else 'n/a'))
    for h in (1, 2):
        n_, m_, cd, cb, ce = tr(tier, h)
        n2, m2, cd2, cb2, ce2 = tr(tier, h, 'g_mid')
        out('      trades h=%d (n=%d): gross mid-to-mid %+.2fc; net round trip %+.2fc, 90%% intervals day %s | 4h-block %s | event %s' % (h, n_, m2, m_, fmt_ci(cd), fmt_ci(cb), fmt_ci(ce)))
out('day-level view of the trades (the only honest day-clustered inference): per UTC day n / mean net round trip, and the t-interval over day means with G-1 df')
for tier in TIERS:
    for h in (1, 2):
        ev = TRADES[(tier, 'exp', h)]; days = sorted(set(e['day'] for e in ev))
        dm = [(d, sum(1 for e in ev if e['day'] == d), 100 * np.mean([e['n_bid_both'] for e in ev if e['day'] == d])) for d in days]
        if len(days) >= 2:
            m = np.mean([x[2] for x in dm]); se = np.std([x[2] for x in dm], ddof=1) / math.sqrt(len(dm)); tc = tdist.ppf(0.95, len(dm) - 1)
            ti = '[%+.1f, %+.1f]' % (m - tc * se, m + tc * se)
        else:
            ti = 'n/a (one day)'
        out('  %-5s h=%d: ' % (tier, h) + '; '.join('%s n=%d mean %+.2fc' % x for x in dm) + ' | t-interval over day means: ' + ti)
        v = sorted(e['n_bid_both'] for e in ev)
        out('        mean without the single largest winner %+.2fc (that trade %+.2fc), without the largest loser %+.2fc (that trade %+.2fc); median %+.2fc' % (
            100 * np.mean(v[:-1]), 100 * v[-1], 100 * np.mean(v[1:]), 100 * v[0], 100 * np.median(v)))
for tier in ('LIVE', 'CLEAN'):
    out('[%s tape] ladder-interval perp return b %+.3f (SE %.3f); perp return in the 30 min before the interval b %+.3f (SE %.3f), n=%d; six windows k0..k5 %s' % (
        (tier,) + TP[tier] + (' '.join('%+.2f' % b for b in TP6[tier][0]),)))
out('DECISION RULE: an edge is claimed only if the day-clustered 90%% interval of net P&L excludes zero.  Every LIVE/CLEAN trade sample sits on %d UTC trading day(s) (G=1 -> the day interval is the point estimate, no inference).' % len(set(e['day'] for e in TRADES[('CLEAN', 'exp', 1)])))
