"""P7 Hormuz ladders on their history: shared loader and arithmetic (paper-only measurement; reads data only through engine.panel).

Data used (state it in every study that imports this):
  * 'candle' weeks: Kalshi's own history, HOURLY CANDLE CLOSING best bid/ask (one quote an hour, sizes 0 = depth unknown),
    engine.panel.history_frames. A candle quote is not an executable price at that instant.
  * 'rec' weeks: the engine's recorded 30-minute frames (real quotes with displayed size), engine.panel.frames (full frames only).
No look-ahead: a frame is chosen only from its own timestamp and the market's close (newest frame whose time to the close is in
[h-0.5, h+0.5] hours: the rule scripts/cell.py uses); the print / rung results are joined afterwards.
Pre-registration: research/notes/p7-hormuz-history-2026-12-30.prereg.txt.
"""
import collections
import hashlib
import math
import statistics
import sys
import time

ROOT = '/home/claude/kalshi-capital'
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

D = ROOT + '/data'
W, P, M = 'KXHORMUZWEEKLY', 'KXHORMUZPEAK', 'KXMAXSHIPSHORMUZ'
SERIES = (W, P, M)
HOLDOUT_BEFORE = '2026-08-22'           # close days before this are the never-looked-at hold-out
PREREG = ROOT + '/research/notes/p7-hormuz-history-2026-12-30.prereg.txt'
HORIZONS = (168, 120, 72, 48, 24, 6)
TOL = 0.5


def sha256_file(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def day_of(ts):
    return time.strftime('%Y-%m-%d', time.gmtime(ts))


def fee(p):
    """taker fee per contract in dollars, the pre-registered continuous form 0.07*p*(1-p)."""
    return 0.07 * p * (1.0 - p)


def load():
    """{event: {series, close, src, print, frames [(ts, {K: rung dict})], res {K: yes payout}}} for every settled Hormuz event
    of the three series. Frames are in time order; a rung dict has yb, ya (None when missing), ybs, yas, id."""
    outcomes = panel.outcomes(D)
    prints = panel.prints(D)
    hm = panel.history_markets(D)
    ev = {}

    def event(s, e, close):
        if e not in ev:
            ev[e] = {'series': s, 'event': e, 'close': close, 'rclose': {}, 'src': None, 'print': None, 'frames': [], 'res': {}, 'ids': {}}
        return ev[e]

    for mid, r in hm.items():
        m = r['m']
        if m.get('series') not in SERIES or (m.get('strike') or {}).get('type') not in ('greater', 'greater_or_equal'):
            continue
        e = event(m['series'], m['event'], m['close'])
        e['close'] = max(e['close'], m['close'])
        e.setdefault('rclose', {})[m['strike']['floor']] = m['close']
        K = m['strike']['floor']
        pay = outcomes.get(mid)
        if pay is not None and pay[0] in (0.0, 1.0):
            e['res'][K] = float(pay[0])
        e['ids'][K] = mid
    for e, v in prints.items():
        if e in ev and v.get('v') is not None:
            ev[e]['print'] = float(v['v'])

    def add(fr, src):
        ts = fr['ts']
        per = collections.defaultdict(dict)
        for m in fr['markets']:
            if m.get('series') not in SERIES or (m.get('strike') or {}).get('type') not in ('greater', 'greater_or_equal'):
                continue
            K = m['strike']['floor']
            per[m['event']][K] = (m.get('yb'), m.get('ya'), m.get('ybs') or 0.0, m.get('yas') or 0.0, m['id'], m.get('close'))
        for e, d in per.items():
            if e not in ev:                      # recorded events not yet in the history
                s = next(iter(d.values()))
                series = e.split(':')[1].split('-')[0]
                event(series, e, s[5])
                for K, x in d.items():
                    ev[e]['ids'][K] = x[4]
                    ev[e]['rclose'][K] = x[5]
                    pay = outcomes.get(x[4])
                    if pay is not None and pay[0] in (0.0, 1.0):
                        ev[e]['res'][K] = float(pay[0])
                if e in prints and prints[e].get('v') is not None:
                    ev[e]['print'] = float(prints[e]['v'])
            ev[e]['frames'].append((ts, src, d))
            if ev[e]['src'] is None:
                ev[e]['src'] = src

    for fr in panel.history_frames(D):
        add(fr, 'candle')
    for fr in panel.frames(D):
        if fr.get('ok', True) and fr.get('ts') is not None:
            add(fr, 'rec')
    for e in list(ev):
        v = ev[e]
        v['frames'].sort(key=lambda x: x[0])
        # a history event can have candle frames only; a recorded one rec frames only; mixed means the event is both:
        srcs = {f[1] for f in v['frames']}
        v['src'] = 'rec' if srcs == {'rec'} else ('candle' if srcs == {'candle'} else 'both')
        if not v['frames'] or not v['res']:
            del ev[e]
            continue
        # settled only: every rung known
        if any(K not in v['res'] for K in v['ids']):
            pass
        v['day'] = day_of(v['close'])
        v['holdout'] = v['day'] < HOLDOUT_BEFORE
    return ev


def pick(event, h):
    """Newest frame of the event with time to the close in [h-0.5, h+0.5] hours -> (ts, src, rungs) or None."""
    best = None
    for ts, src, d in event['frames']:
        hh = (event['close'] - ts) / 3600.0
        if h - TOL <= hh <= h + TOL:
            best = (ts, src, d)
    return best


def pick_rung(event, K, h):
    """Like pick(), for ONE rung of a ladder whose rungs settle at different closes (KXMAXSHIPSHORMUZ): newest frame carrying the rung
    with time to ITS close in [h-0.5, h+0.5] -> (ts, src, (yb, ya, ybs, yas, id, close)) or None."""
    best = None
    rc = event['rclose'].get(K)
    if rc is None:
        return None
    for ts, src, d in event['frames']:
        hh = (rc - ts) / 3600.0
        if h - TOL <= hh <= h + TOL and K in d:
            best = (ts, src, d[K])
    return best


def rung_mid(yb, ya):
    """Pre-registered mid: missing yb read as 0 when ya <= 0.05, missing ya read as 1 when yb >= 0.95; else None."""
    if yb is None and ya is not None and ya <= 0.05:
        yb = 0.0
    if ya is None and yb is not None and yb >= 0.95:
        ya = 1.0
    if yb is None or ya is None or ya <= yb:
        return None
    return (yb + ya) / 2.0


def pav_nonincreasing(vals):
    """Pool-adjacent-violators for a non-increasing fit, equal weights."""
    blocks = []                                   # [sum, count]
    for v in vals:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1]:
            s, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += c
    out = []
    for s, c in blocks:
        out += [s / c] * c
    return out


