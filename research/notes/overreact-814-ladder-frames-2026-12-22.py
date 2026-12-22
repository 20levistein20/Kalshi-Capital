"""OVERREACT-814 steps 2-3: what ladder frames exist around an EIA Wednesday print, the ladder microstructure in the print's clock slot on the one
ordinary Monday we have, the pre-registered statistic G on ordinary frames (the DESIGN sample), and the cost / power arithmetic for the 12-23 test.

Read-only on data/snaps/*/*.json.gz.  No network.  Run:  python3 -I research/notes/overreact-814-ladder-frames-2026-12-22.py  (deterministic, seeded)

Fit conventions are COPIED from research/notes/p8-leadlag-2026-12-22.py (anchors(), fit_norm()) and the causal basis from
research/notes/overreact-808-recentre-2026-12-22.py (basis_anchor(): median ln(c/S) of the previous 4-8 open fits within 6 h):
  anchors: two-sided 'greater' rungs, spread <= 5c, mid in [0.03, 0.97], >= 5 anchors, perp open;  c, w from least squares of mids on Phi((c-K)/w);
  S = perp ref / cs;  b = causal basis;
  G = 100 * 0.3989 * (c - S*exp(b)) / w   cents of the ATM rung  (signed: G < 0 means the ladder centre is BELOW what the perp implies, ladder cheap).
No look-ahead: G at frame t uses the fit at t, S at t, and b from fits strictly before t.
"""
import gzip, glob, json, math, os, sys, datetime, itertools
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
YEAR = 365.25 * 86400
SPREAD_MAX = 0.05
MAXGAP = 35 * 60
BOOT = 4000
rng = np.random.default_rng(814)
SERIES = [('KXWTI', 'KXWTIFUTURE'), ('KXBRENTD', 'KXBRENTFUTURE'), ('KXBRENTW', 'KXBRENTFUTURE')]
PERP = dict(SERIES)

def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def wd(t): return datetime.datetime.fromtimestamp(t, U).strftime('%a')
def fee_c(p, C=100):                      # cents per contract, ceil(0.07*C*P*(1-P)) dollars per order, C contracts
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C

SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
N = len(SN); TS = [s['ts'] for s in SN]
print('=' * 100)
print('0. FRAME AUDIT')
print('frames %d, %s to %s' % (N, iso(TS[0]), iso(TS[-1])))
byd = {}
for t in TS: byd.setdefault(datetime.datetime.fromtimestamp(t, U).strftime('%Y-%m-%d %a'), []).append(t)
print('frames per UTC day: ' + ', '.join('%s %d' % (d, len(v)) for d, v in sorted(byd.items())))
weds = [t for t in TS if datetime.datetime.fromtimestamp(t, U).weekday() == 2]
print('FRAMES ON A WEDNESDAY: %d  ->  %s' % (len(weds), 'there is no EIA print in the ledger: the fund relaunched Sat 12-19 23:36Z, the first Wednesday is 12-23' if not weds else 'present'))
print('KXEIACRUDEW (the EIA stocks ladder, closes 15:29Z 12-23) rows in the frames: first frame with it %s' % next((iso(s['ts']) for s in SN if any(m['series'] == 'KXEIACRUDEW' for m in s['markets'])), 'none'))
slot = [t for t in TS if 15 * 3600 <= (t % 86400) < 17 * 3600 + 1800]
print('frames in the 15:00-17:30Z clock slot (any weekday): %s' % ', '.join('%s %s' % (wd(t), iso(t)) for t in slot))

OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for p in set(PERP.values())}
S = {p: [((s['perps'].get('P:' + p) or {}).get('ref') or 0) / ((s['perps'].get('P:' + p) or {}).get('cs') or 1) or None for s in SN] for p in set(PERP.values())}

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
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng_ = K[-1] - K[0]
    if rng_ <= 0: return None
    o = np.argsort(P)
    c0 = float(np.interp(0.5, P[o], K[o]))
    pad = max(rng_, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]
    best = None
    for wd_ in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng_ / wd_, 2e-4 * abs(c0)), hi[1] * 0.99)
        try:
            r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, w = best.x
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))

# ladders and fits
LAD = {s: [None] * N for s, _ in SERIES}
for i, s in enumerate(SN):
    for ser, _ in SERIES:
        evc = {}
        rows = [m for m in s['markets'] if m['series'] == ser]
        for m in rows: evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        cand = [(c, e) for e, c in evc.items() if c > s['ts']]
        if not cand: continue
        c, e = min(cand)
        rungs = []
        for m in rows:
            if m['event'] != e or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None: continue
            rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0))
        LAD[ser][i] = dict(ev=e, close=c, rungs=rungs)
