#!/usr/bin/env python3
"""CROSSTENOR-607: the variance CLOCK of the commodity ladders across tenors (daily D / weekly W / month-end M) of ONE underlying.

READ-ONLY on data/ (data/snaps, data/cache/perp_candles.json).  No network, no writes, no credentials, no Kalshi tool.  Deterministic.
Run:  python3 -I research/notes/crosstenor-607-varclock-2026-12-22.py            (needs numpy, scipy; about 20 s)
Re-test later: add  --asof <epoch>  (frames and candles with ts > ASOF are ignored; default reproduces the committed .out.txt).

QUESTION.  Each underlying has ladders that settle at different instants: a daily (D, hours out), the 12-24 weekly (W) and the 12-31
month-end (M, and for gold the year-end DIRY).  A ladder implies a total variance V = (w/c)^2 (w = sd of the settle in price units from a
least-squares normal fit of the rung mids, c = the fitted centre).  Between two settles the market therefore implies a FORWARD variance
(V_later - V_earlier).  Under any single clock the forward variance per unit of clock must be the same in every window.  Two clocks:
  * CALENDAR clock: variance proportional to calendar hours.
  * TRADING clock: variance proportional to open-market hours weighted by hour-of-day (4 blocks), closed hours (weekends, the 22:00-23:00Z
    break and the Dec 24 18:45Z -> Dec 27 23:00Z holiday closure) carrying the small per-hour variance MEASURED on the 30 days of
    candles (gold, silver: their candles run through weekends; the others: the weekend reopen-gap returns).
The windows differ in how much of them is closed time (W: Mon-Thu, almost all open; W->M: Dec 24 18:45Z -> Dec 31 22:00Z, 55% open at best),
so the two clocks disagree by a known factor and the ladders say which one the market uses.  Control: the same statistic on the D -> W window,
which contains no holiday.

PRE-DECLARATIONS (fixed before any ladder number was looked at):
  * Fit: anchors = two-sided `greater` rungs, spread <= 5c, mid in [0.03, 0.97], >= 5 anchors (>= 4 allowed for M ladders with wide steps, flagged),
    result rejected if c or w sits on its bound.  w/c is the log-sd (all underlyings are positive prices).
  * Decision frames: frames with ts >= 2026-12-21 00:00Z (weekday sessions; the weekend frames are used only in section 5).
  * Clock inputs come ONLY from candles with ts <= the frame (section 1 uses the whole 30-day file because it is a descriptive weight, not a
    forecast; it is the same for every frame and carries no outcome of any ladder: none of the ladders in this script has settled except the
    12-21 dailies, and those are not used).
  * Holiday schedule used (base case S0): perps/ladders closed from Thu 12-24 18:45Z (CME early close, perp `next_close_ts` per OVERREACT-812 and
    the connector) until Sun 12-27 23:00Z; sensitivity S1: closure only Fri 12-25 00:00Z -> Sun 12-27 23:00Z (i.e. Dec 24 trades to the 22:00Z break).
"""
import argparse
import datetime
import glob
import gzip
import json
import math
import os
import sys
import collections

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
ap = argparse.ArgumentParser()
ap.add_argument('--asof', type=float, default=None)
ARGS = ap.parse_args()
ASOF = ARGS.asof if ARGS.asof else 1797926530.0   # 2026-12-22 08:02:10Z = just after the last frame in the ledger when this was written
HR = 3600.0


def ep(s):
    return datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M').replace(tzinfo=UTC).timestamp()


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def out(*a):
    print(*a)


T_W_METAL = ep('2026-12-24T18:45')
T_W_ENERGY = ep('2026-12-24T22:00')
T_M = ep('2026-12-31T22:00')
HOL_START = {'S0': ep('2026-12-24T18:45'), 'S1': ep('2026-12-25T00:00'), 'NONE': ep('2026-12-27T23:00')}   # NONE = a clock that does not know the holiday (Thu pm and Fri are open hours)
HOL_END = ep('2026-12-27T23:00')
DEC21 = ep('2026-12-21T00:00')

# underlying -> perp, ladder series by tenor, kind of clock
UND = collections.OrderedDict([
    ('gold',   dict(perp='KXGOLDPERP',    D='KXGOLDD',    W='KXGOLDW',    M=['KXGOLDMON', 'KXGOLDDIRY'], H24=True,  wcl=T_W_METAL)),
    ('silver', dict(perp='KXSILVERPERP',  D='KXSILVERD',  W='KXSILVERW',  M=['KXSILVERMON'],             H24=True,  wcl=T_W_METAL)),
    ('copper', dict(perp='KXCOPPERPERP',  D='KXCOPPERD',  W='KXCOPPERW',  M=['KXCOPPERMON'],             H24=False, wcl=T_W_METAL)),
    ('brent',  dict(perp='KXBRENTFUTURE', D='KXBRENTD',   W='KXBRENTW',   M=['KXBRENTMON'],              H24=False, wcl=T_W_ENERGY)),
    ('natgas', dict(perp='KXHHGASFUTURE', D='KXNATGASD',  W='KXNATGASW',  M=['KXNATGASMON'],             H24=False, wcl=T_W_ENERGY)),
])

