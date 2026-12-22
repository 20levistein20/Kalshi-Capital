#!/usr/bin/env python3
"""OVERREACT-819: the Christmas-week variance clock.  Do the Dec 31 month-end / year-end ladders (and the Dec 24 weeklies) price the holiday
closures and thin sessions of 12-22 -> 12-31, or do they price an ordinary weekday clock?  Measured on the recorded frames (read-only).

READ-ONLY on data/ (data/snaps, data/cache/perp_candles.json).  No network, no writes, no credentials, no Kalshi tool.  Deterministic (seeded).
Run:  python3 -I research/notes/overreact-819-holiday-clock-2026-12-22.py        (needs numpy, scipy; about 15 s)
      python3 -I research/notes/overreact-819-holiday-clock-2026-12-22.py --dump-profile   (prints the frozen clock profile as JSON, for the forward script)

DEFINITIONS (fixed before any ladder number was looked at; the Thanksgiving table was looked at first and set the scenario multipliers)
  * hourly candle returns r from data/cache/perp_candles.json (ts = END of the hour; hour START = ts - 3600); consecutive-hour pairs only; |r| > 5% dropped.
  * clock profile  prof[(weekend?, hour-of-day UTC)] = mean r^2 over the 30 days, with Thu 2026-11-26 and Fri 2026-11-27 (US Thanksgiving) EXCLUDED.
    Weekend bins exist only where the perp has weekend candles (gold, silver); exchange-based perps have none -> 0.
  * F(t, T; kappa) = kappa * sum over the hours in (t, T] of prof[bin] * mult(hour)  (partial hours pro rata).  kappa = 1 is the 30-day level (V30);
    kappa7 = (mean r^2 over all weekday hours in the 7 days to the frame) / (the same over 30 days) is the 7-day level (V7).  Two independent vols.
  * ladder side: lognormal fit of rung mids  P(S > K) = Phi((ln c - ln K)/s)  (anchors: two-sided `greater` rungs, spread <= 5c, mid .03-.97, >= 5 anchors,
    least squares; the conventions of OVERREACT-815/LADDERFAIR-108).  s^2 = the ladder's total implied variance of ln S to its close.
  * rho = s^2 / F : implied variance in units of "normal weekday-clock" variance.  rho = 1 means the ladder prices the window as that many ordinary hours.
  * scenarios for mult(): S0 = every hour counts (an ordinary weekday clock, Dec 25 an ordinary Friday);  S1 = exchange closures only: hours of Dec 24 after the
    early close, all of Dec 25, count at the series' measured closure ratio (weekend hourly r^2 / weekday hourly r^2; 0 where the perp has no weekend candles);
    Brent also after the ICE cessation (Dec 24 14:00 ET, Dec 31 15:00 ET);  S2 = S1 and Dec 24 hours before the close multiplied by the pooled Thanksgiving-Friday
    ratio measured in section 1.   Nothing in S0-S2 is a view about Dec 28-30: section 4 solves for the multiplier those days would need.
"""
import bisect
import collections
import datetime
import glob
import gzip
import json
import math
import os
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
SPREAD_MAX = 0.05
SEED = 819
np.set_printoptions(linewidth=200)
rng = np.random.default_rng(SEED)

PERP = {'gold': 'KXGOLDPERP', 'silver': 'KXSILVERPERP', 'copper': 'KXCOPPERPERP', 'brent': 'KXBRENTFUTURE', 'wti': 'KXWTIFUTURE', 'natgas': 'KXHHGASFUTURE'}
LAD = {'gold': {'D': 'KXGOLDD', 'W': 'KXGOLDW', 'M': 'KXGOLDMON', 'Y': 'KXGOLDDIRY'},
       'silver': {'D': 'KXSILVERD', 'M': 'KXSILVERMON'},
       'brent': {'D': 'KXBRENTD', 'W': 'KXBRENTW', 'M': 'KXBRENTMON'},
       'natgas': {'D': 'KXNATGASD', 'W': 'KXNATGASW', 'M': 'KXNATGASMON'},
       'wti': {'D': 'KXWTI', 'Y': 'KXWTIDIRY'},
       'copper': {'D': 'KXCOPPERD', 'W': 'KXCOPPERW'}}
THANKS = ('2026-11-26', '2026-11-27')
# exchange early-close instants on 2026-12-24 / 12-31 in UTC hours (CME Christmas settlement-times PDF, as read by OVERREACT-808: copper 12:00 ET, silver 12:25,
# gold 12:30, energy 13:30 ET = 17:00 / 17:25 / 17:30 / 18:30Z).  Used on the HOUR grid: the first closed hour START is the ceiling of the close.
CLOSE24 = {'copper': 17.0, 'silver': 17.5, 'gold': 17.5, 'wti': 18.5, 'natgas': 18.5, 'brent': 19.0}   # Brent: ICE trading ceases 14:00 ET = 19:00Z (OVERREACT-812)


def out(*a):
    print(*a)
    sys.stdout.flush()


def dt(ts):
    return datetime.datetime.fromtimestamp(ts, UTC)


def iso(ts):
    return dt(ts).strftime('%m-%d %H:%MZ')


def fee_c(p, lot=100):
    """taker fee per contract in cents, ceil to the cent on a 100-lot (engine/fees.py convention)"""
    raw = 0.07 * lot * p * (1.0 - p)                      # dollars on the lot
    return math.ceil(raw * 100.0 - 1e-9) / lot if raw > 0 else 0.0     # round UP to the cent on the lot, then per contract in cents (50c, 100 lots: 1.75c)


# ---------------------------------------------------------------- load
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
CAND = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
ASOF_FRAME = 1797926400.0        # 2026-12-22 08:00Z: frames after this are ignored so a later sync does not change the committed output
for a in sys.argv[1:]:
    if a.startswith('--asof='):
        ASOF_FRAME = float(a.split('=')[1])
