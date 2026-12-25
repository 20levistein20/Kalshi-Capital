"""P8 hourly lead-lag: do the daily commodity ladders LAG the Kalshi perps?  (read-only research, 2026-12-25)

Pre-registered question: does the perp's return in hour h predict the change of the ladder's implied centre in hour h+1
beyond what the ladder already moved in hour h (L_h) and beyond the gap g_h of the centre to the perp?

Reads only (all read-only): engine.panel (history_frames, frames), data/cache/perp_candles.json, data/meta/perp_bars.json.
No network, no writes to data/, engine/, fund/, config/, scripts/, tests/.  Stdout is the note's only source of numbers.
Run:  python3 research/notes/p8-hist-leadlag-2026-12-25.py > research/notes/p8-hist-leadlag-2026-12-25.out.txt
(about a minute, deterministic; no random numbers).

DATA AND DEFINITIONS (every choice is fixed here, none was tuned on the outcome; all are echoed in the output)
  Ladders   daily series KXGOLDD KXSILVERD KXCOPPERD KXWTI KXBRENTD KXNATGASD, 'greater' rungs only, one event = one close.
            Two sources, stated in every table where they matter:
              HIST  engine.panel.history_frames: hourly frames at :00Z, yb/ya = CLOSING best bid/ask of that hour (one quote
                    an hour, no sizes), only for rungs that traded in the hour.  Used from the first perp candle (2026-11-25
                    01:00Z) to the end of the history (2026-12-19 04:00Z).
              REC   engine.panel.frames: recorded ~30-minute frames from 2026-12-19 23:36Z.  Hourly snapshots are every second
                    frame (a snapshot is the first frame >= 3300 s after the previous snapshot, ~61 min apart; a pair is
                    'consecutive' if <= 4500 s apart).  The perp quote used is the one recorded in the SAME frame.
  Centre    c_k = least-squares normal-CDF fit of rung mids: mid_i ~ Phi((c - K_i)/s), rungs with two-sided quotes,
            spread <= 0.05 (fixed QC, not in the pre-registration), 0.03 < mid < 0.97, >= 4 such rungs, else skip.
            Fit rejected (counted) if s sits on a bound or c is outside [Kmin - span, Kmax + span] or rms > 0.08 (fixed QC).
  Perp      level S = perp price / cs (cs: gold .001, silver .1, copper 1, WTI .01, Brent .01, HH gas .1) so it is in the
            ladder's units.  HIST hours: the candle CLOSE at the hour end (candle ts = period end, verified in
            engine/perptape.py).  Candles carry no mid and no ref, so in HIST hours the variants 'ref' and 'mid' are the same
            number.  REC snapshots: perp ref or mid=(bid+ask)/2 from the same frame.  P_k = simple return of S between
            consecutive snapshots.
  Closed or stale perp (excluded: P_k needs a fresh perp at k-1 and k, g_k at k):
            (1) HIST: no candle for the hour, candle volume 0, or high == low;  REC: frame perp 'open' == 0;
            (2) every source: the hour (HIST) or the instant (REC) overlaps the underlying's closure: weekend Fri 22:00Z to
                Sun 23:00Z, or the daily break 22:00-23:00Z (the gold/silver/copper perps keep printing candles in those
                windows while the underlying is shut and silver's ref freezes, research/notes/p8-leadlag-2026-12-22.md);
            (3) REC only, per variant: the variant's value is identical to the previous recorded frame's, or the spread is
                > 8x the median of the last 96 usable earlier spreads (same rule as engine/perptape.bar_flags).
  Variables (all in bp, simple returns):  L_k = (c_k - c_{k-1})/c_{k-1};  P_k = S_k/S_{k-1} - 1;  g_k = (S_k - c_k)/c_k;
            gt_k = g_k - mean of g over the TRAIN snapshots of that underlying and variant (train mean only).
  Regression  y = const + b_P P_k + b_g gt_k + b_L L_k, y = L_{k+1} (1h) or (c_{k+2} - c_k)/c_k (2h), OLS per underlying,
            SE clustered by UTC day of snapshot k (CR1).  Train = events closing before 2026-12-01 00:00Z, test = on/after.
            'oosR2' = 1 - SSE/SST of the test sample using the TRAIN coefficients and the train mean of y.
  Economics  signal hours: |gt_k| > 2 x median |gt| over TRAIN snapshots (per underlying and variant).
            toward move = sign(gt_k) * (c_{k+j} - c_k)/c_k, j = 1 or 2 snapshots, bp.
            Cost of one round trip on the ladder, in bp of the centre: rung with mid nearest 0.5 among the fitted rungs,
            half-spread hs = (ya-yb)/2, fee = 0.07 p (1-p) (unrounded, spec formula, no per-order ceiling), round trip
            = 2 x (hs + fee) dollars per contract (half-spread and fee on both legs).  Price change of that rung per bp of
            centre move = density at the centre = phi(0)/s * c * 1e-4 dollars (phi(0) = 0.39894, s the fitted scale in the
            underlying's units, c the centre), so cost_bp = 2 (hs + fee) / (0.39894 / s * c * 1e-4), per signal hour, averaged.
"""
import math
import sys
import time
import calendar
import json
import os
import collections

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, R)
from engine import panel  # noqa: E402  (read-only, no network)

