#!/usr/bin/env python3
"""OVERREACT-808: how long does the daily ladder take to re-centre on the perp after the perp has moved
(weekend gap, daily break, overnight), and does a taker trade pay after fees against a perp-implied fair at
TWO independent vols?  Read-only on data/; no network; deterministic (seeded bootstrap).
Run:  python3 -I research/notes/overreact-808-recentre-2026-12-22.py   (about 40 s)
The ladder-centre fit (fit_norm) and anchor rules are copied from research/notes/p8-leadlag-2026-12-22.py.
Every number in research/ideas/OVERREACT-808.md is printed by this script.
"""
import bisect, datetime, glob, gzip, json, math, os, sys
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
YEAR = 365.25 * 86400
SERIES = [('KXGOLDD', 'KXGOLDPERP'), ('KXSILVERD', 'KXSILVERPERP'), ('KXWTI', 'KXWTIFUTURE'),
          ('KXBRENTD', 'KXBRENTFUTURE'), ('KXNATGASD', 'KXHHGASFUTURE'), ('KXCOPPERD', 'KXCOPPERPERP')]
SER = [s for s, _ in SERIES]
PERP = dict(SERIES)
SPREAD_MAX = 0.05
BOOT_B = 5000
np.set_printoptions(linewidth=200)


def out(*a):
    print(*a); sys.stdout.flush()


def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%M:%SZ')
def isom(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
def utc(m, d, h, mi=0): return datetime.datetime(2026, m, d, h, mi, tzinfo=UTC).timestamp()


def fee_c(p, C=100):     # taker fee in DOLLARS per contract: ceil(0.07*C*p*(1-p)) to the cent on a C-contract order, divided by C
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C


# ------------------------------------------------------------------ load
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
N = len(SN); TS = [s['ts'] for s in SN]
TAPE = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
CAND = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
SETTLED = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
RULES = json.load(open(os.path.join(R, 'data', 'meta', 'rules.json')))

out('=' * 100)
out('0. DATA AUDIT')
out('frames %d, %s to %s; spacing minutes min %.1f median %.1f max %.1f' % (N, isom(TS[0]), isom(TS[-1]),
    min(np.diff(TS)) / 60, float(np.median(np.diff(TS))) / 60, max(np.diff(TS)) / 60))
days = {}
for t in TS: days[iso(t)[:5]] = days.get(iso(t)[:5], 0) + 1
out('frames per UTC day: ' + ', '.join('%s %d' % kv for kv in sorted(days.items())))
OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for _, p in SERIES}
SS = {}
for _, p in SERIES:
    SS[p] = [(s['perps']['P:' + p]['ref'] / s['perps']['P:' + p]['cs']) if s['perps'].get('P:' + p) and s['perps']['P:' + p].get('ref') else None for s in SN]
for _, p in SERIES:
    out('  %-14s open flag 0->1 or 1->0 flips: %s' % (p, [(isom(TS[i]), int(OPEN[p][i])) for i in range(1, N) if OPEN[p][i] != OPEN[p][i - 1]]))
out('perp tape: %s to %s (%d rows/series, cols [ts,bid,ask,last,ref])' % (isom(TAPE['KXGOLDPERP'][0][0]), isom(TAPE['KXGOLDPERP'][-1][0]), len(TAPE['KXGOLDPERP'])))

# ladders: nearest-close event
LAD = {s: [None] * N for s in SER}
for i, sn in enumerate(SN):
    byser = {x: [] for x in SER}
    for m in sn['markets']:
        if m['series'] in byser: byser[m['series']].append(m)
    for ser in SER:
        evc = {}
        for m in byser[ser]: evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        cand = [(c, e) for e, c in evc.items() if c > sn['ts']]
        if not cand: continue
        c, e = min(cand)
        rungs = []
        for m in byser[ser]:
            if m['event'] != e or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None: continue
            rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs'), yas=m.get('yas')))
        LAD[ser][i] = dict(ev=e, close=c, rungs=rungs)


def eff_close(ser, close):
    """time the settlement value becomes known: WTI settles on the NYMEX daily settlement (14:30 ET = 19:30Z), the rest on the 1-min candle at the close."""
    return close - 4 * 3600 if ser == 'KXWTI' else close


def anchors(rungs):
    A = []
    for r in rungs:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb) or ya - yb > SPREAD_MAX + 1e-9: continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97: A.append((r['K'], mid))
    A.sort()
    return A


def fit_norm(A):
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng = K[-1] - K[0]
    if rng <= 0: return None
    o = np.argsort(P); c0 = float(np.interp(0.5, P[o], K[o]))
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
    if onb or not best.success: return None
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A))