SN = [s for s in SN if s['ts'] <= ASOF_FRAME]

RET = {}      # nm -> {hour_end_ts: r}
for nm, p in PERP.items():
    d = {int(c[0]): float(c[4]) for c in CAND[p]}
    RET[nm] = {t: math.log(d[t] / d[t - 3600]) for t in d if (t - 3600) in d and d[t] > 0 and d[t - 3600] > 0 and abs(math.log(d[t] / d[t - 3600])) <= 0.05}
LASTC = {nm: max(CAND[PERP[nm]], key=lambda c: c[0])[0] for nm in PERP}


def bin_of(hs):
    s = dt(hs)
    return (s.weekday() >= 5, s.hour)


def build_profile(nm, excl_days=THANKS):
    acc = collections.defaultdict(list)
    for te, x in RET[nm].items():
        hs = te - 3600
        if dt(hs).strftime('%Y-%m-%d') in excl_days:
            continue
        acc[bin_of(hs)].append(x * x)
    return {k: float(np.mean(v)) for k, v in acc.items()}, {k: len(v) for k, v in acc.items()}


PROF = {}
NBIN = {}
CLOSED_RATIO = {}
for nm in PERP:
    PROF[nm], NBIN[nm] = build_profile(nm)
    wk = [v for (w, h), v in PROF[nm].items() if not w]
    we = [v for (w, h), v in PROF[nm].items() if w]
    CLOSED_RATIO[nm] = float(np.mean(we) / np.mean(wk)) if (we and NBIN[nm] and sum(NBIN[nm][k] for k in NBIN[nm] if k[0]) >= 20) else 0.0

W30 = {nm: float(np.mean([x * x for te, x in RET[nm].items() if dt(te - 3600).weekday() < 5 and dt(te - 3600).strftime('%Y-%m-%d') not in THANKS])) for nm in PERP}
PROFILE_JSON = os.path.join(HERE, 'overreact-819-profile.json')
if '--dump-profile' in sys.argv:
    print(json.dumps({'_doc': 'frozen 30-day clock profile of overreact-819-holiday-clock-2026-12-22.py (candles to 2026-12-22 00:00Z, Thanksgiving excluded); keys w_h = weekend flag _ UTC hour-of-day',
                      'asof_candle_end': {nm: LASTC[nm] for nm in PERP},
                      'profile': {nm: {('%d_%d' % (int(w), h)): v for (w, h), v in sorted(PROF[nm].items())} for nm in PERP},
                      'closed_ratio': CLOSED_RATIO, 'w30': W30}, indent=1, sort_keys=True))
    sys.exit(0)
if '--frozen' in sys.argv:       # forward runs: use the committed profile, not the (rolling, shorter) cache
    _j = json.load(open(PROFILE_JSON))
    PROF = {nm: {(bool(int(k.split('_')[0])), int(k.split('_')[1])): v for k, v in _j['profile'][nm].items()} for nm in PERP}
    CLOSED_RATIO = _j['closed_ratio']
    W30 = _j['w30']


def kappa7(nm, t):
    """7-day weekday-hour level of r^2 over the 30-day weekday level (both excluding Thanksgiving); candles end before the latest frames, so the window is the last 7 days of candles"""
    ta = min(t, LASTC[nm])
    wk7 = [x * x for te, x in RET[nm].items() if ta - 7 * 86400 < te <= ta and not dt(te - 3600).weekday() >= 5 and dt(te - 3600).strftime('%Y-%m-%d') not in THANKS]
    return float(np.mean(wk7) / W30[nm]) if len(wk7) >= 24 else float('nan')


def thanks_friday_ratio():
    return THANKS_FRI_POOLED[0]


THANKS_FRI_POOLED = [1.0]       # filled by section 1 before use


def mult_factory(nm, scen, mwk=1.0):
    """multiplier on prof for the hour starting at hs (UTC epoch); mwk = extra multiplier on the weekday hours of 2026-12-28..12-31 (thin-week scenario, section 4b)"""
    cr = CLOSED_RATIO[nm]

    def mult(hs):
        if scen == 'S0':
            return 1.0
        s = dt(hs)
        day = s.strftime('%Y-%m-%d')
        hf = s.hour + s.minute / 60.0
        if day in ('2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31') and mwk != 1.0:
            if not (day == '2026-12-31' and nm == 'brent' and hf >= 20.0):
                return mwk
        if day == '2026-12-25':
            return cr
        if day == '2026-12-24' and hf >= math.ceil(CLOSE24[nm] * 1.0 - 1e-9) and nm != 'brent':
            return cr
        if day == '2026-12-24' and nm == 'brent' and hf >= 19.0:
            return cr
        if day == '2026-12-31' and nm == 'brent' and hf >= 20.0:
            return cr
        if scen == 'S2' and day == '2026-12-24' and hf < CLOSE24[nm]:
            return THANKS_FRI_POOLED[0]
        return 1.0
    return mult


def clockvar(nm, t, T, scen='S0', kap=1.0, mwk=1.0):
    pr = PROF[nm]
    mult = mult_factory(nm, scen, mwk)
    tot = 0.0
    hs = int(math.floor(t / 3600.0)) * 3600
    while hs < T:
        lo = max(hs, t)
        hi = min(hs + 3600, T)
        frac = (hi - lo) / 3600.0
        if frac > 0:
            tot += frac * pr.get(bin_of(hs), 0.0) * mult(hs)
        hs += 3600
    return kap * tot


