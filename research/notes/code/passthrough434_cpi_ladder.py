"""PASSTHROUGH-434 step 5: the KXUSGASCPI ladder's own centre (0.5 crossing of rung mids, hourly candle closes, sizes unknown) at fixed
days before each release, against the settled CPI print and against the AAA-month-average map (leave-one-month-out beta, no intercept
variants shown). Read-only. python3 -I research/notes/code/passthrough434_cpi_ladder.py
Frames: history candle frames for 5 settled events (Aug..Dec releases) + recorded frames for the live Dec contract (KXUSGASCPI-27JAN13)."""
import sys, re, datetime, math, collections, statistics as st
sys.path.insert(0, '.')
from engine import panel
D = 'data'; UTC = datetime.UTC
def T(t): return datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev); return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
pr = panel.prints(D)
gas = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXAAAGASD'}
cpi = {edate(k): (v['v'], v['close']) for k, v in pr.items() if v['series'] == 'KXUSGASCPI'}
def mavg(y, m):
    xs = [v for d, v in gas.items() if d.year == y and d.month == m]
    return sum(xs) / len(xs)
def prevm(y, m): return (y - 1, 12) if m == 1 else (y, m - 1)
ev_month = {}
for d in cpi:
    y, m = (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12); ev_month[d] = (y, m)
# frames
quotes = collections.defaultdict(lambda: collections.defaultdict(dict))   # event -> ts -> strike -> (yb, ya)
def feed(frames):
    for fr in frames:
        for m in fr['markets']:
            if m['series'] == 'KXUSGASCPI':
                s = m['strike']['floor']
                quotes[m['event']][fr['ts']][s] = (m.get('yb'), m.get('ya'))
feed(panel.history_frames(D, start=1780000000)); feed(panel.frames(D))
def curve(pts):
    """pts sorted [(strike, p)] with p nonincreasing in strike assumed; returns the strike where p crosses 0.5 (linear), or the
    bracket (lo, hi) of the two nearest rungs when no interpolation is possible"""
    pts = sorted(pts)
    above = [s for s, p in pts if p >= 0.5]; below = [s for s, p in pts if p < 0.5]
    if not above or not below: return None
    s1 = max(above); s2 = min(x for x in below if x > s1) if any(x > s1 for x in below) else None
    if s2 is None: return None
    p1 = dict(pts)[s1]; p2 = dict(pts)[s2]
    return s1 + (s2 - s1) * (p1 - 0.5) / (p1 - p2)
def interval(q):
    """median of the market from the BID curve (P >= yb; missing bid = 0) and from the ASK curve (P <= ya; missing ask = 1):
    the true market median is between them. Needs rungs on both sides of 0.5 on both curves."""
    bid = [(s, b if b is not None else 0.0) for s, (b, a) in q.items()]
    ask = [(s, a if a is not None else 1.0) for s, (b, a) in q.items()]
    lo, hi = curve(bid), curve(ask)
    return lo, hi
print('event | settled print | AAA-map (beta 1, prior CPI x avg ratio) | median interval from bids/asks at release minus 8d, 5d, 3d, 1d (hourly candle close, rungs quoted: n)')
res = {}
for ev in sorted(quotes, key=lambda e: edate(e)):
    d = edate(ev); tss = sorted(quotes[ev]); out = []
    pv = cpi.get(d); ym = ev_month.get(d)
    amap = None
    if ym and ym != (2026, 12):
        pm = prevm(*ym); pd_ = [x for x in cpi if ev_month[x] == pm]
        if pd_: amap = cpi[pd_[0]][0] * mavg(*ym) / mavg(*pm)
    for days in (8, 5, 3, 1):
        target = (datetime.datetime(d.year, d.month, d.day, 12, 29, tzinfo=UTC) - datetime.timedelta(days=days)).timestamp()
        cand = [t for t in tss if t <= target]
        if not cand: out.append(None); continue
        t = cand[-1]; q = quotes[ev][t]; lo, hi = interval(q)
        out.append((T(t), None if lo is None else round(lo, 2), None if hi is None else round(hi, 2), len(q)))
    print(ev.split(':')[1], pv[0] if pv else 'LIVE', None if amap is None else round(amap, 2))
    for o in out: print('     ', o)
