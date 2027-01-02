"""P1-04 acts on CADENCE 'slow' = the 30-minute FULL frames only (backtest.py --mode fine docstring). For each recorded
KXBRENTD event: which full frames fall in the window h 0.30-1.50 (ticks the bot can act on) and does a rung pass the
quote tests + edge_min on them; versus the near-close (fast) frames, which it never acts on. Same tests as
p1_04_edge_min_split_2027_01_02.py."""
import sys, calendar, time, json, collections
sys.path.insert(0, '.')
from engine import panel, fees
cfg = json.load(open('config/fund.json'))
def T(s): return calendar.timegm(time.strptime(s, '%Y-%m-%d'))
def z(ts): return time.strftime('%m-%d %H:%MZ', time.gmtime(ts))
out = collections.defaultdict(lambda: {'slow': [], 'fast': []})
for f in panel.frames('data', start=T('2026-12-27'), end=T('2027-01-03'), fine=True):
    ts = f['ts']; kind = 'fast' if f.get('fine') else 'slow'
    rungs = [m for m in f['markets'] if m.get('series') == 'KXBRENTD' and m.get('close')]
    by = collections.defaultdict(list)
    for m in rungs: by[m['event']].append(m)
    for ev, ms in by.items():
        h = (ms[0]['close'] - ts) / 3600.0
        if not (0.30 <= h <= 1.50): continue
        best = None; nq = 0
        for m in ms:
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None or not (0 < yb < ya < 1): continue
            if round(ya - yb, 4) > 0.05 + 1e-9: continue
            mid = .5 * (yb + ya)
            if not (0.02 <= mid < 0.10): continue
            px = round(1 - yb, 4)
            if px > 0.985: continue
            nq += 1
            e = (1 - 0.35 * mid) - px - fees.fee_per_contract(cfg, m, px)
            if best is None or e > best[0]: best = (e, m['id'][-6:], yb, ya, m.get('ybs') or 0)
        out[ev][kind].append((ts, h, nq, best))
for ev in sorted(out):
    print(f"\n{ev}")
    for kind in ('slow', 'fast'):
        L = out[ev][kind]
        hit = sum(1 for x in L if x[2] > 0)
        print(f"  {kind}: {len(L)} windowed frames, {hit} with a passing rung")
        if kind == 'slow':
            for ts, h, nq, best in L:
                print(f"     {z(ts)} h {h:.2f} rungs passing {nq} best {best}")