# ================================================================ 0. audit
out('=' * 112)
out('0. DATA AUDIT')
out('frames used %d (%s to %s); candles end per series: %s' % (len(SN), iso(SN[0]['ts']), iso(SN[-1]['ts']), ', '.join('%s %s' % (nm, iso(LASTC[nm])) for nm in PERP)))
out('profile observations per series (weekday bins x weekend bins): ' + ', '.join('%s %d/%d' % (nm, sum(v for k, v in NBIN[nm].items() if not k[0]), sum(v for k, v in NBIN[nm].items() if k[0])) for nm in PERP))
out('closure ratio (weekend hourly r^2 / weekday hourly r^2; 0 = the perp has no weekend candles): ' + ', '.join('%s %.3f' % (nm, CLOSED_RATIO[nm]) for nm in PERP))

# ================================================================ 1. Thanksgiving analogue
out('=' * 112)
out('1. THE ONE HOLIDAY ANALOGUE IN THE CANDLES: Thu 2026-11-26 (US Thanksgiving; the candles hold 17-22 hourly returns that day) and Fri 2026-11-27 (the day after; its exchange hours were not opened by the author)')
days = collections.defaultdict(lambda: collections.defaultdict(list))   # nm -> day -> [(hour_start, r2)]
for nm in PERP:
    for te, x in RET[nm].items():
        hs = te - 3600
        days[nm][dt(hs).strftime('%Y-%m-%d')].append((dt(hs).hour, x * x))
allnm = list(PERP)


def day_var(nm, day, h0=0, h1=24):
    v = [r2 for h, r2 in days[nm].get(day, []) if h0 <= h < h1]
    return (sum(v), len(v))


def normal_days(nm, h0=0, h1=24):
    out_ = []
    for day in sorted(days[nm]):
        wd = datetime.date.fromisoformat(day).weekday()
        if wd > 3 or day in THANKS:
            continue
        s, n = day_var(nm, day, h0, h1)
        out_.append((day, s, n))
    nmed = float(np.median([n for _, _, n in out_]))
    return [(d, s, n) for d, s, n in out_ if n >= 0.85 * nmed]


tab = {}
for label, (h0, h1) in (('all day', (0, 24)), ('US session 14-22Z', (14, 22))):
    out('-- window: %s (ratio = holiday-day sum r^2 / mean of the normal Mon-Thu days; rank = position of the holiday among N = normal days + 1, 1 = lowest)' % label)
    rows = []
    for nm in allnm:
        nd = normal_days(nm, h0, h1)
        base = float(np.mean([s for _, s, _ in nd]))
        r26 = day_var(nm, THANKS[0], h0, h1)[0] / base
        r27 = day_var(nm, THANKS[1], h0, h1)[0] / base
        lows26 = 1 + sum(1 for _, s, _ in nd if s / base < r26)
        lows27 = 1 + sum(1 for _, s, _ in nd if s / base < r27)
        rows.append((nm, r26, r27, lows26, lows27, len(nd), float(np.std([s for _, s, _ in nd]) / base)))
        tab[(label, nm)] = (r26, r27)
        out('   %-7s Thu 11-26 ratio %.2f (rank %2d of %2d)   Fri 11-27 ratio %.2f (rank %2d of %2d)   normal days %d, cv of a normal day %.2f' % (
            nm, r26, lows26, len(nd) + 1, r27, lows27, len(nd) + 1, len(nd), rows[-1][6]))
    g26 = math.exp(np.mean([math.log(r[1]) for r in rows]))
    g27 = math.exp(np.mean([math.log(r[2]) for r in rows]))
    # placebo: pooled geometric-mean ratio of each normal day (common to the six series, date by date) vs the others
    alld = sorted(set.intersection(*[set(d for d, _, _ in normal_days(nm, h0, h1)) for nm in allnm]))
    pl = []
    for d0 in alld:
        lr = []
        for nm in allnm:
            nd = normal_days(nm, h0, h1)
            others = [s for d, s, _ in nd if d != d0]
            s0 = [s for d, s, _ in nd if d == d0][0]
            lr.append(math.log(s0 / float(np.mean(others))))
        pl.append(math.exp(np.mean(lr)))
    pl = np.array(pl)
    rk26 = 1 + int(np.sum(pl < g26))
    rk27 = 1 + int(np.sum(pl < g27))
    out('   POOLED geometric mean of the six ratios: Thu 11-26 %.3f (placebo rank %d of %d common normal days + 1; placebo 10th / median / 90th pct %.2f / %.2f / %.2f), Fri 11-27 %.3f (rank %d)' % (
        g26, rk26, len(pl) + 1, np.percentile(pl, 10), np.median(pl), np.percentile(pl, 90), g27, rk27))
    sdl = float(np.std(np.log(pl), ddof=1))
    out('   placebo sd of ln(pooled ratio) over normal days = %.2f; holidays needed to detect a true pooled ratio of 0.5 (one-sided 5%%, 80%% power) = %.1f' % (sdl, (1.645 + 0.842) ** 2 * sdl ** 2 / math.log(2) ** 2))
    if label == 'all day':
        THANKS_FRI_POOLED[0] = g27
        POOL_ALL = (g26, g27)
    else:
        POOL_PM = (g26, g27)
out('   => ONE holiday: the six series share it, so the pooled ratio is one observation, and its smallest possible rank-p is 1/(N+1).  Thu 11-26 US-session variance %.2f x normal;' % POOL_PM[0])
out('      Fri 11-27 (all day) %.2f x normal is the scenario multiplier S2 uses for Dec 24 hours before the early close.' % THANKS_FRI_POOLED[0])

# ================================================================ 2. ladder fits
out('=' * 112)
out('2. LADDER IMPLIED VARIANCE PER NORMAL-CLOCK HOUR (frames: all with a >= 5-anchor lognormal fit; fits with rms > 4c dropped)')


def anchors(ms):
    A = []
    for m in ms:
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or ya <= yb or ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97:
            A.append((float(m['strike']['floor']), mid, yb, ya))
    return sorted(A)