DATA = os.path.join(R, 'data')
UND = [  # name, ladder series, perp ticker, cs
    ('gold', 'KXGOLDD', 'KXGOLDPERP', 0.001),
    ('silver', 'KXSILVERD', 'KXSILVERPERP', 0.1),
    ('copper', 'KXCOPPERD', 'KXCOPPERPERP', 1.0),
    ('WTI', 'KXWTI', 'KXWTIFUTURE', 0.01),
    ('Brent', 'KXBRENTD', 'KXBRENTFUTURE', 0.01),
    ('natgas', 'KXNATGASD', 'KXHHGASFUTURE', 0.1),
]
BY_SERIES = {s: (n, t, cs) for n, s, t, cs in UND}
TRAIN_END = float(calendar.timegm(time.strptime('2026-12-01', '%Y-%m-%d')))
SPREAD_MAX, MID_LO, MID_HI, MIN_RUNGS, RMS_MAX = 0.05, 0.03, 0.97, 4, 0.08
SNAP_GAP, CONSEC = 3300.0, 4500.0
PHI0 = 1.0 / math.sqrt(2 * math.pi)
FEE = 0.07
FIELDS = ('ref', 'mid')


def out(*a):
    print(*a)
    sys.stdout.flush()


# ------------------------------------------------------------------------------ closure windows
def closed_instant(t):
    """True if the underlying is shut at instant t: weekend Fri 22:00Z..Sun 23:00Z or daily break 22:00..23:00Z."""
    g = time.gmtime(t)
    wd, hh = g.tm_wday, g.tm_hour + g.tm_min / 60.0 + g.tm_sec / 3600.0
    if wd == 4 and hh >= 22:
        return True
    if wd == 5:
        return True
    if wd == 6 and hh < 23:
        return True
    return 22 <= hh < 23


def closed_hour(H):
    """True if the candle hour (H-3600, H] overlaps a closure (sampled every 5 minutes)."""
    return any(closed_instant(H - 3600 + k * 300 + 1) for k in range(12))


# ------------------------------------------------------------------------------ centre fit
def fit_centre(K, m):
    """(c, s, rms) or a reason string.  K strikes, m mids, P(above K) = Phi((c-K)/s)."""
    K, m = np.asarray(K, float), np.asarray(m, float)
    span = K.max() - K.min()
    if span <= 0:
        return 'span'
    lo_c, hi_c = K.min() - span, K.max() + span
    s_lo, s_hi = 1e-4 * span, 20.0 * span
    best = None
    j = int(np.argmin(np.abs(m - 0.5)))
    for c0 in (K[j], float(np.median(K))):                  # 4 starts (identical to a 12-start search on 1508 test fits)
        for s0 in (0.15 * span, 0.5 * span):
            try:
                r = least_squares(lambda p: m - norm.cdf((p[0] - K) / p[1]), [c0, s0],
                                  bounds=([lo_c, s_lo], [hi_c, s_hi]), xtol=1e-10, ftol=1e-10)
            except Exception:
                continue
            if best is None or r.cost < best.cost:
                best = r
    if best is None:
        return 'fail'
    c, s = float(best.x[0]), float(best.x[1])
    rms = math.sqrt(2 * best.cost / len(K))
    if s <= s_lo * 1.01 or s >= s_hi * 0.99 or c <= lo_c + 1e-9 or c >= hi_c - 1e-9:
        return 'bound'
    if rms > RMS_MAX:
        return 'rms'
    return c, s, rms