# fits for every frame with a ladder, whether or not the perp flag is open (anchoring needs the closed-window fits too)
FIT = {s: [None] * N for s in SER}
for ser in SER:
    for i in range(N):
        L = LAD[ser][i]
        if not L or SS[PERP[ser]][i] is None: continue
        A = anchors(L['rungs'])
        if len(A) < 5: continue
        f = fit_norm(A)
        if f is None: continue
        f.update(ev=L['ev'], close=L['close'], S=SS[PERP[ser]][i], open=OPEN[PERP[ser]][i], i=i)
        FIT[ser][i] = f
out('fitted frames per series (any perp flag): ' + ', '.join('%s %d (open %d)' % (s, sum(1 for f in FIT[s] if f), sum(1 for f in FIT[s] if f and f['open'])) for s in SER))


# ------------------------------------------------------------------ vol input 1: trailing 7-day trading-hour candle vol
def candle_vol(ser, t, days=7):
    rows = CAND[PERP[ser]]
    xs = [r[0] for r in rows]
    hi = bisect.bisect_right(xs, t)                       # candle ts is the END of its hour
    lo = bisect.bisect_left(xs, t - days * 86400)
    rets = []
    for j in range(max(lo, 1), hi):
        a, b = rows[j - 1], rows[j]
        if b[0] - a[0] > 3600 * 1.1: continue
        if b[2] == b[3]: continue                          # flat candle: closed book
        end = datetime.datetime.fromtimestamp(b[0], UTC)
        # skip the venue weekend (Fri 22:00Z .. Sun 23:00Z, candle end times)
        wd = end.weekday(); hr = end.hour + end.minute / 60
        if (wd == 4 and hr > 22) or wd == 5 or (wd == 6 and hr <= 23): continue
        rets.append(math.log(b[4] / a[4]))
    if len(rets) < 40: return None
    return float(np.std(rets, ddof=1) * math.sqrt(YEAR / 3600.0)), len(rets)


def digital(S, K, tau, vol):                               # zero-drift lognormal P(S_T > K)
    if tau <= 0 or vol <= 0: return float(S > K)
    s = vol * math.sqrt(tau)
    return float(norm.cdf((math.log(S / K) - 0.5 * s * s) / s))


# ------------------------------------------------------------------ causal basis b = median ln(c/S) over earlier fits
def basis_anchor(ser, i, hours=6.0, kmin=4, kmax=8):
    xs = []
    for j in range(i - 1, -1, -1):
        if TS[i] - TS[j] > hours * 3600: break
        f = FIT[ser][j]
        if f and f['open']: xs.append(math.log(f['c'] / f['S']))
        if len(xs) >= kmax: break
    return (float(np.median(xs)), len(xs)) if len(xs) >= kmin else (None, len(xs))


def sess(t):
    h = datetime.datetime.fromtimestamp(t, UTC).hour
    return 'ASIA00-07' if h < 7 else 'EU07-13' if h < 13 else 'US13-22' if h < 22 else 'BRK22-24'


# =========================================================================================================
out('=' * 100)
out('1. REOPEN WINDOWS: the ladder centre against the perp-implied centre S*exp(b), b anchored at the last frame BEFORE the reopen (frozen, so the gap cannot be absorbed into it)')
out('   dev = (c - S exp(b)) / w   in ladder widths (w = fitted normal sd of the ladder, price units);  cents = 100 * 0.3989 * |dev| = what the ATM rung is off if the perp is right')
out('   T0 = calendar reopen 23:00Z (CME metals/energy Globex reopen 18:00 ET). Frames after T0 listed with minutes since T0. A frame is "re-centred" when |dev| < 0.10 w (about 4c at the money).')
REOPENS = [('Sun 12-20', utc(12, 20, 23)), ('Mon 12-21', utc(12, 21, 23))]
rows_re = []
for lab, T0 in REOPENS:
    out('  --- %s reopen, T0 = %s' % (lab, isom(T0)))
    iL = max(i for i in range(N) if TS[i] < T0)
    for ser in SER:
        # b anchor from fits at or before L, any flag, last 6 h, median of up to 8 (fit flags ignored here: the closed-window frozen S is the Friday print)
        xs = []
        for j in range(iL, -1, -1):
            if TS[iL] - TS[j] > 6 * 3600: break
            f = FIT[ser][j]
            if f: xs.append(math.log(f['c'] / f['S']))
            if len(xs) >= 8: break
        if len(xs) < 3:
            out('  %-10s no anchor (%d fits in the 6 h before L=%s)' % (ser, len(xs), isom(TS[iL]))); continue
        b = float(np.median(xs))
        line = []
        first_rc = None
        for k in range(iL, min(iL + 7, N)):
            f = FIT[ser][k]
            if not f or TS[k] - T0 > 4 * 3600: line.append('%+4.0fm: no fit' % ((TS[k] - T0) / 60)); continue
            dev = (f['c'] - f['S'] * math.exp(b)) / f['w']
            line.append('%+4.0fm: S %.5g c %.5g dev %+5.2fw (%4.1fc)' % ((TS[k] - T0) / 60, f['S'], f['c'], dev, 100 * 0.3989 * abs(dev)))
            rows_re.append((lab, ser, (TS[k] - T0) / 60, dev, f['w'], f['S'], f['c']))
            if TS[k] > T0 and first_rc is None and abs(dev) < 0.10: first_rc = (TS[k] - T0) / 60
        out('  %-10s b=%+.5f (n=%d)  re-centred (|dev|<0.10w) first at: %s' % (ser, b, len(xs), '%+.0f min after T0' % first_rc if first_rc is not None else 'not within 6 frames'))
        for l in line: out('        ' + l)

