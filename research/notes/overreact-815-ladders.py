#!/usr/bin/env python3
"""OVERREACT-815 (ladder half): the ladder-vs-ladder implied-vol RATIO of a related pair in the recorded frames, its deviation from the trailing 7-day realised ratio,
and the cost arithmetic of the hedged pair of body brackets with the real two-sided rung quotes.

READ-ONLY on data/ (data/snaps, data/meta/settled.json, data/cache/perp_candles.json).  No network, no writes, no credentials, no Kalshi tool.  Deterministic
(no randomness).  Run:  python3 -I research/notes/overreact-815-ladders.py     (needs numpy and scipy)
Fit conventions are COPIED from research/notes/ladderfair-108-vrp-2026-12-22.py (anchors = two-sided `greater` rungs, spread <= 5c, mid .03-.97, >= 5 anchors, perp live;
least-squares normal fit of the rung mids; sigma_ann = (w/c)/sqrt(tau/8760); bracket = taker at the ask on both legs, fee on a 100-lot as engine/fees.py; WTI settle
taken as 19:30Z = close - 4 h, UNVERIFIED, LADDERFAIR-104).  Settle outcomes: data/meta/settled.json plus the 13 public get_market results carried in the EXT table of
that script (copied unchanged; 12-21 events only).

PRE-DECLARATIONS (fixed before any outcome was read):
  * pairs (A over B): WTI/Brent (KXWTI / KXBRENTD), gold/silver (KXGOLDD / KXSILVERD), copper/gold (KXCOPPERD / KXGOLDD).  Ratio r_t = sigma_ann(A) / sigma_ann(B).
  * anchor: the ratio of the two perps' trailing-7-day per-hour vols (V7, hourly candles, ts <= t, all hours: the Kalshi-Capital convention).  SAME-WINDOW anchor: the same
    7 days but only the hours of the day that the remaining window (t, T] covers (own hours per asset).  D = ln r_t - ln anchor.  THETA = 0.11, derived in the proxy script
    header from LADDERFAIR-108's measured friction (2 x 2.6c / 0.484) before any ladder pair was looked at.
  * MODES: CLOCK = both ladders from the SAME frame (the only version whose four legs can be sent as a set; WTI then has 2.5 h less to its settle than Brent);
    MATCHED = each ladder at the frame h hours before its own settle (legs 2.5 h apart for WTI/Brent, same clock for the others).
  * decision frames: the latest frame at or before (settle of A) - h for h in {8, 4} (CLOCK) / each ladder at its own settle - h (MATCHED), perps of the pair live.
  * strikes: WIDE rule of LADDERFAIR-108 on each ladder (K1 = highest rung <= c - w, K2 = lowest rung >= c + w; c, w from the FULL fit), then the signal and the breakeven
    are computed from the LEAVE-ONE-OUT fit that drops that ladder's two leg rungs.  Signal fires when |D_LOO| > THETA; the rich ladder (larger D side) gets the short-vol
    bracket (YES at K1 + NO at K2), the cheap one the long-vol bracket (NO at K1 + YES at K2), equal contracts, all four legs at the ask.
  * everything in this file is DESIGN / descriptive (12-21 settled, 12-22 not yet settled).  The EVALUATION sample is every pair-date settling 2026-12-23 onward.
"""
import bisect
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
HRS = 8760.0
SPREAD_MAX = 0.05
MAXH = 24.0
MINH = 0.5
THETA = 0.11
HORIZ = [8.0, 4.0]
np.set_printoptions(linewidth=200)
SER = {'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE', 'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXCOPPERD': 'KXCOPPERPERP'}
NAME = {'KXWTI': 'WTI', 'KXBRENTD': 'Brent', 'KXGOLDD': 'gold', 'KXSILVERD': 'silver', 'KXCOPPERD': 'copper'}
PAIRS = [('WTI/Brent', 'KXWTI', 'KXBRENTD'), ('gold/silver', 'KXGOLDD', 'KXSILVERD'), ('copper/gold', 'KXCOPPERD', 'KXGOLDD')]


def out(*a):
    print(*a)


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee_lot(p, mult=1.0, lot=100):
    raw = 0.07 * mult * lot * p * (1.0 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / lot if raw > 0 else 0.0


def mean(x):
    x = list(x)
    return float(np.mean(x)) if x else float('nan')


def fm(x, nd=3):
    return '  n/a' if x is None or x != x else ('%+.' + str(nd) + 'f') % x


# ================================================================== 0. load
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument('--asof', type=float, default=None, help='re-test: a later data cut (epoch s); the default reproduces the committed .out.txt')
_ap.add_argument('--ext', action='append', default=[], help='re-test: public get_market result TICKER=0|1 for a later settle (K: prefix optional)')
_args = _ap.parse_args()
ASOF = 1797913601.0            # 2026-12-22 04:26:41Z: freezes the data cut used when this was written (later frames ignored, so a sync does not change the output)
if _args.asof:
    ASOF = _args.asof
SN_ALL = len(SN)
SN = [s for s in SN if s['ts'] <= ASOF]
N = len(SN)
TS = [s['ts'] for s in SN]
CAND_ALL = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
SETTLED = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
CAND = {p: sorted(c for c in CAND_ALL[p] if c[0] <= ASOF) for p in SER.values()}
out('=' * 112)
out('0. DATA AUDIT')
out('frames used %d (%s to %s), ignored after the cut %d' % (N, iso(TS[0]), iso(TS[-1]), SN_ALL - N))
OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for p in SER.values()}
REF = {}
for p in SER.values():
    REF[p] = [(s['perps']['P:' + p]['ref'], s['perps']['P:' + p]['cs']) if s['perps'].get('P:' + p) and s['perps']['P:' + p].get('ref') else None for s in SN]
