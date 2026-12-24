#!/usr/bin/env python3
"""INTERIM, NON-BINDING MONITORING COPY of ladderfair-108-vrp-2026-12-22.py  (written 2026-12-23 ~18:00Z; desk P1 quant researcher).
It does NOT change the LADDERFAIR-108 rule, thresholds or kill conditions K1-K4 (research/ideas/LADDERFAIR-108.md): sections 0-7 below are the frozen
original logic, byte-for-byte except the four input extensions listed here, and sections 8-10 are NEW read-outs appended after them.
INPUT EXTENSIONS (only these; marked  # INTERIM  in the code):
  (1) ASOF default 2026-12-23 00:00Z (the last hourly candle in data/cache/perp_candles.json) instead of 2026-12-22 04:26Z;
  (2) EXT: the public get_market results of the rungs that bracket each 12-22 settle (fetched 2026-12-23 17:51-17:53Z; table printed in section 0b);
  (3) the 2-min perp tape is the UNION of data/meta/perp_tape.json (rolling 24 h: now starts 12-22 17:48Z), research/notes/ladderfair106_tape_archive.json
      (12-21 04:22Z to 12-22 04:20Z, as ladderfair106_scorecard.py already does) and ladderfair-108-interim-2026-12-23-tape-archive.json (the same union saved on
      2026-12-23 so the 12-22 WTI 19:30Z settle point survives the roll); the union has a hole 12-22 04:20Z to 17:48Z (tape checks skip it);
  (4) the 106-style tape union makes TAPE_OK true again, which the WTI 19:30Z settle point needs (the committed script crashes on today's data/: IndexError at TAPE_OK).
LEGACY TEXT WARNING: the headings of sections 2-7 still say '12-21 only / ONE settle date' (original strings, untouched); their numbers now pool 12-21 AND 12-22.
Read sections 8 (K1-K4 by date), 9 (106 scorecard, crude) and 10 (perp-to-settle gap) for the interim answer.
Run:  python3 -I research/notes/ladderfair-108-interim-2026-12-23.py > research/notes/ladderfair-108-interim-2026-12-23.out.txt

ORIGINAL DOCSTRING FOLLOWS.
LADDERFAIR-108: the ladder volatility risk premium (implied sigma of a daily commodity ladder vs the perp's realised vol
over the REMAINING time to that ladder's settle), and a short-vol / long-vol bracket built from two rungs.

READ-ONLY on data/ (data/snaps, data/meta/{settled,perp_tape}.json, data/cache/perp_candles.json).  No network, no writes, no
credentials, no Kalshi tool.  Deterministic (no randomness at all: every interval is an exact or a closed-form one).
Run:  python3 -I research/notes/ladderfair-108-vrp-2026-12-22.py      (a few seconds; needs numpy and scipy)
Re-test after later settles (pre-registered in LADDERFAIR-108): add  --asof <epoch>  and  --ext TICKER=0|1  for the rungs that bracket each new settle (public get_market
result); the tape is a rolling 24 h window, so the tape cross-checks need the run within a day of each settle (the candle-based numbers do not).
Every number in research/ideas/LADDERFAIR-108.md and research/notes/ladderfair-108-vrp-2026-12-22.md is printed here.

DATA CUT.  ASOF below freezes the data: frames, candles and tape rows with ts > ASOF are ignored, so a later `sync_data.sh`
does not change the output.  (Section 0 prints how many frames/rows were ignored.)  The tape is a rolling 24 h window; if its first
row is later than TAPE_NEED the tape-based checks are skipped and said so.

PRE-DECLARATIONS (fixed here, before any outcome was looked at; none is tuned on outcomes):
  * implied sigma: least-squares normal fit of rung mids  P(YES at K) = Phi((c-K)/w)  (the fit code of research/notes/p8-leadlag-2026-12-22.py,
    copied: anchors = two-sided `greater` rungs, spread <= 5c, mid .03-.97, >= 5 anchors, perp live).  sigma_ann = (w/c)/sqrt(tau/8760),
    tau = hours from the frame to the settle.  w is the sd of the settle in price units, c the ladder's own centre.
  * forward realised sigma: sqrt(sum of squared log returns over (t, T] / (tau/8760)); path = snapshot ref at t, the hourly candle closes
    inside the window, then the settle point (hourly candle at T, or the tape ref at T when T is not on the hour: WTI 19:30Z).
    Second, independent estimate: the 2-min perp tape on a 10-minute grid.  Both annualised per trading hour (x 8760), like V7.
  * ex-ante vol forecast V7: trailing 7 days of consecutive-hour candle closes, ts <= t (the Kalshi-Capital convention, LADDERFAIR-106).
  * settle: KXWTI at 19:30Z of the event date (= close - 4 h; LADDERFAIR-104, NOT verified from the rule text); every other series at its close (22:00Z).
  * a 'ladder-day' = (series, settle date).  All numbers are per ladder-day first; frames within a ladder-day are nested windows ending at the
    same settle and are NOT independent.
  * bracket trade (taker, both legs at the ask, 100-lot fee round-up as engine/fees.py): SHORT-VOL = buy YES at K1 and NO at K2 (K1 < K2): pays
    1 + 1[K1 < S <= K2], costs 1 + (ya1 - yb2): net = 1[K1 < S <= K2] - (ya1 - yb2) - fees, max loss = (ya1 - yb2) + fees.
    LONG-VOL = buy NO at K1 and YES at K2: pays 1[S <= K1 or S > K2], costs na1 + ya2.
    Strikes (fixed rule): WIDE (primary) K1 = highest rung <= c - 1.0 w, K2 = lowest rung >= c + 1.0 w;  NARROW K1 = highest rung <= c < lowest rung K2.
    c and w from the fit LEAVE-ONE-OUT: both leg rungs are removed from the anchors (their mids are the price we pay).
  * trade signal is EX-ANTE: SIG = sigma_imp(LOO) / V7.  Threshold grid {1.0, 1.1, 1.2, 1.3}; PRIMARY 1.20 (needs about 10% of vol to cover
    fees and spread, section 5).  Long-vol side: SIG <= 1/1.20.  Decision frames: the latest frame at or before settle - h, h in {8, 4, 2, 1}.
    An 'oracle' column uses the ex-post ratio (look-ahead; a diagnostic only, never a result).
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
if not os.path.isdir(os.path.join(R, 'data', 'snaps')):
    sys.exit('data/snaps not found under ' + R)
UTC = datetime.timezone.utc
ASOF = 1798070400.0            # INTERIM 12-24: 2026-12-24 00:00:00Z (last hourly candle in the cache; all 12-23 ladders settled before it).  Previous interim: 1797984000.0 (12-23 00:00Z).  INTERIM: 2026-12-23 00:00:00Z (last hourly candle in the cache; the 12-22 ladders are all settled before it).  Original: 1797913601.0
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument('--asof', type=float, default=None, help='re-test: a later data cut (epoch s); the default reproduces the committed .out.txt')
_ap.add_argument('--ext', action='append', default=[], help='re-test: public get_market result TICKER=0|1 for a later settle (K: prefix optional)')
_args = _ap.parse_args()
if _args.asof:
    ASOF = _args.asof
TAPE_NEED = 1797828700.0       # 2026-12-21 04:51:40Z: the tape must reach back to here for the tape checks
HRS = 8760.0
SPREAD_MAX = 0.05
MAXH = 24.0
MINH = 0.5
SERIES = [('KXWTI', 'KXWTIFUTURE'), ('KXBRENTD', 'KXBRENTFUTURE'), ('KXGOLDD', 'KXGOLDPERP'),
          ('KXSILVERD', 'KXSILVERPERP'), ('KXCOPPERD', 'KXCOPPERPERP'), ('KXNATGASD', 'KXHHGASFUTURE')]
SER = [s for s, _ in SERIES]
PERP = dict(SERIES)
NAME = {'KXWTI': 'WTI', 'KXBRENTD': 'Brent', 'KXGOLDD': 'gold', 'KXSILVERD': 'silver', 'KXCOPPERD': 'copper', 'KXNATGASD': 'natgas'}
BUCKETS = [(0.5, 1.5), (1.5, 3.0), (3.0, 6.0), (6.0, 12.0), (12.0, 24.0)]
BNAME = ['0.5-1.5h', '1.5-3h', '3-6h', '6-12h', '12-24h']
THRS = [1.0, 1.1, 1.2, 1.3]
PRIMARY = 1.2
HORIZ = [8.0, 4.0, 2.0, 1.0]
np.set_printoptions(linewidth=200)


def out(*a):
    print(*a)


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee_lot(p, mult=1.0, lot=100):
    """taker fee per contract on a 100-lot: engine/fees.py  round_up_to_cent(mult*0.07*C*P*(1-P)) / C"""
    raw = 0.07 * mult * lot * p * (1.0 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / lot if raw > 0 else 0.0


def mean(x):
    x = list(x)
    return float(np.mean(x)) if x else float('nan')


def fmt(x, nd=3, pct=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return '   n/a'
    return ('%+.' + str(nd) + 'f') % x if pct else ('%.' + str(nd) + 'f') % x


# ================================================================== 0. load and audit
SN_ALL = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
SN = [s for s in SN_ALL if s['ts'] <= ASOF]
N = len(SN)
TS = [s['ts'] for s in SN]
TAPE_ALL = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
for _an in ('ladderfair106_tape_archive.json', 'ladderfair-108-interim-2026-12-23-tape-archive.json'):   # INTERIM: union with the archived slices (as ladderfair106_scorecard.py does)
    _ARCH = os.path.join(R, 'research', 'notes', _an)   # the second file = live tape + 106 archive as of 2026-12-23 17:46Z, saved so the 12-22 settle points survive the 24 h roll
    if os.path.exists(_ARCH):
        for _k, _rows in json.load(open(_ARCH)).items():
            _have = {_r[0] for _r in TAPE_ALL.get(_k, [])}
            TAPE_ALL[_k] = sorted(TAPE_ALL.get(_k, []) + [_r for _r in _rows if _r[0] not in _have])
CAND_ALL = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
SETTLED = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
TAPE = {p: [r for r in TAPE_ALL[p] if r[0] <= ASOF] for _, p in SERIES}
TTS = {p: [r[0] for r in TAPE[p]] for _, p in SERIES}
CAND = {p: sorted(c for c in CAND_ALL[p] if c[0] <= ASOF) for _, p in SERIES}
CTS = {p: [c[0] for c in CAND[p]] for _, p in SERIES}
TAPE_OK = all(TTS[p][0] <= TAPE_NEED for _, p in SERIES)

out('=' * 110)
out('0. DATA AUDIT')
out('frames used %d (%s to %s); ignored after the ASOF cut: %d; all ok=True: %s' % (N, iso(TS[0]), iso(TS[-1]), len(SN_ALL) - N, all(s.get('ok') for s in SN)))
d = np.diff(TS) / 60
out('frame spacing minutes: min %.1f median %.1f max %.1f' % (d.min(), float(np.median(d)), d.max()))
out('hourly candles (ts = END label; close = last trade at ts): ' + '; '.join('%s %d rows %s to %s' % (NAME[s], len(CAND[PERP[s]]), iso(CTS[PERP[s]][0]), iso(CTS[PERP[s]][-1])) for s in SER))
out('perp tape rows: ' + '; '.join('%s %d (%s to %s)' % (NAME[s], len(TAPE[PERP[s]]), iso(TTS[PERP[s]][0]), iso(TTS[PERP[s]][-1])) for s in SER))
out('tape reaches back to %s (needed %s): tape checks %s' % (iso(min(TTS[PERP[s]][0] for s in SER)), iso(TAPE_NEED), 'ON' if TAPE_OK else 'OFF'))
out('settled.json: %d rung results, all dated %s' % (len(SETTLED), sorted(set(k.split('-')[1][:7] for k in SETTLED))))

OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for _, p in SERIES}
REF = {}
for _, p in SERIES:
    REF[p] = [(s['perps']['P:' + p]['ref'], s['perps']['P:' + p]['cs']) if s['perps'].get('P:' + p) and s['perps']['P:' + p].get('ref') else None for s in SN]
LIVE = [OPEN['KXWTIFUTURE'][i] and OPEN['KXBRENTFUTURE'][i] for i in range(N)]
out('venue-live frames (WTI and Brent flags open): %d of %d; first live frame %s' % (sum(LIVE), N, iso(TS[LIVE.index(True)])))

# ladders: nearest-close event per series per frame
EVENTS = {}      # event id -> dict(series, close, settle)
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
evs = sorted(EVENTS.items(), key=lambda kv: (kv[1]['settle'], kv[0]))
out('daily events seen (event, settle UTC): ' + '; '.join('%s %s' % (e.split('K:')[1], iso(v['settle'])) for e, v in evs if v['series'] in SER))
fees_mult = sorted(set(r['mult'] for ser in SER for L in LAD[ser] if L for r in L['rungs']))
out('fee multipliers on these ladders: %s' % fees_mult)


# ================================================================== 1. fits (copied from research/notes/p8-leadlag-2026-12-22.py)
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


def fit_norm(A):
    """least squares of rung mids on Phi((c-K)/w), free c, w (price units)."""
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
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))


def fit_rungs(rungs, skip=(), minA=5):
    A = anchors(rungs, skip)
    if len(A) < minA:
        return None
    f = fit_norm(A)
    if f is None or f['bound'] or not f['ok']:
        return None
    return f


# ================================================================== 2. vol inputs
def v7_asof(p, t, days=7):
    c = [r for r in CAND[p] if t - days * 86400 < r[0] <= t]
    r2 = [math.log(b[4] / a[4]) ** 2 for a, b in zip(c, c[1:]) if abs(b[0] - a[0] - 3600) < 1 and a[4] > 0 and b[4] > 0]
    return (math.sqrt(sum(r2) / len(r2) * HRS) if r2 else float('nan')), len(r2)


def tape_px(p, g, maxage=200.0):
    rows, ts = TAPE[p], TTS[p]
    i = bisect.bisect_right(ts, g) - 1
    if i < 0 or g - ts[i] > maxage:
        return None
    return rows[i][4]


def rv_candle(p, t, ref_t, T):
    """sum of squared log returns over (t,T]: ref at t, hourly closes inside, settle point.  returns (rv, n_returns, ok, max_gap_h)"""
    cts = CTS[p]
    lo = bisect.bisect_right(cts, t)
    hi = bisect.bisect_left(cts, T)
    pts = [(t, ref_t)] + [(CAND[p][k][0], CAND[p][k][4]) for k in range(lo, hi)]
    k = bisect.bisect_left(cts, T)
    if k < len(cts) and abs(cts[k] - T) < 1:
        pT = CAND[p][k][4]
    else:
        pT = tape_px(p, T) if TAPE_OK else None
    if pT is None:
        return None
    pts.append((T, pT))
    r2 = sum(math.log(b[1] / a[1]) ** 2 for a, b in zip(pts, pts[1:]))
    gap = max(b[0] - a[0] for a, b in zip(pts, pts[1:])) / 3600.0
    return r2, len(pts) - 1, gap


def rv_tape(p, t, ref_t, T, step=600.0):
    if not TAPE_OK or TTS[p][0] > t:
        return None
    g = [t + step * k for k in range(1, int((T - t) // step) + 1)]
    if not g or g[-1] < T - 1:
        g.append(T)
    px = [ref_t] + [tape_px(p, x) for x in g]
    if any(v is None for v in px):
        return None
    return sum(math.log(b / a) ** 2 for a, b in zip(px, px[1:])), len(px) - 1


# ================================================================== 3. settled outcomes (intervals from settled.json + public get_market results, read 2026-12-22 by LADDERFAIR-106)
EXT = {   # public Kalshi get_market `result` (1 = yes), copied from research/notes/ladderfair106_scorecard.py EXT; spot-checked in this session where stated in the .md
    'K:KXGOLDD-26DEC2117-T3628': 0, 'K:KXBRENTD-26DEC2117-T88.50': 1, 'K:KXCOPPERD-26DEC2117-T5.50': 0,
    'K:KXSILVERD-26DEC2117-T42': 1, 'K:KXSILVERD-26DEC2117-T42.25': 0, 'K:KXSILVERD-26DEC2117-T42.50': 0,
    'K:KXNATGASD-26DEC2117-T3.050': 1, 'K:KXNATGASD-26DEC2117-T3.100': 1, 'K:KXNATGASD-26DEC2117-T3.125': 1,
    'K:KXNATGASD-26DEC2117-T3.130': 1, 'K:KXNATGASD-26DEC2117-T3.135': 0, 'K:KXNATGASD-26DEC2117-T3.140': 0,
    'K:KXNATGASD-26DEC2117-T3.150': 0,
}
# INTERIM: 12-22 results, public Kalshi get_market (status finalized), fetched 2026-12-23T17:51:48Z-17:52:51Z.  (ticker, result, fetched_at UTC)
EXT_1222 = [
    ('KXWTI-26DEC2218-T83.99', 1, '2026-12-23T17:52:04Z'), ('KXWTI-26DEC2218-T84.49', 0, '2026-12-23T17:51:48Z'),
    ('KXBRENTD-26DEC2217-T91.50', 1, '2026-12-23T17:52:04Z'), ('KXBRENTD-26DEC2217-T92.00', 0, '2026-12-23T17:52:04Z'),
    ('KXGOLDD-26DEC2217-T3590', 1, '2026-12-23T17:52:04Z'), ('KXGOLDD-26DEC2217-T3600', 0, '2026-12-23T17:51:48Z'),
    ('KXSILVERD-26DEC2217-T41.25', 1, '2026-12-23T17:52:04Z'), ('KXSILVERD-26DEC2217-T41.50', 1, '2026-12-23T17:52:04Z'),
    ('KXSILVERD-26DEC2217-T41.75', 0, '2026-12-23T17:52:51Z'),
]
for _tk, _rs, _ft in EXT_1222:
    EXT['K:' + _tk] = _rs
# INTERIM 12-24: 12-23 results, public Kalshi get_market (status finalized).  (a) fetched 2026-12-23T23:09-23:12Z and 12-24 04:19Z by the P8 quant (p8-prereg-settle-2026-12-23.connector-rungs.json,
# boundary rungs re-read by that quant); (b) all rungs below re-read 2026-12-24T08:21:12Z by an independent subagent (status finalized, results identical).
EXT_1223 = [
    ('KXWTI-26DEC2318-T79.99', 1), ('KXWTI-26DEC2318-T80.99', 1), ('KXWTI-26DEC2318-T81.49', 0), ('KXWTI-26DEC2318-T81.99', 0), ('KXWTI-26DEC2318-T82.99', 0),
    ('KXBRENTD-26DEC2317-T87.50', 1), ('KXBRENTD-26DEC2317-T88', 1), ('KXBRENTD-26DEC2317-T88.50', 0), ('KXBRENTD-26DEC2317-T90.50', 0),
    ('KXGOLDD-26DEC2317-T3559', 1), ('KXGOLDD-26DEC2317-T3589', 1), ('KXGOLDD-26DEC2317-T3619', 1), ('KXGOLDD-26DEC2317-T3629', 0),
    ('KXSILVERD-26DEC2317-T40.25', 1), ('KXSILVERD-26DEC2317-T41.75', 1), ('KXSILVERD-26DEC2317-T42', 1), ('KXSILVERD-26DEC2317-T42.25', 0),
    ('KXCOPPERD-26DEC2317-T5.50', 1), ('KXCOPPERD-26DEC2317-T5.52', 0), ('KXNATGASD-26DEC2317-T3.175', 1), ('KXNATGASD-26DEC2317-T3.180', 0),
]
for _tk, _rs in EXT_1223:
    EXT['K:' + _tk] = _rs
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
    for i, (ee, K) in RUNG_K.items():
        if ee == e:
            assert K <= lo or K >= hi, ('rung inside the settle interval', i)
    INTERVAL[e] = (lo, hi)
out('settled intervals S* in (lo, hi]: ' + '; '.join('%s (%s, %s]' % (e.split('K:')[1], lo, hi) for e, (lo, hi) in sorted(INTERVAL.items())))
SETTLED_EV = set(INTERVAL)
out('0b. INTERIM: public get_market results fetched for the 12-22 settles (all status finalized; connector fetch times UTC) + ledger rung results already in settled.json for the same events')
for _tk, _rs, _ft in EXT_1222:
    out('   %-28s result=%-3s fetched %s' % (_tk, 'yes' if _rs else 'no', _ft))
out('   (two other fetches returned HTTP 404 because of a wrong ticker spelling, no data: KXBRENTD-26DEC2217-T92, KXSILVERD-26DEC2217-T41.5; not used)')
_led = sorted(k for k in SETTLED if '26DEC22' in k and any(s_ in k for s_ in ('KXWTI-', 'KXBRENTD-', 'KXGOLDD-', 'KXSILVERD-')))
out('   ledger settled.json 12-22 crude/metal rungs (engine-written, read only): ' + ', '.join('%s=%d' % (k.split('K:')[1], int(SETTLED[k][0])) for k in _led))


def yes_outcome(e, K):
    lo, hi = INTERVAL[e]
    return 1 if K <= lo else 0


# ================================================================== 4. per-frame table
ROWS = []      # one per (series, frame) with a fit
for ser in SER:
    p = PERP[ser]
    for i in range(N):
        L = LAD[ser][i]
        if L is None or not LIVE[i] or REF[p][i] is None:
            continue
        tau = (L['T'] - TS[i]) / 3600.0
        if not (MINH <= tau <= MAXH):
            continue
        f = fit_rungs(L['rungs'])
        if f is None:
            continue
        ref, cs = REF[p][i]
        v7, n7 = v7_asof(p, TS[i])
        sig = (f['w'] / f['c']) / math.sqrt(tau / HRS)
        row = dict(ser=ser, i=i, ev=L['ev'], T=L['T'], t=TS[i], tau=tau, c=f['c'], w=f['w'], S=ref / cs, ref=ref, n=f['n'], rms=f['rms'],
                   sig=sig, v7=v7, n7=n7, settled=L['ev'] in SETTLED_EV)
        rc = rv_candle(p, TS[i], ref, L['T']) if L['T'] <= ASOF else None
        if rc:
            row['rvc'] = math.sqrt(rc[0] / (tau / HRS)); row['rvc_n'] = rc[1]; row['rvc_gap'] = rc[2]
        rt = rv_tape(p, TS[i], ref, L['T']) if L['T'] <= ASOF else None
        if rt:
            row['rvt'] = math.sqrt(rt[0] / (tau / HRS)); row['rvt_n'] = rt[1]
        ROWS.append(row)
EVS = sorted(set((r['ser'], r['ev']) for r in ROWS), key=lambda x: (EVENTS[x[1]]['settle'], x[0]))
out('=' * 110)
out('1. IMPLIED SIGMA PER FRAME (normal fit of rung mids; live frames, %.1f-%.0f h to settle)' % (MINH, MAXH))
out('%-8s %-24s %6s %6s | fitted frames | tau range h | sigma_imp ann: min median max | V7 median | c/S-1 median %%' % ('series', 'event', 'settle', 'frames'))
for ser, e in EVS:
    rr = [r for r in ROWS if r['ev'] == e]
    nfr = sum(1 for i in range(N) if LAD[ser][i] and LAD[ser][i]['ev'] == e and LIVE[i] and MINH <= (LAD[ser][i]['T'] - TS[i]) / 3600 <= MAXH)
    out('%-8s %-24s %s %6d | %13d | %4.1f-%4.1f | %5.3f %5.3f %5.3f | %5.3f | %+.3f' % (NAME[ser], e.split('K:')[1], iso(EVENTS[e]['settle']), nfr, len(rr),
        min(r['tau'] for r in rr), max(r['tau'] for r in rr), min(r['sig'] for r in rr), float(np.median([r['sig'] for r in rr])), max(r['sig'] for r in rr),
        float(np.median([r['v7'] for r in rr])), 100 * float(np.median([r['c'] / r['S'] - 1 for r in rr]))))
out('fit quality (all fitted frames): median rms %.2fc, p90 %.2fc, median anchors %d' % (100 * float(np.median([r['rms'] for r in ROWS])),
    100 * float(np.percentile([r['rms'] for r in ROWS], 90)), int(np.median([r['n'] for r in ROWS]))))
bad = [r for r in ROWS if r['settled'] and 'rvc' not in r]
out('settled-event frames without a candle-path RV: %d (reason would be a missing settle point)' % len(bad))
out('settled-event frames with a tape RV: %d of %d' % (sum(1 for r in ROWS if r['settled'] and 'rvt' in r), sum(1 for r in ROWS if r['settled'])))
mg = [r['rvc_gap'] for r in ROWS if 'rvc_gap' in r]
out('largest single return interval inside any candle path: median %.2f h, max %.2f h (a gap >1.1 h would mean a missing candle)' % (float(np.median(mg)), max(mg)))


# ================================================================== 5. Q1: implied / forward realised by series and hours-to-close bucket (SETTLED events only)
def bucket_of(tau):
    for k, (a, b) in enumerate(BUCKETS):
        if a <= tau < b or (k == len(BUCKETS) - 1 and tau == b):
            return k
    return None


SET_ROWS = [r for r in ROWS if r['settled'] and 'rvc' in r]
out('=' * 110)
out('2. Q1  IMPLIED SIGMA / FORWARD REALISED SIGMA  (settled 12-21 ladders only; ONE settle date; unit = ladder-day)')
out('forward realised = candle path from the frame to the settle (hourly closes; the same source as V7).  Each cell: mean over the frames in the bucket of')
out('sigma_imp(t) / sigma_realised(t, T]  [frames n]; "geo" = exp(mean ln ratio).  A cell with fewer than 2 frames is shown but is one frame.')
out('%-7s | ' % 'series' + ' | '.join('%-22s' % b for b in BNAME) + ' | all frames')
CELL = {}      # (ser, bucket) -> dict
for ser in SER:
    cells = []
    for k in range(len(BUCKETS)):
        rr = [r for r in SET_ROWS if r['ser'] == ser and bucket_of(r['tau']) == k]
        if rr:
            ratio = [r['sig'] / r['rvc'] for r in rr]
            CELL[(ser, k)] = dict(n=len(rr), mean=mean(ratio), geo=math.exp(mean(math.log(x) for x in ratio)), imp=mean(r['sig'] for r in rr),
                                  rv=mean(r['rvc'] for r in rr), v7=mean(r['v7'] for r in rr), varratio=mean(r['sig'] ** 2 for r in rr) / mean(r['rvc'] ** 2 for r in rr))
            c = CELL[(ser, k)]
            cells.append('%5.2f geo %5.2f [%2d]    ' % (c['mean'], c['geo'], c['n']))
        else:
            cells.append('%-22s' % '-')
    rr = [r for r in SET_ROWS if r['ser'] == ser]
    out('%-7s | ' % NAME[ser] + ' | '.join(cells) + ' | %5.2f [%d]' % (mean(r['sig'] / r['rvc'] for r in rr), len(rr)))
out('')
out('Cell means of sigma_imp, sigma_realised(candle path) and V7 (annualised), then the VARIANCE ratio sigma_imp^2 / sigma_realised^2 of the cell means:')
out('%-7s %-9s %7s %7s %7s %7s  %s' % ('series', 'bucket', 'imp', 'real', 'V7', 'frames', 'imp/real  var-ratio  imp/V7  V7/real'))
for ser in SER:
    for k in range(len(BUCKETS)):
        c = CELL.get((ser, k))
        if c:
            out('%-7s %-9s %7.3f %7.3f %7.3f %7d  %7.2f %9.2f %7.2f %8.2f' % (NAME[ser], BNAME[k], c['imp'], c['rv'], c['v7'], c['n'], c['imp'] / c['rv'], c['varratio'], c['imp'] / c['v7'], c['v7'] / c['rv']))
out('')
out('POOLED ACROSS SERIES (mean over series of the series-bucket mean ratio; a series enters a bucket only if it has frames there).  n = ladder-days contributing; ALL ON ONE DATE.')
out('%-9s %5s %9s %9s %9s %12s %s' % ('bucket', 'n', 'mean', 'median', 'geo-mean', 'series>1', 'ex natgas (mean, n)'))
for k in range(len(BUCKETS)):
    xs = [(ser, CELL[(ser, k)]['mean']) for ser in SER if (ser, k) in CELL]
    xe = [x for s_, x in xs if s_ != 'KXNATGASD']
    if xs:
        out('%-9s %5d %9.2f %9.2f %9.2f %7d of %d  %.2f (%d)' % (BNAME[k], len(xs), mean(x for _, x in xs), float(np.median([x for _, x in xs])),
            math.exp(mean(math.log(x) for _, x in xs)), sum(1 for _, x in xs if x > 1), len(xs), mean(xe), len(xe)))
allser = [(ser, mean(r['sig'] / r['rvc'] for r in SET_ROWS if r['ser'] == ser)) for ser in SER if any(r['ser'] == ser for r in SET_ROWS)]
out('all buckets, one number per ladder-day: ' + ', '.join('%s %.2f' % (NAME[s_], x) for s_, x in allser) + ' -> mean %.2f, series with ratio > 1: %d of %d' % (mean(x for _, x in allser), sum(1 for _, x in allser if x > 1), len(allser)))
out('')
# the same with the tape-based realised
out('Cross-check with the independent tape (10-minute grid) realised sigma, frames where both exist (tape starts %s):' % iso(min(TTS[PERP[s]][0] for s in SER)))
out('%-7s %7s %10s %10s %10s %10s' % ('series', 'frames', 'imp/candle', 'imp/tape', 'tape/candle', 'corr(ln)'))
for ser in SER:
    rr = [r for r in SET_ROWS if r['ser'] == ser and 'rvt' in r]
    if len(rr) >= 3:
        a = [math.log(r['sig'] / r['rvc']) for r in rr]; b = [math.log(r['sig'] / r['rvt']) for r in rr]
        out('%-7s %7d %10.2f %10.2f %10.2f %10.2f' % (NAME[ser], len(rr), mean(r['sig'] / r['rvc'] for r in rr), mean(r['sig'] / r['rvt'] for r in rr),
            mean(r['rvt'] / r['rvc'] for r in rr), float(np.corrcoef(a, b)[0, 1])))
rr = [r for r in SET_ROWS if 'rvt' in r]
out('pooled frames %d: imp/candle %.2f, imp/tape %.2f' % (len(rr), mean(r['sig'] / r['rvc'] for r in rr), mean(r['sig'] / r['rvt'] for r in rr)))
out('')
# by bucket on tape
out('imp/realised(tape) by bucket, mean over series of series-bucket means: ' + '; '.join(
    '%s %.2f (n %d)' % (BNAME[k], mean(mean(r['sig'] / r['rvt'] for r in SET_ROWS if r['ser'] == s_ and bucket_of(r['tau']) == k and 'rvt' in r) for s_ in SER
    if any(r['ser'] == s_ and bucket_of(r['tau']) == k and 'rvt' in r for r in SET_ROWS)),
    sum(1 for s_ in SER if any(r['ser'] == s_ and bucket_of(r['tau']) == k and 'rvt' in r for r in SET_ROWS))) for k in range(len(BUCKETS))))
out('')
# realised outcome of the settle itself: the single draw of |ln(S*/S_t)| in units of the implied sd at the frame (z), per ladder-day
out('The one draw per ladder-day: z = ln(S*/c_t) / (w_t/c_t), S* inside its settle interval (a range), frames at the horizon nearest 4 h:')
for ser in SER:
    e = [e_ for s_, e_ in EVS if s_ == ser and e_ in SETTLED_EV]
    if not e:
        continue
    lo, hi = INTERVAL[e[0]]
    rr = [r for r in SET_ROWS if r['ser'] == ser]
    r = min(rr, key=lambda x: abs(x['tau'] - 4.0))
    out('  %-7s frame %s tau %.2f h: c %.4g w %.4g (w/c %.3f%%), S* in (%s, %s] -> z in [%+.2f, %+.2f]' % (NAME[ser], iso(r['t']), r['tau'], r['c'], r['w'], 100 * r['w'] / r['c'],
        lo, hi, (lo - r['c']) / r['w'], (hi - r['c']) / r['w']))


# ================================================================== 6. Q2: 30 days of hourly candles: realised vol of the last h hours before the settle vs the V7 known at the window start
HIST_H = [1, 2, 4, 8, 16]
QFLOOR = 0.05      # logs of q use max(q, 0.05): a window with a flat hourly tape would give ln 0
HB = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4}          # window length -> Q1 bucket (0.5-1.5, 1.5-3, 3-6, 6-12, 12-24)
HIST = {}      # (ser, h) -> list of (date, q, rv, v7)
for ser in SER:
    p = PERP[ser]
    cmap = {int(c[0]): c[4] for c in CAND[p]}
    dates = sorted(set(datetime.datetime.fromtimestamp(c[0], UTC).date() for c in CAND[p]))
    for dd in dates:
        if dd.weekday() > 4:
            continue
        # settle point: 22:00Z, except WTI which settles 19:30Z (hourly proxy: 19:00Z)
        Th = 19 if ser == 'KXWTI' else 22
        T = int(datetime.datetime(dd.year, dd.month, dd.day, Th, tzinfo=UTC).timestamp())
        if T > ASOF or (T - 3600) not in cmap:
            continue
        for h in HIST_H:
            S0 = T - h * 3600
            pts = [S0 + 3600 * k for k in range(h + 1)]
            if any(x not in cmap for x in pts):
                continue
            v7, n7 = v7_asof(p, S0)
            if n7 < 72:
                continue
            rv = sum(math.log(cmap[b] / cmap[a]) ** 2 for a, b in zip(pts, pts[1:]))
            sg = math.sqrt(rv / (h / HRS))
            HIST.setdefault((ser, h), []).append((dd, sg / v7, sg, v7))
out('=' * 110)
out('3. Q2  REALISED VOL OF THE LAST h HOURS BEFORE THE SETTLE vs THE V7 KNOWN AT THE WINDOW START (hourly candles; weekday settle days; WTI window ends 19:00Z, an hourly proxy for 19:30Z)')
out('q = sigma_realised(window) / V7(start).  rms-q = sqrt(mean q^2) is the vol-equivalent of the MEAN realised variance relative to V7; the ladder-day mean of a ratio of vols is not what a seller of variance earns.')
out('%-7s %3s | %5s | %6s %6s %6s %6s | %8s | %6s' % ('series', 'h', 'days', 'mean q', 'median', 'geo', 'rms-q', 'share q<1', 'sd ln q'))
HS = {}
for ser in SER:
    for h in HIST_H:
        L_ = HIST.get((ser, h), [])
        if not L_:
            continue
        q = np.array([x[1] for x in L_])
        HS[(ser, h)] = dict(n=len(q), mean=float(q.mean()), med=float(np.median(q)), geo=float(np.exp(np.log(np.maximum(q, QFLOOR)).mean())), rms=float(np.sqrt((q ** 2).mean())),
                            below=float((q < 1).mean()), sdl=float(np.log(np.maximum(q, QFLOOR)).std(ddof=1)))
        s_ = HS[(ser, h)]
        out('%-7s %3d | %5d | %6.2f %6.2f %6.2f %6.2f | %8.2f | %6.2f' % (NAME[ser], h, s_['n'], s_['mean'], s_['med'], s_['geo'], s_['rms'], s_['below'], s_['sdl']))
out('')
out('Pooled over series (each series-day one observation; the series co-move, see the effective n below):')
out('%3s | %5s %6s %6s %6s %8s | %5s | %-22s | %-18s | %s' % ('h', 'obs', 'mean q', 'median', 'rms-q', 'share<1', 'days', 'mean pairwise corr', 'effective series', 'effective series-days'))
POOLQ = {}
for h in HIST_H:
    allq = [x[1] for ser in SER for x in HIST.get((ser, h), [])]
    byd = {}
    for ser in SER:
        for x in HIST.get((ser, h), []):
            byd.setdefault(x[0], {})[ser] = math.log(max(x[1], QFLOOR))
    common = [d_ for d_, v in byd.items() if len(v) == len(SER)]
    cors = []
    for a in range(len(SER)):
        for b in range(a + 1, len(SER)):
            xa = [byd[d_][SER[a]] for d_ in byd if SER[a] in byd[d_] and SER[b] in byd[d_]]
            xb = [byd[d_][SER[b]] for d_ in byd if SER[a] in byd[d_] and SER[b] in byd[d_]]
            if len(xa) >= 8:
                cors.append(float(np.corrcoef(xa, xb)[0, 1]))
    rho = mean(cors)
    meff = len(SER) / (1 + (len(SER) - 1) * max(rho, 0.0))
    POOLQ[h] = dict(n=len(allq), mean=mean(allq), med=float(np.median(allq)), rms=math.sqrt(mean(x * x for x in allq)), below=mean(x < 1 for x in allq), rho=rho, meff=meff, ndays=len(byd))
    out('%3d | %5d %6.2f %6.2f %6.2f %8.2f | %5d | %22.2f | %18.2f | %.0f' % (h, len(allq), mean(allq), float(np.median(allq)), POOLQ[h]['rms'], POOLQ[h]['below'], len(byd), rho, meff,
        len(byd) * meff))
out('windows with q < %.2f (flat window; floored in log statistics only): %d of %d' % (QFLOOR, sum(1 for v in HIST.values() for x in v if x[1] < QFLOOR), sum(len(v) for v in HIST.values())))
out('')
# persistence: lag-1 autocorrelation of ln q between consecutive settle days, per series, pooled
out('Persistence of the realised-to-trailing ratio: lag-1 autocorrelation of ln q across consecutive settle days (pairs one weekday apart only):')
for h in HIST_H:
    xs, ys = [], []
    for ser in SER:
        L_ = sorted(HIST.get((ser, h), []))
        for a, b in zip(L_, L_[1:]):
            if (b[0] - a[0]).days == 1 or (a[0].weekday() == 4 and (b[0] - a[0]).days == 3):
                xs.append(math.log(max(a[1], QFLOOR))); ys.append(math.log(max(b[1], QFLOOR)))
    out('  h=%2d: pairs %3d, corr %.2f' % (h, len(xs), float(np.corrcoef(xs, ys)[0, 1]) if len(xs) > 5 else float('nan')))
out('')
# implied / V7 from the frames, by bucket, per series: all frames (12-21 settled and 12-22 events), one number per ladder-day
out('IMPLIED / V7 FROM THE FRAMES (ex-ante, no outcome), per ladder-day and bucket (mean over frames; n frames):')
out('%-7s %-9s | ' % ('series', 'date') + ' | '.join('%-12s' % b for b in BNAME))
IV7 = {}
for ser in SER:
    for (s_, e) in EVS:
        if s_ != ser:
            continue
        cells = []
        for k in range(len(BUCKETS)):
            rr = [r for r in ROWS if r['ev'] == e and bucket_of(r['tau']) == k]
            if rr:
                IV7[(e, k)] = mean(r['sig'] / r['v7'] for r in rr)
                cells.append('%5.2f [%2d]   ' % (IV7[(e, k)], len(rr)))
            else:
                cells.append('%-12s' % '-')
        out('%-7s %-9s | ' % (NAME[ser], iso(EVENTS[e]['settle'])[:5]) + ' | '.join(cells))
out('')
out('COMBINED ESTIMATE (INFERENCE: two data sources never observed together): VRP-hat(series, bucket) = [implied/V7 from the frames] / rms-q [from the history of the same series and window length].')
out('A value above 1 says the ladder charges more vol than the perp has delivered, relative to what V7 forecast, on the typical day of the last month.')
out('%-7s %-9s %5s | %9s | %6s | %7s %7s' % ('series', 'bucket', 'h', 'imp/V7', 'rms-q', 'VRP-hat', 'days(q)'))
COMB = {}
for ser in SER:
    for h in HIST_H:
        k = HB[h]
        vals = [IV7[(e, k)] for s_, e in EVS if s_ == ser and (e, k) in IV7]
        if not vals or (ser, h) not in HS:
            continue
        iv = mean(vals)
        COMB[(ser, h)] = iv / HS[(ser, h)]['rms']
        out('%-7s %-9s %5d | %9.2f | %6.2f | %7.2f %7d  (imp/V7 from %d ladder-days)' % (NAME[ser], BNAME[k], h, iv, HS[(ser, h)]['rms'], COMB[(ser, h)], HS[(ser, h)]['n'], len(vals)))
out('')
out('pooled over series (mean of the series values), by window length:')
for h in HIST_H:
    xs = [COMB[(s_, h)] for s_ in SER if (s_, h) in COMB]
    if xs:
        out('  h=%2d (%s): mean VRP-hat %.2f, median %.2f, series above 1: %d of %d' % (h, BNAME[HB[h]], mean(xs), float(np.median(xs)), sum(1 for x in xs if x > 1), len(xs)))


# ================================================================== 7. Q3a: the bracket on the settled 12-21 ladders (REAL quotes, REAL outcomes; one date)
def frame_at(ser, T, h):
    best = None
    for i in range(N):
        L = LAD[ser][i]
        if L is None or L['T'] != T or not LIVE[i]:
            continue
        if TS[i] <= T - h * 3600 and TS[i] > T - h * 3600 - 0.6 * 3600:
            best = i
    return best


def ask_yes(r):
    return r['ya'] if (r['ya'] is not None and 0 < r['ya'] < 1 and r['yas'] >= 1) else None


def ask_no(r):
    return (1 - r['yb']) if (r['yb'] is not None and 0 < r['yb'] < 1 and r['ybs'] >= 1) else None


def pick_strikes(rungs, c, w, rule):
    Ks = sorted(set(r['K'] for r in rungs))
    if rule == 'WIDE':
        lo = [k for k in Ks if k <= c - w]
        hi = [k for k in Ks if k >= c + w]
    else:
        lo = [k for k in Ks if k <= c]
        hi = [k for k in Ks if k > c]
    if not lo or not hi:
        return None
    return max(lo), min(hi)


TRADES = []      # one per (ladder-day, h, rule): both sides evaluated
NOTRADE = []
for ser, e in EVS:
    if e not in SETTLED_EV:
        continue
    T = EVENTS[e]['settle']
    p = PERP[ser]
    for h in HORIZ:
        i = frame_at(ser, T, h)
        if i is None:
            NOTRADE.append((ser, h, 'no live frame'))
            continue
        rungs = LAD[ser][i]['rungs']
        byK = {r['K']: r for r in rungs}
        f = fit_rungs(rungs)
        if f is None:
            NOTRADE.append((ser, h, 'no full fit'))
            continue
        tau = (T - TS[i]) / 3600.0
        v7, _ = v7_asof(p, TS[i])
        ref, cs = REF[p][i]
        rc = rv_candle(p, TS[i], ref, T)
        rvc = math.sqrt(rc[0] / (tau / HRS)) if rc else float('nan')
        for rule in ('WIDE', 'NARROW'):
            ks = pick_strikes(rungs, f['c'], f['w'], rule)
            if ks is None or ks[0] >= ks[1]:
                NOTRADE.append((ser, h, rule + ' no strikes'))
                continue
            r1, r2 = byK[ks[0]], byK[ks[1]]
            loo = fit_rungs(rungs, skip=(r1['id'], r2['id']))
            if loo is None:
                NOTRADE.append((ser, h, rule + ' no LOO fit (<5 anchors without the legs)'))
                continue
            sig_loo = (loo['w'] / loo['c']) / math.sqrt(tau / HRS)
            sig_full = (f['w'] / f['c']) / math.sqrt(tau / HRS)
            inside = 1 if (yes_outcome(e, ks[0]) == 1 and yes_outcome(e, ks[1]) == 0) else 0
            mult = r1['mult']
            res = dict(ser=ser, e=e, h=h, rule=rule, i=i, tau=tau, K1=ks[0], K2=ks[1], c=f['c'], w=f['w'], c_loo=loo['c'], w_loo=loo['w'],
                       sig_loo=sig_loo, sig_full=sig_full, v7=v7, rvc=rvc, SIG=sig_loo / v7, ORA=sig_loo / rvc if rvc == rvc and rvc > 0 else float('nan'), inside=inside,
                       width_w=(ks[1] - ks[0]) / f['w'])
            # short-vol: YES at K1 (ask ya1), NO at K2 (ask 1 - yb2)
            a1, a2 = ask_yes(r1), ask_no(r2)
            if a1 is not None and a2 is not None:
                mid1 = (r1['yb'] + r1['ya']) / 2 if r1['yb'] is not None else a1
                mid2 = (r2['yb'] + r2['ya']) / 2 if r2['yb'] is not None else 1 - a2
                fees = fee_lot(a1, mult) + fee_lot(a2, mult)
                cost = a1 + a2 - 1.0
                res['short'] = dict(ask_cost=cost, mid_price=mid1 - mid2, fees=fees, net=inside - cost - fees, risk=cost + fees, cash=a1 + a2 + fees,
                                    spread_cost=cost - (mid1 - mid2), a1=a1, a2=a2, size=min(r1['yas'], r2['ybs']))
            # long-vol: NO at K1 (ask 1 - yb1), YES at K2 (ask ya2)
            b1, b2 = ask_no(r1), ask_yes(r2)
            if b1 is not None and b2 is not None:
                mid1 = (r1['yb'] + r1['ya']) / 2 if r1['ya'] is not None else 1 - b1
                mid2 = (r2['yb'] + r2['ya']) / 2 if r2['yb'] is not None else b2
                fees = fee_lot(b1, mult) + fee_lot(b2, mult)
                cost = b1 + b2
                res['long'] = dict(ask_cost=cost, mid_price=1 - (mid1 - mid2), fees=fees, net=(1 - inside) - cost - fees, risk=cost + fees, cash=cost + fees,
                                   spread_cost=cost - (1 - (mid1 - mid2)), a1=b1, a2=b2, size=min(r1['ybs'], r2['yas']))
            TRADES.append(res)

out('=' * 110)
out('4. Q3a  BRACKET ON THE SETTLED 12-21 LADDERS (real taker quotes at the frame, real settle outcomes; fee = engine/fees.py on a 100-lot, per leg; max loss of a long bracket = ask cost + fees)')
out('frames: latest live frame at or before settle - h (h = %s); %d (ladder-day, h, rule) cells built, %d dropped:' % (HORIZ, len(TRADES), len(NOTRADE)))
dd = {}
for s_, h, why in NOTRADE:
    dd.setdefault(why, []).append('%s %gh' % (NAME[s_], h))
for why, v in sorted(dd.items()):
    out('   dropped (%s): %d  %s' % (why, len(v), ', '.join(v)))
out('')
for rule in ('WIDE', 'NARROW'):
    out('--- rule %s: every cell (SIG = sigma_imp(LOO)/V7 ex-ante; ORA = sigma_imp(LOO)/forward realised, ex-post oracle) ---' % rule)
    out('%-7s %2s %5s %9s %9s %6s %5s %5s | %5s %5s %5s | %s' % ('series', 'h', 'tau', 'K1', 'K2', 'w/c %', 'SIG', 'ORA', 'full', 'LOO', 'in?', 'SHORT: cost mid fee net | LONG: cost fee net'))
    for t in TRADES:
        if t['rule'] != rule:
            continue
        s_ = t.get('short'); l_ = t.get('long')
        out('%-7s %2g %5.2f %9.5g %9.5g %6.3f %5.2f %5.2f | %5.2f %5.2f %5s | %s | %s' % (NAME[t['ser']], t['h'], t['tau'], t['K1'], t['K2'], 100 * t['w'] / t['c'], t['SIG'], t['ORA'],
            t['sig_full'] / t['v7'], t['sig_loo'] / t['v7'], 'IN' if t['inside'] else 'out',
            ('%.3f %.3f %.3f %+.3f' % (s_['ask_cost'], s_['mid_price'], s_['fees'], s_['net'])) if s_ else 'not quotable',
            ('%.3f %.3f %+.3f' % (l_['ask_cost'], l_['fees'], l_['net'])) if l_ else 'not quotable'))
    out('')


def summarise(sel, side, label):
    """sel: list of trade dicts having `side`; returns line"""
    sel = [t for t in sel if side in t]
    if not sel:
        return '%-34s n=0' % label
    nets = [t[side]['net'] for t in sel]
    risk = [t[side]['risk'] for t in sel]
    cash = [t[side]['cash'] for t in sel]
    byser = {}
    for t in sel:
        byser.setdefault(t['ser'], []).append(t[side]['net'])
    ld = [mean(v) for v in byser.values()]
    gross = [t[side]['net'] + t[side]['fees'] + t[side]['spread_cost'] for t in sel]
    return '%-34s n=%2d cells, %d ladder-days | net/contract %+6.1fc (gross at mid %+6.1fc, spread %5.1fc, fees %4.1fc) | net per $ max-loss %+6.2f | per $ cash out %+6.3f | wins %d | ladder-day mean %+6.1fc' % (
        label, len(sel), len(byser), 100 * mean(nets), 100 * mean(gross), 100 * mean(t[side]['spread_cost'] for t in sel), 100 * mean(t[side]['fees'] for t in sel),
        sum(nets) / sum(risk), sum(nets) / sum(cash), sum(1 for x in nets if x > 0), 100 * mean(ld))


out('SUMMARY (cells pooled; the unit that counts is the ladder-day: %d ladder-days, one date, 5 of 6 co-moving):' % len(set(t['ser'] for t in TRADES)))
for rule in ('WIDE', 'NARROW'):
    rr = [t for t in TRADES if t['rule'] == rule]
    out('rule %s' % rule)
    out('  ' + summarise(rr, 'short', 'SHORT-vol, every cell (control)'))
    for thr in THRS:
        out('  ' + summarise([t for t in rr if t['SIG'] >= thr], 'short', 'SHORT-vol, SIG >= %.1f%s' % (thr, ' (PRIMARY)' if thr == PRIMARY else '')))
    out('  ' + summarise([t for t in rr if t['ORA'] >= PRIMARY], 'short', 'SHORT-vol, ORACLE ORA >= 1.2 (look-ahead)'))
    out('  ' + summarise(rr, 'long', 'LONG-vol, every cell (control)'))
    for thr in THRS:
        out('  ' + summarise([t for t in rr if t['SIG'] <= 1.0 / thr], 'long', 'LONG-vol, SIG <= 1/%.1f%s' % (thr, ' (PRIMARY)' if thr == PRIMARY else '')))
    out('  ' + summarise([t for t in rr if t['ORA'] <= 1.0 / PRIMARY], 'long', 'LONG-vol, ORACLE ORA <= 1/1.2 (look-ahead)'))
out('')
out('by horizon, WIDE rule, SHORT-vol, every cell:')
for h in HORIZ:
    out('  ' + summarise([t for t in TRADES if t['rule'] == 'WIDE' and t['h'] == h], 'short', 'h=%g' % h))
out('Outcome of the settle relative to the bracket (how many of the %d WIDE short-vol cells ended inside): %d' % (
    sum(1 for t in TRADES if t['rule'] == 'WIDE' and 'short' in t), sum(1 for t in TRADES if t['rule'] == 'WIDE' and 'short' in t and t['inside'])))
out('Smallest top-of-book leg size (contracts) among quotable WIDE short cells: %s' % (sorted(set(round(t['short']['size']) for t in TRADES if t['rule'] == 'WIDE' and 'short' in t))[:5]))
out('Does leaving the legs out change sigma? mean |sigma_LOO / sigma_full - 1| over the cells: %.1f%%, max %.1f%%' % (
    100 * mean(abs(t['sig_loo'] / t['sig_full'] - 1) for t in TRADES), 100 * max(abs(t['sig_loo'] / t['sig_full'] - 1) for t in TRADES)))


# ---- break-even vol overstatement of the WIDE short-vol bracket, from the actual quotes
def p_inside(K1, K2, c, w):
    return float(norm.cdf((K2 - c) / w) - norm.cdf((K1 - c) / w))


out('')
out('BREAK-EVEN VOL OVERSTATEMENT x of the WIDE short-vol bracket (actual quotes): the x for which sd_true = w_LOO/(1+x) gives P(inside) = ask cost + fees, centre fixed at the LOO fit.')
out('%-7s %2s | %9s | %9s | %7s %7s %8s %8s | x (ladder sigma / true sigma - 1)' % ('series', 'h', 'P(in) @imp', 'cost+fees', 'fees c', 'spread c', 'friction', 'bracket'))
XB = []
for t in TRADES:
    if t['rule'] != 'WIDE' or 'short' not in t:
        continue
    sh = t['short']
    need = sh['ask_cost'] + sh['fees']
    lo_, hi_ = 0.0, 3.0
    pin = p_inside(t['K1'], t['K2'], t['c_loo'], t['w_loo'])
    if p_inside(t['K1'], t['K2'], t['c_loo'], t['w_loo'] / (1 + hi_)) < need:
        x = float('nan')
    elif pin >= need:
        x = 0.0
    else:
        for _ in range(60):
            m_ = (lo_ + hi_) / 2
            if p_inside(t['K1'], t['K2'], t['c_loo'], t['w_loo'] / (1 + m_)) < need:
                lo_ = m_
            else:
                hi_ = m_
        x = (lo_ + hi_) / 2
    XB.append(x)
    out('%-7s %2g | %9.3f | %9.3f | %7.2f %8.2f %8.2f %8.2f | %+.3f' % (NAME[t['ser']], t['h'], pin, need, 100 * sh['fees'], 100 * sh['spread_cost'], 100 * (sh['fees'] + sh['spread_cost']), 100 * sh['mid_price'], x))
out('mean break-even overstatement over the %d cells: %.1f%% (median %.1f%%): the ladder must charge at least this much more sd than the settle will deliver before a taker short-vol bracket is positive.' % (
    len(XB), 100 * mean(XB), 100 * float(np.median(XB))))
out('rule of thumb: d P(inside)/d ln sd = -2 phi(a) a for a half-width of a sd, maximal at a = 1: %.3f per unit of ln sd, so 1c of friction is %.1f%% of sd' % (2 * float(norm.pdf(1.0)), 100 * 0.01 / (2 * float(norm.pdf(1.0)))))
out('')

# ================================================================== 8. Q3b: PROXY backtest on the last month: SIMULATED ladder prices at sigma_imp = k x V7, PERP-PROXY outcomes
# This is NOT ladder data.  Prices are a normal digital ladder centred on the perp price at T-h with sd = k x V7 x S x sqrt(h/8760); rungs on the real
# grid spacing of each series; every leg bought at mid + the median half-spread of the real 12-21 anchors; fees = engine formula; outcome = the perp candle
# close at T (WTI: 19:00Z hourly proxy for 19:30Z).  It answers one question: at which implied/V7 multiple k does a short-vol bracket stop paying?
SPACING, HALFSP = {}, {}
for ser in SER:
    sp, hs = [], []
    for r in ROWS:
        if r['ser'] != ser:
            continue
        L = LAD[ser][r['i']]
        Ks = sorted(set(x['K'] for x in L['rungs'] if abs(x['K'] - r['c']) <= 2.5 * r['w']))
        sp += list(np.diff(Ks))
        hs += [(x['ya'] - x['yb']) / 2 for x in L['rungs'] if x['ya'] and x['yb'] is not None and x['ya'] > x['yb'] and 0.1 <= (x['ya'] + x['yb']) / 2 <= 0.9 and abs(x['K'] - r['c']) <= 2.5 * r['w']]
    SPACING[ser] = float(np.median(sp)) if sp else float('nan')
    HALFSP[ser] = float(np.median(hs)) if hs else 0.01
out('=' * 110)
out('5. Q3b  PROXY BACKTEST: simulated ladder prices at implied = k x V7, perp-proxy outcomes, last month of hourly candles (NOT ladder prices, NOT settlement values)')
out('rung spacing near the centre (median over live frames) and half-spread of two-sided mid .1-.9 rungs: ' + '; '.join('%s %.4g / %.3f' % (NAME[s_], SPACING[s_], HALFSP[s_]) for s_ in SER))
KGRID = [0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6]
CS = {p: REF[p][next(i for i in range(N) if REF[p][i])][1] for _, p in SERIES}
SIM = {}   # (ser, h, k) -> list of (date, net_short, net_long, inside, pbar)


def sim_cell(ser, h, k, S0u, STu, v7, rule='WIDE'):
    w = k * v7 * S0u * math.sqrt(h / HRS)
    sp = SPACING[ser]
    hs = HALFSP[ser]
    base = math.floor(S0u / sp)
    Ks = [(base + j) * sp for j in range(-60, 61)]
    mid = {K: float(norm.cdf((S0u - K) / w)) for K in Ks}
    lo = [K for K in Ks if K <= S0u - w] if rule == 'WIDE' else [K for K in Ks if K <= S0u]
    hi = [K for K in Ks if K >= S0u + w] if rule == 'WIDE' else [K for K in Ks if K > S0u]
    lo = [K for K in lo if mid[K] <= 0.99 - hs]
    hi = [K for K in hi if mid[K] >= 0.01 + hs]
    if not lo or not hi:
        return None
    K1, K2 = max(lo), min(hi)
    inside = 1 if K1 < STu <= K2 else 0
    a1 = min(0.99, mid[K1] + hs)
    n2 = min(0.99, 1 - mid[K2] + hs)          # NO ask = 1 - YES bid = 1 - (mid - hs)
    cost = a1 + n2 - 1.0
    fees = fee_lot(a1) + fee_lot(n2)
    short = inside - cost - fees
    b1 = min(0.99, 1 - mid[K1] + hs)          # NO at K1
    b2 = min(0.99, mid[K2] + hs)              # YES at K2
    longv = (1 - inside) - (b1 + b2) - fee_lot(b1) - fee_lot(b2)
    return short, longv, inside, mid[K1] - mid[K2], cost + fees


for ser in SER:
    p = PERP[ser]
    cs = CS[p]
    cmap = {int(c[0]): c[4] for c in CAND[p]}
    for h in (2, 4, 8, 16):
        for dd in sorted(set(datetime.datetime.fromtimestamp(c[0], UTC).date() for c in CAND[p])):
            if dd.weekday() > 4:
                continue
            Th = 19 if ser == 'KXWTI' else 22
            T = int(datetime.datetime(dd.year, dd.month, dd.day, Th, tzinfo=UTC).timestamp())
            S0t = T - h * 3600
            if T > ASOF or T not in cmap or S0t not in cmap:
                continue
            v7, n7 = v7_asof(p, S0t)
            if n7 < 72:
                continue
            for k in KGRID:
                res = sim_cell(ser, h, k, cmap[S0t] / cs, cmap[T] / cs, v7)
                if res:
                    SIM.setdefault((ser, h, k), []).append((dd,) + res)
out('SHORT-vol WIDE bracket, mean net per contract (cents) after spread and fees, by implied/V7 multiple k (columns) and window h; pooled over series-days (n in brackets):')
out('%3s %6s | ' % ('h', 'n') + ' '.join('k=%.1f' % k + ' ' * 2 for k in KGRID) + '| break-even k* (pooled, linear interp)')
KSTAR = {}


def kstar(vals):
    for a, b, ya_, yb_ in zip(KGRID, KGRID[1:], vals, vals[1:]):
        if ya_ < 0 <= yb_:
            return a + (b - a) * (0 - ya_) / (yb_ - ya_)
    return float('nan') if vals[-1] < 0 else KGRID[0]


for h in (2, 4, 8, 16):
    vals, ns = [], []
    for k in KGRID:
        xs = [x[1] for ser in SER for x in SIM.get((ser, h, k), [])]
        vals.append(100 * mean(xs)); ns.append(len(xs))
    KSTAR[h] = kstar(vals)
    out('%3d %6d | ' % (h, ns[2]) + ' '.join('%+6.1f ' % v for v in vals) + '| %.2f' % KSTAR[h])
out('')
out('per series break-even k* (the lowest implied/V7 at which the short-vol WIDE bracket still nets >= 0 over the month; "<0.8" = pays at every k on the grid):')
out('%-7s | ' % 'series' + ' | '.join('h=%-2d %-16s' % (h, '') for h in (2, 4, 8, 16)))
KS_SER = {}
for ser in SER:
    cells = []
    for h in (2, 4, 8, 16):
        vals = [100 * mean(x[1] for x in SIM.get((ser, h, k), [])) for k in KGRID]
        ks = kstar(vals)
        KS_SER[(ser, h)] = ks
        n = len(SIM.get((ser, h, 1.0), []))
        cells.append('%-22s' % ('k*=%s (n=%d, k=1.2: %+.1fc)' % ('<0.8' if ks == KGRID[0] else ('%.2f' % ks), n, vals[4])))
    out('%-7s | ' % NAME[ser] + ' | '.join(cells))
out('')
out('long-vol WIDE bracket (buy NO at K1 and YES at K2) at k = 0.8 / 0.9 / 1.0 (should pay when the ladder is priced BELOW realised), mean net cents, pooled, by h:')
for h in (2, 4, 8, 16):
    out('  h=%2d: ' % h + ' / '.join('%+.1f' % (100 * mean(x[2] for ser in SER for x in SIM.get((ser, h, k), []))) for k in (0.8, 0.9, 1.0)))
out('')
out('Calibration of the proxy at k = 1.0: mean price paid for the inside (bracket value at mid) vs the share that finished inside (pooled series-days):')
for h in (2, 4, 8, 16):
    xs = [x for ser in SER for x in SIM.get((ser, h, 1.0), [])]
    out('  h=%2d: n=%d, model price %.3f, inside %.3f' % (h, len(xs), mean(x[4] for x in xs), mean(x[3] for x in xs)))
out('')
out('Same, NARROW rule (adjacent rungs around the centre), net cents at k = 1.0 / 1.2 / 1.4 (pooled):')
NS = {}
for h in (2, 4, 8, 16):
    row = []
    for k in (1.0, 1.2, 1.4):
        xs = []
        for ser in SER:
            p = PERP[ser]; cs = CS[p]; cmap = {int(c[0]): c[4] for c in CAND[p]}
            for dd in sorted(set(datetime.datetime.fromtimestamp(c[0], UTC).date() for c in CAND[p])):
                if dd.weekday() > 4:
                    continue
                Th = 19 if ser == 'KXWTI' else 22
                T = int(datetime.datetime(dd.year, dd.month, dd.day, Th, tzinfo=UTC).timestamp())
                S0t = T - h * 3600
                if T > ASOF or T not in cmap or S0t not in cmap:
                    continue
                v7, n7 = v7_asof(p, S0t)
                if n7 < 72:
                    continue
                res = sim_cell(ser, h, k, cmap[S0t] / cs, cmap[T] / cs, v7, rule='NARROW')
                if res:
                    xs.append(res[0])
        row.append('%+.1f (n %d)' % (100 * mean(xs), len(xs)))
    out('  h=%2d: ' % h + ' / '.join(row))

out('')
out('PROXY WITH THE ACTUAL IMPLIED/V7: for each series and window h, k = the series\' mean implied/V7 over its frame ladder-days in that bucket (section 3); SHORT-vol WIDE bracket, mean net cents per contract over the month\'s days:')
out('%-7s | ' % 'series' + ' | '.join('h=%-2d  k  net   n  ' % h for h in (2, 4, 8, 16)))
CALN = {h: [] for h in (2, 4, 8, 16)}
CALD = {h: {} for h in (2, 4, 8, 16)}
for ser in SER:
    p = PERP[ser]; cs = CS[p]; cmap = {int(c[0]): c[4] for c in CAND[p]}
    cells = []
    for h in (2, 4, 8, 16):
        vals = [IV7[(e, HB[h])] for s_, e in EVS if s_ == ser and (e, HB[h]) in IV7]
        if not vals:
            cells.append('%-22s' % '-'); continue
        k = mean(vals)
        xs = []
        for dd in sorted(set(datetime.datetime.fromtimestamp(c[0], UTC).date() for c in CAND[p])):
            if dd.weekday() > 4:
                continue
            Th = 19 if ser == 'KXWTI' else 22
            T = int(datetime.datetime(dd.year, dd.month, dd.day, Th, tzinfo=UTC).timestamp())
            S0t = T - h * 3600
            if T > ASOF or T not in cmap or S0t not in cmap:
                continue
            v7, n7 = v7_asof(p, S0t)
            if n7 < 72:
                continue
            res = sim_cell(ser, h, k, cmap[S0t] / cs, cmap[T] / cs, v7)
            if res:
                xs.append(res[0]); CALD[h].setdefault(dd, []).append(res[0])
        CALN[h].append(mean(xs))
        cells.append('%4.2f %+6.1f %3d      ' % (k, 100 * mean(xs), len(xs)))
    out('%-7s | ' % NAME[ser] + ' | '.join(cells))
for h in (2, 4, 8, 16):
    if CALN[h]:
        allv = [x for v in CALD[h].values() for x in v]
        out('  h=%2d: mean over series %+.1fc (series positive %d of %d); sd of the series-day net %.1fc; days %d' % (h, 100 * mean(CALN[h]), sum(1 for x in CALN[h] if x > 0), len(CALN[h]), 100 * float(np.std(allv, ddof=1)), len(CALD[h])))

# ---- power: how many independent ladder-days to detect an edge E at one-sided 5%, 80% power, with the sd of the series-day net from the proxy
out('')
out('POWER: independent ladder-days needed to detect a mean net edge E per contract (one-sided 5%, 80% power: n = ((1.645+0.842) sd / E)^2), sd = the proxy series-day net sd above;')
out('"dates" = n / effective independent series per date (pairwise corr of the realised-to-V7 ratio, section 3).')
for h in (4, 8, 16):
    allv = [x for v in CALD[h].values() for x in v]
    if len(allv) < 10:
        continue
    sd = float(np.std(allv, ddof=1)); meff = POOLQ[h]['meff']
    for E in (0.02, 0.03, 0.05, 0.10):
        n = ((1.645 + 0.842) * sd / E) ** 2
        out('  h=%2d sd %.3f  E=%2.0fc: %6.0f series-days = %5.0f dates at %.1f effective series per date' % (h, sd, 100 * E, n, n / meff, meff))

# ================================================================== 9. the 12-22 events, partial window (overnight so far)
out('=' * 110)
out('6. THE UNSETTLED 12-22 LADDERS: partial window only (not a VRP estimate: the window already elapsed is the quiet Asian night)')
t0 = int(datetime.datetime(2026, 12, 22, 0, tzinfo=UTC).timestamp())
t1 = int(datetime.datetime(2026, 12, 22, 4, tzinfo=UTC).timestamp())
out('window %s to %s (4 hourly returns, tape ref on the hour; the same clock window in the candle history, Tue-Fri 00:00Z-04:00Z starts, before today)' % (iso(t0), iso(t1)))
out('%-7s | %12s | %12s | %11s | %s' % ('series', 'realised so far', 'V7 at 00:00Z', 'realised/V7', 'same clock window, history: rms-q (nights), median q'))
NIGHT = {}
for ser in SER:
    p = PERP[ser]
    pts = [tape_px(p, t0 + 3600 * k, maxage=300) for k in range(5)]
    if any(x is None for x in pts):
        out('%-7s | tape hours missing' % NAME[ser]); continue
    rv = sum(math.log(b / a) ** 2 for a, b in zip(pts, pts[1:]))
    sg = math.sqrt(rv / (4 / HRS))
    v7, _ = v7_asof(p, t0)
    cmap = {int(c[0]): c[4] for c in CAND[p]}
    qs = []
    for dd in sorted(set(datetime.datetime.fromtimestamp(c[0], UTC).date() for c in CAND[p])):
        if dd.weekday() < 1 or dd.weekday() > 4 or dd >= datetime.date(2026, 12, 22):
            continue
        a = int(datetime.datetime(dd.year, dd.month, dd.day, 0, tzinfo=UTC).timestamp())
        ps = [a + 3600 * k for k in range(5)]
        if any(x not in cmap for x in ps):
            continue
        v, n7 = v7_asof(p, a)
        if n7 < 72:
            continue
        qs.append(math.sqrt(sum(math.log(cmap[b] / cmap[a_]) ** 2 for a_, b in zip(ps, ps[1:])) / (4 / HRS)) / v)
    NIGHT[ser] = (sg / v7, math.sqrt(mean(q * q for q in qs)) if qs else float('nan'), len(qs))
    out('%-7s | %12.3f | %12.3f | %11.2f | %.2f (%d), %.2f' % (NAME[ser], sg, v7, sg / v7, NIGHT[ser][1], len(qs), float(np.median(qs)) if qs else float('nan')))
out('Implied/V7 on the 12-22 ladders at the first fitted frame of each ladder and at the last frame (sigma_imp(t)/V7; the implied covers the REMAINING hours to the settle):')
for ser in SER:
    e = [e_ for s_, e_ in EVS if s_ == ser and e_ not in SETTLED_EV]
    rr = sorted([r for r in ROWS if e and r['ev'] == e[0]], key=lambda r: r['t'])
    if rr:
        out('  %-7s first %s tau %.1f h imp %.3f imp/V7 %.2f | last %s tau %.1f h imp %.3f imp/V7 %.2f' % (NAME[ser], iso(rr[0]['t']), rr[0]['tau'], rr[0]['sig'], rr[0]['sig'] / rr[0]['v7'],
            iso(rr[-1]['t']), rr[-1]['tau'], rr[-1]['sig'], rr[-1]['sig'] / rr[-1]['v7']))

# ================================================================== 10. headlines (every number below is computed above and restated)
out('=' * 110)
out('7. HEADLINES (restated from the sections above)')
nld = len(set(r['ser'] for r in SET_ROWS))
out('SAMPLE: settled ladder-days %d (%s) on %d settle date (2026-12-21); frames in them %d; unsettled 12-22 ladders %d (partial window only); month of hourly candles: %d weekday settle days per series (%d series-days at h=4).' % (
    nld, ', '.join(NAME[s_] for s_ in SER if any(r['ser'] == s_ for r in SET_ROWS)), 1, len(SET_ROWS), len(set(r['ev'] for r in ROWS if not r['settled'])),
    max(len(v) for v in HIST.values()), POOLQ[4]['n']))
out('Q1: implied/forward realised (candle path), per ladder-day over all buckets: ' + ', '.join('%s %.2f' % (NAME[s_], x) for s_, x in allser) + '; > 1 in %d of %d; ex-ante implied/V7 on those days: ' % (
    sum(1 for _, x in allser if x > 1), len(allser)) + ', '.join('%s %.2f' % (NAME[s_], mean(r['sig'] / r['v7'] for r in SET_ROWS if r['ser'] == s_)) for s_ in SER if any(r['ser'] == s_ for r in SET_ROWS)))
for k in range(len(BUCKETS)):
    xs = [CELL[(s_, k)]['mean'] for s_ in SER if (s_, k) in CELL]
    if xs:
        out('   bucket %-9s: mean over %d ladder-days %.2f, all above 1: %s' % (BNAME[k], len(xs), mean(xs), all(x > 1 for x in xs)))
out('Q2: month of candles, realised(window)/V7(start), rms-q pooled by h: ' + ', '.join('h=%d %.2f' % (h, POOLQ[h]['rms']) for h in HIST_H) + '; lag-1 autocorr of ln q 0.07-0.26 by h (section 3); effective independent series per date %s' % ', '.join(
    '%.1f' % POOLQ[h]['meff'] for h in HIST_H))
out('   combined VRP-hat pooled by h (INFERENCE): ' + ', '.join('h=%d %.2f' % (h, mean(COMB[(s_, h)] for s_ in SER if (s_, h) in COMB)) for h in HIST_H if any((s_, h) in COMB for s_ in SER)))
w = [t for t in TRADES if t['rule'] == 'WIDE' and 'short' in t]
out('Q3: WIDE short-vol bracket on 12-21, %d cells / %d ladder-days / 1 date: net %+.1fc per contract (all inside); at SIG >= 1.2: %d cells net %+.1fc; per $ max-loss %+.2f; friction (fees+spread) %.1fc; break-even vol overstatement %.1f%%.' % (
    len(w), len(set(t['ser'] for t in w)), 100 * mean(t['short']['net'] for t in w), sum(1 for t in w if t['SIG'] >= PRIMARY), 100 * mean(t['short']['net'] for t in w if t['SIG'] >= PRIMARY),
    sum(t['short']['net'] for t in w) / sum(t['short']['risk'] for t in w), 100 * mean(t['short']['fees'] + t['short']['spread_cost'] for t in w), 100 * mean(XB)))
out('   proxy break-even k* (pooled, SIM at implied = k x V7): ' + ', '.join('h=%d %.2f' % (h, KSTAR[h]) for h in (2, 4, 8, 16)) + '; proxy net at the actual implied/V7: ' + ', '.join(
    'h=%d %+.1fc' % (h, 100 * mean(CALN[h])) for h in (2, 4, 8, 16) if CALN[h]))


# ====================================================================================================================================
# ================================  INTERIM SECTIONS 8-10 (NEW; everything above is the frozen original logic)  ===============
# ====================================================================================================================================
def evdate(e):
    return datetime.datetime.fromtimestamp(EVENTS[e]['settle'], UTC).strftime('%m-%d')


KSER = ['KXWTI', 'KXBRENTD', 'KXGOLDD', 'KXSILVERD']      # K1-K3 series (copper and natgas are reported, excluded)
DESIGN, EVAL = '12-21', '12-22'
KH = (8.0, 4.0)
LDAYS = sorted(((evdate(e), ser, e) for ser, e in EVS if e in SETTLED_EV), key=lambda x: (x[0], SER.index(x[1])))
out('=' * 110)
out('8. INTERIM READ OF THE PRE-REGISTERED LADDERFAIR-108 DESIGN  (MONITORING ONLY, NON-BINDING.  Rule WIDE, leave-one-out fit, frames at settle-8h and settle-4h, SIG >= 1.20 short vol,')
out('   SIG <= 1/1.20 long vol, K1-K4 and every threshold are exactly those of research/ideas/LADDERFAIR-108.md; nothing here changes them.  Evaluation sample = ladder-days settling 12-22 .. 01-14;')
out('   this run has ONE evaluation date (12-22).  Design sample (excluded from the test) = 12-21.)')
out('settled ladder-days available (date, series): ' + '; '.join('%s %s' % (d_, NAME[s_]) for d_, s_, _ in LDAYS))


def breakeven(t):
    """same bisection as section 4 (break-even vol overstatement of the WIDE short-vol bracket); asserted equal to section 4 in 8d"""
    sh = t['short']
    need = sh['ask_cost'] + sh['fees']
    pin = p_inside(t['K1'], t['K2'], t['c_loo'], t['w_loo'])
    if p_inside(t['K1'], t['K2'], t['c_loo'], t['w_loo'] / (1 + 3.0)) < need:
        return float('nan')
    if pin >= need:
        return 0.0
    lo_, hi_ = 0.0, 3.0
    for _ in range(60):
        m_ = (lo_ + hi_) / 2
        if p_inside(t['K1'], t['K2'], t['c_loo'], t['w_loo'] / (1 + m_)) < need:
            lo_ = m_
        else:
            hi_ = m_
    return (lo_ + hi_) / 2


def cell_status(ser, e, h):
    """why a (ladder-day, h) cell is or is not a WIDE bracket; the same functions as section 4 (frame_at, fit_rungs, pick_strikes, ask_yes/ask_no)."""
    T = EVENTS[e]['settle']
    i = frame_at(ser, T, h)
    if i is None:
        return 'no live frame', None, None
    rungs = LAD[ser][i]['rungs']
    f = fit_rungs(rungs)
    if f is None:
        return 'no full fit', i, None
    ks = pick_strikes(rungs, f['c'], f['w'], 'WIDE')
    if ks is None or ks[0] >= ks[1]:
        return 'WIDE no strikes', i, None
    t = next((x for x in TRADES if x['e'] == e and x['h'] == h and x['rule'] == 'WIDE'), None)
    if t is None:
        return 'no LOO fit (<5 anchors without the legs)', i, None
    if 'short' not in t:
        return 'fitted, WIDE legs not both quotable with size>=1', i, t
    return 'quotable', i, t


CELLS = {}      # (date, ser, h) -> (status, frame i, trade)
for d_, s_, e_ in LDAYS:
    for h in KH:
        CELLS[(d_, s_, h)] = cell_status(s_, e_, h)
out('')
out('8a. EVERY DECISION CELL (WIDE; ladder-day x h in {8, 4}); SIG = sigma_imp(LOO)/V7 ex-ante; fwd-real = candle-path realised sigma to the settle (ex-post, diagnostic, not a trading input)')
out('%-5s %-7s %2s %-12s %5s | %-44s | %9s %9s %6s %5s %6s %6s %6s | %5s | %s' % ('date', 'series', 'h', 'frame', 'tau', 'status', 'K1', 'K2', 'w/c %', 'SIG', 'imp', 'V7', 'fwd', 'in?', 'SHORT: ask-cost  fees  net  | LONG(SIG<=1/1.2 only): net'))
for d_, s_, e_ in LDAYS:
    for h in KH:
        st, i, t = CELLS[(d_, s_, h)]
        fr = iso(TS[i]) if i is not None else '-'
        tau_ = (EVENTS[e_]['settle'] - TS[i]) / 3600 if i is not None else float('nan')
        if t:
            sh = t.get('short'); lg = t.get('long')
            out('%-5s %-7s %2g %-12s %5.2f | %-44s | %9.5g %9.5g %6.3f %5.2f %6.3f %6.3f %6.3f | %5s | %s | %s' % (d_, NAME[s_], h, fr, tau_, st, t['K1'], t['K2'], 100 * t['w'] / t['c'], t['SIG'], t['sig_loo'], t['v7'], t['rvc'],
                'IN' if t['inside'] else 'out', ('%.3f %.3f %+.3f (break-even x %.1f%%)' % (sh['ask_cost'], sh['fees'], sh['net'], 100 * breakeven(t))) if sh else 'not quotable',
                ('%+.3f' % lg['net']) if (lg and t['SIG'] <= 1 / PRIMARY) else '-'))
        else:
            out('%-5s %-7s %2g %-12s %5.2f | %-44s |' % (d_, NAME[s_], h, fr, tau_, st))
out('')


def sd_se(v):
    v = [x for x in v if x == x]
    if len(v) < 2:
        return float('nan'), float('nan')
    sd = float(np.std(v, ddof=1))
    return sd, sd / math.sqrt(len(v))


def k1_block(date, sers, thr=PRIMARY, label=''):
    cells = [CELLS[(d_, s_, h)][2] for d_, s_, e_ in LDAYS if d_ == date and s_ in sers for h in KH
             if CELLS[(d_, s_, h)][2] is not None and 'short' in CELLS[(d_, s_, h)][2] and CELLS[(d_, s_, h)][2]['SIG'] >= thr]
    byld = {}
    for t in cells:
        byld.setdefault(t['ser'], []).append(t['short']['net'])
    ld = [mean(v) for v in byld.values()]
    sd, se = sd_se(ld)
    return dict(n_cells=len(cells), n_ld=len(ld), cell_mean=mean(t['short']['net'] for t in cells), ld_mean=mean(ld), sd=sd, se=se,
                wins=sum(1 for t in cells if t['short']['net'] > 0), losses=sum(1 for t in cells if t['short']['net'] <= 0), ld_vals=byld)


out('8b. K1 (money): mean net per contract of the short-vol cells (SIG >= %.2f, h in {8,4}), taker at the ask, fees included; unit = ladder-day, then date-mean.  Kill if <= +1.0c.' % PRIMARY)
out('%-26s %-18s | %6s %6s | %10s %10s | %8s %8s | wins/losses | per ladder-day (cents)' % ('sample', 'series set', 'cells', 'l-days', 'cell mean', 'l-day mean', 'sd(ld)', 'SE(ld)'))
K1R = {}
for lab, date in (('DESIGN 12-21 (excluded)', DESIGN), ('EVALUATION 12-22 (1 date)', EVAL)):
    for sl, sers in (('WTI,Brent,gold,silver', KSER),):
        b = k1_block(date, sers)
        K1R[date] = b
        out('%-26s %-18s | %6d %6d | %+9.1fc %+9.1fc | %7.1fc %7.1fc | %d / %d | %s' % (lab, sl, b['n_cells'], b['n_ld'], 100 * b['cell_mean'], 100 * b['ld_mean'], 100 * b['sd'], 100 * b['se'], b['wins'], b['losses'],
            ', '.join('%s %+.1f' % (NAME[k], 100 * mean(v)) for k, v in b['ld_vals'].items()) or 'none'))
bd = k1_block(DESIGN, SER)
out('%-26s %-18s | %6d %6d | %+9.1fc %+9.1fc | (design sample as printed in the idea: all six series, +18.3c, 4 cells / 3 ladder-days)' % ('DESIGN 12-21, all 6 series', 'incl copper,natgas', bd['n_cells'], bd['n_ld'], 100 * bd['cell_mean'], 100 * bd['ld_mean']))
b_all = {d_: k1_block(d_, KSER, thr=-1e9) for d_ in (DESIGN, EVAL)}
out('CONTROL (pre-declared "every cell", no signal filter), WIDE short-vol, 4 series, h in {8,4}:  ' + '; '.join('%s: %d cells / %d l-days, cell mean %+.1fc, l-day mean %+.1fc, wins %d' % (
    d_, b['n_cells'], b['n_ld'], 100 * b['cell_mean'], 100 * b['ld_mean'], b['wins']) for d_, b in b_all.items()))
out('long-vol cells at SIG <= 1/%.2f (pre-declared mirror), 4 series, h in {8,4}:  ' % PRIMARY + '; '.join('%s: %d' % (d_, sum(
    1 for s_ in KSER for h in KH if (d_, s_, h) in CELLS and CELLS[(d_, s_, h)][2] is not None and 'long' in CELLS[(d_, s_, h)][2] and CELLS[(d_, s_, h)][2]['SIG'] <= 1 / PRIMARY)) for d_ in (DESIGN, EVAL)))
out('K1 status for the evaluation sample on 12-22 alone: n = %d ladder-day(s) with a signal cell on %d date; SE of the ladder-day mean = %s; the idea\'s planning sd is 0.36 per series-day (%.0fc), SE on 1 date of ~2 effective series ~ %.0fc.' % (
    K1R[EVAL]['n_ld'], 1, ('%.1fc' % (100 * K1R[EVAL]['se'])) if K1R[EVAL]['se'] == K1R[EVAL]['se'] else 'undefined (n<2)', 36, 36 / math.sqrt(2)))
out('  -> ONE date cannot pass or fail K1: the date-mean is a single number; the idea needs >= 12 dates (about 32 effective observations, SE about 6c) before K1-K4 are read at all.')
out('')

# ---- the 12-22 jump (descriptive), computed from the 30-min snapshot frames: largest frame-to-frame |ln ref| move per K series on each date
JUMP = {}
for ser in KSER:
    p_ = PERP[ser]
    for dd in ('12-21', '12-22'):
        best = None
        for a_, b_ in zip(range(N - 1), range(1, N)):
            if REF[p_][a_] is None or REF[p_][b_] is None or not (OPEN[p_][a_] and OPEN[p_][b_]):
                continue
            if datetime.datetime.fromtimestamp(TS[b_], UTC).strftime('%m-%d') != dd:
                continue
            r_ = math.log((REF[p_][b_][0]) / (REF[p_][a_][0]))
            if best is None or abs(r_) > abs(best[0]):
                best = (r_, TS[a_], TS[b_])
        JUMP[(ser, dd)] = best

# ---- K2
out('8c. K2 (premium): mean over ladder-days of sigma_imp / forward realised sigma (candle path), frames in the 3-6h and 6-12h buckets pooled; kill if <= 1.05 OR fewer than 60% of ladder-days exceed 1.')
out('    sigma_imp = the full-fit (non-LOO) sigma of section 1 (as the original Q1 table uses); ladder-day value = mean over that ladder-day\'s frames in the bucket(s).')


def k2_vals(date, sers, bks):
    res = {}
    for d_, s_, e_ in LDAYS:
        if d_ != date or s_ not in sers:
            continue
        rr = [r for r in SET_ROWS if r['ev'] == e_ and bucket_of(r['tau']) in bks]
        if rr:
            res[s_] = (mean(r['sig'] / r['rvc'] for r in rr), len(rr))
    return res


K2R = {}
out('%-24s %-22s | %-13s | %6s %7s %9s | per ladder-day (ratio [frames])' % ('sample', 'series set', 'buckets', 'l-days', 'mean', 'share>1'))
for lab, date, sers, sl in (('DESIGN 12-21', DESIGN, KSER, 'WTI,Brent,gold,silver'), ('DESIGN 12-21', DESIGN, SER, 'all six (idea basis)'), ('EVALUATION 12-22', EVAL, KSER, 'WTI,Brent,gold,silver'), ('EVALUATION 12-22', EVAL, SER, 'all six (info only)')):
    if date == EVAL and sers is SER:
        sers_ = [s_ for s_ in SER if any(d_ == date and s2 == s_ for d_, s2, _ in LDAYS)]      # only series with a settled 12-22 ladder
    else:
        sers_ = sers
    for bl, bks in (('3-6h', (2,)), ('6-12h', (3,)), ('3-6h+6-12h', (2, 3))):
        v = k2_vals(date, sers_, bks)
        K2R[(date, tuple(sers_), bl)] = v
        if v:
            out('%-24s %-22s | %-13s | %6d %7.2f %5d/%-3d | %s' % (lab, sl, bl, len(v), mean(x[0] for x in v.values()), sum(1 for x in v.values() if x[0] > 1), len(v),
                ', '.join('%s %.2f [%d]' % (NAME[k], x[0], x[1]) for k, x in v.items())))
out('    (design sample in the idea: 2.24 [3-6h] and 1.75 [6-12h], 6 of 6 series > 1 = the all-six rows above; the two-bucket pooled row is the literal K2 wording.)')
v = K2R[(EVAL, tuple(KSER), '3-6h+6-12h')]
out('K2 reading on 12-22: mean %.2f over %d ladder-days, %d of %d above 1 -> by itself it is %s the kill thresholds (> 1.05 and >= 60%% above 1); ONE date, 4 co-moving ladder-days.' % (
    mean(x[0] for x in v.values()), len(v), sum(1 for x in v.values() if x[0] > 1), len(v), 'on the SURVIVE side of' if (mean(x[0] for x in v.values()) > 1.05 and sum(1 for x in v.values() if x[0] > 1) / len(v) >= 0.6) else 'on the KILL side of'))
_a2 = [mean(x[0] for x in K2R[(EVAL, tuple(KSER), b_)].values()) for b_ in ('3-6h', '6-12h')]
out('    alternative pooling of the same two buckets (mean of the two bucket means): 12-22 %.2f; design (4 series) %.2f.  Either way >1.05 on 12-22; the 6-12h bucket alone is %.2f (3 of 4 ladder-days above 1, WTI %.2f).' % (
    mean(_a2), mean([mean(x[0] for x in K2R[(DESIGN, tuple(KSER), b_)].values()) for b_ in ('3-6h', '6-12h')]), _a2[1], K2R[(EVAL, tuple(KSER), '6-12h')]['KXWTI'][0]))
out('NOTE: on 12-22 the crude perps jumped inside ONE 30-min frame: ' + '; '.join('%s %+.2f%% (%s to %s)' % (NAME[s_], 100 * JUMP[(s_, '12-22')][0], iso(JUMP[(s_, '12-22')][1]), iso(JUMP[(s_, '12-22')][2])) for s_ in ('KXWTI', 'KXBRENTD'))
    + ' (cause not identified in this note).  That is the realised variance a short-vol seller loses on; it is NOT one of the K4 event types (EIA Wednesday, OPEC, FOMC), so K4 does not count it.')
out('')

# ---- K3
_chk = [breakeven(t) for t in TRADES if t['rule'] == 'WIDE' and 'short' in t]
assert len(_chk) == len(XB) and all((a == b) or (a != a and b != b) or abs(a - b) < 1e-12 for a, b in zip(_chk, XB)), 'break-even replica differs from section 4'
out('8d. K3 (cost): (i) mean break-even vol overstatement x of the cells > 10%, or (ii) fewer than 60% of the 8h and 4h decision frames give a quotable two-sided WIDE bracket (leg size >= 1).')
out('    (the break-even replica reproduces section 4\'s %d values exactly: asserted)  "cells" is not defined further in the idea, so BOTH readings are printed: A = every quotable cell, B = the SIG>=1.20 short-vol cells.' % len(XB))
out('%-22s %-22s | %8s %8s | %-22s | %-22s' % ('sample', 'series set', 'frames', 'quotable', 'x, A: all quotable cells', 'x, B: signal cells'))
K3R = {}
for lab, date, sers, sl in (('DESIGN 12-21', DESIGN, KSER, 'WTI,Brent,gold,silver'), ('DESIGN 12-21', DESIGN, SER, 'all six (idea basis)'), ('EVALUATION 12-22', EVAL, KSER, 'WTI,Brent,gold,silver')):
    keys = [(d_, s_, h) for d_, s_, e_ in LDAYS if d_ == date and s_ in sers for h in KH]
    q = [CELLS[k][2] for k in keys if CELLS[k][0] == 'quotable']
    xa = [breakeven(t) for t in q]
    xb = [breakeven(t) for t in q if t['SIG'] >= PRIMARY]
    K3R[(date, sl)] = (len(keys), len(q), mean(xa), mean(xb), len(xb))
    out('%-22s %-22s | %8d %5d (%3.0f%%) | %6.1f%% (n=%d, median %.1f%%) | %s' % (lab, sl, len(keys), len(q), 100 * len(q) / len(keys), 100 * mean(xa), len(xa), 100 * float(np.median(xa)) if xa else float('nan'),
        ('%6.1f%% (n=%d)' % (100 * mean(xb), len(xb))) if xb else 'n=0'))
xl = [x for x in XB]
out('    (legacy figure in the idea: 6.6%% = mean over ALL 8 WIDE quotable cells at h in {8,4,2,1} on 12-21, six series; this run\'s section 4 pools both dates: %d cells, mean %.1f%%)' % (len(XB), 100 * mean(XB)))
out('    non-quotable / unfitted decision frames, with the reason:')
for d_, s_, e_ in LDAYS:
    if d_ in (DESIGN, EVAL) and s_ in KSER:
        bad = [(h, CELLS[(d_, s_, h)][0]) for h in KH if CELLS[(d_, s_, h)][0] != 'quotable']
        if bad:
            out('      %s %-6s %s' % (d_, NAME[s_], '; '.join('%gh: %s' % b for b in bad)))
out('')

# ---- K4
out('8e. K4 (event days): on every ladder-day with an EIA Wednesday print, an OPEC meeting or an FOMC decision inside the window, mean net of the short-vol cells < -10c => kill the short side.')
EIA_DATES = ['12-23']      # given by the lead: 12-23 (Wednesday) is the EIA print date; 12-22 (Tuesday) was not.  No OPEC / FOMC date inside 12-21..12-22 is known to this note (not looked up).
out('eligible event ladder-days among the settled ones: %d  (12-21 Mon, 12-22 Tue: no EIA print; EIA print dates considered: %s, whose ladders have not settled yet).  K4 has NO observation yet.' % (
    sum(1 for d_, s_, e_ in LDAYS if d_ in EIA_DATES), EIA_DATES))
out('For information only (NOT K4): 12-22 had an unscheduled 30-min crude jump (see 8c NOTE and 8f); its short-vol cells are in 8a / 8b.  Re-labelling 12-22 as an event day after seeing it would be a post-hoc change of K4 and is NOT done here.')
out('')

# ---- 8f: the jump, descriptive
out('8f. DESCRIPTIVE: the largest 30-min frame move (perp ref, venue open both frames) and the largest hourly candle move (END label, close = last trade) of each K series on 12-21 and 12-22, the latter in units of the V7 hourly sd known at the start of that hour')
for ser in KSER:
    out('  30-min frames, %-6s: ' % NAME[ser] + '; '.join('%s %+.2f%% (%s to %s)' % (dd, 100 * JUMP[(ser, dd)][0], iso(JUMP[(ser, dd)][1]), iso(JUMP[(ser, dd)][2])) for dd in ('12-21', '12-22') if JUMP.get((ser, dd))))
for ser in KSER:
    p = PERP[ser]
    cm = {int(c[0]): c[4] for c in CAND[p]}
    for dd in (datetime.date(2026, 12, 21), datetime.date(2026, 12, 22)):
        base = int(datetime.datetime(dd.year, dd.month, dd.day, tzinfo=UTC).timestamp())
        best = None
        for k in range(1, 24):
            a, b = base + 3600 * (k - 1), base + 3600 * k
            if a in cm and b in cm:
                v7, _ = v7_asof(p, a)
                z = math.log(cm[b] / cm[a]) / (v7 * math.sqrt(1 / HRS))
                if best is None or abs(z) > abs(best[1]):
                    best = (b, z, math.log(cm[b] / cm[a]))
        out('  %-6s %s: largest hourly move ends %s, ln return %+.2f%% = %+.1f hourly sd (V7)' % (NAME[ser], dd.strftime('%m-%d'), iso(best[0]), 100 * best[2], best[1]) if best else '  %s no candles' % NAME[ser])
out('')

# =========================================================================================================================
# 9. LADDERFAIR-106 scorecard extended: crude ladders, every settled ladder-day, h in {8,4,2}
# =========================================================================================================================
out('=' * 110)
out('9. LADDERFAIR-106 SCORECARD EXTENDED (crude: WTI and Brent, every settled ladder-day = %s), horizons settle-8h / -4h / -2h' % ', '.join('%s %s' % (d_, NAME[s_]) for d_, s_, _ in LDAYS if s_ in ('KXWTI', 'KXBRENTD')))
out('ladder mid = (yb+ya)/2 of every rung with both sides quoted and spread <= 5c, at the latest frame at or before settle-h (and not more than 1 h earlier: the 106 frame rule; NOT gated on the 108 live flag);')
out('perp-implied digital = zero-drift lognormal  Phi((ln(L/K) - 0.5 sd^2)/sd), sd = V7 * sqrt(tau/8760), L = perp ref/cs of the SAME frame, V7 = section 2 v7_asof (trailing 7 d of consecutive-hour candle closes <= frame ts); outcome = YES iff S* > K, from the settled interval.')
SCH = (8.0, 4.0, 2.0)
SOBS = []
FRM = []
for d_, s_, e_ in LDAYS:
    if s_ not in ('KXWTI', 'KXBRENTD'):
        continue
    p = PERP[s_]
    T = EVENTS[e_]['settle']
    for h in SCH:
        cands = [i for i in range(N) if TS[i] <= T - h * 3600 and TS[i] > T - h * 3600 - 3600 and e_ in set(m['event'] for m in SN[i]['markets'] if m['series'] == s_)]
        if not cands or REF[p][cands[-1]] is None:
            continue
        i = cands[-1]
        ref, cs = REF[p][i]
        Lv = ref / cs
        tau = (T - TS[i]) / 3600.0
        v7, n7 = v7_asof(p, TS[i])
        opn = OPEN[p][i]
        nr = ntw = 0
        for m in SN[i]['markets']:
            if m['event'] != e_ or not m.get('strike') or m['strike'].get('floor') is None:
                continue
            nr += 1
            yb, ya = m.get('yb'), m.get('ya')
            if not (yb is not None and ya is not None and yb > 0 and ya > 0 and ya - yb <= SPREAD_MAX + 1e-9):
                continue
            ntw += 1
            K = float(m['strike']['floor'])
            sd = v7 * math.sqrt(max(tau, 1e-6) / HRS)
            fp = float(norm.cdf((math.log(Lv / K) - 0.5 * sd * sd) / sd))
            SOBS.append(dict(date=d_, ser=s_, h=h, K=K, mid=(yb + ya) / 2, fp=fp, y=yes_outcome(e_, K), tau=tau, ld=(d_, s_)))
        FRM.append((d_, s_, h, i, tau, Lv, v7, n7, opn, nr, ntw))
out('')
out('%-5s %-6s %2s | %-12s %5s | %9s %6s %4s | rungs two-sided<=5c' % ('date', 'series', 'h', 'frame', 'tau', 'perp L', 'V7', 'open'))
for d_, s_, h, i, tau, Lv, v7, n7, opn, nr, ntw in FRM:
    out('%-5s %-6s %2g | %-12s %5.2f | %9.4f %6.3f %4d | %d of %d' % (d_, NAME[s_], h, iso(TS[i]), tau, Lv, v7, opn, ntw, nr))
out('')


def brier(rows, key):
    return mean((r[key] - r['y']) ** 2 for r in rows)


out('9a. OVERALL Brier on the same rung set (lower is better; D = ladder - perp, positive = the perp-implied digital is better)')
out('%-12s | %5s %4s | %9s %9s %9s | ladder-days where perp better (per-ladder-day mean Brier)' % ('horizon', 'rungs', 'l-d', 'B ladder', 'B perp V7', 'D'))
for hl, hs in (('h=8', (8.0,)), ('h=4', (4.0,)), ('h=2', (2.0,)), ('pooled 8/4/2', SCH)):
    rr = [r for r in SOBS if r['h'] in hs]
    lds = sorted(set(r['ld'] for r in rr))
    better = sum(1 for ld in lds if brier([r for r in rr if r['ld'] == ld], 'fp') < brier([r for r in rr if r['ld'] == ld], 'mid'))
    out('%-12s | %5d %4d | %9.4f %9.4f %+9.4f | %d of %d' % (hl, len(rr), len(lds), brier(rr, 'mid'), brier(rr, 'fp'), brier(rr, 'mid') - brier(rr, 'fp'), better, len(lds)))
out('per ladder-day x horizon (cross-check: the 12-21 h=4 and h=2 rows must equal ladderfair106_scorecard.out.txt "all" rows: WTI 9 rungs 0.0392/0.0257 and 6 rungs 0.0928/0.1428; Brent 6 rungs 0.1323/0.0443 and 4 rungs 0.0554/0.0939):')
for ld in sorted(set(r['ld'] for r in SOBS)):
    for h in SCH:
        rr = [r for r in SOBS if r['ld'] == ld and r['h'] == h]
        if rr:
            out('   %s %-6s h=%g: %2d rungs  B ladder %.4f  B perp %.4f  D %+.4f' % (ld[0], NAME[ld[1]], h, len(rr), brier(rr, 'mid'), brier(rr, 'fp'), brier(rr, 'mid') - brier(rr, 'fp')))
out('per ladder-day (pooled 8/4/2):  ' + '; '.join('%s %s: B ladder %.4f, B perp %.4f (%d rungs)' % (ld[0], NAME[ld[1]], brier([r for r in SOBS if r['ld'] == ld], 'mid'), brier([r for r in SOBS if r['ld'] == ld], 'fp'),
    len([r for r in SOBS if r['ld'] == ld])) for ld in sorted(set(r['ld'] for r in SOBS))))
out('')
EDG = [0.0, 0.15, 0.35, 0.65, 0.85, 1.0001]
BN = ['0-0.15', '0.15-0.35', '0.35-0.65', '0.65-0.85', '0.85-1']


def calib_table(rows, title):
    out(title)
    out('%-10s | %5s %6s %5s | %8s %8s %8s | %9s %9s %9s | %-28s | YES' % ('mid bucket', 'rungs', 'l-days', 'l-d*h', 'mean mid', 'mean perp', 'YES rate', 'B ladder', 'B perp', 'D=lad-perp', 'l-days perp better (of l-days)'))
    for a, b, nm in zip(EDG, EDG[1:], BN):
        rr = [r for r in rows if a <= r['mid'] < b]
        if not rr:
            out('%-10s | %5d' % (nm, 0))
            continue
        lds = sorted(set(r['ld'] for r in rr))
        better = sum(1 for ld in lds if brier([r for r in rr if r['ld'] == ld], 'fp') < brier([r for r in rr if r['ld'] == ld], 'mid'))
        ties = sum(1 for ld in lds if abs(brier([r for r in rr if r['ld'] == ld], 'fp') - brier([r for r in rr if r['ld'] == ld], 'mid')) < 1e-12)
        out('%-10s | %5d %6d %5d | %8.3f %8.3f %8.3f | %9.4f %9.4f %+9.4f | %d of %d%s | %d' % (nm, len(rr), len(lds), len(set((r['ld'], r['h']) for r in rr)), mean(r['mid'] for r in rr), mean(r['fp'] for r in rr), mean(r['y'] for r in rr),
            brier(rr, 'mid'), brier(rr, 'fp'), brier(rr, 'mid') - brier(rr, 'fp'), better, len(lds), (' (%d tie)' % ties) if ties else '', sum(r['y'] for r in rr)))


calib_table(SOBS, '9b. CALIBRATION BY LADDER-MID BUCKET, horizons 8/4/2 pooled, 4 crude ladder-days (rungs of one ladder at one horizon share ONE outcome; 3 horizons of one ladder-day are nested; effective n is the ladder-day count in column 3, not the rung count)')
out('')
for h in SCH:
    calib_table([r for r in SOBS if r['h'] == h], '9c. same, h = %g only' % h)
    out('')
for d_ in (DESIGN, EVAL):
    calib_table([r for r in SOBS if r['date'] == d_], '9d. same, settle date %s only (horizons pooled)%s' % (d_, '  [design date]' if d_ == DESIGN else '  [first evaluation date]'))
    out('')
nb = [(nm, [r for r in SOBS if a <= r['mid'] < b]) for a, b, nm in zip(EDG, EDG[1:], BN)]
winb = [nm for nm, rr in nb if rr and brier(rr, 'fp') < brier(rr, 'mid')]
out('9e. READ: buckets (pooled 8/4/2) where the perp-implied digital has the lower Brier: %s.  Counts are rungs, but each bucket contains at most %d ladder-days; see the l-days columns.' % (', '.join(winb) if winb else 'none', len(set(r['ld'] for r in SOBS))))
out('    WARNING: the four ladder-days are two subjects at best (WTI and Brent move together: both +2% in the same hour on 12-22; 12-21 and 12-22 are two dates), rungs within a ladder are one outcome, horizons are nested.  A bucket cell with 3-4 ladder-days is a description, not a test.')
out('')

# =========================================================================================================================
# 10. perp-to-settle gap for each settled crude daily
# =========================================================================================================================
out('=' * 110)
out('10. PERP-TO-SETTLE GAP: perp ref/cs at settle-4h, settle-1h, settle-10min vs the interval (lo, hi] the daily settled in; plus the ladder centre (0.5 crossing of two-sided mids, spread <= 10c, 106 method) in the latest frame at or before the same time')
out('source = 2-min tape row (union of live tape and the 106 archive) if its age <= 300 s, else the latest 30-min snapshot frame (age shown), else n/a; "candle" = the hourly candle close at the last full hour at or before the time (END label, close = last trade at that ts).')
out('gap vs interval = 0 if lo < ref <= hi, else ref - hi (above) or ref - lo (below); ref - mid = ref minus the interval midpoint (S* is somewhere inside (lo, hi], width 0.5).  WTI settles at 19:30Z (= close - 4h, not verified from the rule text), Brent at 22:00Z.')
out('%-5s %-6s %-8s %-12s | %-9s %9s | %-19s %9s %8s %8s | %-26s | %-12s %6s %8s %8s' % ('date', 'series', 'target', 'time', 'source', 'perp ref', 'interval (lo,hi]', 'vs inter', 'ref-mid', 'candle', 'snapshot frame / its ref', 'ladder centre', '', 'c-ref(f)', 'c vs int'))
GAP = []
for d_, s_, e_ in LDAYS:
    if s_ not in ('KXWTI', 'KXBRENTD'):
        continue
    p = PERP[s_]
    T = EVENTS[e_]['settle']
    lo, hi = INTERVAL[e_]
    cs = REF[p][next(i for i in range(N) if REF[p][i])][1]
    for lab, sec in (('-4h', 4 * 3600), ('-1h', 3600), ('-10min', 600)):
        g = T - sec
        # tape
        j = bisect.bisect_right(TTS[p], g) - 1
        src, val, age = None, None, None
        if j >= 0 and g - TTS[p][j] <= 300:
            src, val, age = 'tape', TAPE[p][j][4] / cs, g - TTS[p][j]
        # snapshot
        k = max((i for i in range(N) if TS[i] <= g and REF[p][i] is not None), default=None)
        if val is None and k is not None:
            src, val, age = 'snapshot', REF[p][k][0] / REF[p][k][1], g - TS[k]
        # candle
        cj = bisect.bisect_right(CTS[p], g) - 1
        cval = (CAND[p][cj][4] / cs, g - CTS[p][cj]) if cj >= 0 else None
        # ladder centre in latest frame <= g with the event
        kk = max((i for i in range(N) if TS[i] <= g and any(m['event'] == e_ for m in SN[i]['markets'])), default=None)
        cen, cref = None, None
        if kk is not None:
            rs = sorted((float(m['strike']['floor']), (m['yb'] + m['ya']) / 2) for m in SN[kk]['markets'] if m['event'] == e_ and m.get('strike') and m['strike'].get('floor') is not None and m.get('yb') and m.get('ya') and m['ya'] - m['yb'] <= 0.10 + 1e-9)
            for (k1, p1), (k2, p2) in zip(rs, rs[1:]):
                if p1 >= 0.5 > p2:
                    cen = k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
                    break
            cref = REF[p][kk][0] / REF[p][kk][1] if REF[p][kk] else None
        gap = 0.0 if (val is not None and lo < val <= hi) else (None if val is None else (val - hi if val > hi else val - lo))
        GAP.append((d_, s_, lab, val, gap))
        cgap = None if cen is None else (0.0 if lo < cen <= hi else (cen - hi if cen > hi else cen - lo))
        out('%-5s %-6s %-8s %-12s | %-9s %9.3f | (%7.2f,%7.2f] %9s %+8.3f %8s | %-26s | %12s %6s %+8s %8s' % (
            d_, NAME[s_], lab, iso(g), '%s %ds' % (src, age) if src else 'n/a', val if val is not None else float('nan'), lo, hi, ('inside' if gap == 0 else '%+.3f' % gap) if gap is not None else 'n/a',
            (val - (lo + hi) / 2) if val is not None else float('nan'), ('%.3f (%dm)' % (cval[0], cval[1] // 60)) if cval else 'n/a',
            ('%s / %.3f' % (iso(TS[kk]), cref)) if kk is not None and cref else 'n/a', ('%.3f' % cen) if cen is not None else 'n/a', '', ('%+.3f' % (cen - cref)) if (cen is not None and cref) else 'n/a',
            ('inside' if cgap == 0 else '%+.3f' % cgap) if cgap is not None else 'n/a'))
out('')
out('summary of the signed gap, perp ref minus nearest interval edge (inside = 0):')
for lab in ('-4h', '-1h', '-10min'):
    xs = [(d_, NAME[s_], g_) for d_, s_, l_, v_, g_ in GAP if l_ == lab and g_ is not None]
    out('  settle%-7s %s' % (lab, '; '.join('%s %s %s' % (d_, s_, 'inside' if g_ == 0 else '%+.3f' % g_) for d_, s_, g_ in xs)))
out('(4 crude ladder-days; WTI and Brent co-move; the gaps are signed levels in USD/bbl, not model sd.)')


# =========================================================================================================================
# ===========  INTERIM 12-24 ADDITION: section 8g, the 12-23 evaluation date (first EIA Wednesday = first K4 observation)  ===========
# Everything above is the 12-23 interim script unchanged (its 8b-8e blocks are still hard-wired to 12-21/12-22 and say "K4 has NO observation yet": 8g supersedes that line).
# Nothing here changes a rule, threshold or kill condition of LADDERFAIR-108.
# =========================================================================================================================
out('=' * 110)
out('8g. 12-23 EVALUATION DATE (Wednesday, EIA weekly petroleum status release = the first K4 event day).  MONITORING ONLY, NON-BINDING.  Same rule WIDE / LOO / h in {8,4} / SIG >= %.2f / taker at the ask.' % PRIMARY)
E3 = '12-23'
for d_ in (EVAL, E3):
    b = k1_block(d_, KSER)
    cells_ = [(s_, h) for s_ in KSER for h in KH if (d_, s_, h) in CELLS and CELLS[(d_, s_, h)][2] is not None and 'short' in CELLS[(d_, s_, h)][2] and CELLS[(d_, s_, h)][2]['SIG'] >= PRIMARY]
    out('K1 %s: %d signal cells / %d ladder-days; cell mean %+.1fc, ladder-day mean %+.1fc, wins/losses %d/%d; per ladder-day: %s' % (d_, b['n_cells'], b['n_ld'], 100 * b['cell_mean'], 100 * b['ld_mean'], b['wins'], b['losses'],
        ', '.join('%s %+.1f' % (NAME[k], 100 * mean(v)) for k, v in b['ld_vals'].items())))
    out('   cells: ' + '; '.join('%s %gh net %+.1fc (SIG %.2f)' % (NAME[s_], h, 100 * CELLS[(d_, s_, h)][2]['short']['net'], CELLS[(d_, s_, h)][2]['SIG']) for s_, h in cells_))
b22, b23 = k1_block(EVAL, KSER), k1_block(E3, KSER)
out('K1 two evaluation dates pooled: date-mean of ladder-day means = %+.2fc (12-22 %+.1fc, 12-23 %+.1fc); all signal cells pooled (%d cells) mean %+.2fc.  Two dates, ~7 ladder-days: undecidable (needs >= 12 dates; K1 line +1.0c).' % (
    100 * (b22['ld_mean'] + b23['ld_mean']) / 2, 100 * b22['ld_mean'], 100 * b23['ld_mean'], b22['n_cells'] + b23['n_cells'],
    100 * (b22['cell_mean'] * b22['n_cells'] + b23['cell_mean'] * b23['n_cells']) / (b22['n_cells'] + b23['n_cells'])))
b_all23 = k1_block(E3, KSER, thr=-1e9)
out('CONTROL 12-23 (every quotable cell, no signal filter): %d cells / %d l-days, cell mean %+.1fc, l-day mean %+.1fc, wins %d' % (b_all23['n_cells'], b_all23['n_ld'], 100 * b_all23['cell_mean'], 100 * b_all23['ld_mean'], b_all23['wins']))
out('')
out('K2 (premium) on 12-23, 4 series, ladder-day mean of sigma_imp / forward realised (candle path), per bucket and pooled 3-6h+6-12h:')
for bl, bks in (('3-6h', (2,)), ('6-12h', (3,)), ('3-6h+6-12h', (2, 3))):
    v = k2_vals(E3, KSER, bks)
    out('   12-23 %-11s l-days %d mean %.2f share>1 %d/%d | %s' % (bl, len(v), mean(x[0] for x in v.values()), sum(1 for x in v.values() if x[0] > 1), len(v), ', '.join('%s %.2f [%d]' % (NAME[k], x[0], x[1]) for k, x in v.items())))
v22 = k2_vals(EVAL, KSER, (2, 3)); v23 = k2_vals(E3, KSER, (2, 3))
allv = [x[0] for x in list(v22.values()) + list(v23.values())]
out('   K2 two dates pooled (8 ladder-days, literal bucket pooling): mean %.2f, %d of %d above 1 -> %s the kill thresholds (<= 1.05 or < 60%% above 1).  Date means: 12-22 %.2f, 12-23 %.2f.' % (
    mean(allv), sum(1 for a in allv if a > 1), len(allv), 'SURVIVE side of' if (mean(allv) > 1.05 and sum(1 for a in allv if a > 1) / len(allv) >= 0.6) else 'KILL side of', mean(x[0] for x in v22.values()), mean(x[0] for x in v23.values())))
out('')
keys = [(E3, s_, h) for s_ in KSER for h in KH]
q = [CELLS[k][2] for k in keys if CELLS[k][0] == 'quotable']
xa = [breakeven(t) for t in q]
xb = [breakeven(t) for t in q if t['SIG'] >= PRIMARY]
out('K3 (cost) on 12-23: quotable %d of %d decision frames (%.0f%%); break-even overstatement all quotable cells %.1f%% (n=%d), signal cells %.1f%% (n=%d).  Non-quotable: %s' % (
    len(q), len(keys), 100 * len(q) / len(keys), 100 * mean(xa), len(xa), 100 * mean(xb), len(xb), '; '.join('%s %gh %s' % (NAME[k[1]], k[2], CELLS[k][0]) for k in keys if CELLS[k][0] != 'quotable')))
out('')
out('K4 (event days) on 12-23, the first EIA Wednesday observation: kill the short side if the mean net of the short-vol cells on every event ladder-day is below -10c.')
ev_ld = b23['ld_vals']
out('   ladder-day means: ' + ', '.join('%s %+.1fc' % (NAME[k], 100 * mean(v)) for k, v in ev_ld.items()))
out('   (A) ladder-day mean (the unit K1 uses): %+.2fc -> %s -10c;   (B) cell mean: %+.2fc -> %s -10c.   n = 1 event date, 3 ladder-days, 4 cells.' % (
    100 * b23['ld_mean'], 'BELOW' if b23['ld_mean'] < -0.10 else 'above', 100 * b23['cell_mean'], 'BELOW' if b23['cell_mean'] < -0.10 else 'above'))
out('   The two aggregations straddle the line.  K4 does not say which unit it uses; read per ladder-day, silver (-77.5c) is below -10c and WTI (+23.9c) and gold (+20.6c) are not.  The whole loss is one cell: silver 8h, bracket 40.25-41.75, settle in (42.00, 42.25], i.e. above the bracket top.')
out('   One event date cannot decide K4 (needs the same sign on repeated EIA / OPEC / FOMC days); no verdict, no rule change.  Next EIA date: 12-30 (STORAGE-312 holiday calendar).')