# ceiling: what the ATM rung could pay if the ladder were 100% stale at L and the first fast tick saw all of the gap
out('')
out('1a. CEILING per reopen window: G = S(first frame >= T0+15 min) - S(L); max_c = 100*0.3989*|G|/w_L = the move of the nearest-50c rung if the whole gap were still unpriced; cost = entry fee + half-spread + exit fee + half-spread (50c)')
CEIL = []
for lab, T0 in REOPENS:
    iL = max(i for i in range(N) if TS[i] < T0)
    iF = min(i for i in range(N) if TS[i] >= T0 + 15 * 60)
    for ser in SER:
        fL, fF = FIT[ser][iL], FIT[ser][iF]
        if not fL or not fF: continue
        def atm(i):
            cand = [r for r in LAD[ser][i]['rungs'] if r['yb'] is not None and r['ya'] is not None and r['ya'] > r['yb'] and 0.3 <= (r['ya'] + r['yb']) / 2 <= 0.7]
            return min(cand, key=lambda r: abs((r['ya'] + r['yb']) / 2 - 0.5)) if cand else None
        rL, rF = atm(iL), atm(iF)
        G = fF['S'] - fL['S']
        mx = 100 * 0.3989 * abs(G) / fL['w']
        spr = 100 * (rL['ya'] - rL['yb']) if rL else float('nan')
        cost = 2 * 100 * fee_c(0.5) + spr
        CEIL.append((lab, ser, G, fL['w'], mx, spr, cost))
        out('  %-10s %-10s G %+.5g  w_L %.4g  G/w %+.2f  max_c %5.1fc | ATM spread at L %.0fc | cost %.1fc | ceiling net %+.1fc' % (lab, ser, G, fL['w'], G / fL['w'], mx, spr, cost, mx - cost))
gap = [c for c in CEIL if abs(c[2]) / c[3] >= 0.10]
out('  windows with |G|/w >= 0.10: %d of %d; mean max_c %.1fc, mean cost %.1fc, so the ladder must still be >= %.0f%% stale at the first fast tick for break-even; ceiling net if 100%% stale %+.1fc' % (
    len(gap), len(CEIL), np.mean([c[4] for c in gap]), np.mean([c[6] for c in gap]), 100 * np.mean([c[6] for c in gap]) / np.mean([c[4] for c in gap]), np.mean([c[4] - c[6] for c in gap])))

# the 2-min perp tape pins WHEN the underlying moved at the Monday reopen
out('')
out('1b. Monday 12-21 reopen on the 2-min perp tape (the only reopen inside the 24 h tape): first row where ref differs from the 22:45Z ref, and ref gap at the first ladder frames')
for ser in SER:
    p = PERP[ser]; rows = TAPE[p]
    pre = [r for r in rows if utc(12, 21, 22, 40) <= r[0] <= utc(12, 21, 22, 59)]
    post = [r for r in rows if utc(12, 21, 23, 0) <= r[0] <= utc(12, 21, 23, 40)]
    if not pre or not post: out('  %-10s no tape rows' % ser); continue
    ref0 = pre[-1][4]
    mov = [r for r in post if abs(r[4] - ref0) > 1e-12]
    big = max(post, key=lambda r: abs(r[4] - ref0))
    mid = lambda r: (r[1] + r[2]) / 2
    out('  %-10s ref at %s %.5g | first changed ref row %s | max |ref gap| in 23:00-23:40: %.5g at %s (%.3f%% of ref) | perp book mid - ref at 22:59 row %.5g, at %s %.5g' % (
        ser, iso(pre[-1][0]), ref0, iso(mov[0][0]) if mov else 'never', big[4] - ref0, iso(big[0]), 100 * (big[4] - ref0) / ref0,
        mid(pre[-1]) - pre[-1][4], iso(big[0]), mid(big) - big[4]))