# ================================================================== 0. load
SN_ALL = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
SN = [s for s in SN_ALL if s['ts'] <= ASOF]
CAND_ALL = json.load(open(os.path.join(ROOT, 'data', 'cache', 'perp_candles.json')))['candles']
CAND = {p: sorted(c for c in CAND_ALL[p] if c[0] <= ASOF) for p in CAND_ALL}
out('=' * 112)
out('0. DATA')
out('frames used %d (%s to %s), ignored after ASOF %d; spacing min %.1f median %.1f max %.1f minutes' % (
    len(SN), iso(SN[0]['ts']), iso(SN[-1]['ts']), len(SN_ALL) - len(SN),
    *[f(np.diff([s['ts'] for s in SN]) / 60) for f in (np.min, np.median, np.max)]))
for u, d in UND.items():
    c = CAND[d['perp']]
    out('  %-7s perp %-14s hourly candles %d (%s to %s)' % (u, d['perp'], len(c), iso(c[0][0]), iso(c[-1][0])))


# ================================================================== 1. the clock, measured on the candles
def hour_class(t0, h24):
    """class of the clock hour STARTING at t0 (epoch): 'open', 'break' (22:00-23:00Z Mon-Thu) or 'weekend' (Fri 22:00Z -> Sun 23:00Z)."""
    d = datetime.datetime.fromtimestamp(t0, UTC)
    wd, h = d.weekday(), d.hour
    if (wd == 4 and h >= 22) or wd == 5 or (wd == 6 and h < 23):
        return 'weekend'
    if h == 22:
        return 'break'
    return 'open'


def blk(h):
    """hour-of-day block of an hour starting at UTC hour h"""
    if h >= 23 or h < 7:
        return 0
    if h < 13:
        return 1
    if h < 17:
        return 2
    return 3


BLK_NAME = ['23-07Z', '07-13Z', '13-17Z', '17-22Z']
CLOCK = {}
TRIM = 0.08          # |hourly log return| above 8% is a bad print (Brent 11-24 22:00Z -10.8% and 11-25 00:00Z +10.2%): dropped, both halves
out('')
out('1. THE CLOCK (30 days of hourly candles; consecutive candles only; |r| > %.0f%% dropped: bad prints)' % (TRIM * 100))
for u, d in UND.items():
    c = CAND[d['perp']]
    agg = collections.defaultdict(lambda: [0, 0.0])
    blkagg = collections.defaultdict(lambda: [0, 0.0])
    gaps = []
    ndrop = 0
    for a, b in zip(c, c[1:]):
        g = (b[0] - a[0]) / HR
        if a[4] <= 0 or b[4] <= 0:
            continue
        r = math.log(b[4] / a[4])
        if abs(r) > TRIM:
            ndrop += 1
            continue
        if abs(g - 1.0) < 1e-6:
            k = hour_class(b[0] - HR, d['H24'])
            agg[k][0] += 1
            agg[k][1] += r * r
            if k == 'open':
                blkagg[blk(datetime.datetime.fromtimestamp(b[0] - HR, UTC).hour)][0] += 1
                blkagg[blk(datetime.datetime.fromtimestamp(b[0] - HR, UTC).hour)][1] += r * r
        elif g >= 40:                      # a weekend gap (Fri close -> Mon 00:00Z candle): return over the closure (+ the first open hour after 23:00Z)
            gaps.append(r)
    v_open = agg['open'][1] / agg['open'][0]
    blkv = [blkagg[i][1] / blkagg[i][0] for i in range(4)]
    if d['H24']:
        v_wk = agg['weekend'][1] / agg['weekend'][0]           # per closed weekend hour
        v_br = agg['break'][1] / agg['break'][0]
        c_closed = v_wk / v_open                                 # open-hour equivalents per closed hour
        note = 'weekend hours %d (v/hr %.2e), break hours %d (v/hr %.2e)' % (agg['weekend'][0], v_wk, agg['break'][0], v_br)
    else:
        g = np.array(gaps)
        gv = float(np.mean((g - g.mean()) ** 2)) if len(g) > 1 else float('nan')       # de-meaned: HH gaps are all about -2% (roll-down), not variance
        gv_raw = float(np.mean(g ** 2)) if len(g) else float('nan')
        c_closed = gv / v_open / 49.0
        note = 'weekend gap returns n=%d: %s %%; mean-square %.2e (de-meaned %.2e) = %.2f / %.2f open-hour equivalents; %d returns dropped' % (
            len(g), ' '.join('%+.2f' % (100 * x) for x in g), gv_raw, gv, gv_raw / v_open, gv / v_open, ndrop)
    CLOCK[u] = dict(v_open=v_open, blk=[b / v_open for b in blkv], c_closed=c_closed, n_open=agg['open'][0])
    out('  %-7s open hours %d, v/hr %.3e (ann %.1f%%); block weights %s; closed hr = %.4f open-hr-equivalents (weekend of 49 h = %.2f); %s' % (
        u, agg['open'][0], v_open, 100 * math.sqrt(v_open * 8760), ' '.join('%s %.2f' % (n, w) for n, w in zip(BLK_NAME, CLOCK[u]['blk'])),
        c_closed, 49 * c_closed, note))


