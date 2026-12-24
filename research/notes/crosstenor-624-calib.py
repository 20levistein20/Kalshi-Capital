#!/usr/bin/env python3
"""CROSSTENOR-624 - realised-outcome calibration of the commodity ladders by TENOR CLASS and TIME-TO-CLOSE (favourite-longshot by tenor), net of taker fees.
Read-only on data/.  Run:  python3 -I research/notes/crosstenor-624-calib.py > research/notes/crosstenor-624-calib.out.txt   (deterministic; seed 624)

DESIGN (fixed before any outcome was joined to a price, 2026-12-24 ~12:55Z):
  * universe = every commodity `greater`-strike ladder in data/snaps whose event has a KNOWN settle interval (lo, hi] (YES iff settle > K).
    Tenor classes (the only ones the ledger can ever have a settled print for as of 12-24 12:55Z):
        daily_pv      KXWTI KXBRENTD KXGOLDD KXSILVERD KXCOPPERD KXNATGASD   (perp-linked price ladders, settle dates 12-21..12-23)
        daily_retail  KXAAAGASD KXDIESELD                                     (AAA survey, settle dates 12-20..12-23; 12-24 pending)
        weekly_retail KXAAAGASW KXDIESELW                                     (AAA survey weekly, 12-21 only)
        weekly_data   KXHORMUZWEEKLY KXHORMUZPEAK KXEIACRUDEW KXSPRLVL        (non-price weekly releases; 4 prints)
    NOT AVAILABLE (0 settled prints): weekly PRICE ladders (first settle 12-24 18:45Z-22:00Z), month-end/year-end ladders (first settle 12-31).
  * unit = PRINT (one event = one settle value; rungs of one ladder share it).  Within a print, observations in a time-to-close bucket
    (nested 30-min frames x rungs) are averaged with equal weight; classes average over prints with equal weight; 90% CIs are print-cluster bootstraps.
    A second, coarser cluster (settle DATE within class) is printed beside it, since metals/crude co-move.
  * taker side: YES at ya (size yas) or NO at 1-yb (size ybs); observation kept when ask in band, same-side spread <= 5c, ask size >= 1.
  * fee: engine/fees.py kalshi_fee on a 100-lot, per contract: ceil(0.07*100*p*(1-p) to the cent)/100.
  * outcomes: settle intervals from the ledger's settled.json (rung results of watched ids) plus public get_market `result` (status finalized),
    fetched 2026-12-24T12:53Z-12:54Z; the daily_pv intervals are the ones listed in ladderfair-109-favourites.py (themselves get_market results) and are
    cross-checked here against settled.json and against the spot re-fetches listed in SPOT.
"""
import json, gzip, glob, math, os, random, bisect, sys, collections
from datetime import datetime, timezone

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
random.seed(624)
NOW = datetime(2026, 12, 24, 12, 55, tzinfo=timezone.utc).timestamp()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%MZ')

# ------------------------------------------------------------------ outcomes
# daily_pv intervals (lo, hi]; source: research/notes/ladderfair-109-favourites.py INTERVAL (public get_market results), cross-checked below
PV = {
    ('KXWTI', '12-21'): (81.49, 81.99), ('KXBRENTD', '12-21'): (88.50, 89.00), ('KXGOLDD', '12-21'): (3618, 3628),
    ('KXSILVERD', '12-21'): (42.00, 42.25), ('KXCOPPERD', '12-21'): (5.48, 5.50), ('KXNATGASD', '12-21'): (3.130, 3.135),
    ('KXWTI', '12-22'): (83.99, 84.49), ('KXBRENTD', '12-22'): (91.50, 92.00), ('KXGOLDD', '12-22'): (3590, 3600),
    ('KXSILVERD', '12-22'): (41.50, 41.75), ('KXCOPPERD', '12-22'): (5.46, 5.48), ('KXNATGASD', '12-22'): (3.160, 3.165),
    ('KXWTI', '12-23'): (80.99, 81.49), ('KXBRENTD', '12-23'): (88.00, 88.50), ('KXGOLDD', '12-23'): (3619, 3629),
    ('KXSILVERD', '12-23'): (42.00, 42.25), ('KXCOPPERD', '12-23'): (5.50, 5.52), ('KXNATGASD', '12-23'): (3.175, 3.180),
}
# other intervals: from public get_market `result`, fetched 2026-12-24T12:53:30Z-12:54:31Z in this session (rung: result)
EXT_RES = {
    'KXAAAGASW-26DEC21': {3.34: 1, 3.35: 0, 3.38: 0},
    'KXAAAGASD-26DEC20': {3.34: 1, 3.345: 0},
    'KXAAAGASD-26DEC21': {3.335: 1, 3.34: 1, 3.345: 0},
    'KXDIESELD-26DEC20': {5.055: 1, 5.06: 0},
    'KXDIESELW-26DEC21': {5.02: 1, 5.04: 0},          # 5.02 yes is also in settled.json
    'KXHORMUZWEEKLY-26DEC20': {25: 1, 27: 0},
    'KXHORMUZPEAK-26DEC20': {5: 1, 6: 1, 7: 0},
    'KXEIACRUDEW-26DEC23': {421: 1, 422: 1, 423: 1, 424: 0},
    'KXSPRLVL-26DEC23': {259: 1, 260: 0},
}
# spot re-fetches of daily_pv boundaries, filled after the get_market calls (ticker suffix: result)
SPOT = {}
spot_path = os.path.join(R, 'research', 'notes', 'crosstenor-624-spot.json')
if os.path.exists(spot_path):
    SPOT = json.load(open(spot_path))