LIVE = {ser: [OPEN[SER[ser]][i] and OPEN['KXWTIFUTURE'][i] and OPEN['KXBRENTFUTURE'][i] for i in range(N)] for ser in SER}
LIVE_ALL = [OPEN['KXWTIFUTURE'][i] and OPEN['KXBRENTFUTURE'][i] for i in range(N)]
out('venue-live frames (WTI and Brent flags open): %d of %d; first %s, last %s' % (sum(LIVE_ALL), N, iso(TS[LIVE_ALL.index(True)]), iso(max(t for t, l in zip(TS, LIVE_ALL) if l))))
out('live frames by UTC date: ' + ', '.join('%s %d' % (d, n) for d, n in sorted(
    {datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d'): sum(1 for t2, l in zip(TS, LIVE_ALL) if l and datetime.datetime.fromtimestamp(t2, UTC).strftime('%m-%d') == datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d')) for t in TS}.items())))

EVENTS = {}
LAD = {s: [None] * N for s in SER}
for i, s in enumerate(SN):
    byser = {x: [] for x in SER}
    for m in s['markets']:
        if m['series'] in byser:
            byser[m['series']].append(m)
    for ser in SER:
        evc = {}
        for m in byser[ser]:
            evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        for e, c in evc.items():
            EVENTS.setdefault(e, dict(series=ser, close=c, settle=(c - 4 * 3600 if ser == 'KXWTI' else c)))
        cand = [(EVENTS[e]['settle'], e) for e in evc if EVENTS[e]['settle'] > s['ts']]
        if not cand:
            continue
        T, e = min(cand)
        rungs = []
        for m in byser[ser]:
            if m['event'] != e or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None:
                continue
            rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya'), nb=m.get('nb'), na=m.get('na'),
                              ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0, mult=(m.get('fee') or ['k', 1.0, 0])[1]))
        LAD[ser][i] = dict(ev=e, T=T, rungs=rungs)
out('events seen: ' + '; '.join('%s %s' % (e.split('K:')[1], iso(v['settle'])) for e, v in sorted(EVENTS.items(), key=lambda kv: (kv[1]['settle'], kv[0])) if v['series'] in SER))


# ================================================================== 1. fits (copied from ladderfair-108 / p8-leadlag)
def anchors(rungs, skip=()):
    A = []
    for r in rungs:
        if r['id'] in skip:
            continue
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb):
            continue
        if ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97:
            A.append((r['K'], mid))
    A.sort()
    return A


def fit_norm(A, lognormal=False):
    """least squares of rung mids on Phi((c-K)/w) (normal) or Phi((ln c - ln K)/s) (lognormal; returned c, w = c*s so w/c = s)"""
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
            if lognormal:
                lo_l = [max(lo[0], 1e-9), 1e-4]
                hi_l = [hi[0], 0.5]
                x0 = [min(max(c0, lo_l[0] * 1.0001), hi_l[0] * 0.9999), min(max(w0 / abs(c0), lo_l[1] * 1.01), hi_l[1] * 0.99)]
                r = least_squares(lambda x: norm.cdf((math.log(x[0]) - np.log(K)) / x[1]) - P, x0, bounds=(lo_l, hi_l))
            else:
                r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    c, w = best.x
    if lognormal:
        s_ = w
        return dict(c=float(c), w=float(c * s_), rel=float(s_), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), ok=bool(best.success), bound=bool(s_ >= 0.4999 or s_ <= 1.0001e-4 or abs(c - hi[0]) < 1e-6 * pad))
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), rel=float(w / c), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))


def fit_rungs(rungs, skip=(), minA=5, lognormal=False):
    A = anchors(rungs, skip)
    if len(A) < minA:
        return None
    f = fit_norm(A, lognormal)
    if f is None or f['bound'] or not f['ok']:
        return None
    return f


# ================================================================== 2. vol inputs from the candles (same conventions as the proxy script)
def rets_of(p):
    d = {int(c[0]): float(c[4]) for c in CAND[p]}
    return {t: math.log(d[t] / d[t - 3600]) for t in d if (t - 3600) in d and d[t] > 0 and d[t - 3600] > 0}


RET = {p: rets_of(p) for p in SER.values()}
RETT = {p: sorted(RET[p]) for p in SER.values()}
BADRET = 0.05