def moments(mids, right='mid'):
    """mids = {K: mid of P(X>K)}. Returns dict(mean, sd, pmf {k: p}, left, right, n, lo, hi, mean_a, mean_b) or None.
    Wings: left mass 1-S(lo) uniform on 0..lo; right mass S(hi) uniform on hi+1..hi+ceil((hi-lo)/2) (headline), at hi+1 (mean_a),
    at hi+(hi-lo) (mean_b)."""
    if len(mids) < 4:
        return None
    ks = sorted(mids)
    S = pav_nonincreasing([mids[k] for k in ks])
    if not (max(S) >= 0.5 and min(S) <= 0.5):
        return None
    lo, hi = int(ks[0]), int(ks[-1])
    Sk = {}
    for K in range(lo, hi + 1):
        a = max(k for k in ks if k <= K)
        b = min(k for k in ks if k >= K)
        pa, pb = S[ks.index(a)], S[ks.index(b)]
        Sk[K] = pa if a == b else pa + (pb - pa) * (K - a) / (b - a)
    pmf = collections.OrderedDict()
    left = 1.0 - Sk[lo]
    for k in range(0, lo + 1):
        pmf[k] = left / (lo + 1)
    for k in range(lo + 1, hi + 1):
        pmf[k] = Sk[k - 1] - Sk[k]
    R = max(1, math.ceil((hi - lo) / 2.0))
    rmass = Sk[hi]
    for k in range(hi + 1, hi + R + 1):
        pmf[k] = rmass / R
    tot = sum(pmf.values())
    mean = sum(k * p for k, p in pmf.items()) / tot
    sd = math.sqrt(sum(p * (k - mean) ** 2 for k, p in pmf.items()) / tot)
    base = mean - sum(k * p for k in range(hi + 1, hi + R + 1) for p in [rmass / R]) / tot
    mean_a = base + (hi + 1) * rmass / tot
    mean_b = base + (hi + (hi - lo)) * rmass / tot if hi > lo else mean_a
    return {'mean': mean, 'sd': sd, 'pmf': pmf, 'left': left, 'right': rmass, 'n': len(ks), 'lo': lo, 'hi': hi,
            'mean_a': mean_a, 'mean_b': mean_b, 'S': Sk}


def mids_of(rungs):
    out = {}
    for K, x in rungs.items():
        m = rung_mid(x[0], x[1])
        if m is not None:
            out[K] = m
    return out


def mid_pit(pm, x):
    """mid-PIT of an integer print x under the pmf: P(X<x) + 0.5 P(X=x)."""
    below = sum(p for k, p in pm.items() if k < x)
    return below + 0.5 * pm.get(int(x), 0.0)


def tstat(vals):
    n = len(vals)
    if n < 3:
        return None
    sd = statistics.stdev(vals)
    return None if sd == 0 else statistics.fmean(vals) / (sd / math.sqrt(n))


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r


def rt(r, n):
    if r is None or n < 3 or abs(r) >= 1:
        return None
    return r * math.sqrt((n - 2) / (1 - r * r))


def fmt(x, nd=2, plus=False):
    if x is None:
        return 'n/a'
    return (f'{x:+.{nd}f}' if plus else f'{x:.{nd}f}')


def header(title, ev):
    L = [title, '=' * len(title)]
    L.append(f'prereg sha256 {sha256_file(PREREG)}  (file research/notes/p7-hormuz-history-2026-12-30.prereg.txt)')
    L.append('data: hourly CANDLE closing bid/ask for weeks before 2026-12-19 (sizes 0 = depth unknown; closing quote of the hour, not an '
             'executable fill); recorded 30-min frames (real size) for 26DEC20, 26DEC27')
    byseries = collections.defaultdict(list)
    for e in ev.values():
        byseries[e['series']].append(e)
    for s in SERIES:
        es = sorted(byseries.get(s, []), key=lambda e: e['close'])
        if not es:
            continue
        c = [e for e in es if e['src'] != 'rec']
        r = [e for e in es if e['src'] == 'rec']
        L.append(f'{s}: {len(es)} settled events with frames (candle {len(c)}, recorded {len(r)}); first close day used '
                 f'{es[0]["day"]}, last {es[-1]["day"]}; with a print {sum(1 for e in es if e["print"] is not None)}; '
                 f'hold-out (close before {HOLDOUT_BEFORE}) {sum(1 for e in es if e["holdout"])}')
    return L
