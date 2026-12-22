"""OVERREACT-825 step 2: markout of every ladder BUY fill against later 30-min-frame mids (held-side), by bot.
Entry-frame spread paid, mid markout at +1, +2, +4 frames. Clusters = (bot, tick). Read-only."""
import sys, os, collections, statistics as st, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overreact_2026_12_22c_lib as L
S = L.snaps(); F = L.fills()
ts_list = [x[0] for x in S]
def frame_at(ts):
    for i, t in enumerate(ts_list):
        if abs(t - ts) < 5: return i
    return None
def held_mid(row, side):
    m = L.mid_yes(row)
    if m is None: return None
    return m if side == 'Y' else 1 - m
def held_bid(row, side):
    if side == 'Y': return row.get('yb')
    return row.get('nb')
rows = []
for r in F:
    if r['side'] != 'buy': continue
    m, s = L.split_inst(r['inst'])
    if s is None: continue
    i = frame_at(r['ts'])
    if i is None or m not in S[i][1]: continue
    row = S[i][1][m]
    mid0 = held_mid(row, s)
    if mid0 is None: continue
    ask0 = row['ya'] if s == 'Y' else row['na']
    d = dict(bot=r['bot'], inst=m, side=s, qty=r['qty'], px=r['px'], mid0=mid0, ask0=ask0, tick=r['ts'], maker=r['maker'], fee=r['fee'])
    d['paid_vs_mid'] = r['px'] - mid0
    for k in (1, 2, 4):
        j = i + k
        if j < len(S) and m in S[j][1]:
            mm = held_mid(S[j][1][m], s)
            d[f'mo{k}'] = None if mm is None else mm - r['px']
            d[f'mo{k}_mid'] = None if mm is None else mm - mid0
            d[f'bid{k}'] = (held_bid(S[j][1][m], s) or 0) - r['px']
        else:
            d[f'mo{k}'] = d[f'mo{k}_mid'] = d[f'bid{k}'] = None
    rows.append(d)
print('buy fills with a frame and a market row:', len(rows), 'contracts', round(sum(d['qty'] for d in rows)))
def wmean(xs, ws):
    s = sum(ws); return sum(x * w for x, w in zip(xs, ws)) / s if s else float('nan')
def report(label, ds):
    out = [f'{label:28s} fills {len(ds):3d} lots {sum(d["qty"] for d in ds):7.0f} ']
    out.append(f'paid-vs-mid {100 * wmean([d["paid_vs_mid"] for d in ds], [d["qty"] for d in ds]):5.2f}c')
    for k in (1, 2, 4):
        xs = [(d[f'mo{k}_mid'], d['qty']) for d in ds if d[f'mo{k}_mid'] is not None]
        if xs:
            out.append(f'mid+{k}: {100 * wmean([x for x, _ in xs], [w for _, w in xs]):6.2f}c (n={len(xs)})')
    print(' | '.join(out))
print('-- by bot (lot-weighted; mid markout = mid_{t+k} - mid_t, held side; entry paid-vs-mid = half spread + any impact)')
by = collections.defaultdict(list)
for d in rows: by[d['bot']].append(d)
for b, ds in sorted(by.items()): report(b, ds)
print('-- all'); report('ALL', rows)
print('-- by entry price bucket')
for lab, lo, hi in (('fav>=0.85', .85, 1.01), ('mid .35-.85', .35, .85), ('low .15-.35', .15, .35), ('tail<.15', 0, .15)):
    report(lab, [d for d in rows if lo <= d['px'] < hi])
print('-- clusters (bot, tick): lot-weighted mid+1 markout per cluster minus nothing; sign test')
cl = collections.defaultdict(list)
for d in rows: cl[(d['bot'], d['tick'])].append(d)
v1 = []
for k, ds in cl.items():
    xs = [(d['mo1_mid'], d['qty']) for d in ds if d['mo1_mid'] is not None]
    if xs: v1.append(wmean([x for x, _ in xs], [w for _, w in xs]))
pos = sum(1 for x in v1 if x > 0); neg = sum(1 for x in v1 if x < 0)
print(f'clusters with mid+1: {len(v1)} positive {pos} negative {neg} zero {len(v1) - pos - neg}  mean {100 * st.mean(v1):.2f}c  median {100 * st.median(v1):.2f}c  sd {100 * st.pstdev(v1):.2f}c')