FIT = {s: [None] * N for s, _ in SERIES}
for ser, p in SERIES:
    for i in range(N):
        L = LAD[ser][i]
        if not L or not OPEN[p][i] or S[p][i] is None: continue
        A = anchors(L['rungs'])
        if len(A) < 5: continue
        f = fit_norm(A)
        if f is None or f['bound'] or not f['ok']: continue
        f.update(ev=L['ev'], close=L['close'], i=i, S=S[p][i])
        FIT[ser][i] = f
print('fits (series: frames fitted of frames with a ladder): ' + ', '.join('%s %d/%d' % (s, sum(1 for f in FIT[s] if f), sum(1 for x in LAD[s] if x)) for s, _ in SERIES))

def atm(L):
    best = None
    for r in L['rungs']:
        if r['yb'] is None or r['ya'] is None or not (r['ya'] > r['yb']): continue
        m = (r['yb'] + r['ya']) / 2
        if best is None or abs(m - 0.5) < abs(best[0] - 0.5): best = (m, r)
    return best

# ------------------------------------------------------------------ 1. ladder microstructure by clock slot, perp open
print('=' * 100)
print('1. ATM-RUNG SPREAD AND DEPTH BY CLOCK SLOT (the rung whose two-sided mid is closest to 0.50), frames with the perp open')
print('   depth = YES bid size / YES ask size at the touch of the ATM rung, contracts (sizes < 1 are residual crumbs, shown as is); n_two = rungs with a two-sided quote')
print('   Slot A = the frames 15:00-17:30Z (where a Wednesday print would sit) on any weekday; slot B = all other perp-open frames. Mon 12-21 is the only full ordinary US day.')
def slot_of(t):
    h = (t % 86400) / 3600.0
    return 'A' if 15.0 <= h < 17.5 else 'B'
for ser, p in SERIES:
    print('-- %s' % ser)
    for sl in ('A', 'B'):
        sp = []; bs = []; as_ = []; nt = []; ts_ = []
        for i in range(N):
            L = LAD[ser][i]
            if not L or not OPEN[p][i] or slot_of(TS[i]) != sl: continue
            a = atm(L)
            if a is None: continue
            r = a[1]
            sp.append(100 * (r['ya'] - r['yb'])); bs.append(r['ybs']); as_.append(r['yas'])
            nt.append(sum(1 for q in L['rungs'] if q['yb'] is not None and q['ya'] is not None and q['ya'] > q['yb']))
            ts_.append(TS[i])
        if sp:
            print('   slot %s: n=%3d frames | ATM spread median %.1fc mean %.2fc p90 %.1fc | YES bid size median %.0f ask size median %.0f | two-sided rungs median %d' % (
                sl, len(sp), np.median(sp), np.mean(sp), np.percentile(sp, 90), np.median(bs), np.median(as_), int(np.median(nt))))
    print('   the slot-A frames one by one (frame, event, ATM K, spread c, bid size, ask size, two-sided rungs, fit width w as cents of price per rung step):')
    for i in range(N):
        L = LAD[ser][i]
        if not L or not OPEN[PERP[ser]][i] or slot_of(TS[i]) != 'A': continue
        a = atm(L)
        if a is None: print('     %s %s no two-sided ATM' % (wd(TS[i]), iso(TS[i]))); continue
        r = a[1]; f = FIT[ser][i]
        print('     %s %s %-26s K %-7s mid %.2f spread %.0fc | bid size %8.1f ask size %8.1f | n_two %2d | %s' % (
            wd(TS[i]), iso(TS[i]), L['ev'].split(':')[1], r['K'], a[0], 100 * (r['ya'] - r['yb']), r['ybs'], r['yas'],
            sum(1 for q in L['rungs'] if q['yb'] is not None and q['ya'] is not None and q['ya'] > q['yb']),
            ('fit w %.3f rms %.2fc' % (f['w'], 100 * f['rms'])) if f else 'no fit'))

# ------------------------------------------------------------------ 2. G on ordinary frames
def basis_anchor(ser, i, hours=6.0, kmin=4, kmax=8):
    xs = []
    for j in range(i - 1, -1, -1):
        if TS[i] - TS[j] > hours * 3600: break
        f = FIT[ser][j]
        if f: xs.append(math.log(f['c'] / f['S']))
        if len(xs) >= kmax: break
    return (float(np.median(xs)), len(xs)) if len(xs) >= kmin else (None, len(xs))