def closed_at(t0, hol):
    """is the clock hour starting at t0 closed under the schedule (weekend, break, holiday closure)?"""
    if HOL_START[hol] <= t0 < HOL_END:
        return True
    return hour_class(t0, True) != 'open'


def neff(u, t, T, hol='S0', clock='trading'):
    """effective variance-hours in (t, T]: sum over (partial) clock hours of block weight (open) or c_closed (closed). 'calendar' = 1 per hour * (open share of an average calendar hour is NOT used: plain hours)."""
    if T <= t:
        return 0.0
    if clock == 'calendar':
        return (T - t) / HR
    cl = CLOCK[u]
    tot = 0.0
    h0 = math.floor(t / HR) * HR
    x = h0
    while x < T:
        a, b = max(x, t), min(x + HR, T)
        f = (b - a) / HR
        if closed_at(x, hol):
            tot += f * cl['c_closed']
        else:
            tot += f * cl['blk'][blk(datetime.datetime.fromtimestamp(x, UTC).hour)]
        x += HR
    return tot


# ================================================================== 2. ladder fits
def anchors(rungs, spread=0.05):
    A = []
    for m in rungs:
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not ya > yb or ya - yb > spread + 1e-9:
            continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97:
            A.append((float(m['strike']['floor']), mid))
    return sorted(A)


def fit_norm(A):
    K = np.array([a[0] for a in A])
    P = np.array([a[1] for a in A])
    rng = K[-1] - K[0]
    if rng <= 0:
        return None
    o = np.argsort(P)
    c0 = float(np.interp(0.5, P[o], K[o]))
    pad = max(rng, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]
    hi = [K[-1] + pad, 0.5 * abs(c0)]
    best = None
    for wd in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng / wd, 2e-4 * abs(c0)), hi[1] * 0.99)
        try:
            r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    c, w = best.x
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    if onb or not best.success:
        return None
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A))


def ladder_fit(markets, minA=5):
    A = anchors(markets)
    if len(A) < minA:
        return None
    return fit_norm(A)


def frame_ladders(s, series):
    """{event: (close, [market rows])} for `greater` rungs of one series still open at the frame."""
    ev = collections.defaultdict(list)
    for m in s['markets']:
        if m['series'] == series and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None and m['close'] > s['ts']:
            ev[m['event']].append(m)
    return {e: (min(m['close'] for m in l), l) for e, l in ev.items()}


# ================================================================== 3. per-frame chain D -> W -> M for each underlying
FIT = {}    # (u, i) -> dict(D=(T,fit), W=(T,fit), M=(T,fit,series))
for u, d in UND.items():
    for i, s in enumerate(SN):
        row = {}
        dl = frame_ladders(s, d['D'])
        if dl:
            e, (cl, l) = min(dl.items(), key=lambda kv: kv[1][0])
            f = ladder_fit(l)
            if f and cl < d['wcl'] - 3 * HR:
                row['D'] = (cl, f, e)
        wl = frame_ladders(s, d['W'])
        wl = {e: v for e, v in wl.items() if abs(v[0] - d['wcl']) < 60}
        if wl:
            e, (cl, l) = list(wl.items())[0]
            f = ladder_fit(l, 5) or ladder_fit(l, 4)
            if f:
                row['W'] = (cl, f, e)
        for ms in d['M']:
            ml = frame_ladders(s, ms)
            if ml:
                e, (cl, l) = min(ml.items(), key=lambda kv: kv[1][0])
                f = ladder_fit(l, 5) or ladder_fit(l, 4)
                if f:
                    row['M:' + ms] = (cl, f, e)
        FIT[(u, i)] = row

out('')
out('3. FITS PER FRAME (frames with ts >= 12-21 00:00Z): number of frames with a fit per tenor')
for u, d in UND.items():
    idx = [i for i, s in enumerate(SN) if s['ts'] >= DEC21]
    cnt = collections.Counter()
    for i in idx:
        for k in FIT[(u, i)]:
            cnt[k] += 1
    out('  %-7s frames %d: %s' % (u, len(idx), ', '.join('%s %d' % (k, cnt[k]) for k in sorted(cnt))))


def var_of(f):
    return (f['w'] / f['c']) ** 2


def table_for(u, hol, clock):
    """one row per decision frame with D, W and M fits: (ts, V_D, V_W, V_M, nD, nW, nM, ...)"""
    d = UND[u]
    rows = []
    for i, s in enumerate(SN):
        if s['ts'] < DEC21:
            continue
        r = FIT[(u, i)]
        mk = [k for k in r if k.startswith('M:')]
        if 'W' not in r or not mk:
            continue
        for k in mk:
            t = s['ts']
            TW, fw, _ = r['W']
            TM, fm, _ = r[k]
            nW = neff(u, t, TW, hol, clock)
            nB = neff(u, TW, TM, hol, clock)
            row = dict(ts=t, ms=k[2:], VW=var_of(fw), VM=var_of(fm), nW=nW, nB=nB, TW=TW, TM=TM, cW=fw['c'], cM=fm['c'])
            if 'D' in r:
                TD, fd, _ = r['D']
                row.update(VD=var_of(fd), nD=neff(u, t, TD, hol, clock), nDW=neff(u, TD, TW, hol, clock), TD=TD)
            rows.append(row)
    return rows