def fit_ln(A):
    K = np.array([a[0] for a in A])
    P = np.array([a[1] for a in A])
    o = np.argsort(P)
    c0 = float(np.interp(0.5, P[o], K[o]))
    best = None
    for s0 in (0.01, 0.03, 0.08):
        try:
            r = least_squares(lambda x: norm.cdf((math.log(x[0]) - np.log(K)) / x[1]) - P, [c0, s0], bounds=([K.min() * 0.5, 1e-4], [K.max() * 2.0, 0.5]))
        except Exception:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    c, s = best.x
    return dict(c=float(c), s=float(s), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A))


FITS = collections.defaultdict(list)    # (nm, tenor) -> [dict(t, c, s, rms, n, close, anchors)]
for fr in SN:
    t = fr['ts']
    byev = collections.defaultdict(list)
    for m in fr['markets']:
        for nm, l in LAD.items():
            for tn, ser in l.items():
                if m['series'] == ser and (m.get('strike') or {}).get('type') == 'greater' and m.get('strike', {}).get('floor') is not None:
                    byev[(nm, tn, m['event'], m['close'])].append(m)
    for (nm, tn, ev, close), ms in byev.items():
        if tn == 'D' and close < t + 3600:
            continue
        # the nearest not-yet-closed event of each tenor only
        A = anchors(ms)
        if len(A) < 5:
            continue
        f = fit_ln(A)
        if f is None or f['rms'] > 0.04:
            continue
        f.update(t=t, close=close, ev=ev, anchors=A)
        FITS[(nm, tn)].append(f)
# keep, per frame and (nm, tn), the earliest-closing event
KEEP = {}
for k, v in FITS.items():
    byt = {}
    for f in v:
        if f['t'] not in byt or f['close'] < byt[f['t']]['close']:
            byt[f['t']] = f
    KEEP[k] = [byt[t] for t in sorted(byt)]
out('fits kept (frames): ' + ', '.join('%s %s %d' % (k[0], k[1], len(v)) for k, v in sorted(KEEP.items())))

RHO = {}     # (nm, tn, scen, vol) -> {t: rho}
for (nm, tn), v in sorted(KEEP.items()):
    for scen in ('S0', 'S1'):
        for vol in ('V30', 'V7'):
            d = {}
            for f in v:
                kap = 1.0 if vol == 'V30' else kappa7(nm, f['t'])
                F = clockvar(nm, f['t'], f['close'], scen, kap)
                if F > 0 and kap == kap:
                    d[f['t']] = f['s'] ** 2 / F
            RHO[(nm, tn, scen, vol)] = d


def q(x, p):
    return float(np.percentile(x, p)) if len(x) else float('nan')


out('rho = implied variance / normal-clock variance (S0 = ordinary weekday clock).  median [p10, p90] over frames; sd-equivalent = sqrt(rho)')
out('%-7s %-3s %5s | %-26s %-26s | %-26s | impl s (sd of ln S) med | rms med' % ('under', 'ten', 'n', 'rho S0 @V30', 'rho S0 @V7', 'rho S1 @V30'))
for (nm, tn), v in sorted(KEEP.items()):
    a = list(RHO[(nm, tn, 'S0', 'V30')].values())
    b = list(RHO[(nm, tn, 'S0', 'V7')].values())
    c = list(RHO[(nm, tn, 'S1', 'V30')].values())
    out('%-7s %-3s %5d | %.2f [%.2f, %.2f]          %.2f [%.2f, %.2f]          | %.2f [%.2f, %.2f]          | %.4f | %.2fc' % (
        nm, tn, len(v), np.median(a), q(a, 10), q(a, 90), np.median(b), q(b, 10), q(b, 90), np.median(c), q(c, 10), q(c, 90),
        np.median([f['s'] for f in v]), 100 * np.median([f['rms'] for f in v])))
out('')
out('vol-free ratio: monthly (or year-end) rho over WEEKLY rho from the SAME frame (the vol level cancels; the weekly window holds only Dec 24 as a holiday hour set).')
out('A holiday-aware monthly sits BELOW 1 by the share of its extra window that is closed; 1 or above = no discount visible.  median [p10, p90], n frames, then by UTC date')
PAIRS = []
for nm, tn_m in (('brent', 'M'), ('natgas', 'M'), ('gold', 'M'), ('gold', 'Y')):
    wk = {f['t']: f for f in KEEP.get((nm, 'W'), [])}
    mm = {f['t']: f for f in KEEP.get((nm, tn_m), [])}
    ts = sorted(set(wk) & set(mm))
    for scen in ('S0', 'S1'):
        rat = []
        bydate = collections.defaultdict(list)
        for t in ts:
            rw = wk[t]['s'] ** 2 / clockvar(nm, t, wk[t]['close'], scen)
            rm = mm[t]['s'] ** 2 / clockvar(nm, t, mm[t]['close'], scen)
            rat.append(rm / rw)
            bydate[dt(t).strftime('%m-%d')].append(rm / rw)
        out('  %-7s %s/W %s: n %3d  median %.2f [%.2f, %.2f]   by date: %s' % (nm, tn_m, scen, len(rat), np.median(rat), q(rat, 10), q(rat, 90),
            ', '.join('%s %.2f (%d)' % (d, np.median(x), len(x)) for d, x in sorted(bydate.items()))))
        PAIRS.append((nm, tn_m, scen, float(np.median(rat))))
    r0 = [r for (a_, b_, c_, r) in PAIRS if a_ == nm and b_ == tn_m and c_ == 'S0'][0]
    r1 = [r for (a_, b_, c_, r) in PAIRS if a_ == nm and b_ == tn_m and c_ == 'S1'][0]
    out('  %-7s %s/W: a monthly priced closure-aware with a FLAT term structure would read about S0/S1 = %.2f at S0 (measured S0 %.2f)' % (nm, tn_m, r0 / r1, r0))