out('  (the tape is 2-min; frames are 30-min; ladder rows are fetched about 85-160 s after the frame stamp per the earlier notes, not re-verified)')

# =========================================================================================================
out('=' * 100)
out('2. STALENESS CENSUS over ALL open-perp frames with a causal basis (median ln(c/S) of the previous 4-8 open fits within 6 h; fail closed otherwise), >= 2 h to the effective settle')
out('   dev_k = (c_k - S_k exp(b_k)) / w_k; cents = 100*0.3989*|dev_k|. Cost to beat at the money: half-spread ~1.3c + 2 fees ~3.5c = about 5c (taker round trip), 3c one way (entry + hold to settlement)')
CEN = []
excl = dict(no_fit=0, no_basis=0, near_close=0)
for ser in SER:
    p = PERP[ser]
    for i in range(N):
        f = FIT[ser][i]
        if not f or not f['open']: excl['no_fit'] += 1; continue
        if eff_close(ser, f['close']) - TS[i] < 2 * 3600: excl['near_close'] += 1; continue
        b, nb = basis_anchor(ser, i)
        if b is None: excl['no_basis'] += 1; continue
        dev = (f['c'] - f['S'] * math.exp(b)) / f['w']
        CEN.append(dict(ser=ser, i=i, ev=f['ev'], dev=dev, cents=100 * 0.3989 * abs(dev), sess=sess(TS[i]), t=TS[i], w=f['w'], c=f['c'], S=f['S'], b=b))
out('census rows %d; excluded: %s' % (len(CEN), excl))
c_all = np.array([r['cents'] for r in CEN])
out('all: median %.2fc p75 %.2fc p90 %.2fc p99 %.2fc max %.2fc;  share >= 2c %.1f%%, >= 4c %.1f%%, >= 6c %.1f%%' % (
    np.median(c_all), np.percentile(c_all, 75), np.percentile(c_all, 90), np.percentile(c_all, 99), c_all.max(),
    100 * np.mean(c_all >= 2), 100 * np.mean(c_all >= 4), 100 * np.mean(c_all >= 6)))
out('%-10s %5s %7s %7s %7s | >=2c  >=4c  >=6c' % ('series', 'n', 'median', 'p90', 'max'))
for ser in SER:
    x = np.array([r['cents'] for r in CEN if r['ser'] == ser])
    if len(x): out('%-10s %5d %7.2f %7.2f %7.2f | %4.1f%% %4.1f%% %4.1f%%' % (ser, len(x), np.median(x), np.percentile(x, 90), x.max(), 100 * np.mean(x >= 2), 100 * np.mean(x >= 4), 100 * np.mean(x >= 6)))
out('by UTC session:')
for sname in ('ASIA00-07', 'EU07-13', 'US13-22', 'BRK22-24'):
    x = np.array([r['cents'] for r in CEN if r['sess'] == sname])
    if len(x): out('  %-10s n %4d median %.2fc p90 %.2fc | >=4c %.1f%% >=6c %.1f%%' % (sname, len(x), np.median(x), np.percentile(x, 90), 100 * np.mean(x >= 4), 100 * np.mean(x >= 6)))
# first 3 frames after a perp flag reopen or 23:00Z calendar reopen vs others
def post_reopen(r):
    for _, T0 in REOPENS:
        if T0 < r['t'] <= T0 + 100 * 60: return True
    return False
a = np.array([r['cents'] for r in CEN if post_reopen(r)]); bb = np.array([r['cents'] for r in CEN if not post_reopen(r)])
out('first 100 min after a 23:00Z reopen: n %d median %.2fc max %.2fc >=4c %.1f%% | all other frames n %d median %.2fc >=4c %.1f%%' % (len(a), np.median(a) if len(a) else float('nan'), a.max() if len(a) else float('nan'), 100 * np.mean(a >= 4) if len(a) else float('nan'), len(bb), np.median(bb), 100 * np.mean(bb >= 4)))
out('the %d largest dev rows (cents), with the frame:' % 12)
for r in sorted(CEN, key=lambda r: -r['cents'])[:12]:
    out('   %-10s %s %-9s dev %+5.2fw = %5.1fc  S %.5g c %.5g  b %+.5f  %s' % (r['ser'], isom(r['t']), r['sess'], r['dev'], r['cents'], r['S'], r['c'], r['b'], r['ev'].split('-')[-1]))

