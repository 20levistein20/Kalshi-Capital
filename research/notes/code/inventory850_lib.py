"""INVENTORY-850 shared loader (paper-only measurement; reads data only through engine.panel, defaults = in-sample, no hold-out).

Data: 'candle' frames = Kalshi's hourly CLOSING best bid/ask of that hour (one quote an hour, sizes 0, depth unknown);
      'rec' frames = the engine's recorded 30-minute frames (real quotes). Never pooled silently: every row carries its source.
Frame rule (scripts/cell.py): for horizon h, the NEWEST frame whose time to the close is in [h-0.5, h+0.5] hours.
"""
import collections, math, sys, time
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
from engine.fees import kalshi_fee

D = '/home/claude/kalshi-capital/data'
SERIES = ('KXHORMUZWEEKLY', 'KXHORMUZPEAK', 'KXEIACRUDEW', 'KXSPRLVL')


def day_of(ts):
    return time.strftime('%Y-%m-%d', time.gmtime(ts))


def fee_c(px):                       # the fund's taker fee on a 100-lot, per contract, dollars
    return kalshi_fee(px, 100) / 100.0


def norm_print(series, v):
    if v is None:
        return None
    v = float(v)
    if series == 'KXEIACRUDEW' and v > 5000:        # thousand barrels before 09-16
        v /= 1000.0
    if series == 'KXSPRLVL' and v > 5000:           # SPR 11-18 printed in thousand barrels
        v /= 1000.0
    return v


def load(series=SERIES):
    outcomes = panel.outcomes(D)
    prints = panel.prints(D)
    hm = panel.history_markets(D)
    ev = {}

    def event(s, e, close):
        if e not in ev:
            ev[e] = dict(series=s, event=e, close=close, print=None, frames=[], res={}, ids={})
        return ev[e]

    for mid, r in hm.items():
        m = r['m']
        if m.get('series') not in series or (m.get('strike') or {}).get('type') not in ('greater', 'greater_or_equal'):
            continue
        e = event(m['series'], m['event'], m['close'])
        e['close'] = max(e['close'], m['close'])
        K = m['strike']['floor']
        pay = outcomes.get(mid)
        if pay is not None and pay[0] in (0.0, 1.0):
            e['res'][K] = float(pay[0])
        e['ids'][K] = mid
    for e, v in prints.items():
        if e in ev and v.get('v') is not None:
            ev[e]['print'] = norm_print(ev[e]['series'], v['v'])

    def add(fr, src):
        ts = fr['ts']
        per = collections.defaultdict(dict)
        for m in fr['markets']:
            if m.get('series') not in series or (m.get('strike') or {}).get('type') not in ('greater', 'greater_or_equal'):
                continue
            per[m['event']][m['strike']['floor']] = (m.get('yb'), m.get('ya'), m.get('ybs') or 0.0, m.get('yas') or 0.0, m['id'], m.get('close'))
        for e, d in per.items():
            if e not in ev:
                s = next(iter(d.values()))
                series_ = e.split(':')[1].split('-')[0]
                event(series_, e, s[5])
                for K, x in d.items():
                    ev[e]['ids'][K] = x[4]
                    pay = outcomes.get(x[4])
                    if pay is not None and pay[0] in (0.0, 1.0):
                        ev[e]['res'][K] = float(pay[0])
                if e in prints and prints[e].get('v') is not None:
                    ev[e]['print'] = norm_print(series_, prints[e]['v'])
            ev[e]['frames'].append((ts, src, d))

    for fr in panel.history_frames(D):
        add(fr, 'candle')
    for fr in panel.frames(D):
        if fr.get('ok', True) and fr.get('ts') is not None:
            add(fr, 'rec')
    for e in list(ev):
        v = ev[e]
        v['frames'].sort(key=lambda x: x[0])
        if not v['frames'] or not v['res'] or any(K not in v['res'] for K in v['ids']):
            del ev[e]
            continue
        v['day'] = day_of(v['close'])
    return ev


def pick(event, h, tol=0.5):
    """(ts, src, {K: (yb, ya, ybs, yas, id, close)}) newest frame with time to close in [h-tol, h+tol] hours, or None."""
    best = None
    for ts, src, d in event['frames']:
        ttc = (event['close'] - ts) / 3600.0
        if h - tol <= ttc <= h + tol:
            best = (ts, src, d, ttc)
    return best


def t_stat(xs):
    n = len(xs)
    if n < 2:
        return float('nan')
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m / (sd / math.sqrt(n)) if sd > 0 else float('nan')