out('  (the weekly ladders of silver, WTI and copper-month-end have no usable pair in the recorded frames; copper W has no monthly fit, silver no weekly fit)')

# ---------------------------------------------------------------- 2b. the weekend analogue: does a daily ladder price closed hours as variance?
out('-' * 112)
out('2b. WEEKEND ANALOGUE (the closure the Dec 25 clock turns on): the six daily ladders that closed Mon 2026-12-21, frames from Sat 12-19 23:36Z, rho on the TRADING clock (weekend bins of the')
out('    profile: 0 for the exchange-based perps, the measured weekend variance for gold/silver) vs rho on a CALENDAR clock (every hour counted as an average weekday hour); median by block')
BLOCKS = [('Sat-Sun pre-reopen (closed)', datetime.datetime(2026, 12, 19, 0, 0, tzinfo=UTC).timestamp(), datetime.datetime(2026, 12, 20, 23, 0, tzinfo=UTC).timestamp()),
          ('Sun 23Z-Mon 07Z (Asia)', datetime.datetime(2026, 12, 20, 23, 0, tzinfo=UTC).timestamp(), datetime.datetime(2026, 12, 21, 7, 0, tzinfo=UTC).timestamp()),
          ('Mon 07Z-13Z (Europe)', datetime.datetime(2026, 12, 21, 7, 0, tzinfo=UTC).timestamp(), datetime.datetime(2026, 12, 21, 13, 0, tzinfo=UTC).timestamp()),
          ('Mon 13Z-close (US)', datetime.datetime(2026, 12, 21, 13, 0, tzinfo=UTC).timestamp(), datetime.datetime(2026, 12, 21, 21, 0, tzinfo=UTC).timestamp())]
D1221 = datetime.datetime(2026, 12, 21, 0, 0, tzinfo=UTC).timestamp()
WK = {}
out('%-7s | %s' % ('under', ' | '.join('%-34s' % b[0] for b in BLOCKS)))
for nm in ('gold', 'silver', 'brent', 'natgas', 'copper', 'wti'):
    v = [f for f in KEEP.get((nm, 'D'), []) if D1221 + 21 * 3600 <= f['close'] <= D1221 + 24 * 3600 and f['t'] < f['close'] - 3600]
    mean_wk = np.mean([x for (w, h), x in PROF[nm].items() if not w])
    cells = []
    for (lab, a, b) in BLOCKS:
        vv = [f for f in v if a <= f['t'] < b]
        if len(vv) < 2:
            cells.append('%-34s' % ('n=%d (too few)' % len(vv)))
            WK[(nm, lab)] = None
            continue
        rt = [f['s'] ** 2 / clockvar(nm, f['t'], f['close'], 'S0') for f in vv]
        rc = [f['s'] ** 2 / ((f['close'] - f['t']) / 3600.0 * mean_wk) for f in vv]
        WK[(nm, lab)] = (float(np.median(rt)), float(np.median(rc)), len(vv))
        cells.append('%-34s' % ('rho_trade %.2f  rho_cal %.2f  n=%d' % (np.median(rt), np.median(rc), len(vv))))
    out('%-7s | %s' % (nm, ' | '.join(cells)))
out('    reading: if the ladder prices closed hours as variance, rho_trade falls from the pre-reopen block to the Monday blocks while rho_cal stays flat; if it prices a trading clock, rho_trade is flat and rho_cal is not.')
for nm in ('gold', 'silver', 'brent', 'natgas', 'copper', 'wti'):
    a = WK.get((nm, BLOCKS[0][0]))
    b = WK.get((nm, BLOCKS[2][0]))
    if a and b:
        out('    %-7s Monday-Europe / pre-reopen:  rho_trade %.2f   rho_cal %.2f' % (nm, b[0] / a[0], b[1] / a[1]))