def med(x):
    x = [v for v in x if v == v and v not in (float('inf'), float('-inf'))]
    return float(np.median(x)) if x else float('nan')


def summarise(u, hol, clock, label=''):
    rows = table_for(u, hol, clock)
    res = {}
    for ms in sorted(set(r['ms'] for r in rows)):
        rr = [r for r in rows if r['ms'] == ms]
        rhoA = [r['VW'] / r['nW'] for r in rr if r['nW'] > 0]
        rhoB = [(r['VM'] - r['VW']) / r['nB'] for r in rr if r['nB'] > 0]
        ratio = [((r['VM'] - r['VW']) / r['nB']) / (r['VW'] / r['nW']) for r in rr if r['nB'] > 0 and r['nW'] > 0]
        # extrapolated sd of M from the weekly at the clock's rate, and the market/extrapolated sd ratio
        G = [math.sqrt(r['VM'] / (r['VW'] * (1.0 + r['nB'] / r['nW']))) for r in rr if r['nW'] > 0]
        ctl = [r for r in rr if 'VD' in r and r['nD'] > 0 and r['nDW'] > 0 and r['VW'] > r['VD']]
        Gc = [math.sqrt(r['VW'] / (r['VD'] * (1.0 + r['nDW'] / r['nD']))) for r in ctl]
        res[ms] = dict(n=len(rr), rhoA=rhoA, rhoB=rhoB, ratio=ratio, G=G, Gc=Gc, rows=rr, nctl=len(ctl))
    return res


# ================================================================== 4. the three-window forward variance, per underlying
out('')
out('=' * 112)
out('4. FORWARD VARIANCE PER CLOCK UNIT, weekday frames 12-21 00:00Z -> last frame, medians over frames (frames overlap; they are NOT independent)')
out('   V = (w/c)^2 of each ladder.  rho_A = V_W / N(t, T_W]  (the weekly window),  rho_B = (V_M - V_W) / N(T_W, T_M]  (the holiday week).  ratio = rho_B / rho_A.')
out('   G_WM = sd_M(market) / sd_M(weekly extrapolated at the weekly\'s own rate per clock unit) = sqrt( V_M / (V_W (1 + N_B / N_A)) );  G = 1 means one clock fits both ladders.')
out('   G_DW (control, no holiday in the window) = sqrt( V_W / (V_D (1 + N_DW / N_D)) ) from the same frame\'s next daily D.')
out('   N in clock units: trading = open-hour equivalents (S0 = holiday closure from 12-24 18:45Z, S1 = from 12-25 00:00Z); calendar = plain hours.')
ALL = {}
for hol in ('S0', 'S1'):
    for clock in ('trading', 'calendar'):
        if clock == 'calendar' and hol == 'S1':
            continue
        out('')
        out('  --- clock = %s%s ---' % (clock, ' (holiday schedule %s)' % hol if clock == 'trading' else ' (plain hours)'))
        out('  %-7s %-11s %3s | %-9s %-9s | %-6s | %-12s %-12s | %-5s' % ('und', 'M ladder', 'n', 'rho_A', 'rho_B', 'ratio', 'G_WM med', '[p10,p90]', 'ctl n / G_DW med [p10,p90]'))
        for u in UND:
            res = summarise(u, hol, clock)
            for ms, r in res.items():
                ALL[(hol, clock, u, ms)] = r
                G = r['G']
                Gc = r['Gc']
                out('  %-7s %-11s %3d | %9.3e %9.3e | %6.2f | %5.3f       [%5.3f,%5.3f] | %3d  %s' % (
                    u, ms[2:], r['n'], med(r['rhoA']), med(r['rhoB']), med(r['ratio']), med(G), np.percentile(G, 10), np.percentile(G, 90),
                    r['nctl'], ('%5.3f [%5.3f,%5.3f]' % (med(Gc), np.percentile(Gc, 10), np.percentile(Gc, 90))) if Gc else 'n/a (no D fit in the same frame as W and M)'))


# ================================================================== 4b. tenor profile against trailing realised variance (per open-hour equivalent)
def v_trail(u, t, days):
    """trailing realised variance per OPEN hour (candles with ts <= t, consecutive hours, class open, |r| <= TRIM) -- causal."""
    d = UND[u]
    c = [r for r in CAND[d['perp']] if t - days * 86400 < r[0] <= t]
    s, n = 0.0, 0
    for a, b in zip(c, c[1:]):
        if abs(b[0] - a[0] - HR) > 1e-6 or a[4] <= 0 or b[4] <= 0:
            continue
        r = math.log(b[4] / a[4])
        if abs(r) > TRIM or hour_class(b[0] - HR, d['H24']) != 'open':
            continue
        s += r * r
        n += 1
    return (s / n if n else float('nan')), n