def v_asof(p, t, hours=None, days=7):
    """per-hour vol x sqrt(8760) over the 7 days at or before t (returns with end ts in (t-7d, t]); hours = optional set of UTC hours-of-day (end label)"""
    ts = RETT[p]
    lo = bisect.bisect_right(ts, t - days * 86400)
    hi = bisect.bisect_right(ts, t)
    x = [RET[p][u] for u in ts[lo:hi] if abs(RET[p][u]) <= BADRET and (hours is None or ((u // 3600) % 24) in hours)]
    return (math.sqrt(sum(v * v for v in x) / len(x) * HRS) if len(x) >= 8 else float('nan')), len(x)


def hours_in(t, T):
    """UTC end-hours of the whole-hour returns inside (t, T]"""
    k0 = int(math.floor(t / 3600.0)) + 1
    k1 = int(math.floor(T / 3600.0 + 1e-9))
    return set(k % 24 for k in range(k0, k1 + 1))


# ================================================================== 3. settled outcomes (same table as ladderfair-108; 12-21 events)
EXT = {
    'K:KXGOLDD-26DEC2117-T3628': 0, 'K:KXBRENTD-26DEC2117-T88.50': 1, 'K:KXCOPPERD-26DEC2117-T5.50': 0,
    'K:KXSILVERD-26DEC2117-T42': 1, 'K:KXSILVERD-26DEC2117-T42.25': 0, 'K:KXSILVERD-26DEC2117-T42.50': 0,
    'K:KXNATGASD-26DEC2117-T3.050': 1, 'K:KXNATGASD-26DEC2117-T3.100': 1, 'K:KXNATGASD-26DEC2117-T3.125': 1,
    'K:KXNATGASD-26DEC2117-T3.130': 1, 'K:KXNATGASD-26DEC2117-T3.135': 0, 'K:KXNATGASD-26DEC2117-T3.140': 0,
    'K:KXNATGASD-26DEC2117-T3.150': 0,
}
for _e in _args.ext:
    _k, _v = _e.split('=')
    EXT[_k if _k.startswith('K:') else 'K:' + _k] = int(_v)
KNOWN = {k: int(v[0]) for k, v in SETTLED.items()}
for k, v in EXT.items():
    assert k not in KNOWN or KNOWN[k] == v
    KNOWN[k] = v
RUNG_K = {}
for s in SN:
    for m in s['markets']:
        if m['series'] in SER and m.get('strike') and m['strike'].get('floor') is not None:
            RUNG_K[m['id']] = (m['event'], float(m['strike']['floor']))
INTERVAL = {}
for e in sorted(EVENTS):
    if EVENTS[e]['series'] not in SER:
        continue
    kn = {i: v for i, v in KNOWN.items() if i in RUNG_K and RUNG_K[i][0] == e}
    if not kn or not any(v == 1 for v in kn.values()) or not any(v == 0 for v in kn.values()):
        continue
    lo = max(RUNG_K[i][1] for i, v in kn.items() if v == 1)
    hi = min(RUNG_K[i][1] for i, v in kn.items() if v == 0)
    assert lo < hi
    INTERVAL[e] = (lo, hi)
out('settled intervals S* in (lo, hi]: ' + '; '.join('%s (%s, %s]' % (e.split('K:')[1], lo, hi) for e, (lo, hi) in sorted(INTERVAL.items())))


def yes_outcome(e, K):
    lo, hi = INTERVAL[e]
    return 1 if K <= lo else 0


# ================================================================== 4. per (series, frame) fit table
FIT = {}      # (ser, i) -> dict
for ser in SER:
    p = SER[ser]
    for i in range(N):
        L = LAD[ser][i]
        if L is None or not LIVE[ser][i] or REF[p][i] is None:
            continue
        tau = (L['T'] - TS[i]) / 3600.0
        if not (MINH <= tau <= MAXH):
            continue
        f = fit_rungs(L['rungs'])
        if f is None:
            continue
        fl = fit_rungs(L['rungs'], lognormal=True)
        v7, n7 = v_asof(p, TS[i])
        v7s, n7s = v_asof(p, TS[i], hours=hours_in(TS[i], L['T']))
        sig = f['rel'] / math.sqrt(tau / HRS)
        sigl = fl['rel'] / math.sqrt(tau / HRS) if fl else float('nan')
        FIT[(ser, i)] = dict(ser=ser, i=i, ev=L['ev'], T=L['T'], t=TS[i], tau=tau, c=f['c'], w=f['w'], sig=sig, sigl=sigl, v7=v7, v7s=v7s, n7s=n7s, rms=f['rms'], n=f['n'])
out('fitted (series, frame) cells: ' + ', '.join('%s %d' % (NAME[s], sum(1 for k in FIT if k[0] == s)) for s in SER) + '; lognormal fit available for %d of %d' % (
    sum(1 for v in FIT.values() if v['sigl'] == v['sigl']), len(FIT)))
dd = [abs(v['sigl'] / v['sig'] - 1) for v in FIT.values() if v['sigl'] == v['sigl']]
out('lognormal vs normal sigma: mean |difference| %.2f%%, max %.2f%%' % (100 * mean(dd), 100 * max(dd)))

# ================================================================== 5. pair table, CLOCK mode (same frame)
out('=' * 112)
out('1. THE IMPLIED RATIO AND ITS DEVIATION D = ln r_t - ln anchor, every frame where BOTH ladders of the pair are fitted (CLOCK mode: same frame)')
out('anchor = ratio of trailing-7-day V7 (all hours); SW = the same with only the hours of the day each ladder\'s remaining window covers.  D by normal fit; Dl = lognormal fit.')
PROWS = {}
for nm, A, B in PAIRS:
    rows = []
    for i in range(N):
        a, b = FIT.get((A, i)), FIT.get((B, i))
        if not a or not b or not (a['v7'] == a['v7'] and b['v7'] == b['v7']):
            continue
        r = a['sig'] / b['sig']
        row = dict(i=i, t=TS[i], a=a, b=b, r=r, anc=a['v7'] / b['v7'], D=math.log(r / (a['v7'] / b['v7'])),
                   Dsw=(math.log(r / (a['v7s'] / b['v7s'])) if a['v7s'] == a['v7s'] and b['v7s'] == b['v7s'] else float('nan')),
                   Dl=(math.log(a['sigl'] / b['sigl'] / (a['v7'] / b['v7'])) if a['sigl'] == a['sigl'] and b['sigl'] == b['sigl'] else float('nan')),
                   evp=(a['ev'], b['ev']))
        rows.append(row)
    PROWS[nm] = rows
    out('')
    out('%-12s frames %d; event pairs: %s' % (nm, len(rows), '; '.join('%s+%s' % (x[0].split('K:')[1], x[1].split('K:')[1]) for x in sorted(set(r['evp'] for r in rows)))))
    for evp in sorted(set(r['evp'] for r in rows)):
        rr = [r for r in rows if r['evp'] == evp]
        D = np.array([r['D'] for r in rr])
        Dsw = np.array([r['Dsw'] for r in rr])
        Dl = np.array([r['Dl'] for r in rr if r['Dl'] == r['Dl']])
        rat = np.array([r['r'] for r in rr])
        anc = np.array([r['anc'] for r in rr])
        # lag-1 autocorrelation of D across consecutive frames (the 30-minute frames within one pair-event)
        ac = float(np.corrcoef(D[1:], D[:-1])[0, 1]) if len(D) > 6 and D.std() > 0 else float('nan')
        out('  %s: frames %2d tau %.1f-%.1f h (A) | r_t median %.2f (range %.2f-%.2f), anchor median %.2f | D: mean %+.3f sd %.3f, share |D|>%.2f %.2f | SW anchor D mean %+.3f sd %.3f share %.2f | lognormal Dl mean %+.3f | lag-1 autocorr of D %s' % (
            ' / '.join(x.split('K:')[1][:-2] for x in evp), len(rr), min(r['a']['tau'] for r in rr), max(r['a']['tau'] for r in rr), float(np.median(rat)), rat.min(), rat.max(), float(np.median(anc)),
            D.mean(), D.std(ddof=1) if len(D) > 1 else float('nan'), THETA, float(np.mean(np.abs(D) > THETA)),
            np.nanmean(Dsw), np.nanstd(Dsw, ddof=1) if len(Dsw) > 1 else float('nan'), float(np.nanmean(np.abs(Dsw) > THETA)), Dl.mean() if len(Dl) else float('nan'), fm(ac, 2)))
out('')
out('Reading: D includes (i) mispricing, (ii) information, (iii) STRUCTURE: the ladder settles on an index that is not the perp (basis, section 6) and the two ladders have different settle clocks.')
out('A persistent nonzero mean D inside one pair-event, with a lag-1 autocorrelation near 1, is structure or a one-sided information state, not a fade signal.')

# ================================================================== 6. next-frame reversion of D
out('=' * 112)
out('2. DOES D REVERT?  frames where |D| > THETA (CLOCK, normal fit, all-hours anchor): the change of D at the next frame (+30 min), +1 h and +2 h; toward-zero = -sign(D) x change.')
out('Clusters: pair-event (each is ONE ladder-day: its frames are nested windows ending at the same settle).  Two dates only (12-21 settled, 12-22 live), so intervals are not printed: n is the evidence.')
out('%-12s %-9s | %-5s %7s %7s | %-7s' % ('pair', 'event', 'lag', 'frames', 'mean', 'toward-zero (mean move, share of frames)'))
RV = {}
for nm, A, B in PAIRS:
    rows = PROWS[nm]
    byt = {r['i']: r for r in rows}
    for evp in sorted(set(r['evp'] for r in rows)):
        for lag_h, lab in ((0.5, '30m'), (1.0, '1h'), (2.0, '2h')):
            moves = []
            for r in rows:
                if r['evp'] != evp or abs(r['D']) <= THETA:
                    continue
                # next frame at least lag_h later (within 15 minutes)
                j = None
                for k in range(r['i'] + 1, N):
                    if abs(TS[k] - r['t'] - lag_h * 3600) <= 15 * 60 and k in byt and byt[k]['evp'] == evp:
                        j = k
                        break
                if j is None:
                    continue
                moves.append(-math.copysign(1, r['D']) * (byt[j]['D'] - r['D']))
            RV[(nm, evp, lab)] = moves
            if moves:
                out('%-12s %-9s | %-5s %7d %+7.3f | toward-zero share %.2f' % (nm, evp[0].split('K:')[1].split('-')[1][:7], lab, len(moves), mean(moves), float(np.mean([m > 0 for m in moves]))))
for lab in ('30m', '1h', '2h'):
    allm = [m for k, v in RV.items() if k[2] == lab for m in v]
    out('ALL pair-events, lag %s: signals %d, mean move toward zero %+.3f (sd %.3f), toward-zero share %.2f' % (lab, len(allm), mean(allm), float(np.std(allm, ddof=1)) if len(allm) > 1 else float('nan'),
        float(np.mean([m > 0 for m in allm])) if allm else float('nan')))


# ================================================================== 7. the brackets with the real two-sided quotes
def ask_yes(r):
    return r['ya'] if (r['ya'] is not None and 0 < r['ya'] < 1 and r['yas'] >= 1) else None


def ask_no(r):
    return (1 - r['yb']) if (r['yb'] is not None and 0 < r['yb'] < 1 and r['ybs'] >= 1) else None


def pick_strikes(rungs, c, w):
    Ks = sorted(set(r['K'] for r in rungs))
    lo = [k for k in Ks if k <= c - w]
    hi = [k for k in Ks if k >= c + w]
    if not lo or not hi:
        return None
    return max(lo), min(hi)


def bracket(ser, i, kind):
    """WIDE bracket on ladder `ser` at frame i; both legs at the ask.  Returns dict or None.  Signal sigma from the LOO fit (both leg rungs dropped)."""
    L = LAD[ser][i]
    f = fit_rungs(L['rungs'])
    if f is None:
        return None
    ks = pick_strikes(L['rungs'], f['c'], f['w'])
    if ks is None or ks[0] >= ks[1]:
        return None
    byK = {r['K']: r for r in L['rungs']}
    r1, r2 = byK[ks[0]], byK[ks[1]]
    loo = fit_rungs(L['rungs'], skip=(r1['id'], r2['id']))
    if loo is None:
        return None
    tau = (L['T'] - TS[i]) / 3600.0
    sig_loo = loo['rel'] / math.sqrt(tau / HRS)
    mult = r1['mult']
    if any(x is None for x in (r1['yb'], r1['ya'], r2['yb'], r2['ya'])):
        return None
    mid1 = (r1['yb'] + r1['ya']) / 2
    mid2 = (r2['yb'] + r2['ya']) / 2
    if kind == 'short':          # YES at K1, NO at K2
        a1, a2 = ask_yes(r1), ask_no(r2)
        size = min(r1['yas'], r2['ybs'])
        mid_val = mid1 - mid2     # value above the 1.0 floor
        cost = (a1 + a2 - 1.0) if a1 is not None and a2 is not None else None
    else:                        # NO at K1, YES at K2
        a1, a2 = ask_no(r1), ask_yes(r2)
        size = min(r1['ybs'], r2['yas'])
        mid_val = 1 - (mid1 - mid2)
        cost = (a1 + a2) if a1 is not None and a2 is not None else None
    if cost is None:
        return None
    fees = fee_lot(a1, mult) + fee_lot(a2, mult)
    half = (ks[1] - ks[0]) / 2.0
    a_sd = half / f['w']                          # half-width in sd of the full fit
    g = 2 * norm.pdf(a_sd) * a_sd                 # |dP(inside)/d ln sigma|
    return dict(ser=ser, i=i, kind=kind, K1=ks[0], K2=ks[1], e=L['ev'], T=L['T'], tau=tau, c=f['c'], w=f['w'], sig_loo=sig_loo, a1=a1, a2=a2, cost=cost, fees=fees,
                spread=cost - mid_val, size=size, g=g, a_sd=a_sd, risk=cost + fees)


def frame_at(ser, T, h, need=None):
    best = None
    for i in range(N):
        L = LAD[ser][i]
        if L is None or L['T'] != T or not LIVE[ser][i]:
            continue
        if TS[i] <= T - h * 3600 and TS[i] > T - h * 3600 - 0.6 * 3600:
            best = i
    return best


out('=' * 112)
out('3. REAL-QUOTE COST ARITHMETIC OF THE HEDGED PAIR, EVERY FRAME where both ladders of a pair are fitted and all four legs are quotable (size >= 1) (CLOCK; WIDE brackets; both orientations)')
out('friction of a bracket = taker spread cost (ask-cost minus mid value) + fee on a 100-lot; a bracket with half-width a sd earns g = 2 phi(a) a per unit of ln-sd mispricing (max 0.484 at a = 1);')
out('pair edge per unit D = (g_rich + g_cheap)/2 when the ratio mispricing D is split evenly (common premium cancels only if g_A = g_B: the vega-matching ratio g_A/g_B is printed);')
out('breakeven D* = pair friction / ((g_A + g_B)/2).  capacity = min top-of-book size over the four legs, contracts.')
COST = {}
for nm, A, B in PAIRS:
    cells = []
    for r in PROWS[nm]:
        i = r['i']
        for orient in ('A_rich', 'B_rich'):
            ka, kb = ('short', 'long') if orient == 'A_rich' else ('long', 'short')
            ba, bb = bracket(A, i, ka), bracket(B, i, kb)
            if ba is None or bb is None:
                continue
            cells.append(dict(row=r, orient=orient, ba=ba, bb=bb, fric=(ba['spread'] + ba['fees'] + bb['spread'] + bb['fees']), gm=(ba['g'] + bb['g']) / 2.0,
                              cap=min(ba['size'], bb['size']), tauA=ba['tau']))
    COST[nm] = cells
    # one record per frame: friction is orientation-dependent, report both
    out('')
    for orient in ('A_rich', 'B_rich'):
        cc = [c for c in cells if c['orient'] == orient]
        if not cc:
            out('%-12s %-7s : no frame with all four legs quotable' % (nm, orient))
            continue
        fr = np.array([c['fric'] for c in cc])
        sp = np.array([c['ba']['spread'] + c['bb']['spread'] for c in cc])
        fe = np.array([c['ba']['fees'] + c['bb']['fees'] for c in cc])
        gm = np.array([c['gm'] for c in cc])
        dstar = fr / gm
        cap = np.array([c['cap'] for c in cc])
        gr = np.array([c['ba']['g'] / c['bb']['g'] for c in cc])
        out('%-12s %-7s : frames %3d | friction per pair-set median %.1fc (spread %.1fc + fees %.1fc; range %.1f-%.1fc) | g mean %.3f, g_A/g_B median %.2f | breakeven D* median %.3f (p10 %.3f, p90 %.3f) | frames with D* < %.2f: %d | capacity min-leg median %.0f (p10 %.0f, min %.0f) contracts' % (
            nm, orient, len(cc), 100 * float(np.median(fr)), 100 * float(np.median(sp)), 100 * float(np.median(fe)), 100 * fr.min(), 100 * fr.max(), gm.mean(), float(np.median(gr)),
            float(np.median(dstar)), float(np.percentile(dstar, 10)), float(np.percentile(dstar, 90)), THETA, int((dstar < THETA).sum()), float(np.median(cap)), float(np.percentile(cap, 10)), cap.min()))
        # the frames where the sign of D matches the orientation and |D| > theta: how many, and net expected edge at the measured D
        sg = [c for c in cc if (c['row']['D'] > THETA if orient == 'A_rich' else c['row']['D'] < -THETA)]
        if sg:
            exp_edge = np.array([c['gm'] * abs(c['row']['D']) - c['fric'] for c in sg])
            out('             signal frames (D has the orientation sign and |D| > %.2f): %d | model edge = g*|D| - friction: median %+.1fc, share > 0: %.2f | |D| median %.3f' % (
                THETA, len(sg), 100 * float(np.median(exp_edge)), float(np.mean(exp_edge > 0)), float(np.median([abs(c['row']['D']) for c in sg]))))
        else:
            out('             signal frames: none')

# ---- 3b. model edge by anchor and cluster; the mark of the pair at the next frames (mid and bid)
def mid_of(ser, j, K1, K2):
    L = LAD[ser][j]
    if L is None:
        return None
    byK = {r['K']: r for r in L['rungs']}
    if K1 not in byK or K2 not in byK:
        return None
    r1, r2 = byK[K1], byK[K2]
    if any(x is None for x in (r1['yb'], r1['ya'], r2['yb'], r2['ya'])):
        return None
    return r1, r2, L['ev']


def bracket_mark(ser, j, K1, K2, kind, ev):
    """value above the floor (short) or the long-vol bracket value, at MID and EXIT AT THE BID (sell the legs), with exit fees; None if not quotable at j"""
    m = mid_of(ser, j, K1, K2)
    if m is None or m[2] != ev:
        return None
    r1, r2, _ = m
    mid1, mid2 = (r1['yb'] + r1['ya']) / 2, (r2['yb'] + r2['ya']) / 2
    if kind == 'short':           # long YES@K1, long NO@K2: sell YES@K1 at yb1, sell NO@K2 at nb2 = 1 - ya2
        mid_val = mid1 - mid2
        ex = (r1['yb'] + (1 - r2['ya']) - 1.0)
        fee = fee_lot(r1['yb'], r1['mult']) + fee_lot(1 - r2['ya'], r1['mult'])
        sz = min(r1['ybs'], 1e9)
    else:                         # long NO@K1, long YES@K2: sell NO@K1 at 1 - ya1, sell YES@K2 at yb2
        mid_val = 1 - (mid1 - mid2)
        ex = ((1 - r1['ya']) + r2['yb'])
        fee = fee_lot(1 - r1['ya'], r1['mult']) + fee_lot(r2['yb'], r1['mult'])
    return mid_val, ex - fee


out('')
out('MODEL EDGE g*|D| - friction on the frames where the orientation matches sign(D), by anchor; and the pair\'s MARK at the next frames (same strikes held, no new quote chosen):')
out('mark P&L per pair-set = [value change of the rich-side short-vol bracket at mid] - [value change of the cheap-side long-vol bracket]... both as held positions; "net of entry" subtracts the entry friction;')
out('"exit at bid" values the position at what the legs would sell for (bid, minus exit fees) instead of mid.  Signal = |D| > %.2f (all-hours anchor, full fit).' % THETA)
MARK = {}
for nm, A, B in PAIRS:
    for anc in ('all-hours', 'same-window'):
        cc = []
        for c in COST[nm]:
            r = c['row']
            D = r['D'] if anc == 'all-hours' else r['Dsw']
            if D != D:
                continue
            if (c['orient'] == 'A_rich') == (D > 0):
                cc.append((c, D))
        if not cc:
            continue
        pos = [(c, D) for c, D in cc if c['gm'] * abs(D) - c['fric'] > 0]
        clus = sorted(set(c['row']['evp'] for c, _ in pos))
        out('%-12s %-11s anchor: frames with matching orientation %3d | model edge > 0 in %3d frames (%s pair-events) | median model edge over all %+.1fc, over the positive ones %s' % (
            nm, anc, len(cc), len(pos), len(clus), 100 * float(np.median([c['gm'] * abs(D) - c['fric'] for c, D in cc])),
            ('%+.1fc' % (100 * float(np.median([c['gm'] * abs(D) - c['fric'] for c, D in pos])))) if pos else 'n/a'))
    sg = [c for c in COST[nm] if (c['orient'] == 'A_rich') == (c['row']['D'] > 0) and abs(c['row']['D']) > THETA]
    for lag_h, lab in ((0.5, '30m'), (1.0, '1h'), (2.0, '2h')):
        vals_mid, vals_bid = [], []
        for c in sg:
            r = c['row']
            j = None
            for k in range(r['i'] + 1, N):
                if abs(TS[k] - r['t'] - lag_h * 3600) <= 15 * 60:
                    j = k
                    break
            if j is None or not (LIVE[A][j] and LIVE[B][j]):
                continue
            ba, bb = c['ba'], c['bb']
            ma = bracket_mark(A, j, ba['K1'], ba['K2'], ba['kind'], ba['e'])
            mb = bracket_mark(B, j, bb['K1'], bb['K2'], bb['kind'], bb['e'])
            if ma is None or mb is None:
                continue
            # entry mid values: cost - spread
            ea_mid = ba['cost'] - ba['spread']
            eb_mid = bb['cost'] - bb['spread']
            d_mid = (ma[0] - ea_mid) + (mb[0] - eb_mid)
            entry_fric = ba['spread'] + ba['fees'] + bb['spread'] + bb['fees']
            vals_mid.append((r['evp'], d_mid - entry_fric))
            vals_bid.append((r['evp'], (ma[1] - ba['cost'] - ba['fees']) + (mb[1] - bb['cost'] - bb['fees'])))
        MARK[(nm, lab)] = (vals_mid, vals_bid)
        if vals_mid:
            cl = {}
            for evp, v in vals_mid:
                cl.setdefault(evp, []).append(v)
            cb = {}
            for evp, v in vals_bid:
                cb.setdefault(evp, []).append(v)
            out('%-12s lag %-3s | signal frames marked %2d (%d pair-events) | mark at mid, net of ENTRY friction: mean %+.1fc (cluster means %s) | exit at bid + exit fees: mean %+.1fc (cluster means %s)' % (
                nm, lab, len(vals_mid), len(cl), 100 * mean(v for _, v in vals_mid), ' '.join('%+.1f' % (100 * mean(v)) for v in cl.values()),
                100 * mean(v for _, v in vals_bid), ' '.join('%+.1f' % (100 * mean(v)) for v in cb.values())))

# ---- 3c. does the ratio remove the common premium?  sd of ln(sigma/V7) per ladder vs sd of D, per pair-event
out('')
out('DOES THE RATIO CANCEL THE COMMON PREMIUM?  per pair-event: sd of ln(sigma_imp/V7) of each ladder (frame to frame), their correlation, and sd of D = difference (all-hours anchor)')
for nm, A, B in PAIRS:
    for evp in sorted(set(r['evp'] for r in PROWS[nm])):
        rr = [r for r in PROWS[nm] if r['evp'] == evp]
        if len(rr) < 6:
            continue
        la = np.array([math.log(r['a']['sig'] / r['a']['v7']) for r in rr])
        lb = np.array([math.log(r['b']['sig'] / r['b']['v7']) for r in rr])
        out('  %-12s %s: frames %2d | sd ln SIG_%s %.3f, sd ln SIG_%s %.3f, corr %+.2f | mean ln SIG_%s %+.3f, ln SIG_%s %+.3f | sd D %.3f' % (
            nm, evp[0].split('K:')[1].split('-')[1][:7], len(rr), NAME[A], la.std(ddof=1), NAME[B], lb.std(ddof=1), float(np.corrcoef(la, lb)[0, 1]), NAME[A], la.mean(), NAME[B], lb.mean(), (la - lb).std(ddof=1)))

# ================================================================== 8. decision-frame trades on the settled date (12-21), real outcomes
out('=' * 112)
out('4. DECISION-FRAME PAIR TRADES ON THE ONE SETTLED DATE (12-21), real quotes, real outcomes.  Pre-declared: signal |D_LOO| > %.2f; CLOCK frame = latest frame <= settle(A) - h, h in %s;' % (THETA, [int(h) for h in HORIZ]))
out('MATCHED = each ladder at its own settle - h.  D_LOO uses the leave-one-out sigma of each ladder (its own two leg rungs dropped) over the all-hours anchor.  net = pair payoff - costs - fees, per 1 contract of each ladder.')
TR = []
for nm, A, B in PAIRS:
    eA = [e for e, v in EVENTS.items() if v['series'] == A and e in INTERVAL]
    eB = [e for e, v in EVENTS.items() if v['series'] == B and e in INTERVAL]
    for ea in eA:
        for eb in eB:
            if abs(EVENTS[ea]['settle'] - EVENTS[eb]['settle']) > 4 * 3600:
                continue
            for mode in ('CLOCK', 'MATCHED'):
                for h in HORIZ:
                    iA = frame_at(A, EVENTS[ea]['settle'], h)
                    iB = iA if mode == 'CLOCK' else frame_at(B, EVENTS[eb]['settle'], h)
                    if iA is None or iB is None:
                        out('  %-12s %-7s h=%g: no live frame' % (nm, mode, h))
                        continue
                    if LAD[B][iB] is None or LAD[B][iB]['ev'] != eb:
                        out('  %-12s %-7s h=%g: B ladder not at that frame' % (nm, mode, h))
                        continue
                    cands = {}
                    for kA, kB, ori in (('short', 'long', 'A_rich'), ('long', 'short', 'B_rich')):
                        ba, bb = bracket(A, iA, kA), bracket(B, iB, kB)
                        cands[ori] = (ba, bb)
                    # signal from the LOO sigma of each ladder (the legs differ by orientation only in kind; strikes are identical, so LOO sigma is the same): use A_rich's brackets
                    ba0, bb0 = cands['A_rich']
                    if ba0 is None or bb0 is None:
                        ba0, bb0 = cands['B_rich']
                    if ba0 is None or bb0 is None:
                        out('  %-12s %-7s h=%g: no WIDE bracket with a LOO fit' % (nm, mode, h))
                        continue
                    pa, pb = SER[A], SER[B]
                    v7a, _ = v_asof(pa, TS[iA])
                    v7b, _ = v_asof(pb, TS[iB])
                    D = math.log((ba0['sig_loo'] / bb0['sig_loo']) / (v7a / v7b))
                    ori = 'A_rich' if D > 0 else 'B_rich'
                    ba, bb = cands[ori]
                    fire = abs(D) > THETA
                    inA = 1 if (yes_outcome(ea, ba0['K1']) == 1 and yes_outcome(ea, ba0['K2']) == 0) else 0
                    inB = 1 if (yes_outcome(eb, bb0['K1']) == 1 and yes_outcome(eb, bb0['K2']) == 0) else 0
                    rec = dict(pair=nm, mode=mode, h=h, D=D, fire=fire, ori=ori, inA=inA, inB=inB, ba=ba, bb=bb, iA=iA, iB=iB)
                    if ba is not None and bb is not None:
                        netA = (inA - ba['cost'] - ba['fees']) if ba['kind'] == 'short' else ((1 - inA) - ba['cost'] - ba['fees'])
                        netB = (inB - bb['cost'] - bb['fees']) if bb['kind'] == 'short' else ((1 - inB) - bb['cost'] - bb['fees'])
                        rec.update(net=netA + netB, netA=netA, netB=netB, fric=ba['spread'] + ba['fees'] + bb['spread'] + bb['fees'], cap=min(ba['size'], bb['size']),
                                   maxloss=ba['risk'] + bb['risk'], worst_leg=max(ba['a1'], ba['a2'], bb['a1'], bb['a2']))
                    TR.append(rec)
                    out('  %-12s %-7s h=%g | frames A %s B %s | D_LOO %+.3f %s | %s: A K %.6g-%.6g (%s, in=%d) B K %.6g-%.6g (%s, in=%d) | %s' % (
                        nm, mode, h, iso(TS[iA]), iso(TS[iB]), D, 'FIRES' if fire else 'no signal', ori, ba0['K1'], ba0['K2'], (ba or ba0)['kind'], inA, bb0['K1'], bb0['K2'], (bb or bb0)['kind'], inB,
                        ('net %+.1fc (A %+.1fc, B %+.1fc), friction %.1fc, capacity %.0f, max loss %.2f, worst naked leg %.2f' % (100 * rec['net'], 100 * rec['netA'], 100 * rec['netB'], 100 * rec['fric'], rec['cap'], rec['maxloss'], rec['worst_leg'])) if 'net' in rec else 'legs not quotable'))
fired = [t for t in TR if t['fire'] and 'net' in t]
out('')
out('pair-decisions evaluated %d (%d fire the pre-declared signal and are quotable); the %d settled pair-dates are ONE calendar date' % (len(TR), len(fired), len(set((t['pair']) for t in TR))))
for mode in ('CLOCK', 'MATCHED'):
    ff = [t for t in fired if t['mode'] == mode]
    if ff:
        out('  %-7s fired %d | mean net %+.1fc per pair-set | wins %d | mean friction %.1fc | min capacity %.0f contracts | mean |D| %.3f' % (mode, len(ff), 100 * mean(t['net'] for t in ff),
            sum(1 for t in ff if t['net'] > 0), 100 * mean(t['fric'] for t in ff), min(t['cap'] for t in ff), mean(abs(t['D']) for t in ff)))
    else:
        out('  %-7s fired 0' % mode)
allq = [t for t in TR if 'net' in t]
out('  CONTROL (every quotable pair-decision, signal ignored, orientation by sign of D): mean net %+.1fc, n %d' % (100 * mean(t['net'] for t in allq), len(allq)))

# ================================================================== 9. settle-basis scenario
out('=' * 112)
out('5. SETTLE-BASIS SCENARIO (ARITHMETIC ON CONSTANTS FROM research/notes/settlement-spec-2026-12-22.md section 2.2, NOT A MEASUREMENT OF THE LADDERS)')
out('The ladders settle on Pyth Brent 24/7 index (22:00Z), the ICE WTI daily settle of a named month (19:30Z, unverified), gold/silver/copper Pyth feeds; the anchor is the PERP vol.')
out('Constants (sd of the daily settle-minus-perp basis, "sd_true_est", price units): Brent 0.48, WTI 0.39, silver 0.17, gold and copper 0 (intervals too coarse to resolve).')
BASIS = {'KXBRENTD': 0.48, 'KXWTI': 0.39, 'KXSILVERD': 0.17, 'KXGOLDD': 0.0, 'KXCOPPERD': 0.0}
out('If the basis changes accumulate with the square root of clock time (sd_b x sqrt(h/24)), the share of the settle variance that is basis and the implied-ratio distortion at the decision frames are:')
out('%-6s %-5s | %-9s %-9s %-9s | %-10s' % ('ladder', 'h', 'price sd', 'basis sd', 'sigma x', 'ratio effect (A over B), added in ln'))
for nm, A, B in PAIRS:
    for h in (8.0, 4.0, 2.0):
        res = []
        for ser in (A, B):
            fr = [v for (s_, i), v in FIT.items() if s_ == ser and abs(v['tau'] - h) < 0.6 and v['ev'] in INTERVAL]
            if not fr:
                res.append(None)
                continue
            S = mean(v['c'] for v in fr)
            pv = mean(v['sig'] for v in fr)          # implied sigma (ann per hour): w = S*sig*sqrt(h/8760)
            wsd = S * pv * math.sqrt(h / HRS)
            bsd = BASIS[ser] * math.sqrt(h / 24.0)
            share = min(bsd * bsd / (wsd * wsd), 0.999)
            res.append((wsd, bsd, math.sqrt(1.0 / (1.0 - share))))
        if res[0] and res[1]:
            out('%-12s h=%g | %s: price-sd-equivalent %.3f basis %.3f -> implied sigma x%.3f | %s: %.3f %.3f -> x%.3f | ln ratio distortion (A/B) %+.3f' % (
                nm, h, NAME[A], res[0][0], res[0][1], res[0][2], NAME[B], res[1][0], res[1][1], res[1][2], math.log(res[0][2] / res[1][2])))
out('(the multiplier is sqrt(1/(1-share)) = how much the ladder-implied sd would exceed the sd of the perp-like price component if the whole basis variance were in the ladder.')
out(' It is an UPPER-BOUND scenario: a ladder trader who watches the settle index in real time faces less basis uncertainty than an observer of the perp.)')
