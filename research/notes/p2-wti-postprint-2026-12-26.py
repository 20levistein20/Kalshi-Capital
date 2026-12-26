"""P2 measurement: KXWTI daily ladder between the ICE settle (~19:30Z) and the market's 23:30Z close.
Reads recorded frames + outcomes only (no network, no data/ writes). Pre-registered cell: a rung whose outcome is
already fixed by the 19:30Z print; buy the winning side at the displayed ask after 19:45Z; net of the taker fee."""
import sys, math, calendar, json, collections, time
sys.path.insert(0, '.')
from engine import panel
DATA = 'data'
out = panel.outcomes(DATA)
t0 = calendar.timegm((2026, 12, 18, 0, 0, 0)); t1 = calendar.timegm((2026, 12, 27, 0, 0, 0))
def fee(p, q=1):  # kalshi taker fee per contract, ceil to cent on the order
    return math.ceil(0.07 * q * p * (1 - p) * 100 - 1e-9) / 100
rows = []
seen_ev = collections.defaultdict(set)
for f in panel.frames(DATA, start=t0, end=t1):
    ts = f['ts']
    for m in f['markets']:
        if m.get('series') != 'KXWTI' or m['id'] not in out: continue
        close = m['close']
        if abs((close % 86400) - 23.5 * 3600) > 60: continue
        sec = ts % 86400
        mins_after = (ts - (close - 4 * 3600)) / 60.0   # minutes after 19:30Z
        if ts >= close or mins_after < 15: continue
        res = out[m['id']]; res = res[0] if isinstance(res, (list, tuple)) else res
        yb, ya, ybs, yas = m.get('yb'), m.get('ya'), m.get('ybs') or 0, m.get('yas') or 0
        nb, na = m.get('nb'), m.get('na')
        rows.append(dict(ev=m['event'], id=m['id'], ts=ts, mins=mins_after, res=res, ya=ya, yas=yas, na=na, nb=nb, yb=yb, ybs=ybs, fine=f.get('fine', 0)))
print('rung-frames', len(rows), 'events', len({r['ev'] for r in rows}))
print('quoted winning side (ask present):', sum(1 for r in rows if (r['ya'] if r['res']==1 else r['na']) is not None), ' no ask:', sum(1 for r in rows if (r['ya'] if r['res']==1 else r['na']) is None))
print('first post-print frame per event, minutes after 19:30Z:', {e.split('-')[-1]: round(min(r['mins'] for r in rs)) for e, rs in __import__('collections').defaultdict(list, {}).items()} or '')
by_ev = collections.defaultdict(list)
for r in rows: by_ev[r['ev']].append(r)
for ev, rs in sorted(by_ev.items()):
    tss = sorted({r['ts'] for r in rs})
    print(ev, 'rungs', len({r['id'] for r in rs}), 'frames', len(tss), 'first', time.strftime('%H:%MZ', time.gmtime(tss[0])), 'last', time.strftime('%H:%MZ', time.gmtime(tss[-1])))
# per frame: free-lunch cells: winning side ask < 0.99
print('\n== winning-side ask, net of fee, by minutes after 19:30Z bucket')
bk = collections.defaultdict(list)
for r in rows:
    won_yes = r['res'] == 1 or r['res'] == 1.0
    ask = r['ya'] if won_yes else r['na']
    size = r['yas'] if won_yes else None
    if ask is None: continue
    gross = 1 - ask
    net = gross - fee(ask)
    b = int(r['mins'] // 30) * 30
    bk[b].append((r['ev'], r['id'], r['ts'], ask, net, won_yes, size))
for b in sorted(bk):
    v = bk[b]
    pos = [x for x in v if x[4] > 0.0]
    print(f'{b:4d}-{b+30:<4d} min  n={len(v):4d}  asks<0.99: {sum(1 for x in v if x[3] < 0.99):4d}  net>0: {len(pos):4d}  mean net {sum(x[4] for x in v)/len(v)*100:6.2f}c  max net {max(x[4] for x in v)*100:6.2f}c')
print('\n== the best cells (net >= 1c)')
cells = [(x[0], x[1], x[2], x[3], x[4], x[5], x[6], b) for b in bk for x in bk[b] if x[4] >= 0.01]
cells.sort(key=lambda z: -z[4])
for c in cells[:25]:
    print(c[0], c[1].split('-')[-1], time.strftime('%d %H:%MZ', time.gmtime(c[2])), 'ask', c[3], 'net', round(c[4]*100, 2), 'c', 'yes' if c[5] else 'no', 'size', c[6])
print('distinct events with a >=1c cell:', len({c[0] for c in cells}), 'of', len(by_ev))
json.dump({'rows': len(rows)}, open('/dev/null', 'w'))

# every winning-side ask the book showed, by event (the whole sample, not only cells >= 1c)
print('\n== all winning-side asks shown, by event (ask, displayed size at the YES ask where known, minutes after 19:30Z)')
for ev, rs in sorted(by_ev.items()):
    ws = []
    for r in rs:
        yes = r['res'] == 1
        ask = r['ya'] if yes else r['na']
        if ask is None: continue
        ws.append((round(r['mins']), r['id'].split('-')[-1], 'Y' if yes else 'N', ask, r['yas'] if yes else '-'))
    ws.sort()
    print(ev.split('-')[-1], 'n', len(ws), ws[:12])
print('\nfirst post-print frame per event (min after 19:30Z):', {ev.split('-')[-1]: round(min(r['mins'] for r in rs)) for ev, rs in by_ev.items()})
# the cost of the last quote before the print is outside this note (see LESSONS P1-03)