out('')
out('4b. TENOR PROFILE (trading clock, S0): implied variance per open-hour-equivalent of each window, as a multiple of the trailing 7-day and 30-day realised variance per open hour')
out('    window D = (t, daily close], W = (t, 12-24 weekly close], B = the forward window (12-24 close, 12-31 close] = (V_M - V_W) / N_B.  Medians over weekday frames; candles <= frame only.')
out('  %-7s %-11s %3s | %-10s %-10s | %7s %7s %7s | %7s %7s %7s' % ('und', 'M ladder', 'n', 'v7/hr', 'v30/hr', 'D/v7', 'W/v7', 'B/v7', 'D/v30', 'W/v30', 'B/v30'))
PROF = {}
for u in UND:
    rows = table_for(u, 'S0', 'trading')
    for ms in sorted(set(r['ms'] for r in rows)):
        rr = [r for r in rows if r['ms'] == ms]
        v7 = [v_trail(u, r['ts'], 7)[0] for r in rr]
        v30 = [v_trail(u, r['ts'], 30)[0] for r in rr]
        D7 = [r['VD'] / r['nD'] / a for r, a in zip(rr, v7) if 'VD' in r and r['nD'] > 0]
        W7 = [r['VW'] / r['nW'] / a for r, a in zip(rr, v7)]
        B7 = [(r['VM'] - r['VW']) / r['nB'] / a for r, a in zip(rr, v7)]
        D30 = [r['VD'] / r['nD'] / a for r, a in zip(rr, v30) if 'VD' in r and r['nD'] > 0]
        W30 = [r['VW'] / r['nW'] / a for r, a in zip(rr, v30)]
        B30 = [(r['VM'] - r['VW']) / r['nB'] / a for r, a in zip(rr, v30)]
        PROF[(u, ms)] = dict(D7=D7, W7=W7, B7=B7)
        out('  %-7s %-11s %3d | %10.3e %10.3e | %7.2f %7.2f %7.2f | %7.2f %7.2f %7.2f' % (u, ms[2:], len(rr), med(v7), med(v30), med(D7), med(W7), med(B7), med(D30), med(W30), med(B30)))
out('    (a ratio of 1.00 = the ladder prices that window at exactly the trailing realised variance; sd ratio = sqrt)')


# ================================================================== 4c. robust width (inter-quartile) instead of the normal fit, to rule out tail inflation of the wide month-end rungs
def iqr_width(markets):
    A = anchors(markets)
    if len(A) < 4:
        return None
    K = [a[0] for a in A]
    P = [a[1] for a in A]
    if not (max(P) >= 0.75 and min(P) <= 0.25):
        return None
    # P(YES) decreases in K; interpolate K at 0.75 and 0.25
    Pn = np.array(P)
    Kn = np.array(K)
    o = np.argsort(-Pn)
    k75 = float(np.interp(-0.75, -Pn[o], Kn[o]))
    k25 = float(np.interp(-0.25, -Pn[o], Kn[o]))
    c = float(np.interp(-0.5, -Pn[o], Kn[o]))
    return (k25 - k75) / 1.34898, c


out('')
out('4c. ROBUST WIDTH: same G_WM with w = (K at P=0.25 minus K at P=0.75)/1.349 (linear interpolation of the mids, needs rungs on both sides of both quartiles) instead of the normal fit')
out('    S0 trading clock and calendar clock.  Frames where both W and M have an inter-quartile width.')
for u in UND:
    d = UND[u]
    for ms in d['M']:
        G_tr, G_cal, n = [], [], 0
        for i, s in enumerate(SN):
            if s['ts'] < DEC21:
                continue
            wl = {e: v for e, v in frame_ladders(s, d['W']).items() if abs(v[0] - d['wcl']) < 60}
            ml = frame_ladders(s, ms)
            if not wl or not ml:
                continue
            (TW, lw), (TM, lm) = list(wl.values())[0], min(ml.values(), key=lambda v: v[0])
            a, b = iqr_width(lw), iqr_width(lm)
            if not a or not b:
                continue
            VW, VM = (a[0] / a[1]) ** 2, (b[0] / b[1]) ** 2
            nW, nB = neff(u, s['ts'], TW, 'S0', 'trading'), neff(u, TW, TM, 'S0', 'trading')
            cW, cB = neff(u, s['ts'], TW, 'S0', 'calendar'), neff(u, TW, TM, 'S0', 'calendar')
            if nW <= 0:
                continue
            G_tr.append(math.sqrt(VM / (VW * (1 + nB / nW))))
            G_cal.append(math.sqrt(VM / (VW * (1 + cB / cW))))
            n += 1
        out('  %-7s %-11s frames %3d: G_WM(IQR) trading %s   calendar %s' % (
            u, ms[2:], n, ('%.3f [%.3f,%.3f]' % (med(G_tr), np.percentile(G_tr, 10), np.percentile(G_tr, 90))) if G_tr else 'n/a',
            ('%.3f [%.3f,%.3f]' % (med(G_cal), np.percentile(G_cal, 10), np.percentile(G_cal, 90))) if G_cal else 'n/a'))


# ================================================================== 4d. stability of G_WM by UTC day
out('')
out('4d. G_WM (normal fit, trading clock S0) by UTC day of the frame - is the cross-tenor slope stable or closing?')
for u in UND:
    rows = table_for(u, 'S0', 'trading')
    for ms in sorted(set(r['ms'] for r in rows)):
        byd = collections.defaultdict(list)
        for r in rows:
            if r['ms'] == ms and r['nW'] > 0:
                byd[datetime.datetime.fromtimestamp(r['ts'], UTC).strftime('%m-%d')].append(math.sqrt(r['VM'] / (r['VW'] * (1 + r['nB'] / r['nW']))))
        out('  %-7s %-11s ' % (u, ms[2:]) + '  '.join('%s: %.3f (n %d)' % (k, med(v), len(v)) for k, v in sorted(byd.items())))