def ladder_fit(recs):
    """recs: market records of ONE event at one snapshot -> fit dict, or a reason string."""
    K, m, sp = [], [], []
    for r in recs:
        st = r.get('strike') or {}
        if st.get('type') not in ('greater', 'greater_or_equal') or st.get('floor') is None:
            continue
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None or ya is None or ya < yb or ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = 0.5 * (yb + ya)
        if not (MID_LO < mid < MID_HI):
            continue
        K.append(float(st['floor']))
        m.append(mid)
        sp.append(ya - yb)
    if len(K) < MIN_RUNGS:
        return 'few'
    if len(set(K)) < len(K):
        return 'dupK'
    f = fit_centre(K, m)
    if isinstance(f, str):
        return f
    c, s, rms = f
    j = int(np.argmin(np.abs(np.array(m) - 0.5)))
    return {'c': c, 's': s, 'rms': rms, 'n': len(K), 'hs': sp[j] / 2.0, 'p': m[j]}


def isfit(x):
    return isinstance(x, dict)


# ------------------------------------------------------------------------------ perp levels
def load_candles():
    d = json.load(open(os.path.join(DATA, 'cache', 'perp_candles.json')))['candles']
    return {t: {float(r[0]): r for r in d.get(t, []) if r[4] is not None} for _, _, t, _ in UND}


def hist_perp(candles, tk, cs, H):
    """(S, reason): fresh candle close at the hour end H, in ladder units; S None if closed or stale."""
    r = candles[tk].get(H)
    if r is None:
        return None, 'nocandle'
    if not r[5]:
        return None, 'novol'
    if r[2] is not None and r[3] is not None and r[2] == r[3]:
        return None, 'flat'
    if closed_hour(H):
        return None, 'closed'
    return r[4] / cs, 'fresh'


