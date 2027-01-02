"""P1-04 (p1_brent_deep_no) quote-test pass vs edge_min fail, on the recorded two-minute books.
Replicates deep_rungs() and the window of strategies/p1_crude/p1_brent_deep_no.py with its PARAMS (h 0.30-1.50,
max_spread 0.05, mid 0.02-<0.10, px_cap 0.985, shrink 0.35, edge_min 0.005). Fee = engine.fees over a 100-lot.
Frames: panel.frames(fine=True) (recorded books, 2026-12-27 on). No hold-out read. One row per (tick, rung)."""
import sys, calendar, time, collections
sys.path.insert(0, '.')
from engine import panel, fees
import json
cfg = json.load(open('config/fund.json'))
P = dict(h_lo=0.30, h_hi=1.50, max_spread=0.05, mid_lo=0.02, mid_hi=0.10, shrink=0.35, edge_min=0.005, px_cap=0.985)
def T(s): return calendar.timegm(time.strptime(s, '%Y-%m-%d'))
rows = []  # (day, event, ts, id, yb, ya, ybs, mid, px, fee, edge, passes_edge)
seen_ticks = collections.defaultdict(set)
for f in panel.frames('data', start=T('2026-12-27'), end=T('2027-01-03'), fine=True):
    ts = f['ts']
    for m in f['markets']:
        if m.get('series') != 'KXBRENTD' or not m.get('close'): continue
        h = (m['close'] - ts) / 3600.0
        if h < P['h_lo'] or h > P['h_hi']: continue
        ev = m['event']; seen_ticks[ev].add(ts)
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        if round(ya - yb, 4) > P['max_spread'] + 1e-9: continue
        mid = 0.5 * (yb + ya)
        if not (P['mid_lo'] <= mid < P['mid_hi']): continue
        px = round(1 - yb, 4)
        if px > P['px_cap']: continue
        fee = fees.fee_per_contract(cfg, m, px)
        edge = (1 - P['shrink'] * mid) - px - fee
        rows.append((ev, ts, m['id'], yb, ya, m.get('ybs') or 0, mid, px, fee, edge, edge >= P['edge_min']))
print(f"quote-test passes (rung-ticks): {len(rows)}; edge_min passes {sum(r[-1] for r in rows)}; fails {sum(not r[-1] for r in rows)}")
evs = sorted(set(r[0] for r in rows) | set(seen_ticks))
print("\nPER EVENT: windowed ticks | ticks with a quote-test rung | ticks with an edge_min-passing rung | ticks with quote-pass but ALL rungs fail edge_min")
for ev in evs:
    by = collections.defaultdict(list)
    for r in rows:
        if r[0] == ev: by[r[1]].append(r)
    ok = sum(1 for t, rs in by.items() if any(x[-1] for x in rs))
    bad = sum(1 for t, rs in by.items() if not any(x[-1] for x in rs))
    print(f"{ev}  window {len(seen_ticks[ev])} | quote {len(by)} | edge ok {ok} | quote-only {bad}")
print("\nFAILING rung-ticks by (yb, ya): count, mean edge, mean displayed bid size")
agg = collections.defaultdict(list)
for r in rows:
    if not r[-1]: agg[(r[3], r[4])].append(r)
for k, rs in sorted(agg.items()):
    print(f"yb {k[0]:.2f} ya {k[1]:.2f} mid {0.5*(k[0]+k[1]):.3f}: n {len(rs)} edge {sum(x[9] for x in rs)/len(rs):+.4f} fee {sum(x[8] for x in rs)/len(rs):.4f} bidsize {sum(x[5] for x in rs)/len(rs):.0f}")
print("\nPASSING rung-ticks by (yb, ya):")
agg = collections.defaultdict(list)
for r in rows:
    if r[-1]: agg[(r[3], r[4])].append(r)
for k, rs in sorted(agg.items()):
    print(f"yb {k[0]:.2f} ya {k[1]:.2f} mid {0.5*(k[0]+k[1]):.3f}: n {len(rs)} edge {sum(x[9] for x in rs)/len(rs):+.4f} bidsize {sum(x[5] for x in rs)/len(rs):.0f}")
# what edge_min would be needed: count of rung-ticks and ticks recovered at edge_min values
print("\nRecovered if edge_min were lower (rung-ticks / distinct (event,tick) with any passing rung):")
for em in (0.005, 0.004, 0.003, 0.002, 0.001, 0.0):
    rt = [r for r in rows if r[9] >= em]
    print(f"edge_min {em:.3f}: rung-ticks {len(rt)}, ticks {len(set((r[0], r[1]) for r in rt))}, events {len(set(r[0] for r in rt))}")
