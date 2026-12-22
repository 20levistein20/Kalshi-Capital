"""OVERREACT-825 step 1: what actually made / lost money in the ledger. Read-only.
FIFO-match every ladder fill (bot, market, side) into closes (taker sell, maker sell, settlement).
Reports gross (price) P&L, fees, net, and splits by entry price bucket, hold-time, close type. Perp hedge legs shown separately."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overreact_2026_12_22c_lib as L

F = L.fills()
open_lots = collections.defaultdict(list)   # key -> [qty, px, fee_per, ts, tag, maker]
trips = []   # dict per closed piece
perp_pnl = collections.defaultdict(float)
perp_fee = collections.defaultdict(float)
for r in F:
    m, s = L.split_inst(r['inst'])
    if s is None:   # perp leg
        perp_fee[r['bot']] += r['fee']
        key = (r['bot'], m)
        q, p = r['qty'], r['px']
        sign = 1 if r['side'] == 'buy' else -1
        # signed running position with average cost -> realised P&L
        pos = open_lots[key]
        # pos holds [signed_qty, avg_px]
        if not pos:
            pos.append([0.0, 0.0])
        sq, ap = pos[0]
        if sq == 0 or (sq > 0) == (sign > 0):
            nq = sq + sign * q
            ap = (ap * abs(sq) + p * q) / abs(nq) if nq else 0
            pos[0] = [nq, ap]
        else:
            close = min(q, abs(sq))
            perp_pnl[r['bot']] += (p - ap) * close * (1 if sq > 0 else -1) * 1.0
            rest = q - close
            nq = sq + sign * q
            if rest > 1e-9:
                pos[0] = [nq, p]
            else:
                pos[0] = [nq, ap if abs(nq) > 1e-9 else 0]
        continue
    key = (r['bot'], m, s)
    if r['side'] == 'buy':
        open_lots[key].append([r['qty'], r['px'], r['fee'] / r['qty'], r['ts'], r['tag'], r['maker']])
    else:
        q = r['qty']; px = r['px']; fee_per = r['fee'] / r['qty'] if r['side'] == 'sell' else 0.0
        kind = 'settle' if r['side'] == 'settle' else ('maker_sell' if r['maker'] else 'taker_sell')
        lots = open_lots[key]
        while q > 1e-9 and lots:
            lot = lots[0]
            take = min(q, lot[0])
            trips.append(dict(bot=r['bot'], mkt=m, side=s, qty=take, pe=lot[1], px=px, fe=lot[2] * take, fx=fee_per * take,
                              t0=lot[3], t1=r['ts'], kind=kind, tag0=lot[4], maker0=lot[5]))
            lot[0] -= take; q -= take
            if lot[0] <= 1e-9:
                lots.pop(0)

def gross(t): return (t['px'] - t['pe']) * t['qty']
def net(t): return gross(t) - t['fe'] - t['fx']

print('== closed ladder lots (FIFO), all bots ==')
print('pieces', len(trips), 'contracts', round(sum(t['qty'] for t in trips)))
tot_g = sum(gross(t) for t in trips); tot_f = sum(t['fe'] + t['fx'] for t in trips)
print(f'gross {tot_g:.2f} fees {tot_f:.2f} net {tot_g - tot_f:.2f}')
print()
print('bot     pieces  lots  gross   fees    net   gain_lots%  (by contracts, net>0)')
by = collections.defaultdict(list)
for t in trips: by[t['bot']].append(t)
for b, ts in sorted(by.items()):
    q = sum(t['qty'] for t in ts); g = sum(gross(t) for t in ts); f = sum(t['fe'] + t['fx'] for t in ts)
    w = sum(t['qty'] for t in ts if net(t) > 0)
    print(f'{b:6s} {len(ts):6d} {q:6.0f} {g:8.2f} {f:6.2f} {g - f:8.2f}  {100 * w / q:5.1f}%')
print()
print('== by close type ==')
for k in ('taker_sell', 'maker_sell', 'settle'):
    ts = [t for t in trips if t['kind'] == k]
    if not ts: continue
    q = sum(t['qty'] for t in ts); g = sum(gross(t) for t in ts); f = sum(t['fe'] + t['fx'] for t in ts)
    print(f'{k:10s} pieces {len(ts):3d} lots {q:7.0f} gross {g:8.2f} fees {f:6.2f} net {g - f:8.2f}  gross/lot {100 * g / q:6.2f}c')
print()
print('== by entry price bucket (held-side price at entry) ==')
bk = lambda p: 'fav>=0.85' if p >= 0.85 else ('mid 0.35-0.85' if p >= 0.35 else ('low 0.15-0.35' if p >= 0.15 else 'tail<0.15'))
for k in ('fav>=0.85', 'mid 0.35-0.85', 'low 0.15-0.35', 'tail<0.15'):
    for kind in ('taker_sell', 'settle'):
        ts = [t for t in trips if bk(t['pe']) == k and t['kind'] == kind]
        if not ts: continue
        q = sum(t['qty'] for t in ts); g = sum(gross(t) for t in ts); f = sum(t['fe'] + t['fx'] for t in ts)
        n = len(set((t['bot'], t['mkt'], t['t0']) for t in ts))
        print(f'{k:14s} {kind:10s} entries {n:3d} lots {q:7.0f} gross/lot {100 * g / q:6.2f}c fee/lot {100 * f / q:5.2f}c net/lot {100 * (g - f) / q:6.2f}c')
print()
print('== early exits (taker_sell) per entry-cluster (bot, market, side, entry ts): gain vs loss, gross ==')
cl = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
for t in trips:
    if t['kind'] != 'taker_sell': continue
    c = cl[(t['bot'], t['mkt'], t['side'], t['t0'])]
    c[0] += gross(t); c[1] += t['fe'] + t['fx']; c[2] += t['qty']
gain_g = sum(1 for v in cl.values() if v[0] > 0); gain_n = sum(1 for v in cl.values() if v[0] - v[1] > 0)
print(f'clusters {len(cl)}  gross>0 {gain_g}  net>0 {gain_n}  sum gross {sum(v[0] for v in cl.values()):.2f}  sum fees {sum(v[1] for v in cl.values()):.2f}')
print()
print('== perp hedge legs (round-trip avg-cost realised, no funding) ==')
for b in sorted(perp_fee):
    print(f'{b} perp realised {perp_pnl[b]:.2f} fees {perp_fee[b]:.2f} net {perp_pnl[b] - perp_fee[b]:.2f}')