def rec_perp_series(frames):
    """Per frame, per ticker: {'ref': S|None, 'mid': S|None} after the stale rules, in ladder units."""
    res = [dict() for _ in frames]
    for _, _, tk, cs in UND:
        prev = {'ref': None, 'mid': None}
        hist_sp = []
        for i, fr in enumerate(frames):
            q = (fr.get('perps') or {}).get('P:' + tk)
            cur = {'ref': None, 'mid': None}
            if q:
                bid, ask, ref = q.get('bid'), q.get('ask'), q.get('ref')
                vals = {'ref': ref,
                        'mid': 0.5 * (bid + ask) if bid is not None and ask is not None and ask >= bid else None}
                spread = (ask - bid) / vals['mid'] if vals['mid'] else None
                ok = bool(q.get('open')) and not closed_instant(fr['ts'])
                wide = False
                if ok and spread is not None and len(hist_sp) >= 8:
                    rec = sorted(hist_sp[-96:])
                    wide = spread > 8.0 * rec[len(rec) // 2]
                if ok and spread is not None and not wide:
                    hist_sp.append(spread)
                for f in FIELDS:
                    v = vals[f]
                    if ok and not wide and v is not None and v != prev[f]:
                        cur[f] = v / cs
                    if v is not None:
                        prev[f] = v
            res[i][tk] = cur
    return res


# ------------------------------------------------------------------------------ build the snapshot panel
def build():
    """snaps[und][event] = [snapshot dict sorted by time]; snapshot = {t, src, fit|reason, close, S: {ref, mid}}."""
    candles = load_candles()
    first_candle = min(min(r) for r in candles.values() if r)
    snaps = {n: collections.defaultdict(list) for n, *_ in UND}
    cnt = collections.defaultdict(collections.Counter)

    def add(und, ev, close, t, src, recs, S):
        fit = ladder_fit(recs)
        cnt[und]['snap_' + src] += 1
        cnt[und][('fit_' + src) if isfit(fit) else ('nofit_' + src + '_' + str(fit))] += 1
        snaps[und][ev].append({'t': t, 'src': src, 'fit': fit, 'close': close, 'S': S})

    for fr in panel.history_frames(DATA, start=first_candle):          # HIST
        by = collections.defaultdict(list)
        for m in fr['markets']:
            if m.get('series') in BY_SERIES:
                by[m['event']].append(m)
        for ev, recs in by.items():
            und, tk, cs = BY_SERIES[recs[0]['series']]
            close = recs[0]['close']
            if fr['ts'] > close:
                continue
            S, why = hist_perp(candles, tk, cs, fr['ts'])
            cnt[und]['perp_hist_' + why] += 1
            add(und, ev, close, fr['ts'], 'HIST', recs, {'ref': S, 'mid': S})
    frames = list(panel.frames(DATA))                                   # REC
    pp = rec_perp_series(frames)
    last = -1e18
    for i, fr in enumerate(frames):
        if fr['ts'] < last + SNAP_GAP:
            continue
        last = fr['ts']
        by = collections.defaultdict(list)
        for m in fr['markets']:
            if m.get('series') in BY_SERIES:
                by[m['event']].append(m)
        for ev, recs in by.items():
            und, tk, cs = BY_SERIES[recs[0]['series']]
            close = recs[0]['close']
            if fr['ts'] > close:
                continue
            S = pp[i][tk]
            for f in FIELDS:
                cnt[und]['perp_rec_' + ('fresh' if S[f] is not None else 'stale') + '_' + f] += 1
            add(und, ev, close, fr['ts'], 'REC', recs, S)
    for und in snaps:
        for ev in snaps[und]:
            snaps[und][ev].sort(key=lambda x: x['t'])
    return snaps, cnt


# ------------------------------------------------------------------------------ statistics
def day_of(t):
    return int(t // 86400)


def ols_cluster(y, X, days):
    """OLS (intercept in X): (beta, se, t, r2, n, G) with CR1 clustering by day."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    n, k = X.shape
    if n <= k + 1:
        return None
    try:
        XtXi = np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        return None
    b = XtXi @ X.T @ y
    e = y - X @ b
    ug = np.unique(days)
    G = len(ug)
    meat = np.zeros((k, k))
    for g in ug:
        sg = X[days == g].T @ e[days == g]
        meat += np.outer(sg, sg)
    adj = (G / (G - 1.0)) * ((n - 1.0) / (n - k)) if G > 1 else float('nan')
    se = np.sqrt(np.maximum(np.diag(adj * XtXi @ meat @ XtXi), 0.0))
    sst = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float((e ** 2).sum()) / sst if sst > 0 else float('nan')
    with np.errstate(divide='ignore', invalid='ignore'):
        t = b / se
    return b, se, t, r2, n, G


def mean_cluster(x, days):
    x, days = np.asarray(x, float), np.asarray(days)
    n = len(x)
    m = x.mean()
    ug = np.unique(days)
    G = len(ug)
    if G < 2:
        return m, float('nan'), n, G
    s = sum((x[days == g] - m).sum() ** 2 for g in ug)
    return m, math.sqrt(G / (G - 1.0) * s) / n, n, G


def fmt(x, d=2):
    return 'nan' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.{d}f}'


def snapshot_table(snaps, und, field):
    """Every snapshot of one underlying with this variant's perp level and links to the neighbouring snapshots of the
    same event (prev, next, next2); linked only if consecutive (HIST exactly 3600 s, REC <= CONSEC s)."""
    out_ = []
    for ev, lst in snaps[und].items():
        def adj(a, b):
            d = b['t'] - a['t']
            if a['src'] == 'HIST' and b['src'] == 'HIST':
                return abs(d - 3600.0) < 1.0
            return a['src'] == 'REC' and b['src'] == 'REC' and 0 < d <= CONSEC
        for i, s in enumerate(lst):
            d = {'ev': ev, 't': s['t'], 'src': s['src'], 'close': s['close'], 'fit': s['fit'], 'S': s['S'][field]}
            p = lst[i - 1] if i > 0 and adj(lst[i - 1], s) else None
            nx = lst[i + 1] if i + 1 < len(lst) and adj(s, lst[i + 1]) else None
            nx2 = lst[i + 2] if nx is not None and i + 2 < len(lst) and adj(lst[i + 1], lst[i + 2]) else None
            d['prev'], d['next'], d['next2'] = p, nx, nx2
            d['Sprev'] = p['S'][field] if p is not None else None
            out_.append(d)
    return out_


def build_obs(tab):
    """Regression rows: fits at k-1, k, k+1, fresh perp at k-1 and k.  Returns bp variables (g raw)."""
    rows = []
    for d in tab:
        p, nx = d['prev'], d['next']
        if p is None or nx is None or d['S'] is None or d['Sprev'] is None:
            continue
        if not (isfit(d['fit']) and isfit(p['fit']) and isfit(nx['fit'])):
            continue
        c0, c1, c2 = p['fit']['c'], d['fit']['c'], nx['fit']['c']
        n2 = d['next2']
        rows.append({'t': d['t'], 'day': day_of(d['t']), 'close': d['close'], 'src': d['src'],
                     'y1': (c2 / c1 - 1) * 1e4, 'P': (d['S'] / d['Sprev'] - 1) * 1e4, 'L': (c1 / c0 - 1) * 1e4,
                     'g': (d['S'] / c1 - 1) * 1e4,
                     'y2': (n2['fit']['c'] / c1 - 1) * 1e4 if n2 is not None and isfit(n2['fit']) else None})
    return rows


def run():
    out('P8 hourly lead-lag: do the daily ladders lag the perps?')
    out('train = events closing before 2026-12-01 00:00Z; test = on/after; centre = normal-CDF fit; units bp unless noted')
    snaps, cnt = build()

    out('\n=== 0. SAMPLE COUNTS (snapshot = event x hour with ladder quotes; fit = usable centre; perp reasons count event-hours)')
    for n, _, _, _ in UND:
        c = cnt[n]
        out(f'{n:7s} snapshots HIST {c["snap_HIST"]:5d} REC {c["snap_REC"]:4d} | fits HIST {c["fit_HIST"]:4d} REC {c["fit_REC"]:4d} | no-fit: ' +
            ', '.join(f'{k[6:]}={v}' for k, v in sorted(c.items()) if k.startswith('nofit_')))
        out('        perp HIST: ' + ', '.join(f'{k[10:]}={v}' for k, v in sorted(c.items()) if k.startswith('perp_hist_')) +
            ' | REC: ' + ', '.join(f'{k[9:]}={v}' for k, v in sorted(c.items()) if k.startswith('perp_rec_')))

    out('\n=== 0b. candle close vs recorded 30-min bar [ts, mid, ref, spread, open] at identical timestamps, open bars outside closures, bp')
    cand = load_candles()
    bars = json.load(open(os.path.join(DATA, 'meta', 'perp_bars.json')))
    for n, _, tk, _ in UND:
        pairs = [(cand[tk][r[0]][4], r[1], r[2]) for r in bars.get(tk, [])
                 if r[0] in cand[tk] and len(r) > 4 and r[4] and not closed_hour(r[0])]
        if pairs:
            a = np.array(pairs)
            dm, dr = (a[:, 0] / a[:, 1] - 1) * 1e4, (a[:, 0] / a[:, 2] - 1) * 1e4
            out(f'{n:7s} n={len(a):3d} close-mid mean {dm.mean():7.2f} sd {dm.std():6.2f} | close-ref mean {dr.mean():7.2f} sd {dr.std():6.2f}')

    results = {}
    for field in FIELDS:
        for n, _, _, _ in UND:
            tab = snapshot_table(snaps, n, field)
            gtr = [(d['S'] / d['fit']['c'] - 1) * 1e4 for d in tab
                   if isfit(d['fit']) and d['S'] is not None and d['close'] < TRAIN_END]
            gmean = float(np.mean(gtr)) if gtr else float('nan')
            thr = 2.0 * float(np.median(np.abs(np.array(gtr) - gmean))) if gtr else float('nan')
            obs = build_obs(tab)
            for r in obs:
                r['gt'] = r['g'] - gmean
            results[(field, n)] = {'tab': tab, 'obs': obs, 'gmean': gmean, 'thr': thr, 'ngtr': len(gtr)}

    # ---------------------------------------------------------------- 1. regressions
    out('\n=== 1. REGRESSIONS  y = const + b_P P_k + b_g gt_k + b_L L_k  (bp; SE clustered by UTC day, CR1; G = number of days)')
    out('    1h: y = L_{k+1};  2h: y = (c_{k+2}-c_k)/c_k.   P_k perp return in the hour, gt_k centre-to-perp gap minus its train mean, L_k ladder return in the hour')
    out('    b_P > 0 with t > 2 would mean the ladder LAGS the perp.  (HIST hours have ref == mid: the two variants differ only on REC snapshots)')
    coefs = {}
    for field in FIELDS:
        for hz in ('1h', '2h'):
            out(f'\n--- perp field = {field}, forward horizon = {hz}')
            out(f'{"und":7s} {"split":5s} {"n":>4s} {"G":>2s} | {"b_P":>6s} {"t":>5s} | {"b_g":>6s} {"t":>5s} | {"b_L":>6s} {"t":>5s} | {"const":>6s} {"R2":>5s} {"oosR2":>6s} | sd(y) sd(P)')
            for n, _, _, _ in UND:
                for split in ('train', 'test'):
                    key = 'y1' if hz == '1h' else 'y2'
                    obs = [r for r in results[(field, n)]['obs']
                           if (r['close'] < TRAIN_END) == (split == 'train') and r[key] is not None]
                    if len(obs) < 8:
                        out(f'{n:7s} {split:5s} {len(obs):4d}  too few')
                        continue
                    y = np.array([r[key] for r in obs])
                    X = np.array([[1, r['P'], r['gt'], r['L']] for r in obs])
                    f = ols_cluster(y, X, np.array([r['day'] for r in obs]))
                    if f is None:
                        out(f'{n:7s} {split:5s} {len(obs):4d}  singular')
                        continue
                    b, se, t, r2, nn, G = f
                    coefs[(field, hz, n, split)] = (b, y)
                    oos = ''
                    if split == 'test' and (field, hz, n, 'train') in coefs:
                        bt, ytr = coefs[(field, hz, n, 'train')]
                        oos = fmt(1 - float(((y - X @ bt) ** 2).sum()) / float(((y - ytr.mean()) ** 2).sum()), 3)
                    out(f'{n:7s} {split:5s} {nn:4d} {G:2d} | {b[1]:6.3f} {fmt(t[1],1):>5s} | {b[2]:6.3f} {fmt(t[2],1):>5s} | {b[3]:6.3f} {fmt(t[3],1):>5s} | '
                        f'{b[0]:6.2f} {r2:5.3f} {oos:>6s} | {y.std():5.1f} {X[:,1].std():5.1f}')
    out('\n(train covers UTC days 2026-11-25..2026-11-30 only, so train clustered t-stats rest on about 6 clusters)')

    out('\n=== 1b. DIAGNOSTICS on the regression rows (field = ref): noise in the fitted centre, and what b_P would be worth')
    out('    corr(L_k, L_{k+1}) < 0 and cov(L_k, L_{k+1}) = -var(noise) if the centre carries iid fit noise; b_g near +1 is what pure fit noise produces too')
    out(f'{"und":7s} {"split":5s} {"n":>4s} | corr(L_k,L_k+1) | implied noise sd bp | sd(g) bp | sd(L) bp | b_P*2sd(P) (bp, test 1h) vs median round-trip cost bp')
    for n, _, _, _ in UND:
        for split in ('train', 'test'):
            obs = [r for r in results[('ref', n)]['obs'] if (r['close'] < TRAIN_END) == (split == 'train')]
            if len(obs) < 8:
                continue
            L = np.array([r['L'] for r in obs])
            y = np.array([r['y1'] for r in obs])
            cv = float(np.cov(L, y)[0, 1])
            extra = ''
            if split == 'test' and ('ref', '1h', n, 'test') in coefs:
                bP = coefs[('ref', '1h', n, 'test')][0][1]
                cs_ = []
                for lst in snaps[n].values():
                    for x in lst:
                        f = x['fit']
                        if isfit(f):
                            cs_.append(2.0 * (f['hs'] + FEE * f['p'] * (1 - f['p'])) / (PHI0 / f['s'] * f['c'] * 1e-4))
                extra = f'{bP * 2 * np.std([r["P"] for r in obs]):6.1f} vs {np.median(cs_):5.1f}'
            out(f'{n:7s} {split:5s} {len(obs):4d} | {np.corrcoef(L, y)[0,1]:15.3f} | {math.sqrt(max(0.0, -cv)):18.1f} | '
                f'{np.std([r["g"] for r in obs]):8.1f} | {L.std():8.1f} | {extra}')

    out('\n=== 1c. TEST sample split by ladder source (field = ref, 1h, same regression): HIST = candle closes, REC = recorded frames with the perp quote of the same frame')
    out('    (a result on HIST candles is a lead to confirm on REC frames; REC here is only 2026-12-19 23:36Z to 2026-12-25 20:17Z)')
    out(f'{"und":7s} {"src":4s} {"n":>4s} {"G":>2s} | {"b_P":>6s} {"t":>5s} | {"b_g":>6s} {"t":>5s} | {"b_L":>6s} {"t":>5s} | R2')
    for n, _, _, _ in UND:
        for src in ('HIST', 'REC'):
            obs = [r for r in results[('ref', n)]['obs'] if r['close'] >= TRAIN_END and r['src'] == src]
            if len(obs) < 15:
                out(f'{n:7s} {src:4s} {len(obs):4d}  too few')
                continue
            f = ols_cluster([r['y1'] for r in obs], [[1, r['P'], r['gt'], r['L']] for r in obs], np.array([r['day'] for r in obs]))
            if f is None:
                continue
            b, se, t, r2, nn, G = f
            out(f'{n:7s} {src:4s} {nn:4d} {G:2d} | {b[1]:6.3f} {fmt(t[1],1):>5s} | {b[2]:6.3f} {fmt(t[2],1):>5s} | {b[3]:6.3f} {fmt(t[3],1):>5s} | {r2:5.3f}')

    # ---------------------------------------------------------------- 2. economics
    out('\n=== 2. ECONOMICS  hours where |gt_k| > 2 x TRAIN median |gt|  (gt = g minus its own train mean, per underlying and variant)')
    out('    toward = sign(gt_k) * (c_{k+j} - c_k)/c_k in bp (j = 1 or 2 snapshots ~ hours); cost = round trip on the rung with mid nearest 0.5: 2*(half-spread + 0.07 p(1-p)),')
    out('    converted to bp of the centre by the density at the centre, delta = 0.39894/s * c * 1e-4 dollars per bp (s the fitted scale, c the centre, both in underlying units)')
    out('    toward SE is clustered by UTC day; hit% = share of signal hours whose centre moved toward the perp; net = toward - cost (bp); all-hours = same statistic on every hour')
    for field in FIELDS:
        for hz in (1, 2):
            out(f'\n--- perp field = {field}, forward move = {hz}h')
            out(f'{"und":7s} {"split":5s} {"nsig":>4s} {"G":>2s} | {"toward":>7s} {"se":>5s} {"hit%":>5s} | {"cost":>6s} {"medcost":>7s} {"net":>7s} | {"all-hrs toward":>14s} {"n":>4s} | thr   gmean  mean|gt|')
            for n, _, _, _ in UND:
                res = results[(field, n)]
                thr, gmean = res['thr'], res['gmean']
                for split in ('train', 'test'):
                    sig, allh = [], []
                    for d in res['tab']:
                        if (d['close'] < TRAIN_END) != (split == 'train') or not (isfit(d['fit']) and d['S'] is not None):
                            continue
                        nxt = d['next'] if hz == 1 else d['next2']
                        if nxt is None or not isfit(nxt['fit']):
                            continue
                        g = (d['S'] / d['fit']['c'] - 1) * 1e4 - gmean
                        f = d['fit']
                        tw = np.sign(g) * (nxt['fit']['c'] / f['c'] - 1) * 1e4
                        cost = 2.0 * (f['hs'] + FEE * f['p'] * (1 - f['p'])) / (PHI0 / f['s'] * f['c'] * 1e-4)
                        row = (tw, cost, day_of(d['t']), abs(g))
                        allh.append(row)
                        if abs(g) > thr:
                            sig.append(row)
                    if not sig:
                        out(f'{n:7s} {split:5s}    0  none (all-hours n={len(allh)})')
                        continue
                    a = np.array(sig)
                    m, se, nn, G = mean_cluster(a[:, 0], a[:, 2])
                    cost = a[:, 1].mean()
                    out(f'{n:7s} {split:5s} {nn:4d} {G:2d} | {m:7.2f} {fmt(se,1):>5s} {100*np.mean(a[:,0]>0):5.1f} | {cost:6.1f} {np.median(a[:,1]):7.1f} {m-cost:7.1f} | '
                        f'{np.mean([r[0] for r in allh]):14.2f} {len(allh):4d} | {thr:5.1f} {gmean:6.1f} {a[:,3].mean():7.1f}')

    # ---------------------------------------------------------------- 3. cost anatomy
    out('\n=== 3. COST ANATOMY on all fitted snapshots (HIST + REC), one round trip in bp of the centre')
    out(f'{"und":7s} {"n":>5s} | cost bp p25 median p75 | s/c bp (median) | half-spread c (median) | fee c at p=.5 | rungs used (median)')
    for n, _, _, _ in UND:
        costs, sc, hs, nr = [], [], [], []
        for lst in snaps[n].values():
            for x in lst:
                f = x['fit']
                if isfit(f):
                    costs.append(2.0 * (f['hs'] + FEE * f['p'] * (1 - f['p'])) / (PHI0 / f['s'] * f['c'] * 1e-4))
                    sc.append(f['s'] / f['c'] * 1e4)
                    hs.append(f['hs'] * 100)
                    nr.append(f['n'])
        if costs:
            q = np.percentile(costs, [25, 50, 75])
            out(f'{n:7s} {len(costs):5d} | {q[0]:7.1f} {q[1]:7.1f} {q[2]:7.1f} | {np.median(sc):9.1f} | {np.median(hs):6.2f} | {FEE*0.25*100:5.2f} | {np.median(nr):4.0f}')

    # ---------------------------------------------------------------- 4. usable hours
    out('\n=== 4. USABLE HOURS (regression-eligible: fits at k-1, k, k+1 and fresh perp at k-1 and k), by source and split')
    for field in FIELDS:
        out(f'-- field {field}')
        for n, _, _, _ in UND:
            res = results[(field, n)]
            c = collections.Counter((r['src'], 'train' if r['close'] < TRAIN_END else 'test') for r in res['obs'])
            fitted = sum(1 for d in res['tab'] if isfit(d['fit']))
            hours = len({d['t'] for d in res['tab'] if isfit(d['fit'])})
            out(f'{n:7s} regression rows {len(res["obs"]):4d} | ' + ', '.join(f'{k[0]}-{k[1]} {v}' for k, v in sorted(c.items())) +
                f' | days {len(set(r["day"] for r in res["obs"]))} | fitted event-hours {fitted}, distinct clock hours/snapshots with a fit {hours} | train snapshots used for gmean/thr {res["ngtr"]} | gmean {res["gmean"]:.1f} thr {res["thr"]:.1f} bp')

    # ---------------------------------------------------------------- 5. g drift
    out('\n=== 5. g level: train mean vs test mean (bp); a drift means train-mean centring does not carry out of sample')
    for field in FIELDS:
        for n, _, _, _ in UND:
            res = results[(field, n)]
            te = [(d['S'] / d['fit']['c'] - 1) * 1e4 for d in res['tab']
                  if isfit(d['fit']) and d['S'] is not None and d['close'] >= TRAIN_END]
            if te:
                out(f'{field} {n:7s} train mean {res["gmean"]:8.1f} | test mean {np.mean(te):8.1f} sd {np.std(te):6.1f} n {len(te)}')


if __name__ == '__main__':
    run()