CLASS = {'KXWTI': 'daily_pv', 'KXBRENTD': 'daily_pv', 'KXGOLDD': 'daily_pv', 'KXSILVERD': 'daily_pv', 'KXCOPPERD': 'daily_pv',
         'KXNATGASD': 'daily_pv', 'KXAAAGASD': 'daily_retail', 'KXDIESELD': 'daily_retail', 'KXAAAGASW': 'weekly_retail',
         'KXDIESELW': 'weekly_retail', 'KXHORMUZWEEKLY': 'weekly_data', 'KXHORMUZPEAK': 'weekly_data', 'KXEIACRUDEW': 'weekly_data',
         'KXSPRLVL': 'weekly_data'}

def fee(p, C=100):
    raw = 0.07 * C * p * (1 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0) / C if raw > 0 else 0.0

# ------------------------------------------------------------------ frames
files = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '2026-12-*', '*.json.gz')))
FR = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'):
        FR.append(d)
FR.sort(key=lambda d: d['ts'])
settled = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))

# event table from frames
EV = {}     # event -> dict(series, close, rungs{K:set(ids)})
for d in FR:
    for m in d['markets']:
        if m.get('cat') != 'commodities' or m['series'] not in CLASS:
            continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater':
            continue
        e = EV.setdefault(m['event'], dict(series=m['series'], close=m['close'], rungs={}))
        e['rungs'][float(st['floor'])] = m['id']

def ev_date(event, close):
    return datetime.fromtimestamp(close, timezone.utc).strftime('%m-%d')

def settle_ts(series, close):
    return close - 4 * 3600 if series == 'KXWTI' else close      # KXWTI event close is 23:30Z, ICE settle 19:30Z (LADDERFAIR-104)

# resolve intervals per event
INTERVAL = {}
src = {}
for ev, e in EV.items():
    s = e['series']; base = ev[2:]
    if s in ('KXWTI', 'KXBRENTD', 'KXGOLDD', 'KXSILVERD', 'KXCOPPERD', 'KXNATGASD'):
        dd = base.split('-')[1][3:7]            # 26DEC2117 -> DEC21
        key = (s, '12-' + base.split('-')[1][5:7])
        if key in PV:
            INTERVAL[ev] = PV[key]; src[ev] = 'ladderfair-109 INTERVAL'
    elif base in EXT_RES:
        res = EXT_RES[base]
        lo = max([k for k, v in res.items() if v == 1], default=None)
        hi = min([k for k, v in res.items() if v == 0], default=None)
        INTERVAL[ev] = (lo, hi); src[ev] = 'get_market 12-24'
# settled.json (ledger) intervals
led = collections.defaultdict(dict)
for k, (r, t) in settled.items():
    ev = k.rsplit('-', 1)[0]
    try:
        K = float(k.rsplit('-', 1)[1].lstrip('T'))
    except Exception:
        continue
    led[ev][K] = int(round(r))
for ev, res in led.items():
    if ev in EV and ev not in INTERVAL:
        lo = max([k for k, v in res.items() if v == 1], default=None)
        hi = min([k for k, v in res.items() if v == 0], default=None)
        if lo is not None and hi is not None:
            INTERVAL[ev] = (lo, hi); src[ev] = 'ledger settled.json'

def win_yes(ev, K):
    lo, hi = INTERVAL[ev]
    assert K <= lo or K >= hi, ('rung inside settle interval', ev, K, lo, hi)
    return 1 if K <= lo else 0

out = []
def P(*a):
    print(' '.join(str(x) for x in a))

P('=' * 118)
P('CROSSTENOR-624 realised-outcome calibration by tenor class and time-to-close.  frames %d (%s to %s), settled.json rung results %d' % (len(FR), iso(FR[0]['ts']), iso(FR[-1]['ts']), len(settled)))
P('=' * 118)

# ---- 0a. consistency checks of outcomes
bad = 0; chk = 0
for ev, res in led.items():
    if ev in INTERVAL:
        for K, v in res.items():
            chk += 1
            if win_yes(ev, K) != v:
                bad += 1; P('MISMATCH vs settled.json', ev, K, v, INTERVAL[ev])