G = {s: {} for s, _ in SERIES}
for ser, p in SERIES:
    for i in range(N):
        f = FIT[ser][i]
        if not f: continue
        b, nb = basis_anchor(ser, i)
        if b is None: continue
        G[ser][i] = 39.89 * (f['c'] - f['S'] * math.exp(b)) / f['w']
print('=' * 100)
print('2. THE PRE-REGISTERED STATISTIC G (cents of the ATM rung; negative = ladder centre below the perp-implied centre) ON ORDINARY FRAMES = DESIGN SAMPLE (12-20 to 12-22 frames)')
for ser, _ in SERIES:
    g = np.array(list(G[ser].values()))
    if len(g):
        print('   %-9s n=%3d frames with a causal basis | G sd %.2fc, median |G| %.2fc, p90 |G| %.2fc, max |G| %.2fc | share |G| >= 3c %.0f%%, >= 5c %.0f%%' % (
            ser, len(g), g.std(ddof=1), np.median(np.abs(g)), np.percentile(np.abs(g), 90), np.abs(g).max(), 100 * np.mean(np.abs(g) >= 3), 100 * np.mean(np.abs(g) >= 5)))

def block_boot(vals, groups, B=BOOT, level=0.90):
    g = {}
    for v, k in zip(vals, groups): g.setdefault(k, []).append(v)
    keys = sorted(g)
    if len(keys) < 2: return (float('nan'), float('nan'))
    ms = []
    for _ in range(B):
        pick = rng.integers(0, len(keys), len(keys))
        ms.append(np.mean([v for i in pick for v in g[keys[i]]]))
    a = (1 - level) / 2
    return (float(np.quantile(ms, a)), float(np.quantile(ms, 1 - a)))