# ================================================================== 5. weekend natural experiment: does a ladder's width decay through CLOSED hours (calendar clock) or stand still (trading clock)?
out('')
out('=' * 112)
out('5. WEEKEND TEST.  Frames 12-19 23:36Z -> 12-20 22:29Z are all inside the closed weekend (Fri 22:00Z -> Sun 23:00Z).  For each ladder with a fit at both ends:')
out('   w_end / w_start observed, against the calendar-clock prediction sqrt(T_end/T_start) and the trading-clock prediction sqrt(N_end/N_start) (closed hours at the measured closed-hour weight).')
S_A, S_B = ep('2026-12-19T23:30'), ep('2026-12-20T22:30')
ia = min(range(len(SN)), key=lambda i: abs(SN[i]['ts'] - S_A))
ib = min(range(len(SN)), key=lambda i: abs(SN[i]['ts'] - S_B))
out('   start frame %s, end frame %s' % (iso(SN[ia]['ts']), iso(SN[ib]['ts'])))
out('  %-7s %-12s | %8s %8s %7s | %7s %7s' % ('und', 'ladder', 'w_start', 'w_end', 'obs', 'cal', 'trading'))
obs_cal, obs_tr = [], []
obs_wm, obs_d = [], []
for u, d in UND.items():
    for ser in [d['W']] + d['M'] + [d['D']]:
        la, lb = frame_ladders(SN[ia], ser), frame_ladders(SN[ib], ser)
        common = set(la) & set(lb)
        for e in sorted(common):
            (Ta, ma), (Tb, mb) = la[e], lb[e]
            fa, fb = ladder_fit(ma, 4), ladder_fit(mb, 4)
            if not fa or not fb:
                continue
            ta, tb = SN[ia]['ts'], SN[ib]['ts']
            obs = (fb['w'] / fb['c']) / (fa['w'] / fa['c'])
            cal = math.sqrt((Ta - tb) / (Ta - ta))
            na, nb = neff(u, ta, Ta, 'S0', 'trading'), neff(u, tb, Ta, 'S0', 'trading')
            if na <= 0:
                continue
            tr = math.sqrt(nb / na)
            out('  %-7s %-12s | %8.4f %8.4f %7.3f | %7.3f %7.3f   (T %s)' % (u, e.split('K:')[1][:18], fa['w'] / fa['c'], fb['w'] / fb['c'], obs, cal, tr, iso(Ta)))
            if (Ta - ta) / HR > 30:
                obs_cal.append(math.log(obs / cal))
                obs_tr.append(math.log(obs / tr))
                (obs_wm if (Ta - ta) / HR > 80 else obs_d).append((math.log(obs / cal), math.log(obs / tr)))
out('   split: ladders > 80 h out (the %d W/M ladders): mean ln(obs/calendar) %+.3f, ln(obs/trading) %+.3f, trading-clock range %+.3f to %+.3f;  daily ladders 46 h out (%d): ln(obs/calendar) %+.3f, ln(obs/trading) %+.3f, range %+.3f to %+.3f' % (
    len(obs_wm), float(np.mean([a for a, b in obs_wm])), float(np.mean([b for a, b in obs_wm])), min(b for a, b in obs_wm), max(b for a, b in obs_wm),
    len(obs_d), float(np.mean([a for a, b in obs_d])), float(np.mean([b for a, b in obs_d])), min(b for a, b in obs_d), max(b for a, b in obs_d)))
out('   ladders more than 30 h from settle at the start (W and M and the 12-21 dailies): n=%d; mean ln(obs/calendar) %+.3f, mean ln(obs/trading) %+.3f (0 = that clock fits).  The weekend is only 22 h of 49 closed hours.' % (
    len(obs_cal), float(np.mean(obs_cal)), float(np.mean(obs_tr))))


# ================================================================== 6. Thanksgiving analogue in the 30 days of candles (the only US holiday inside the file)
out('')
out('6. THANKSGIVING ANALOGUE (n = 1 holiday): realised variance per OPEN hour by UTC day from the candles, as a multiple of the median of the other weekdays 11-23 -> 12-21')
out('   (Thu 11-26 US Thanksgiving; Fri 11-27 early close - the perp candles stop at 20:00Z; trading-hour counts printed).')
DAYS = ['2026-11-23', '2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27']
for u, d in UND.items():
    c = CAND[d['perp']]
    byday = collections.defaultdict(lambda: [0, 0.0])
    for a, b in zip(c, c[1:]):
        if abs(b[0] - a[0] - HR) > 1e-6 or a[4] <= 0 or b[4] <= 0:
            continue
        r = math.log(b[4] / a[4])
        if abs(r) > TRIM or hour_class(b[0] - HR, d['H24']) != 'open':
            continue
        day = datetime.datetime.fromtimestamp(b[0] - HR, UTC).strftime('%Y-%m-%d')
        byday[day][0] += 1
        byday[day][1] += r * r
    wk = [k for k in sorted(byday) if datetime.date.fromisoformat(k).weekday() < 5 and k not in ('2026-11-26', '2026-11-27') and byday[k][0] >= 12]
    base = float(np.median([byday[k][1] / byday[k][0] for k in wk]))
    out('  %-7s median other weekday v/hr %.3e (n days %d) | %s' % (u, base, len(wk), ' | '.join(
        '%s %dh x%.2f' % (k[5:], byday[k][0], byday[k][1] / byday[k][0] / base) for k in DAYS if k in byday)))