P('0a. outcome cross-check: %d ledger rung results compared with the interval used, %d mismatches' % (chk, bad))
nspot = 0
for tk, v in SPOT.items():
    ev, Ks = tk.rsplit('-', 1)
    ev = 'K:' + ev
    K = float(Ks.lstrip('T'))
    if ev in INTERVAL:
        nspot += 1
        ok = win_yes(ev, K) == v
        P('   SPOT %-34s get_market=%s interval=%s %s' % (tk, v, INTERVAL[ev], 'OK' if ok else 'MISMATCH'))
P('   spot re-fetches of daily_pv boundary rungs compared: %d' % nspot)

# ---- 0b. print census
P('-' * 118)
P('0b. PRINT CENSUS (events with greater-strike rungs in the ledger, class = tenor).  `known` = settle interval available now.')
P('%-26s %-14s %-12s %7s %6s %7s %s' % ('event', 'class', 'settle', 'rungs', 'known', 'frames', 'interval (source)'))
nfr = collections.Counter()
for d in FR:
    for m in d['markets']:
        if m['event'] in EV and m['series'] in CLASS:
            pass
frames_by_ev = collections.defaultdict(set)
for d in FR:
    for m in d['markets']:
        if m['event'] in EV:
            frames_by_ev[m['event']].add(d['ts'])
CENS = collections.defaultdict(lambda: collections.Counter())
for ev in sorted(EV, key=lambda x: (EV[x]['close'], x)):
    e = EV[ev]; s = e['series']; c = CLASS[s]; st = settle_ts(s, e['close'])
    kn = ev in INTERVAL
    pre = sum(1 for t in frames_by_ev[ev] if t < st)
    P('%-26s %-14s %-12s %7d %6s %7d %s' % (ev[2:], c, iso(st), len(e['rungs']), 'yes' if kn else ('PENDING' if st > NOW else 'AWAIT-PRINT'), pre,
                                              ('%s (%s)' % (INTERVAL[ev], src[ev])) if kn else ''))
    CENS[c]['prints'] += 1; CENS[c]['known'] += kn
P('')
P('class summary: ' + '; '.join('%s: %d events in ledger, %d with a settle interval' % (c, v['prints'], v['known']) for c, v in sorted(CENS.items())))
P('Tenor classes with ZERO settled prints in the ledger today: weekly PRICE ladders (KXGOLDW KXSILVERW KXCOPPERW KXBRENTW KXNATGASW KXTTFW: first settle 12-24 18:45Z-22:00Z; KXWTIW is a bracket),')
P('month-end ladders (KXGOLDMON KXSILVERMON KXBRENTMON KXCOPPERMON KXNATGASMON KXTTFMON KXAAAGASM KXDIESELMON: 12-31) and year-end (KXGOLDDIRY KXWTIDIRY KXDIESELYE: 12-31).')

# ------------------------------------------------------------------ observations
BUCKETS = [(0, 1), (1, 2), (2, 4), (4, 8), (8, 16), (16, 40)]
def bucket(h):
    for b in BUCKETS:
        if b[0] <= h < b[1]:
            return b
    return None

OBS = []   # one per (frame, rung, side) with a two-sided quote
for d in FR:
    ts = d['ts']
    for m in d['markets']:
        ev = m['event']
        if ev not in INTERVAL or m['series'] not in CLASS:
            continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater':
            continue
        e = EV[ev]
        T = settle_ts(e['series'], e['close'])
        h = (T - ts) / 3600.0
        if h <= 0 or h >= 40:
            continue
        K = float(st['floor'])
        wy = win_yes(ev, K)
        yb, ya, ybs, yas = m.get('yb'), m.get('ya'), m.get('ybs') or 0.0, m.get('yas') or 0.0
        for side in ('YES', 'NO'):
            if side == 'YES':
                ask = ya; bid = yb; size = yas; win = wy
            else:
                ask = None if yb is None else round(1 - yb, 4)
                bid = None if ya is None else round(1 - ya, 4)
                size = ybs; win = 1 - wy
            if ask is None or ask <= 0 or ask >= 1:
                continue
            OBS.append(dict(ev=ev, cls=CLASS[e['series']], date=ev_date(ev, e['close']), h=h, b=bucket(h), K=K, side=side, ask=ask, bid=bid,
                            size=size, win=win, mid=(None if (yb is None or ya is None) else (yb + ya) / 2.0), spr=(None if (yb is None or ya is None) else ya - yb),
                            ts=ts))
P('')
P('observations (frame x rung x side with an ask): %d over %d prints' % (len(OBS), len(set(o['ev'] for o in OBS))))

CLASSES = ['daily_pv', 'daily_retail', 'weekly_retail', 'weekly_data']
BANDS = [('longshot ask .03-.10', 0.03, 0.10), ('body ask .10-.80', 0.10, 0.80), ('favourite ask .80-.97', 0.80, 0.97), ('deep fav ask .97-.995', 0.97, 0.995)]

