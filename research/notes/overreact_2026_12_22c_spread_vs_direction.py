"""OVERREACT-825 step 3: split every closed taker round trip on a ladder into (a) mid move in our favour, (b) entry half-spread paid,
(c) exit half-spread paid, (d) fees; and test own-size impact (mid drift after large vs small buys). Read-only; ledger + snaps.
Entry mid = snap at the entry tick (same ts as the fill stamp); exit mid = snap at the exit tick; both held-side. Pieces whose
market is missing from either snap are counted and excluded (printed)."""
import sys, os, collections, statistics as st, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overreact_2026_12_22c_lib as L
S = L.snaps(); F = L.fills()
fidx = {round(x[0], 2): i for i, x in enumerate(S)}
def frame_at(ts):
    for i, x in enumerate(S):
        if abs(x[0] - ts) < 5: return i
    return None
def hmid(row, s):
    m = L.mid_yes(row)
    return None if m is None else (m if s == 'Y' else 1 - m)
open_lots = collections.defaultdict(list); pieces = []
for r in F:
    m, s = L.split_inst(r['inst'])
    if s is None: continue
    key = (r['bot'], m, s)
    if r['side'] == 'buy':
        open_lots[key].append([r['qty'], r['px'], r['fee'] / r['qty'], r['ts']])
    elif r['side'] == 'sell':
        q = r['qty']
        while q > 1e-9 and open_lots[key]:
            lot = open_lots[key][0]; take = min(q, lot[0])
            pieces.append(dict(bot=r['bot'], m=m, s=s, qty=take, pe=lot[1], px=r['px'], fe=lot[2] * take, fx=r['fee'] / r['qty'] * take, t0=lot[3], t1=r['ts'], maker_exit=r['maker']))
            lot[0] -= take; q -= take
            if lot[0] <= 1e-9: open_lots[key].pop(0)
    else:
        # settlement closes: drop remaining lots of that key (not a taker exit)
        open_lots[key] = []
use, drop = [], 0
for p in pieces:
    i0, i1 = frame_at(p['t0']), frame_at(p['t1'])
    if i0 is None or i1 is None or p['m'] not in S[i0][1] or p['m'] not in S[i1][1]: drop += 1; continue
    m0, m1 = hmid(S[i0][1][p['m']], p['s']), hmid(S[i1][1][p['m']], p['s'])
    if m0 is None or m1 is None: drop += 1; continue
    p['dmid'] = (m1 - m0) * p['qty']; p['in_sp'] = (p['pe'] - m0) * p['qty']; p['out_sp'] = (m1 - p['px']) * p['qty']; p['gross'] = (p['px'] - p['pe']) * p['qty']
    use.append(p)
print(f'closed taker/maker-exit pieces {len(pieces)}; with both frames {len(use)}; dropped {drop}')
# check identity gross = dmid - in_sp - out_sp
bad = max(abs(p['gross'] - (p['dmid'] - p['in_sp'] - p['out_sp'])) for p in use); print('identity check max abs diff $%.6f' % bad)
def agg(lab, ps):
    q = sum(p['qty'] for p in ps)
    if not q: return
    f = lambda k: 100 * sum(p[k] for p in ps) / q
    fee = 100 * sum(p['fe'] + p['fx'] for p in ps) / q
    ncl = len(set((p['bot'], p['t0'], p['m']) for p in ps))
    print(f'{lab:26s} pieces {len(ps):3d} clusters {ncl:3d} lots {q:7.0f} | mid move {f("dmid"):+6.2f}c | entry half-spread paid {-f("in_sp"):+6.2f}c | exit half-spread {-f("out_sp"):+6.2f}c | gross {f("gross"):+6.2f}c | fees {-fee:+6.2f}c | net {f("gross") - fee:+6.2f}c')
agg('ALL', use)
for b in sorted(set(p['bot'] for p in use)): agg(b, [p for p in use if p['bot'] == b])
agg('ex P8-03/P8-02/P8-01', [p for p in use if p['bot'] not in ('P8-03', 'P8-02', 'P8-01')])
print('-- hold time bucket')
def hold(p): return (p['t1'] - p['t0']) / 3600
for lo, hi in ((0, 1), (1, 3), (3, 8), (8, 99)): agg(f'hold {lo}-{hi} h', [p for p in use if lo <= hold(p) < hi])
print('-- cluster-level (bot, entry tick, market) sign of mid move and of gross')
cl = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
for p in use:
    c = cl[(p['bot'], p['t0'], p['m'])]; c[0] += p['dmid']; c[1] += p['gross']; c[2] += p['qty']
up = sum(1 for v in cl.values() if v[0] > 0); dn = sum(1 for v in cl.values() if v[0] < 0)
gp = sum(1 for v in cl.values() if v[1] > 0); gn = sum(1 for v in cl.values() if v[1] < 0)
print(f'clusters {len(cl)}: mid moved our way {up}, against {dn}, flat {len(cl) - up - dn}; gross>0 {gp}, gross<0 {gn}, gross=0 {len(cl) - gp - gn}')
vals = [v[0] / v[2] for v in cl.values()]
print(f'cluster mean mid move per lot {100 * st.mean(vals):+.2f}c, median {100 * st.median(vals):+.2f}c, sd {100 * st.pstdev(vals):.2f}c')
random.seed(7); B = []
keys = list(cl)
for _ in range(4000):
    smp = [cl[random.choice(keys)] for _ in keys]; B.append(sum(x[0] for x in smp) / sum(x[2] for x in smp))
B.sort(); print(f'lot-weighted mid move per lot, cluster bootstrap 90% CI [{100 * B[200]:+.2f}, {100 * B[3800]:+.2f}]c (mean {100 * sum(v[0] for v in cl.values()) / sum(v[2] for v in cl.values()):+.2f}c)')
print('\n-- OWN-SIZE IMPACT: mid drift after buys by size (held-side mid_{t+1} - mid_t, next frame), all bots, clusters = (bot, tick, market)')
rows = []
for r in F:
    if r['side'] != 'buy': continue
    m, s = L.split_inst(r['inst'])
    if s is None: continue
    i = frame_at(r['ts'])
    if i is None or i + 1 >= len(S) or m not in S[i][1] or m not in S[i + 1][1]: continue
    a, b = hmid(S[i][1][m], s), hmid(S[i + 1][1][m], s)
    if a is None or b is None: continue
    rows.append((r['bot'], r['ts'], m, r['qty'], b - a))
cl2 = collections.defaultdict(lambda: [0, 0.0])
for bot, ts, m, q, d in rows:
    c = cl2[(bot, ts, m)]; c[0] += q; c[1] = d
for lab, lo, hi in (('<20 lots', 0, 20), ('20-99 lots', 20, 100), ('100-299 lots', 100, 300), ('300+ lots', 300, 10 ** 9)):
    v = [x[1] for x in cl2.values() if lo <= x[0] < hi]
    if v: print(f'{lab:14s} clusters {len(v):3d} mean mid drift {100 * st.mean(v):+6.2f}c median {100 * st.median(v):+6.2f}c  positive {sum(1 for x in v if x > 0)} negative {sum(1 for x in v if x < 0)}')
v = [x[1] for k, x in cl2.items() if k[0] not in ('P8-03', 'P8-02', 'P8-01')]
print(f'ex P8 bots: clusters {len(v)} mean {100 * st.mean(v):+.2f}c median {100 * st.median(v):+.2f}c')