# ================================================================ 3. the bracket economics on the real quotes
out('=' * 112)
out('3. WIDE BODY BRACKET ON THE DEC-31 LADDERS (LADDERFAIR-108 rule: K1 = highest anchor rung <= c - w, K2 = lowest anchor rung >= c + w, w = c*s): economics on the recorded quotes')
out('   bracket = buy YES(K1) at the ask + buy NO(K2) at 1 - yes_bid(K2); pays 1 + [K1 < S <= K2]; net per contract = [inside] - (ya1 - yb2) - fees.  Edge(g) = P_in(s*(1-g)) - (ya1 - yb2) - fees')
out('   g = how much the ladder sd exceeds the sd the clock supports.  Latest frame with a fit per ladder; sizes are the recorded top-of-book contracts (only rungs with vol24 > 0 are recorded)')
BR = {}
GS = [0.0, 0.03, 0.06, 0.10, 0.15, 0.20]
for (nm, tn) in (('brent', 'M'), ('gold', 'M'), ('gold', 'Y'), ('silver', 'M'), ('natgas', 'M'), ('wti', 'Y')):
    v = KEEP.get((nm, tn))
    if not v:
        continue
    f = v[-1]
    c, s = f['c'], f['s']
    A = f['anchors']
    lo = [a for a in A if a[0] <= c * (1 - s)]
    hi = [a for a in A if a[0] >= c * (1 + s)]
    if not lo or not hi:
        out('  %-7s %s  %s : no anchor pair outside +-1 sd (anchors %d)' % (nm, tn, iso(f['t']), len(A)))
        continue
    k1, k2 = lo[-1], hi[0]
    # the rung quotes: need yb/ya at those strikes
    ya1, yb2 = k1[3], k2[2]
    prem = ya1 - yb2
    fee = (fee_c(ya1) + fee_c(1 - yb2)) / 100.0
    fr = [fr for fr in SN if fr['ts'] == f['t']][0]
    feeflag = sorted({tuple(m.get('fee') or ()) for m in fr['markets'] if m['event'] == f['ev']})
    size = {}
    for m in fr['markets']:
        if m['event'] == f['ev'] and m.get('strike') and m['strike'].get('floor') in (k1[0], k2[0]):
            size[m['strike']['floor']] = (m.get('yas'), m.get('ybs'))
    spread_leg = (k1[3] - k1[2], k2[3] - k2[2])

    def pin(sd, c=c, ka=k1[0], kb=k2[0]):      # defaults bind this ladder's values (a closure over the loop variables would read the last ladder)
        return norm.cdf((math.log(c) - math.log(ka)) / sd) - norm.cdf((math.log(c) - math.log(kb)) / sd)
    row = [pin(s * (1 - g)) - prem - fee for g in GS]
    # breakeven g
    gstar = float('nan')
    for g in np.linspace(0, 0.6, 6001):
        if pin(s * (1 - g)) - prem - fee >= 0:
            gstar = float(g)
            break
    BR[(nm, tn)] = dict(c=c, s=s, k1=k1[0], k2=k2[0], prem=prem, fee=fee, pin=pin, gstar=gstar, t=f['t'], ev=f['ev'], close=f['close'])
    out('  %-7s %s %s  %s  c %.4g  s %.4f  K1 %.6g (ask %.2f, spread %.0fc, ask size %s)  K2 %.6g (YES bid %.2f, spread %.0fc, bid size %s)  premium %.1fc  fees %.2fc  P_in(fit) %.3f' % (
        nm, tn, f['ev'].split(':')[1], iso(f['t']), c, s, k1[0], ya1, 100 * spread_leg[0], size.get(k1[0], (None, None))[0], k2[0], yb2, 100 * spread_leg[1],
        size.get(k2[0], (None, None))[1], 100 * prem, 100 * fee, pin(s)))
    out('           fee flag in the frame (kind, multiplier, maker-charged): %s' % (feeflag,))
    out('           edge by g:  ' + '  '.join('g=%2d%% %+5.1fc' % (100 * g, 100 * r) for g, r in zip(GS, row)) + '   | break-even g* = %.1f%%' % (100 * gstar))

# ---------------------------------------------------------------- 3b. live books read through the public connector (committed JSON; the reviewer re-reads them)
out('-' * 112)
out('3b. LIVE BOOKS (connector get_market_orderbook, about 08:46Z 12-22; research/notes/overreact-819-live-2026-12-22.json): the same two-leg bracket at the live touch')
LIVE = json.load(open(os.path.join(HERE, 'overreact-819-live-2026-12-22.json')))['books']


def touch(book):
    yb = max(book['yes'], key=lambda x: x[0]) if book['yes'] else None
    nb = max(book['no'], key=lambda x: x[0]) if book['no'] else None
    return yb, nb


for (nm, tn, t1, t2) in (('brent', 'M', 'KXBRENTMON-26DEC3117-T81.99', 'KXBRENTMON-26DEC3117-T93.99'), ('natgas', 'M', 'KXNATGASMON-26DEC3117-T2.799', 'KXNATGASMON-26DEC3117-T4.599')):
    y1, n1 = touch(LIVE[t1])
    y2, n2 = touch(LIVE[t2])
    ask1, ask1_sz = 1 - n1[0], n1[1]          # YES ask on K1
    no_ask2, no_ask2_sz = 1 - y2[0], y2[1]    # NO ask on K2 = 1 - best YES bid, size = that bid's size
    prem = ask1 - y2[0]
    fee = (fee_c(ask1) + fee_c(no_ask2)) / 100.0
    C = min(ask1_sz, no_ask2_sz)
    b = BR[(nm, tn)]
    gst = float('nan')
    for g in np.linspace(0, 0.6, 6001):
        if b['pin'](b['s'] * (1 - g)) - prem - fee >= 0:
            gst = float(g)
            break
    out('  %-7s %s  K1 %.6g YES ask %.2f x %.1f | K2 %.6g YES bid %.2f x %.1f (NO ask %.2f) | premium %.1fc  fees %.2fc  contracts both legs fill: %.1f  max cash at risk $%.2f | break-even g* %.1f%% (frame fit c, s of %s)' % (
        nm, tn, b['k1'], ask1, ask1_sz, b['k2'], y2[0], y2[1], no_ask2, 100 * prem, 100 * fee, C, C * (prem + fee), 100 * gst, iso(b['t'])))

# ================================================================ 4. the implied overstatement g at two vols and three scenarios
out('=' * 112)
out('4. g = 1 - sqrt(F / s^2): by how much the ladder sd exceeds the clock-supported sd, at TWO vols (V30 = 30-day shape and level; V7 = same shape, 7-day level) and scenarios S0-S2')
out('   (LESSONS Batch 1 rule 1: the edge must clear the break-even g* at BOTH vols.  median over the last 12 frames with a fit; s from the fit, F from section 0 clock)')
G = {}
for (nm, tn), b in sorted(BR.items()):
    v = KEEP[(nm, tn)][-12:]
    line = []
    for scen in ('S0', 'S1', 'S2'):
        for vol in ('V30', 'V7'):
            gs = []
            for f in v:
                kap = 1.0 if vol == 'V30' else kappa7(nm, f['t'])
                F = clockvar(nm, f['t'], f['close'], scen, kap)
                gs.append(1.0 - math.sqrt(F) / f['s'])
            G[(nm, tn, scen, vol)] = float(np.median(gs))
            line.append('%s@%s g %+5.1f%%' % (scen, vol, 100 * np.median(gs)))
    out('  %-7s %s  break-even g* %.1f%% | ' % (nm, tn, 100 * b['gstar']) + '   '.join(line))