# ================================================================== 7. what the hypothesis would be worth: the short-vol bracket on the month-end body at the LAST frame
def fee_lot(p, lot=100, mult=1.0):
    raw = 0.07 * mult * lot * p * (1.0 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / lot if raw > 0 else 0.0


out('')
out('=' * 112)
out('7. THE PRICE OF THE HYPOTHESIS: short-vol bracket on the month-end ladder body at the last frame (%s).  WIDE rule of LADDERFAIR-108: K1 = highest rung <= c - w, K2 = lowest rung >= c + w,' % iso(SN[-1]['ts']))
out('   c, w from the fit with BOTH leg rungs removed.  Buy YES(K1) at the ask and NO(K2) at 1 - yes_bid; pays 1 if K1 < S <= K2.  Taker fee on a 100-lot per leg (engine/fees.py rounding).')
out('   g* = the factor by which the TRUE sd must be smaller than the ladder\'s fitted w for the bracket to break even (inside probability under N(c, (w/g)^2) = cost + fees).')
last = SN[-1]
for u, d in UND.items():
    for ms in d['M']:
        ml = frame_ladders(last, ms)
        if not ml:
            continue
        TM, l = min(ml.values(), key=lambda v: v[0])
        rungs = sorted(l, key=lambda m: m['strike']['floor'])
        f0 = ladder_fit(l, 4)
        if not f0:
            out('  %-7s %-11s no fit' % (u, ms[2:]))
            continue
        c0, w0 = f0['c'], f0['w']
        lo = [m for m in rungs if m['strike']['floor'] <= c0 - w0 and m.get('ya') is not None and m.get('yb') is not None]
        hi = [m for m in rungs if m['strike']['floor'] >= c0 + w0 and m.get('ya') is not None and m.get('yb') is not None]
        if not lo or not hi:
            out('  %-7s %-11s no WIDE legs (c %.5g w %.4g)' % (u, ms[2:], c0, w0))
            continue
        m1, m2 = lo[-1], hi[0]
        sub = [m for m in l if m['id'] not in (m1['id'], m2['id'])]
        f = ladder_fit(sub, 4)
        if not f:
            out('  %-7s %-11s no LOO fit' % (u, ms[2:]))
            continue
        c, w = f['c'], f['w']
        K1, K2 = float(m1['strike']['floor']), float(m2['strike']['floor'])
        ya1, yb2 = m1['ya'], m2['yb']
        na2 = 1.0 - yb2
        cost = ya1 + na2 - 1.0
        fees = fee_lot(ya1) + fee_lot(na2)
        mkt_in = norm.cdf((K2 - c) / w) - norm.cdf((K1 - c) / w)
        lo_g, hi_g = 0.2, 4.0
        for _ in range(60):
            g = (lo_g + hi_g) / 2
            inside = norm.cdf((K2 - c) * g / w) - norm.cdf((K1 - c) * g / w)
            if inside < cost + fees:
                lo_g = g
            else:
                hi_g = g
        gstar = (lo_g + hi_g) / 2
        sz = min(m1.get('yas') or 0.0, m2.get('ybs') or 0.0)
        out('  %-7s %-11s c %.5g w %.4g (LOO, n %d) | K1 %g ask %.2f (size %.0f)  K2 %g yes-bid %.2f (size %.0f) | cost %.3f fees %.4f | model-at-w inside %.3f | g* %.3f | edge at g=1.10/1.20/1.30: %+.3f %+.3f %+.3f' % (
            u, ms[2:], c, w, f['n'], K1, ya1, m1.get('yas') or 0, K2, yb2, m2.get('ybs') or 0, cost, fees, mkt_in, gstar,
            *[(norm.cdf((K2 - c) * g / w) - norm.cdf((K1 - c) * g / w)) - cost - fees for g in (1.1, 1.2, 1.3)]))
        Gm = med(ALL[('S0', 'trading', u, ms)]['G']) if ('S0', 'trading', u, ms) in ALL else float('nan')
        if Gm == Gm:
            e_g = (norm.cdf((K2 - c) * Gm / w) - norm.cdf((K1 - c) * Gm / w)) - cost - fees
            out('          at the measured G_WM = %.3f (section 4 median): edge %+.3f per contract, size at the touch %.0f -> $%.2f ; ladder right (g = 1): %+.3f' % (
                Gm, e_g, sz, sz * e_g, mkt_in - cost - fees))
out('   The sd ratio needed (g*) is the whole hypothesis: g* above is what the ladder would have to be over-wide by, in sd, before a taker keeps a cent.')


# ================================================================== 8. how much of the month-end ladder's width is the holiday closure itself?
out('')
out('=' * 112)
out('8. THE HOLIDAY CLOSURE ALONE.  Window sizes at the last frame (%s) in open-hour equivalents, for a clock that knows the closure (S0, S1) and one that does not (NONE: Thu 12-24 pm and Fri 12-25 counted as ordinary open hours).' % iso(SN[-1]['ts']))
out('   sd inflation of a clock-blind maker = sqrt((N_W + N_B[NONE]) / (N_W + N_B[S0])); gain of a short-vol WIDE bracket per unit of ln-sd mispricing = 2*phi(1) = %.3f (the bracket at +-1 sd), so edge ~ 0.484 * ln(inflation).' % (2 * norm.pdf(1.0)))
out('  %-7s | %8s | %8s %8s %8s | %8s %8s' % ('und', 'N_W', 'N_B S0', 'N_B S1', 'N_B NONE', 'infl S0', 'edge c'))
tl = SN[-1]['ts']
for u, d in UND.items():
    nW = neff(u, tl, d['wcl'], 'S0', 'trading')
    nb = {h: neff(u, d['wcl'], T_M, h, 'trading') for h in ('S0', 'S1', 'NONE')}
    infl = math.sqrt((nW + nb['NONE']) / (nW + nb['S0']))
    out('  %-7s | %8.1f | %8.1f %8.1f %8.1f | %8.3f %8.2f' % (u, nW, nb['S0'], nb['S1'], nb['NONE'], infl, 100 * 2 * norm.pdf(1.0) * math.log(infl)))
out('   (closure-only edge in cents per bracket, before the 1.4-2.6c of spread and fees of section 7)')


# ================================================================== 9. dollars and power
out('')
out('=' * 112)
out('9. DOLLARS AND POWER')
# live connector quotes, get_market, fetched 2026-12-22T08:44:45-46Z (yes bid, yes ask, size at that side)
LIVE = {
    'DIRY T3400': dict(yb=0.94, ya=0.95, ybs=1407.11, yas=1760.00),
    'DIRY T3800': dict(yb=0.09, ya=0.11, ybs=1.32, yas=27.00),
    'MON T3446.99': dict(yb=0.82, ya=0.88, ybs=6.00, yas=201.00),
    'MON T3766.99': dict(yb=0.11, ya=0.14, ybs=201.00, yas=1.00),
    # Brent month-end legs, get_market fetched 2026-12-22T08:49:47.69Z
    'BRENT T81.99': dict(yb=0.93, ya=0.96, ybs=200.00, yas=506.20),
    'BRENT T93.99': dict(yb=0.15, ya=0.18, ybs=200.00, yas=1000.00),
}
out('   live legs (connector get_market, fetched 12-22 08:44:45-46Z gold, 08:49:47Z Brent): ' + '; '.join('%s %.2f/%.2f sizes %.2f/%.2f' % (k, v['yb'], v['ya'], v['ybs'], v['yas']) for k, v in LIVE.items()))
# fits from the 08:02Z frame (section 7 printed them): DIRY c 3623.5 w 145.1 ; MON c 3607.2 w 156.3 ; Brent MON c 88.419 w 4.567 (LOO)
for name, lo_k, hi_k, c, w, G in (('DIRY', 'DIRY T3400', 'DIRY T3800', 3623.5, 145.1, 1.237), ('MON', 'MON T3446.99', 'MON T3766.99', 3607.2, 156.3, 1.304), ('BRENT', 'BRENT T81.99', 'BRENT T93.99', 88.419, 4.567, 1.110)):
    lo_q, hi_q = LIVE[lo_k], LIVE[hi_k]
    K1 = float(lo_k.rsplit(' T', 1)[1])
    K2 = float(hi_k.rsplit(' T', 1)[1])
    ya1, na2 = lo_q['ya'], 1.0 - hi_q['yb']
    cost = ya1 + na2 - 1.0
    fees = fee_lot(ya1) + fee_lot(na2)
    size = min(lo_q['yas'], hi_q['ybs'])
    for g in (1.0, 1.1, G):
        inside = norm.cdf((K2 - c) * g / w) - norm.cdf((K1 - c) * g / w)
        out('   %-5s bracket %g-%g live: cost %.3f fees/ct %.4f, inside-prob at sd = w/%.3f -> %.3f, edge %+.3f per contract; size at the touch %.2f contracts -> $%.2f' % (
            name, K1, K2, cost, fees, g, inside, inside - cost - fees, size, size * (inside - cost - fees)))
out('   (g = 1.237 / 1.304 / 1.110 are the measured G_WM medians of section 4 for gold DIRY / gold MON / Brent MON, i.e. the case where the weekly\'s trading-clock rate is the truth.)')
out('   OUTCOME POWER for a short-vol bracket (one-sided 5%, 80% power, binomial sd sqrt(p(1-p)), one independent outcome per month-end):')
for p in (0.69, 0.81, 0.83):
    sd = math.sqrt(p * (1 - p))
    out('     inside-prob %.2f (sd %.3f): N for +1c %d, +3c %d, +5c %d month-ends' % (p, sd, math.ceil(((1.645 + 0.842) * sd / 0.01) ** 2), math.ceil(((1.645 + 0.842) * sd / 0.03) ** 2), math.ceil(((1.645 + 0.842) * sd / 0.05) ** 2)))
