"""P2: first 60 minutes of trade prints on the 12-27 23:00Z reopen, Brent, WTI, RBOB, diesel perps (descriptive, one event).
Run from repo root: python3 -I research/notes/p2_reopen_first_hour_2026_12_29.py ; reads engine.panel.perp_prints('data') only."""
import sys, datetime as dt, statistics as st
sys.path.insert(0, '.')
from engine import panel
T0 = dt.datetime(2026, 12, 27, 23, tzinfo=dt.timezone.utc).timestamp()
P = panel.perp_prints('data')
F = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%a %H:%M:%S')
for k in ('KXBRENTFUTURE', 'KXWTIFUTURE', 'KXRBOBFUTURE', 'KXDIESELFUTURE'):
    xs = sorted((p for p in P if p['t'] == k and p['ts'] >= T0 - 3600), key=lambda p: p['ts'])
    pre = [p for p in xs if p['ts'] < T0]
    print(f"== {k}: prints in the hour before 23:00Z {len(pre)}; first print after {F(next(p['ts'] for p in xs if p['ts']>=T0)) if any(p['ts']>=T0 for p in xs) else 'none'}")
    for lo, hi in ((0, 60), (60, 300), (300, 900), (900, 1800), (1800, 3600)):
        w = [p for p in xs if T0+lo <= p['ts'] < T0+hi]
        if not w: print(f"   {lo:5d}-{hi:5d}s: no prints"); continue
        px = [p['px'] for p in w]
        print(f"   {lo:5d}-{hi:5d}s: {len(w):4d} prints, notional-units {sum(p['n'] for p in w):10.2f}, px first {px[0]:.4f} min {min(px):.4f} max {max(px):.4f} last {px[-1]:.4f}")