print('-- ordinary jump: a perp move over one frame of |M| >= 4c of the ATM rung, M_t = 100*0.3989*(S_t - S_{t-1})/w_t (frames <= 35 min apart, both fitted, live).')
print('   lag_k = -sign(M_t) * G_{t+k-1}: positive = the ladder has NOT yet re-centred onto the perp (a taker would buy the lagging side).  k=1 is the signal frame itself (F1), k=2 the next (F2).')
LAGS = []
for ser, p in SERIES:
    for i in range(1, N):
        if i not in G[ser] or (i - 1) not in G[ser]: continue
        if TS[i] - TS[i - 1] > MAXGAP: continue
        f = FIT[ser][i]
        M = 39.89 * (S[p][i] - S[p][i - 1]) / f['w']
        if abs(M) < 4.0: continue
        row = dict(ser=ser, i=i, M=M, lag1=-np.sign(M) * G[ser][i], blk=int(TS[i] // (4 * 3600)), t=TS[i])
        if (i + 1) in G[ser] and TS[i + 1] - TS[i] <= MAXGAP: row['lag2'] = -np.sign(M) * G[ser][i + 1]
        LAGS.append(row)
for k in ('lag1', 'lag2'):
    v = [r[k] for r in LAGS if k in r]
    if v:
        lo, hi = block_boot(v, [r['blk'] for r in LAGS if k in r])
        print('   %s: n=%2d jumps (%d 4-h blocks), mean %+.2fc, median %+.2fc, 90%% block-bootstrap [%+.2f, %+.2f]' % (k, len(v), len(set(r['blk'] for r in LAGS if k in r)), np.mean(v), np.median(v), lo, hi))
for ser, _ in SERIES:
    v = [r['lag1'] for r in LAGS if r['ser'] == ser]
    if v: print('     %-9s lag1 n=%d mean %+.2fc' % (ser, len(v), np.mean(v)))
print('   (G has a noise floor of about one cent from the 1c quote grid and a fit rms of 1-1.7c, see p8-leadlag s.1; the frames are one Monday plus the Sunday reopen: this is a design check, not an edge)')

print('-- the same jumps priced with the pre-registered rule: at the signal frame buy the LAGGING side of the ATM rung at the ask (YES if the ladder centre is below the perp-implied centre, else NO at 1 - YES bid)')
print('   model net = lag1 - half-spread - fee(ask) [cents per contract, hold-to-settlement value if the perp-implied centre is right];  trigger = lag1 >= half-spread + fee + 1.0c AND ask size >= 50;')
print('   realised round trip = bid at the next frame on the same rung (YES: yb_{t+1}; NO: 1 - ya_{t+1}) minus the entry ask minus two fees')
def rung_by_id(i, ser, rid):
    L = LAD[ser][i]
    if not L: return None
    for r in L['rungs']:
        if r['id'] == rid: return r
    return None
MN = []; TR = []
for r_ in LAGS:
    ser, i = r_['ser'], r_['i']
    a = atm(LAD[ser][i])
    if a is None: continue
    rg = a[1]
    yes = G[ser][i] < 0                      # ladder centre below perp-implied: buy YES
    ask = rg['ya'] if yes else 1 - rg['yb']
    size = rg['yas'] if yes else rg['ybs']
    hs = 50 * (rg['ya'] - rg['yb'])
    fe = fee_c(ask)
    net = r_['lag1'] - hs - fe
    MN.append((net, r_['blk']))
    if r_['lag1'] >= hs + fe + 1.0 and size >= 50:
        nxt = rung_by_id(i + 1, ser, rg['id']) if i + 1 < N and TS[i + 1] - TS[i] <= MAXGAP else None
        rt = None
        if nxt is not None:
            bid = nxt['yb'] if yes else (1 - nxt['ya'] if nxt['ya'] is not None else None)
            if bid is not None: rt = 100 * (bid - ask) - 2 * fe  # cents
        TR.append(dict(ser=ser, t=TS[i], lag1=r_['lag1'], net=net, rt=rt, blk=r_['blk']))
v = [m[0] for m in MN]
lo, hi = block_boot(v, [m[1] for m in MN])
print('   all %d jumps with an ATM rung: mean model net %+.2fc, 90%% block-bootstrap [%+.2f, %+.2f] (7 four-hour blocks, 2 UTC days: weak clustering)' % (len(v), np.mean(v), lo, hi))
print('   triggered: %d (%s)' % (len(TR), ', '.join('%s %s lag1 %+.1f net %+.1f rt %s' % (t['ser'], iso(t['t']), t['lag1'], t['net'], ('%+.1f' % t['rt']) if t['rt'] is not None else 'n/a') for t in TR)))
if TR:
    print('   triggered mean model net %+.2fc; realised round trip (n=%d with a next-frame quote) mean %+.2fc' % (np.mean([t['net'] for t in TR]), sum(1 for t in TR if t['rt'] is not None), np.mean([t['rt'] for t in TR if t['rt'] is not None]) if any(t['rt'] is not None for t in TR) else float('nan')))
    # the trigger is chosen on lag1 so its model net is selected on the outcome measure: say so
    print('   (the trigger selects on lag1, which is also the model-net input, so the triggered model net is upward-biased by construction; the realised round trip is the cleaner number)')

# ------------------------------------------------------------------ 3. cost arithmetic and power
print('=' * 100)
print('3. COST ARITHMETIC AT THE ATM RUNG (buy at the ask, hold to settlement; one taker fee): net edge in cents per contract = |G| - half-spread - fee')
print('   fee at C=100 contracts, cents per contract: ' + ', '.join('P=%.2f %.2fc' % (q, fee_c(q)) for q in (0.20, 0.35, 0.45, 0.50, 0.55, 0.65, 0.80)))
print('   break-even |G| (cents) by ATM spread: ' + ', '.join('%dc spread: %.2f' % (s, s / 2 + fee_c(0.5)) for s in (1, 2, 3, 4, 5)))
print('   round trip (buy at the ask at F1, sell at the bid at F2, two fees): break-even catch-up = spread + 2 fees = ' + ', '.join('%dc: %.2f' % (s, s + 2 * fee_c(0.5)) for s in (1, 2, 3, 4)))
print('   pre-registered trade threshold: |G_F1| >= half-spread + fee + 1.0c margin  (e.g. 2c spread -> 3.75c).  A trade must also have an ask size >= 50 contracts at the ATM rung.')
sp_all = []
for ser, p in SERIES:
    for i in range(N):
        L = LAD[ser][i]
        if not L or not OPEN[p][i] or i not in G[ser]: continue
        a = atm(L)
        if a: sp_all.append(100 * (a[1]['ya'] - a[1]['yb']))
if sp_all: print('   observed ATM spread on fitted live frames: median %.1fc, p90 %.1fc (n=%d) -> median break-even |G| %.2fc' % (np.median(sp_all), np.percentile(sp_all, 90), len(sp_all), np.median(sp_all) / 2 + fee_c(0.5)))
g_all = np.concatenate([list(G[s].values()) for s, _ in SERIES])
sd = float(np.std(g_all, ddof=1))
print('   power: the sd of G on ordinary frames is %.2fc (n=%d).  A per-print net edge of +1c would need about (2 sd / 1c)^2 = %.0f independent prints to detect at 2 standard errors' % (sd, len(g_all), (2 * sd / 1.0) ** 2))
print('   -> four prints (12-23, 12-30, 01-06, 01-13) can KILL (tradability, sign, size) but cannot confirm an edge of cent size.')