# how fast does dev close?  dev_{k+1} on dev_k, consecutive frames, same event
out('')
out('2b. persistence of dev: dev_{k+1} = rho * dev_k (through the origin), consecutive frames (<= 35 min) and same event; block bootstrap over 4-hour blocks.')
out('    CAUTION: dev contains the fit noise of c_k (rms 1-2.5c), which alone makes rho < 1; rho near 0 means "re-centred by the next frame (or noise)", it is NOT a measure of a lag.')
byk = {(r['ser'], r['i']): r for r in CEN}
pairs = [(byk[(s, i)], byk[(s, i + 1)]) for (s, i) in byk if (s, i + 1) in byk and TS[i + 1] - TS[i] <= 35 * 60 and byk[(s, i)]['ev'] == byk[(s, i + 1)]['ev']]
rng = np.random.default_rng(808)
def rho_of(prs):
    x = np.array([a['dev'] for a, _ in prs]); y = np.array([b['dev'] for _, b in prs])
    return float((x * y).sum() / (x * x).sum())
def boot_blocks(prs, fn, B=BOOT_B):
    blocks = {}
    for a, b in prs: blocks.setdefault(int(a['t'] // (4 * 3600)), []).append((a, b))
    keys = list(blocks)
    vals = []
    for _ in range(B):
        samp = [pp for k in rng.choice(len(keys), len(keys)) for pp in blocks[keys[k]]]
        try: vals.append(fn(samp))
        except Exception: pass
    return np.percentile(vals, [5, 95])
out('all pairs n %d: rho = %.3f  90%% block-bootstrap [%.3f, %.3f] (%d blocks)' % (len(pairs), rho_of(pairs), *boot_blocks(pairs, rho_of), len({int(a['t'] // (4 * 3600)) for a, _ in pairs})))
big = [pr for pr in pairs if pr[0]['cents'] >= 4]
out('pairs with |dev_k| >= 4c n %d: rho = %.3f [%.3f, %.3f];  share of those whose next |dev| < 4c: %.0f%%' % (len(big), rho_of(big), *boot_blocks(big, rho_of), 100 * np.mean([b['cents'] < 4 for _, b in big])))
for sname in ('ASIA00-07', 'EU07-13', 'US13-22', 'BRK22-24'):
    pp = [pr for pr in pairs if pr[0]['sess'] == sname]
    if len(pp) > 8: out('  %-10s n %d rho %.3f' % (sname, len(pp), rho_of(pp)))

# =========================================================================================================
out('=' * 100)
out('3. TAKER TEST AGAINST THE PERP-IMPLIED DIGITAL AT TWO VOLS (LESSONS Batch 1 rule 1). Fair YES = digital(S exp(b), K, tau, vol) with')
out('   V1 = trailing 7-day trading-hour candle vol of the perp (flat candles and the venue weekend dropped), V2 = ladder-implied vol w/(c sqrt tau) from the same frame (the market restated).')
out('   A rung-side is a candidate only if edge = fair_side - (ask + taker fee) > 0 at BOTH vols. Fee = ceil(0.07*C*p*(1-p)) cents, C = 100. Entry at the frame-k ask; markout at the frame k+1 bid (taker exit, fee again) and at settlement where the ledger has the rung.')
TRADES = []; cand_stat = dict(rungsides=0, pos_v1=0, pos_v2=0, pos_both=0)
for ser in SER:
    for i in range(N - 1):
        f = FIT[ser][i]; L = LAD[ser][i]
        if not f or not f['open'] or not L: continue
        tau_end = eff_close(ser, f['close'])
        if tau_end - TS[i] < 2 * 3600: continue
        b, nb = basis_anchor(ser, i)
        if b is None: continue
        v1 = candle_vol(ser, TS[i])
        if v1 is None: continue
        tau = (tau_end - TS[i]) / YEAR
        v2 = f['w'] / (f['c'] * math.sqrt(tau))
        Sadj = f['S'] * math.exp(b)
        nxt = LAD[ser][i + 1]
        nxt_by = {r['id']: r for r in nxt['rungs']} if nxt and nxt['ev'] == L['ev'] and TS[i + 1] - TS[i] <= 35 * 60 else {}
        stale = (f['c'] - Sadj) / f['w']
        for r in L['rungs']:
            yb, ya = r['yb'], r['ya']
            if yb is None or ya is None or not (ya > yb) or ya - yb > SPREAD_MAX + 1e-9: continue
            mid = (yb + ya) / 2
            if not (0.10 <= mid <= 0.90): continue
            for side in ('YES', 'NO'):
                ask = ya if side == 'YES' else 1 - yb
                bid_now = yb if side == 'YES' else 1 - ya
                fv = [digital(Sadj, r['K'], tau, v) for v in (v1[0], v2)]
                fs = [x if side == 'YES' else 1 - x for x in fv]
                e = [fs[0] - ask - fee_c(ask), fs[1] - ask - fee_c(ask)]
                cand_stat['rungsides'] += 1; cand_stat['pos_v1'] += e[0] > 0; cand_stat['pos_v2'] += e[1] > 0; cand_stat['pos_both'] += (e[0] > 0 and e[1] > 0)
                n1 = nxt_by.get(r['id'])
                if n1 and n1.get('yb') is not None and n1.get('ya') is not None:
                    exit_bid = n1['yb'] if side == 'YES' else 1 - n1['ya']
                    mo = exit_bid - ask - fee_c(ask) - fee_c(exit_bid)
                    mo_mid = ((n1['yb'] + n1['ya']) / 2 if side == 'YES' else 1 - (n1['yb'] + n1['ya']) / 2) - ask - fee_c(ask)
                else: mo = None; mo_mid = None
                res = SETTLED.get(r['id'])
                st = None
                if res is not None: st = (res[0] if side == 'YES' else 1 - res[0]) - ask - fee_c(ask)
                TRADES.append(dict(ser=ser, i=i, ev=L['ev'], id=r['id'], side=side, ask=ask, e1=e[0], e2=e[1], mo=mo, mo_mid=mo_mid, st=st,
                                   size=(r['yas'] if side == 'YES' else r['ybs']) or 0, stale_c=100 * 0.3989 * abs(stale), v1=v1[0], v2=v2, t=TS[i], sess=sess(TS[i]), spread=ya - yb, post=post_reopen(dict(t=TS[i]))))
out('rung-sides priced: %d;  edge>0 at V1: %d, at V2: %d, at both: %d (%.2f%%)' % (cand_stat['rungsides'], cand_stat['pos_v1'], cand_stat['pos_v2'], cand_stat['pos_both'], 100 * cand_stat['pos_both'] / max(1, cand_stat['rungsides'])))
vv = {}
for t in TRADES: vv.setdefault(t['ser'], []).append((t['v1'], t['v2']))
out('vols used (median over priced rung-sides): ' + '; '.join('%s V1 %.1f%% V2 %.1f%%' % (s, 100 * np.median([a for a, _ in v]), 100 * np.median([b for _, b in v])) for s, v in vv.items()))
both = [t for t in TRADES if t['e1'] > 0 and t['e2'] > 0]
out('both-vol positives: n %d in %d events; edge at V1 mean %.2fc max %.2fc, at V2 mean %.2fc max %.2fc; with markout at k+1: %d' % (
    len(both), len({t['ev'] for t in both}), 100 * np.mean([t['e1'] for t in both]) if both else float('nan'), 100 * max([t['e1'] for t in both], default=float('nan')),
    100 * np.mean([t['e2'] for t in both]) if both else float('nan'), 100 * max([t['e2'] for t in both], default=float('nan')), sum(1 for t in both if t['mo'] is not None)))


def one_per_event(sel, gap_frames=2):
    """cluster = (event, side): first qualifying entry, then a lockout of gap_frames frames; best-edge rung (V2-min edge) per frame."""
    byfr = {}
    for t in sel: byfr.setdefault((t['ev'], t['side'], t['i']), []).append(t)
    chosen = []; last = {}
    for (ev, side, i) in sorted(byfr, key=lambda k: (k[0], k[1], k[2])):
        if (ev, side) in last and i - last[(ev, side)] < gap_frames: continue
        t = max(byfr[(ev, side, i)], key=lambda x: min(x['e1'], x['e2']))
        chosen.append(t); last[(ev, side)] = i
    return chosen


def boot_cluster(vals, cl, B=BOOT_B):
    ks = sorted(set(cl)); g = {k: [v for v, c in zip(vals, cl) if c == k] for k in ks}
    m = []
    for _ in range(B):
        s = [x for k in rng.choice(len(ks), len(ks)) for x in g[ks[k]]]
        m.append(np.mean(s))
    return np.percentile(m, [5, 95])


def report(label, sel):
    ch = one_per_event([t for t in sel if t['mo'] is not None])
    if not ch: out('  %-58s no trades' % label); return
    mo = [100 * t['mo'] for t in ch]; cl = [t['ev'].split('K:')[-1] for t in ch]
    lo, hi = boot_cluster(mo, cl)
    ev = len(set(cl)); days_ = len({isom(t['t'])[:5] for t in ch})
    out('  %-58s n %3d events %2d days %d | entry edge V1/V2 %+.2f/%+.2fc | mid-mark %+.2fc | taker k+1 net %+.2fc [90%% cl %+.2f, %+.2f] | positive %d/%d' % (
        label, len(ch), ev, days_, 100 * np.mean([t['e1'] for t in ch]), 100 * np.mean([t['e2'] for t in ch]), 100 * np.mean([t['mo_mid'] for t in ch]),
        np.mean(mo), lo, hi, sum(1 for x in mo if x > 0), len(mo)))
    return ch


out('')
out('3b. markouts, one entry per (event, side) with a 2-frame lockout, cluster bootstrap over events (90%); cents per contract, net of both fees:')
for th in (0.0, 0.01, 0.02, 0.03):
    report('both-vol edge >= %.0fc, any frame' % (100 * th), [t for t in TRADES if t['e1'] >= th and t['e2'] >= th and t['e1'] > 0 and t['e2'] > 0])
for th in (0.0, 0.01, 0.02):
    report('both-vol edge >= %.0fc AND stale >= 3c (ladder off perp)' % (100 * th), [t for t in TRADES if t['e1'] > th and t['e2'] > th and t['stale_c'] >= 3])
report('both-vol edge > 0, first 100 min after a 23:00Z reopen', [t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['post']])
report('both-vol edge > 0, ASIA 00-07Z', [t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['sess'] == 'ASIA00-07'])
report('both-vol edge > 0, EU 07-13Z', [t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['sess'] == 'EU07-13'])
report('both-vol edge > 0, US 13-22Z', [t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['sess'] == 'US13-22'])
report('V1 only (edge at the candle vol > 0, no V2 check) -- NOT the rule', [t for t in TRADES if t['e1'] > 0])
report('V2 only (edge at the ladder vol > 0) -- NOT the rule', [t for t in TRADES if t['e2'] > 0])
ch = one_per_event([t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['mo'] is not None])
out('')
out('3c. held to settlement (rungs in settled.json, 12-21 events only), both-vol positives, one per (event, side), net of entry fee:')
chs = [t for t in one_per_event([t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['st'] is not None])]
for t in chs: out('   %s %s %s ask %.2f entry V1/V2 %+.1f/%+.1fc settled net %+.1fc' % (isom(t['t']), t['id'].split('K:')[-1], t['side'], t['ask'], 100 * t['e1'], 100 * t['e2'], 100 * t['st']))
out('   n %d, mean %+.2fc' % (len(chs), 100 * np.mean([t['st'] for t in chs]) if chs else float('nan')))
evm = {}
for t in chs: evm.setdefault(t['ev'].split('K:')[-1], []).append(100 * t['st'])
out('   event-cluster means (the independent unit; ONE trading day, 4 events): ' + '; '.join('%s n=%d mean %+.1fc' % (k, len(v), np.mean(v)) for k, v in sorted(evm.items())) + ' | mean of the 4 cluster means %+.2fc' % np.mean([np.mean(v) for v in evm.values()]))
cap = [t['size'] for t in one_per_event([t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['mo'] is not None])]
out('   displayed size at the entry ask over the 3b first row (n %d): p25 %.0f median %.0f p75 %.0f contracts' % (len(cap), *np.percentile(cap, [25, 50, 75])))
rf = [t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['post']]
out('   both-vol positives in the first 100 min after the two 23:00Z reopens: %d rung-sides in %d (series,event) pairs: %s' % (len(rf), len({(t['ser'], t['ev']) for t in rf}), sorted({(t['ser'], isom(t['t'])) for t in rf})))
perday = {}
for t in one_per_event([t for t in TRADES if t['e1'] > 0 and t['e2'] > 0 and t['mo'] is not None]): perday[isom(t['t'])[:5]] = perday.get(isom(t['t'])[:5], 0) + 1
out('   one-per-(event,side) both-vol entries by UTC day: %s' % perday)
out('   (the 12-21 events with a settled rung: gold, Brent, copper, WTI; silver and natgas 12-21 rungs are not in settled.json)')

# =========================================================================================================
out('=' * 100)
out('4. LIQUIDITY BY SESSION and weekend: what a taker meets at the nearest-50c rung (two-sided, mid .3-.7) -- the closest recorded proxy for a thin holiday book')
LQ = {}
for ser in SER:
    for i in range(N):
        L = LAD[ser][i]
        if not L: continue
        cand = [r for r in L['rungs'] if r['yb'] is not None and r['ya'] is not None and r['ya'] > r['yb'] and 0.3 <= (r['ya'] + r['yb']) / 2 <= 0.7]
        if not cand: continue
        r = min(cand, key=lambda r: abs((r['ya'] + r['yb']) / 2 - 0.5))
        wk = (datetime.datetime.fromtimestamp(TS[i], UTC).weekday() in (5,)) or (datetime.datetime.fromtimestamp(TS[i], UTC).weekday() == 6 and TS[i] < utc(12, 20, 23))
        LQ.setdefault((ser, 'WEEKEND(Sat-Sun<23Z)' if wk else sess(TS[i])), []).append((100 * (r['ya'] - r['yb']), r['yas'] or 0, r['ybs'] or 0))
out('%-10s %-22s %4s | spread c: median p90 | ask size: median p25' % ('series', 'bucket', 'n'))
for key in sorted(LQ):
    v = np.array(LQ[key])
    out('%-10s %-22s %4d | %6.1f %5.1f | %8.0f %6.0f' % (key[0], key[1], len(v), np.median(v[:, 0]), np.percentile(v[:, 0], 90), np.median(v[:, 1]), np.percentile(v[:, 1], 25)))

# =========================================================================================================
out('=' * 100)
out('5. WHAT THE LADDER SETTLES ON vs THE PERP REF (rules.json text; settled.json brackets; perp tape)')
def rule(sid):
    for k, v in RULES.items():
        if k.startswith('K:' + sid): return k, v
for sid in ('KXGOLDD-26DEC2117', 'KXSILVERD-26DEC2117', 'KXBRENTD-26DEC2117', 'KXCOPPERD-26DEC2117', 'KXNATGASD-26DEC2117', 'KXWTI-26DEC2118', 'KXGOLDW-26DEC2413', 'KXWTIW-26DEC2414'):
    k, v = rule(sid)
    out('  %-34s %s' % (k.replace('K:', ''), v))
def interval(prefix):
    ys = []; ns = []
    for k, v in SETTLED.items():
        if k.startswith('K:' + prefix + '-T'):
            K = float(k.split('-T')[-1]); (ys if v[0] == 1.0 else ns).append(K)
    return (max(ys) if ys else None, min(ns) if ns else None)
def tape_at(p, t):
    rows = TAPE[p]; xs = [r[0] for r in rows]; j = bisect.bisect_right(xs, t) - 1
    return rows[j] if j >= 0 else None
out('settled brackets from settled.json (S* > highest settled-YES strike, S* <= lowest settled-NO strike) against the perp tape row at/before the time the settlement value is struck:')
for ser, pref, tl in (('KXGOLDD', 'KXGOLDD-26DEC2117', utc(12, 21, 22)), ('KXBRENTD', 'KXBRENTD-26DEC2117', utc(12, 21, 22)), ('KXCOPPERD', 'KXCOPPERD-26DEC2117', utc(12, 21, 22)),
                      ('KXWTI', 'KXWTI-26DEC2118', utc(12, 21, 19, 30))):
    lo, hi = interval(pref); p = PERP[ser]; cs = [s for s in SN[:1]][0]['perps']['P:' + p]['cs']
    r = tape_at(p, tl)
    ref = r[4] / cs; mid = (r[1] + r[2]) / 2 / cs
    lab = 'S* in (%s, %s]' % (lo, hi)
    gap = ''
    if hi is not None and ref > hi: gap = 'ref ABOVE the bracket by %.4g' % (ref - hi)
    elif lo is not None and ref <= lo: gap = 'ref BELOW the bracket by %.4g' % (lo - ref)
    else: gap = 'ref inside the bracket (or bracket open on that side)'
    out('  %-9s %-26s | %s tape row %s: ref %.4f perp mid %.4f | %s' % (ser, lab, 'at', iso(r[0]), ref, mid, gap))

# =========================================================================================================
out('=' * 100)
out('6. HOW MANY CLUSTERS CAN THE NEXT 9 DAYS GIVE?  reopen windows between 2026-12-22 22:00Z and 2026-12-31 (perp flags: WTI/Brent have a 22:00-23:00Z daily break and a weekend close; gold/silver/copper/natgas flags did not show a daily break)')
import calendar
wins = []
d0 = datetime.date(2026, 12, 22)
for k in range(0, 10):
    d = d0 + datetime.timedelta(days=k)
    wd = d.weekday()
    name = d.strftime('%a %m-%d')
    if wd == 4 and d == datetime.date(2026, 12, 25): wins.append((name, 'CME closed for Christmas Day: no 23:00Z reopen expected on 12-25 (and no 12-24 close-to-reopen mid-week), see CME note')); continue
    if wd in (0, 1, 2, 3, 4): wins.append((name, 'daily 23:00Z reopen (Brent, WTI flagged; others calendar)'))
    if wd == 6: wins.append((name, 'weekend reopen 23:00Z (all six)'))
for w in wins: out('  ' + '%s: %s' % w)
out('Mon-Fri daily 23:00Z windows from 12-22 to 12-30 : 12-22, 12-23, 12-24(day of the early close; the 23:00Z reopen still follows a normal break only if Globex reopens 18:00 ET; UNVERIFIED), 12-28, 12-29, 12-30 = 6 (excluding 12-25 Fri and 12-31 Thu night, whose 23:00Z reopen precedes the Jan 1 closure: UNVERIFIED)')
out('weekend reopen: 12-27 only (1). Series x window clusters for the FLAG list in the earlier note (Brent, WTI daily; 4 weekend): at most 6 x 2 + 6 = 18 flag clusters, CAL placebos extra.')
out('done')