out('  edge in cents at the median g (negative g -> the ladder is CHEAP to the clock; the short-body bracket then loses):')
for (nm, tn), b in sorted(BR.items()):
    parts = []
    for scen in ('S0', 'S1', 'S2'):
        for vol in ('V30', 'V7'):
            g = G[(nm, tn, scen, vol)]
            e = b['pin'](b['s'] * (1 - g)) - b['prem'] - b['fee']
            parts.append('%s@%s %+5.1fc' % (scen, vol, 100 * e))
    out('  %-7s %s  ' % (nm, tn) + '   '.join(parts))
out('')
out('   multiplier m* that Dec 28-31 weekday hours would need (all other hours as S1) for the clock to equal the ladder, by vol (1 = ordinary days; < 0 = impossible):')
for (nm, tn), b in sorted(BR.items()):
    f = KEEP[(nm, tn)][-1]
    t, T = f['t'], f['close']
    parts = []
    for vol in ('V30', 'V7'):
        kap = 1.0 if vol == 'V30' else kappa7(nm, t)
        base = clockvar(nm, t, T, 'S1', kap)
        # hours of Dec 28-31 inside the window
        a28 = datetime.datetime(2026, 12, 28, 0, 0, tzinfo=UTC).timestamp()
        part = clockvar(nm, max(t, a28), T, 'S1', kap)
        need = f['s'] ** 2 - (base - part)
        parts.append('%s m* = %.2f' % (vol, need / part if part > 0 else float('nan')))
    out('  %-7s %s  ' % (nm, tn) + '   '.join(parts))

# ---------------------------------------------------------------- 4b. how thin would Dec 28-31 have to be?
out('-' * 112)
out('4b. THIN-WEEK BREAK-EVEN: mwk = multiplier on the weekday hours of Dec 28-31 (S1 for everything else).  m_BE = the mwk at which the short-body bracket just pays its cost at the latest frame')
out('    (the ladder sd is then s*(1-g*)); edge = Edge(g(mwk)) in cents at the frame quotes of section 3.  The one holiday measured (Thanksgiving, section 1) read 0.52 all-day / 0.20 US session for ONE day.')
MW = [1.0, 0.8, 0.6, 0.52, 0.4, 0.2]
MBE = {}
for (nm, tn), b in sorted(BR.items()):
    f = KEEP[(nm, tn)][-1]
    t, T = f['t'], f['close']
    parts = []
    for vol in ('V30', 'V7'):
        kap = 1.0 if vol == 'V30' else kappa7(nm, t)
        base = clockvar(nm, t, T, 'S1', kap)
        part = base - clockvar(nm, t, T, 'S1', kap, 0.0)         # variance carried by the Dec 28-31 weekday hours at mwk = 1
        target = (f['s'] * (1 - b['gstar'])) ** 2
        mbe = (target - (base - part)) / part if part > 0 else float('nan')
        MBE[(nm, tn, vol)] = mbe
        es = []
        for m_ in MW:
            Fm = clockvar(nm, t, T, 'S1', kap, m_)
            g = 1.0 - math.sqrt(Fm) / f['s']
            es.append(100 * (b['pin'](f['s'] * (1 - g)) - b['prem'] - b['fee']))
        parts.append('%s: m_BE %.2f; share of window variance in Dec 28-31 %.2f; edge(c) at mwk %s' % (vol, mbe, part / base, ' '.join('%.2f:%+.1f' % (m_, e) for m_, e in zip(MW, es))))
    out('  %-7s %s  g* %.1f%%\n      %s\n      %s' % (nm, tn, 100 * b['gstar'], parts[0], parts[1]))

# ================================================================ 5. summary lines and the forward test definition
out('=' * 112)
out('5. HEADLINES')
pm = {(nm, tn, scen): m for nm, tn, scen, m in PAIRS}
out('  monthly/weekly rho ratio at S0: ' + ', '.join('%s %s %.2f' % (nm, tn, m) for (nm, tn, scen), m in sorted(pm.items()) if scen == 'S0'))
out('  Thanksgiving pooled: Thu all-day %.2f, Thu US session %.2f, Fri all-day %.2f' % (POOL_ALL[0], POOL_PM[0], POOL_ALL[1]))
pos_both = [(nm, tn) for (nm, tn) in sorted(BR) if all(BR[(nm, tn)]['pin'](BR[(nm, tn)]['s'] * (1 - G[(nm, tn, sc, vol)])) - BR[(nm, tn)]['prem'] - BR[(nm, tn)]['fee'] > 0 for sc in ('S1', 'S2') for vol in ('V30', 'V7'))]
out('  ladders whose short-body bracket nets > 0 at BOTH vols under S1 and S2: %s' % (pos_both or 'none'))
out('  clock-hours to the Dec-31 close at the latest frame, S0 / S1 (in units of normal weekday-hours of the 30-day profile; 1 normal weekday = about 24 x mean prof): ')
for (nm, tn), b in sorted(BR.items()):
    f = KEEP[(nm, tn)][-1]
    mean_prof = np.mean([v for (w, h), v in PROF[nm].items() if not w])
    out('    %-7s %s  S0 %.1f h   S1 %.1f h   (S1/S0 = %.3f; sd effect of S1 vs S0 = %+.1f%%)' % (
        nm, tn, clockvar(nm, f['t'], f['close'], 'S0') / mean_prof, clockvar(nm, f['t'], f['close'], 'S1') / mean_prof,
        clockvar(nm, f['t'], f['close'], 'S1') / clockvar(nm, f['t'], f['close'], 'S0'),
        100 * (math.sqrt(clockvar(nm, f['t'], f['close'], 'S1') / clockvar(nm, f['t'], f['close'], 'S0')) - 1)))