def boot(vals, B=4000):
    n = len(vals)
    if n == 0:
        return (float('nan'), float('nan'), float('nan'))
    m = sum(vals) / n
    if n == 1:
        return (m, float('nan'), float('nan'))
    bs = []
    for _ in range(B):
        s = sum(vals[random.randrange(n)] for _ in range(n)) / n
        bs.append(s)
    bs.sort()
    return (m, bs[int(0.05 * B)], bs[int(0.95 * B)])

def cell_stats(obs, need_spread=True):
    """obs: list of observations of one class x bucket x band. returns print-level means."""
    sel = [o for o in obs if o['size'] >= 1 and o['bid'] is not None and o['ask'] - o['bid'] <= 0.05 + 1e-9]
    by = collections.defaultdict(list)
    for o in sel:
        by[o['ev']].append(o)
    pr = {}
    for ev, L in by.items():
        pr[ev] = dict(n=len(L), win=sum(o['win'] for o in L) / len(L), ask=sum(o['ask'] for o in L) / len(L),
                      net=sum(o['win'] - o['ask'] - fee(o['ask']) for o in L) / len(L), fee=sum(fee(o['ask']) for o in L) / len(L),
                      loss=sum(1 for o in L if not o['win']), date=L[0]['date'], size=sorted(o['size'] for o in L)[len(L) // 2])
    return sel, pr

def fmt_c(x):
    return '%+.2f' % (100 * x) if x == x else '  nan'

P('')
P('=' * 118)
P('1. TAKER-SIDE CALIBRATION BY TENOR CLASS x TIME-TO-CLOSE x ASK BAND (net of taker fee; hold to settlement)')
P('   obs = rung-side observations; prints = independent prints with >=1 obs; lossP = prints with >=1 losing obs; net = print-mean of (win - ask - fee), cents/contract')
P('   win-ask = print-mean of (win - ask) before fee; 90% = print-cluster bootstrap interval of net (nan when < 2 prints); dates = distinct settle dates')
P('=' * 118)
CELL = {}
for c in CLASSES:
    for (bl, blo, bhi) in BANDS:
        P('')
        P('[%s | %s]' % (c, bl))
        P('%-8s %6s %6s %5s %5s %7s %7s %8s %9s %8s %20s %s' % ('ttc h', 'obs', 'wins', 'prints', 'lossP', 'dates', 'meanask', 'win-ask', 'fee', 'net', '90% net (prints)', 'size p50 / note'))
        for b in BUCKETS:
            obs = [o for o in OBS if o['cls'] == c and o['b'] == b and blo <= o['ask'] < bhi + (1e-9 if bhi > 0.99 else 0)]
            sel, pr = cell_stats(obs)
            if not pr:
                P('%-8s %6s' % ('%g-%g' % b, '-'))
                continue
            nets = [v['net'] for v in pr.values()]
            m, lo, hi = boot(nets)
            wa = sum(v['win'] - v['ask'] for v in pr.values()) / len(pr)
            nd = len(set(v['date'] for v in pr.values()))
            CELL[(c, bl, b)] = dict(prints=len(pr), net=m, lo=lo, hi=hi, wa=wa, nets=nets, pr=pr)
            sz = sorted(v['size'] for v in pr.values())[len(pr) // 2]
            P('%-8s %6d %6d %5d %5d %7d %7.3f %8s %9.2f %8s %20s %s' % ('%g-%g' % b, len(sel), sum(o['win'] for o in sel), len(pr), sum(1 for v in pr.values() if v['loss'] > 0), nd,
                                                                          sum(v['ask'] for v in pr.values()) / len(pr), fmt_c(wa), 100 * sum(v['fee'] for v in pr.values()) / len(pr), fmt_c(m),
                                                                          '[%s, %s]' % (fmt_c(lo), fmt_c(hi)), 'p50 size %g' % sz))

# ------------------------------------------------------------------ 2. side-symmetric favourite calibration at the MID (no fee, no spread)
P('')
P('=' * 118)
P('2. SIDE-SYMMETRIC MID CALIBRATION (drift-robust): for every two-sided rung (spread <= 5c) the FAVOURITE side is the side whose mid p_f = max(mid, 1-mid) >= .5;')
P('   statistic = print-cluster mean of (favourite wins - p_f).  > 0: favourites under-priced / longshots over-priced = favourite-longshot bias; < 0: the reverse.')
P('   YES-favourites and NO-favourites are pooled, so a common up/down settle drift across a date cancels to first order (it does NOT in the one-sided YES-mid tables: see note).')
P('=' * 118)
MCELL = {}
FB = [('p_f .50-.70', 0.50, 0.70), ('p_f .70-.90', 0.70, 0.90), ('p_f .90-.97', 0.90, 0.97)]
for c in CLASSES:
    P('')
    P('[%s]' % c)
    P('%-8s | %s' % ('ttc h', ' | '.join('%-34s' % fb[0] for fb in FB)))
    for b in BUCKETS + [(2, 16), (0, 40)]:
        parts = []
        for (fl, flo, fhi) in FB:
            by = collections.defaultdict(list)
            for o in OBS:
                if o['cls'] != c or o['side'] != 'YES' or o['mid'] is None or o['spr'] > 0.05 + 1e-9:
                    continue
                if not (b[0] <= o['h'] < b[1]):
                    continue
                pf = max(o['mid'], 1 - o['mid'])
                if not (flo <= pf < fhi + (1e-9 if fhi > 0.96 else 0)):
                    continue
                wf = o['win'] if o['mid'] >= 0.5 else 1 - o['win']
                by[o['ev']].append(wf - pf)
            if not by:
                parts.append('%-34s' % '-')
                continue
            vals = [sum(L) / len(L) for L in by.values()]
            m, lo, hi = boot(vals, 2000)
            MCELL[(c, b, fl)] = (len(by), m, lo, hi, sum(len(L) for L in by.values()))
            parts.append('%-34s' % ('n%2dP %+6.2fc [%s,%s] o%d' % (len(by), 100 * m, fmt_c(lo), fmt_c(hi), sum(len(L) for L in by.values()))))
        P('%-8s | %s' % ('%g-%g' % b, ' | '.join(parts)))
P('')
P('note: the one-sided YES-mid residual (y - mid) is NOT a favourite-longshot statistic: in daily_pv it is positive in every bin (low, middle, high) at 2-8h, i.e. the')
P('settles of all three dates landed above the ladder centres (the K2 tilt of LADDERFAIR-109); that is a common drift, one factor x 3 dates, not a tail effect.')
P('YES-mid residual by bin, daily_pv, 2-8 h, for the record (print-cluster mean):')
for (ml, mlo, mhi) in [('low .03-.30', 0.03, 0.30), ('mid .30-.70', 0.30, 0.70), ('high .70-.97', 0.70, 0.97)]:
    by = collections.defaultdict(list)
    for o in OBS:
        if o['cls'] == 'daily_pv' and o['side'] == 'YES' and o['mid'] is not None and o['spr'] <= 0.05 + 1e-9 and mlo <= o['mid'] < mhi and 2 <= o['h'] < 8:
            by[o['ev']].append(o['win'] - o['mid'])
    vals = [sum(L) / len(L) for L in by.values()]
    m, lo, hi = boot(vals, 2000)
    P('   %-12s prints %2d  mean %+6.2fc  90%% [%s, %s]' % (ml, len(vals), 100 * m, fmt_c(lo), fmt_c(hi)))

# ------------------------------------------------------------------ 3. logistic calibration slope by class (print-cluster bootstrap)
def logit(p):
    return math.log(p / (1 - p))

def fit_slope(rows):
    # y = sigmoid(a + b*x); Newton; rows = [(x,y)]
    a, b = 0.0, 1.0
    for _ in range(50):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in rows:
            z = max(-30.0, min(30.0, a + b * x))
            p = 1 / (1 + math.exp(-z))
            w = p * (1 - p) + 1e-9
            g0 += y - p; g1 += (y - p) * x
            h00 += w; h01 += w * x; h11 += w * x * x
        det = h00 * h11 - h01 * h01
        if abs(det) < 1e-12:
            return (float('nan'), float('nan'))
        da = (h11 * g0 - h01 * g1) / det
        db = (-h01 * g0 + h00 * g1) / det
        a += da; b += db
        if abs(da) + abs(db) < 1e-9:
            break
    return (a, b)

P('')
P('=' * 118)
P('3. LOGISTIC CALIBRATION SLOPE y ~ a + b*logit(mid) (YES mid in [.03,.97], two-sided spread <= 5c), per class and window; b > 1 = outcomes more extreme than mids (favourites under-priced, longshots over-priced = favourite-longshot bias); b < 1 = ladder over-confident (reverse); b = 1 calibrated; b >> 5 = outcomes separated by the mid (uninformative)')
P('   print-cluster bootstrap 90% interval (resample prints; rows of one print stay together). n small => interval is wide by construction.')
P('=' * 118)
for c in CLASSES:
    for (lo_h, hi_h, lab) in [(0, 40, 'all <40h'), (4, 40, '4-40h'), (1, 4, '1-4h'), (0, 1, '<1h')]:
        rows = collections.defaultdict(list)
        for o in OBS:
            if o['cls'] == c and o['side'] == 'YES' and o['mid'] is not None and o['spr'] <= 0.05 + 1e-9 and 0.03 <= o['mid'] <= 0.97 and lo_h <= o['h'] < hi_h:
                rows[o['ev']].append((logit(o['mid']), o['win']))
        if len(rows) < 2:
            P('%-14s %-9s prints %d  (too few)' % (c, lab, len(rows)))
            continue
        allr = [r for L in rows.values() for r in L]
        a, b = fit_slope(allr)
        evs = list(rows)
        bs = []
        for _ in range(500):
            rr = []
            for _ in evs:
                rr += rows[evs[random.randrange(len(evs))]]
            bb = fit_slope(rr)[1]
            if bb == bb and abs(bb) < 50:
                bs.append(bb)
        bs.sort()
        ci = '[%.2f, %.2f]' % (bs[int(0.05 * len(bs))], bs[int(0.95 * len(bs))]) if len(bs) > 20 else 'n/a'
        P('%-14s %-9s prints %2d rows %5d  a %+.2f  b %.2f  90%% %s' % (c, lab, len(evs), len(allr), a, b, ci))

# ------------------------------------------------------------------ 3b. cluster comparison and tenor contrasts on the favourite cell
P('')
P('=' * 118)
P('3b. FAVOURITE CELL (ask .80-.97, spread <= 5c, size >= 1) NET PER CONTRACT, windows pooled by print, two cluster definitions, and TENOR CONTRASTS')
P('    unit A = print, unit B = settle date within class (prints of one date averaged first).  contrast = class mean minus daily_pv mean (independent bootstrap over each arm\'s prints).')
P('=' * 118)
def fav_print_means(c, hlo, hhi, band=(0.80, 0.97)):
    obs = [o for o in OBS if o['cls'] == c and hlo <= o['h'] < hhi and band[0] <= o['ask'] <= band[1]]
    sel, pr = cell_stats(obs)
    return pr
for (hlo, hhi) in [(2, 8), (8, 16), (2, 16)]:
    P('window %g-%g h' % (hlo, hhi))
    base = None
    for c in CLASSES:
        pr = fav_print_means(c, hlo, hhi)
        if not pr:
            P('   %-14s no prints' % c); continue
        a = [v['net'] for v in pr.values()]
        bydate = collections.defaultdict(list)
        for v in pr.values():
            bydate[v['date']].append(v['net'])
        bd = [sum(L) / len(L) for L in bydate.values()]
        ma, la, ha = boot(a); mb, lb, hb = boot(bd)
        wa = sum(v['win'] - v['ask'] for v in pr.values()) / len(pr)
        P('   %-14s prints %2d net %+6.2fc [%s,%s]  win-ask %+6.2fc | dates %d net %+6.2fc [%s,%s] | prints with a loss %d' % (
            c, len(a), 100 * ma, fmt_c(la), fmt_c(ha), 100 * wa, len(bd), 100 * mb, fmt_c(lb), fmt_c(hb), sum(1 for v in pr.values() if v['loss'] > 0)))
        if c == 'daily_pv':
            base = a
        elif base is not None and len(a) >= 2:
            ds = []
            for _ in range(4000):
                x = sum(base[random.randrange(len(base))] for _ in base) / len(base)
                y = sum(a[random.randrange(len(a))] for _ in a) / len(a)
                ds.append(y - x)
            ds.sort()
            P('       contrast vs daily_pv: %+6.2fc  90%% [%s, %s]' % (100 * (sum(a) / len(a) - sum(base) / len(base)), fmt_c(ds[200]), fmt_c(ds[3800])))

# ------------------------------------------------------------------ 4. the simple rule: favourite taker, closest to .90, per print and window, sized by the 0.5% market cap
P('')
P('=' * 118)
P('4. SIMPLE RULE (pre-declared): at the last frame inside each ttc window buy ONE favourite side per print (ask .85-.97, spread <= 5c, size >= 1, ask closest to .90), hold to settle.')
P('   size = min(top-of-book ask size, floor($500 / ask)); $500 = 0.5% of a $100k desk (FUND.md s5 worst-case loss per market). EV in $ per print = contracts x net/contract.')
P('=' * 118)
RULE = {}
for c in CLASSES:
    for (hlo, hhi) in [(1, 2), (2, 4), (4, 8), (8, 16)]:
        reps = {}
        for o in OBS:
            if o['cls'] != c or not (hlo <= o['h'] < hhi) or not (0.85 <= o['ask'] <= 0.97) or o['bid'] is None or o['ask'] - o['bid'] > 0.05 + 1e-9 or o['size'] < 1:
                continue
            key = o['ev']
            sc = (-o['ts'], abs(o['ask'] - 0.90), o['K'])
            if key not in reps or sc < reps[key][0]:
                reps[key] = (sc, o)
        L = [v[1] for v in reps.values()]
        if not L:
            P('%-14s %4gh-%-4gh  no print with a qualifying side' % (c, hlo, hhi))
            continue
        nets = [o['win'] - o['ask'] - fee(o['ask']) for o in L]
        m, lo, hi = boot(nets)
        losses = sum(1 for o in L if not o['win'])
        ct = [min(o['size'], math.floor(500 / o['ask'])) for o in L]
        ev_d = sum(c_ * n_ for c_, n_ in zip(ct, nets)) / len(L)
        worst = sum(c_ * o['ask'] for c_, o in zip(ct, L)) / len(L)
        RULE[(c, hlo, hhi)] = dict(n=len(L), net=m, losses=losses)
        P('%-14s %4gh-%-4gh prints %2d wins %2d  mean ask %.3f  mean fee %.2fc  net %+.2fc  90%% [%s, %s]  losses %d  median size %g  contracts/print %.0f  EV $/print %+.2f  cost at risk $%.0f' % (
            c, hlo, hhi, len(L), len(L) - losses, sum(o['ask'] for o in L) / len(L), 100 * sum(fee(o['ask']) for o in L) / len(L), 100 * m, fmt_c(lo), fmt_c(hi),
            losses, sorted(o['size'] for o in L)[len(L) // 2], sum(ct) / len(ct), ev_d, worst))

# ------------------------------------------------------------------ 4b. exact binomial test of the rule against its own break-even loss rate
P('')
P('4b. EXACT BINOMIAL: is the rule\'s loss count compatible with the break-even loss rate q* = (1 - ask - fee) at the class\'s mean ask? P(losses <= observed | q*), per print as one trial')
for (c, hlo, hhi), v in sorted(RULE.items()):
    reps = {}
    for o in OBS:
        if o['cls'] != c or not (hlo <= o['h'] < hhi) or not (0.85 <= o['ask'] <= 0.97) or o['bid'] is None or o['ask'] - o['bid'] > 0.05 + 1e-9 or o['size'] < 1:
            continue
        sc = (-o['ts'], abs(o['ask'] - 0.90), o['K'])
        if o['ev'] not in reps or sc < reps[o['ev']][0]:
            reps[o['ev']] = (sc, o)
    L = [x[1] for x in reps.values()]
    n = len(L); k = sum(1 for o in L if not o['win'])
    ma = sum(o['ask'] for o in L) / n; mf = sum(fee(o['ask']) for o in L) / n
    q = 1 - ma - mf        # break-even: win prob w = ask + fee, so loss rate = 1 - ask - fee
    pv = sum(math.comb(n, j) * q ** j * (1 - q) ** (n - j) for j in range(0, k + 1))
    P('   %-14s %4gh-%-4gh n %2d losses %d  break-even loss rate %.3f  P(losses <= %d | break-even) = %.3f   (a small value would mean better than break-even)' % (c, hlo, hhi, n, k, q, k, pv))

# ------------------------------------------------------------------ 5. detectability
P('')
P('=' * 118)
P('5. DETECTABILITY - prints needed to detect a net edge d per contract in the favourite cell, from the MEASURED between-print sd of the rule\'s net (one-sided 5%, 80% power)')
P('   n = ((1.645 + 0.842) * sd / d)^2 ; also the binary-outcome floor: sd = sqrt(q(1-q)) at the break-even loss rate q.')
P('=' * 118)
allnets = []
for (c, hlo, hhi), v in RULE.items():
    pass
for c in CLASSES:
    ns = []
    for (hlo, hhi) in [(2, 4), (4, 8)]:
        reps = {}
        for o in OBS:
            if o['cls'] != c or not (hlo <= o['h'] < hhi) or not (0.85 <= o['ask'] <= 0.97) or o['bid'] is None or o['ask'] - o['bid'] > 0.05 + 1e-9 or o['size'] < 1:
                continue
            sc = (-o['ts'], abs(o['ask'] - 0.90), o['K'])
            if o['ev'] not in reps or sc < reps[o['ev']][0]:
                reps[o['ev']] = (sc, o)
        ns += [o['win'] - o['ask'] - fee(o['ask']) for (_, o) in reps.values()]
    if len(ns) < 3:
        continue
    mu = sum(ns) / len(ns)
    sd = math.sqrt(sum((x - mu) ** 2 for x in ns) / (len(ns) - 1))
    if c == 'daily_pv':
        SD_PV = sd
    P('%-14s pooled 2-8h favourite rule: n %2d mean %+.2fc sd %.3f  prints needed for d = 1c: %5.0f   2c: %4.0f   3c: %4.0f   5c: %3.0f' % (
        c, len(ns), 100 * mu, sd, *[((1.645 + 0.842) * sd / d) ** 2 for d in (0.01, 0.02, 0.03, 0.05)]))
for q, lab in [(0.094, 'ask .90 (fee .63c)'), (0.065, 'ask .93'), (0.047, 'ask .95')]:
    sd = math.sqrt(q * (1 - q))
    P('binary-outcome floor at break-even loss rate %.3f (%s): sd %.3f -> prints for d=1c %5.0f, 2c %4.0f, 3c %4.0f, 5c %3.0f' % (q, lab, sd, *[((1.645 + 0.842) * sd / d) ** 2 for d in (0.01, 0.02, 0.03, 0.05)]))

# difference of two tenors: two-sample
P('')
P('two-tenor difference (e.g. daily vs month-end), per-arm prints for effect d with print-level sd s (two-sided 5%, 80%): n = 2 * ((1.96+0.842) * s / d)^2')
for s in (0.10, 0.20, 0.30):
    P('   s = %.2f: d=2c %6.0f per arm, d=3c %5.0f, d=5c %4.0f, d=10c %3.0f' % (s, *[2 * ((1.96 + 0.842) * s / d) ** 2 for d in (0.02, 0.03, 0.05, 0.10)]))

# ------------------------------------------------------------------ 6. calendar of future prints per class
P('')
P('=' * 118)
P('6. FUTURE PRINT CALENDAR (events already listed in the ledger with a close after now; prints = events with greater-strike rungs; independent factors = my grouping)')
P('=' * 118)
FUT = collections.defaultdict(list)
for d in FR[-3:]:
    for m in d['markets']:
        if m.get('cat') != 'commodities':
            continue
        st = m.get('strike') or {}
        if st.get('type') not in ('greater', 'less'):
            continue
        if m['close'] > NOW:
            FUT[m['event']] = (m['series'], m['close'], st.get('type'))
tenor_of = lambda s: ('daily' if s.endswith('D') or s in ('KXWTI',) else 'weekly' if s.endswith('W') or s in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK', 'KXSPRLVL', 'KXEIACRUDEW') else
                      'month/year-end' if s.endswith(('MON', 'DIRY', 'YE', 'M')) and not s.endswith(('HIGHM', 'LOWM', 'MAXM', 'MINM')) else 'path/touch/other')
cal = collections.defaultdict(lambda: collections.defaultdict(list))
for ev, (s, cl, ty) in FUT.items():
    if ty != 'greater':
        continue
    cal[tenor_of(s)][datetime.fromtimestamp(cl, timezone.utc).strftime('%m-%d')].append(s)
for t in ('daily', 'weekly', 'month/year-end', 'path/touch/other'):
    P('%-16s' % t + '  '.join('%s:%d' % (k, len(v)) for k, v in sorted(cal[t].items())))
P('(weekly price ladders: one settle date per week (Friday), 6 `greater` prints + a bracket; month-end: one date, 12-31, 8-11 prints, the next not before 2027-01-29/30.)')

# ------------------------------------------------------------------ 7. when would the tenor comparison become testable
P('')
P('=' * 118)
P('7. WHEN CAN A TENOR CONTRAST BE MEASURED?  prints per week by class (from the listing pattern in the ledger), independent-factor assumptions, and the MDE of a class-vs-daily contrast')
P('   sd per print = the daily_pv 2-8h favourite-rule sd measured in section 5. MDE = (1.645 + 0.842) * sd * sqrt(1/n_a + 1/n_b), n = INDEPENDENT prints (factor groups x dates).')
P('   independent-factor assumption (NOT measured: 3 dates cannot estimate a factor structure): daily_pv 3 groups per date (crude: WTI+Brent; metals: gold+silver+copper; natgas); weekly price 3; month-end 4; weekly data 1-2.')
P('=' * 118)
import datetime as _dt
def weekdays(a, b):
    n = 0; d = a
    while d <= b:
        if d.weekday() < 5:
            n += 1
        d += _dt.timedelta(days=1)
    return n
start = _dt.date(2026, 12, 25)
SD = SD_PV
for end in (_dt.date(2027, 1, 31), _dt.date(2027, 3, 31), _dt.date(2027, 6, 30), _dt.date(2027, 12, 31)):
    wd = weekdays(start, end)
    fridays = sum(1 for k in range((end - start).days + 1) if (start + _dt.timedelta(days=k)).weekday() == 4)
    months = (end.year - 2027) * 12 + end.month + 1    # month-ends 12-31-2026 .. end
    arms = {'daily_pv': (6 * wd, 3 * wd), 'weekly price': (6 * fridays, 3 * fridays), 'month-end/year-end (8 prints/month)': (8 * months, 4 * months)}
    base_ind = 3 * wd + 9          # + the 9 factor-dates already in the ledger
    P('to %s: weekdays %d, Fridays %d, month-ends %d | prints/independent: %s' % (end, wd, fridays, months, '; '.join('%s %d/%d' % (k, v[0], v[1]) for k, v in arms.items())))
    for k in ('weekly price', 'month-end/year-end (8 prints/month)'):
        na = arms[k][1]
        mde = (1.645 + 0.842) * SD * math.sqrt(1.0 / na + 1.0 / base_ind)
        P('     MDE of (%s) minus daily_pv favourite net: %.1fc (n_a %d independent vs daily %d)' % (k, 100 * mde, na, base_ind))
    mde_d = (1.645 + 0.842) * SD / math.sqrt(base_ind)
    P('     MDE of daily_pv favourite net against its break-even alone: %.1fc (n %d independent prints)' % (100 * mde_d, base_ind))
need = lambda d: ((1.645 + 0.842) * SD / d) ** 2
for d in (0.02, 0.03):
    n_need = need(d)
    P('prints needed for a %.0fc single-class edge: %d independent; at 3 independent per weekday = %d weekdays (~%s), at 6 (no co-movement) = %d weekdays; weekly price at 3 per Friday = %d Fridays; month-end at 4 per month = %d months' % (
        100 * d, n_need, n_need / 3, (start + _dt.timedelta(days=int(n_need / 3 * 7 / 5))).isoformat(), n_need / 6, n_need / 3, n_need / 4))