# ================================================================ 6. FORWARD MEASUREMENT (pre-registered; prints NOT YET until the candles / outcomes exist)
# run after 2026-12-31 22:10Z and a data sync:  python3 -I research/notes/overreact-819-holiday-clock-2026-12-22.py --frozen --forward [--decision=<epoch>] [--ext=TICKER=0|1 ...]
if '--forward' in sys.argv:
    out('=' * 112)
    out('6. FORWARD: realised holiday multipliers  m = sum r^2 / sum prof (frozen 30-day profile, V30 level) over the window hours; and the pre-registered bracket scoring')
    WIN = {'Dec 24 before the early close': ('2026-12-24', None), 'Dec 25': ('2026-12-25', None), 'Dec 28-31 weekday hours (to the 22:00Z close)': None}
    t0 = datetime.datetime(2026, 12, 28, 0, 0, tzinfo=UTC).timestamp()
    t1 = datetime.datetime(2026, 12, 31, 22, 0, tzinfo=UTC).timestamp()
    res = {}
    for nm in PERP:
        if LASTC[nm] < t1:
            out('  %-7s NOT YET: candles end %s (< 12-31 22:00Z)' % (nm, iso(LASTC[nm])))
            continue
        a = b = c = 0.0
        pa = pb = pc = 0.0
        for te, x in RET[nm].items():
            hs = te - 3600
            d = dt(hs)
            day = d.strftime('%Y-%m-%d')
            pf = PROF[nm].get(bin_of(hs), 0.0)
            if day == '2026-12-24' and d.hour < CLOSE24[nm]:
                a += x * x
                pa += pf
            elif day == '2026-12-25':
                b += x * x
                pb += pf
            elif t0 <= hs < t1 and d.weekday() < 5:
                c += x * x
                pc += pf
        res[nm] = (a / pa if pa > 0 else float('nan'), b / pb if pb > 0 else float('nan'), c / pc if pc > 0 else float('nan'))
        out('  %-7s m(Dec 24 pre-close) %.2f   m(Dec 25) %s   m(Dec 28-31) %.2f     [profile sums %.2e / %.2e / %.2e]' % (
            nm, res[nm][0], ('%.2f' % res[nm][1]) if pb > 0 else 'n/a (profile 0: closed perp)', res[nm][2], pa, pb, pc))
    if len(res) == len(PERP):
        gm = math.exp(np.mean([math.log(r[2]) for r in res.values() if r[2] > 0]))
        out('  POOLED geometric mean m(Dec 28-31) = %.2f   K1: >= 0.85 -> the thin-week claim is dead for this year; <= 0.60 -> thin week real (log for MLK 2027-01-18); between -> unresolved' % gm)
    dec = [float(a.split('=')[1]) for a in sys.argv if a.startswith('--decision=')]
    ext = {a.split('=', 1)[1].split('=')[0]: int(a.split('=', 1)[1].split('=')[1]) for a in sys.argv if a.startswith('--ext=')}
    if dec:
        out('  bracket registration at the frame nearest before %s: enter only if the short-body bracket nets > 0 at BOTH vols under S1 (frozen profile)' % iso(dec[0]))
        for (nm, tn) in (('brent', 'M'), ('gold', 'M'), ('gold', 'Y'), ('natgas', 'M'), ('wti', 'Y')):
            v = [f for f in KEEP.get((nm, tn), []) if f['t'] <= dec[0]]
            if not v:
                out('   %-7s %s no fit' % (nm, tn))
                continue
            f = v[-1]
            A = f['anchors']
            lo = [a for a in A if a[0] <= f['c'] * (1 - f['s'])]
            hi = [a for a in A if a[0] >= f['c'] * (1 + f['s'])]
            if not lo or not hi:
                out('   %-7s %s %s no anchor pair outside +-1 sd' % (nm, tn, iso(f['t'])))
                continue
            k1, k2 = lo[-1], hi[0]
            prem = k1[3] - k2[2]
            fee = (fee_c(k1[3]) + fee_c(1 - k2[2])) / 100.0
            es = []
            for vol in ('V30', 'V7'):
                kap = 1.0 if vol == 'V30' else kappa7(nm, f['t'])
                g = 1.0 - math.sqrt(clockvar(nm, f['t'], f['close'], 'S1', kap)) / f['s']
                sd = f['s'] * (1 - g)
                es.append(norm.cdf((math.log(f['c']) - math.log(k1[0])) / sd) - norm.cdf((math.log(f['c']) - math.log(k2[0])) / sd) - prem - fee)
            enter = all(e > 0 for e in es)
            rid1 = [m['id'] for m in [mm for fr in SN if fr['ts'] == f['t'] for mm in fr['markets']] if m['event'] == f['ev'] and m['strike']['floor'] == k1[0]][0]
            rid2 = [m['id'] for m in [mm for fr in SN if fr['ts'] == f['t'] for mm in fr['markets']] if m['event'] == f['ev'] and m['strike']['floor'] == k2[0]][0]
            line = '   %-7s %s frame %s K1 %s (ask %.2f) K2 %s (yes bid %.2f) premium %.1fc fees %.2fc edge V30 %+.1fc V7 %+.1fc -> %s' % (
                nm, tn, iso(f['t']), rid1, k1[3], rid2, k2[2], 100 * prem, 100 * fee, 100 * es[0], 100 * es[1], 'ENTER' if enter else 'no entry')
            if enter and rid1 in ext and rid2 in ext:
                pay = ext[rid1] + (1 - ext[rid2])
                line += '   outcome: payoff %d, net %+.1fc per contract (payoff - 1 - premium - fees)' % (pay, 100 * (pay - 1 - prem - fee))
            out(line)
