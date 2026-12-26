#!/usr/bin/env python3
"""Read-only re-add of desk P4 bots P4-05 and P4-06 from the ledger (data/fills, data/accounts, engine.panel frames).
Run from the repo root: python3 research/notes/p4-book-readd-2026-12-26.py
Equity = cash (start - buys - fees + sells, from fills only) + sum(q * best YES bid of the frame) for longs; no bid -> 0.
Depth: only the frame's top bid and its size (ybs) are known (connector not used)."""
import glob, json, sys, time, math
sys.path.insert(0, '.')
from engine import panel

def T(ts): return time.strftime('%m-%d %H:%M:%S', time.gmtime(ts))
BOTS = ['P4-05', 'P4-06']
fills = {b: [] for b in BOTS}
for f in sorted(glob.glob('data/fills/*.jsonl')):
    for l in open(f):
        d = json.loads(l)
        if d.get('bot') in fills: fills[d['bot']].append((f, d))
acc = {b: json.load(open(f'data/accounts/{b}.json')) for b in BOTS}

def book(bot):
    """FIFO-free average-cost book per instrument; realised = gross close P&L (before fees)."""
    pos = {}; real_gross = 0.0; fees = 0.0; cash = acc[bot]['start']; closed = []
    for f, d in fills[bot]:
        q, p, fee = d['qty'], d['px'], d['fee']; fees += fee
        s = pos.setdefault(d['inst'], [0.0, 0.0])
        if d['side'] == 'buy':
            cash -= q * p + fee; s[1] = (s[0] * s[1] + q * p) / (s[0] + q); s[0] += q
        else:
            cash += q * p - fee; g = q * (p - s[1]); real_gross += g; s[0] -= q; closed.append((d['inst'], q, s[1], p, g))
    return pos, real_gross, fees, cash, closed

books = {}
for b in BOTS:
    pos, rg, fees, cash, closed = book(b)
    books[b] = (pos, rg, fees, cash)
    print(f'===== {b}  ({acc[b]["name"]})  source: data/fills/*.jsonl, data/accounts/{b}.json')
    print(f'{"time(UTC)":15} {"ticker":38} side qty    px    fee   file')
    for f, d in fills[b]:
        print(f'{T(d["ts"]):15} {d["inst"]:38} {d["side"]:4} {d["qty"]:<5.0f} {d["px"]:.2f} {d["fee"]:6.2f}  {f[-16:-6]}  [{d.get("tag")}]')
    for c in closed: print(f'  closed {c[0]} q={c[1]:.0f} avg {c[2]:.4f} -> {c[3]:.2f} gross {c[4]:+.2f}')
    print(f'  gross realised {rg:+.2f} | fees (all fills) {fees:.2f} | realised net of ALL fees (incl. fees on open buys) {rg - fees:+.2f} | cash from fills {cash:.2f}')
    a = acc[b]
    print(f'  account: cash {a["cash"]:.2f} real {a["real"]:+.2f} fees {a["fees"]:.2f} n_fills {a["n_fills"]} n_closed {a["n_closed"]} -> tie cash {abs(cash - a["cash"]) < .006}, real {abs(rg - fees - a["real"]) < .006}, fees {abs(fees - a["fees"]) < .006}')
    for i, (q, avg) in pos.items():
        if q > 1e-9: print(f'  OPEN {i} q={q:.0f} avg {avg:.4f} (account avg {a["pos"].get(i, {}).get("avg")}, mk {a["pos"].get(i, {}).get("mk")})')

# ---- frames
frames = list(panel.frames('data', start=1798243200))   # 2026-12-26 00:00:00Z
print(f'\n===== frames since 2026-12-26 00:00Z: {len(frames)} (panel.frames default, 30-min cadence; fine frames not merged: these ladders close 12-28/ are not within 3h)')
def longs(b):
    out = {}
    for i, (q, avg) in books[b][0].items():
        if q > 1e-9:
            assert i.endswith(':Y'), i       # all open longs are YES here
            out[i[:-2]] = (q, avg)
    return out
def row(fr, mid):
    for m in fr['markets']:
        if m['id'] == mid: return m
    return None
def eq(b, fr):
    cash = books[b][3]; tot = cash; marks = {}
    for mid, (q, avg) in longs(b).items():
        r = row(fr, mid); bid = (r or {}).get('yb') or 0.0
        marks[mid] = (bid, (r or {}).get('ybs'), (r or {}).get('ya'), (r or {}).get('last')); tot += q * bid
    return tot, marks
for b in BOTS:
    print(f'\n--- {b} equity path (equity - start {acc[b]["start"]:.0f}); marks bid/ybs(size at bid)/ask/last')
    prev = None
    for fr in frames:
        e, mk = eq(b, fr); pnl = e - acc[b]['start']
        print(f'{T(fr["ts"])} ok={int(bool(fr["ok"]))} pnl {pnl:+8.2f} d {(pnl - prev) if prev is not None else 0:+8.2f} | ' +
              ' ; '.join(f'{k.split("-")[-1]}:{v[0]:.2f}/{v[1]}/{v[2]}/{v[3]}' for k, v in mk.items()))
        prev = pnl
    fr = frames[-1]; e, mk = eq(b, fr)
    print(f'LATEST frame {T(fr["ts"])} ok={fr["ok"]}: equity {e:.2f} pnl {e - acc[b]["start"]:+.2f}')
    for mid, (q, avg) in longs(b).items():
        bid, ybs, ya, last = mk[mid]; r = row(fr, mid)
        print(f'  {mid}: q={q:.0f} avg {avg:.4f} bid {bid} bid-size {ybs} ask {ya} last {last} | MTM at bid {q * bid:.2f} (unrealised vs cost {q * (bid - avg):+.2f}); '
              f'dump at top bid only: fill {min(q, ybs or 0):.0f} of {q:.0f} at {bid}; walking deeper depth UNAVAILABLE (no connector/ladder in frames) ')
    print(f'  account marks: ' + str({i: v.get('mk') for i, v in acc[b]['pos'].items()}))

# ---- cross-check against data/equity/2026-12-26.csv (engine's own per-tick equity: ts,bot,equity,alloc,n_pos) -- NOT used for my numbers
import csv
rows = {b: [] for b in BOTS}
for r in csv.reader(open('data/equity/2026-12-26.csv')):
    if r[1] in rows: rows[r[1]].append((float(r[0]), float(r[2]), float(r[3])))
for b in BOTS:
    R = rows[b]; print(f'\n--- {b}: data/equity/2026-12-26.csv has {len(R)} ticks, first {T(R[0][0])}, last {T(R[-1][0])} equity {R[-1][1]:.2f} (pnl {R[-1][1] - acc[b]["start"]:+.2f})')
    byts = {int(t): e for t, e, a in R}
    mx = 0
    for fr in frames:
        e, _ = eq(b, fr)
        near = min(byts, key=lambda t: abs(t - fr['ts']))
        mx = max(mx, abs(byts[near] - e)) if abs(near - fr['ts']) < 130 else mx
    print(f'  max |my frame equity - engine equity at nearest tick (<130 s)| over the {len(frames)} frames: {mx:.2f}')
    if b == 'P4-06':
        print('  tick-level path around the fall (every tick with |d|>=3 or the peak):')
        pk = max(R, key=lambda x: x[1]); print(f'  day peak {T(pk[0])} pnl {pk[1] - 1250:+.2f}')
        for (t0, e0, _), (t1, e1, _) in zip(R, R[1:]):
            if abs(e1 - e0) >= 3: print(f'   {T(t1)} pnl {e1 - 1250:+8.2f} d {e1 - e0:+7.2f}')

# ---- dump value at the LATEST frame's top bid only (taker fee = ceil(0.07*q*p*(1-p) to the cent); formula inferred from and reproduces all 7 fills)
def fee(q, p): return math.ceil(round(0.07 * q * p * (1 - p) * 100, 6)) / 100
print('\n===== sell-everything at the latest frame\'s TOP BID ONLY (frame has no ladder depth; connector not available; ybs = size at bid)')
for b in BOTS:
    fr = frames[-1]; tot = 0; tf = 0
    for mid, (q, avg) in longs(b).items():
        r = row(fr, mid); bid = r.get('yb') or 0.0; sz = r.get('ybs') or 0.0; fq = min(q, sz) if bid else 0
        pr = fq * bid; f = fee(fq, bid) if fq else 0; tot += pr; tf += f
        print(f'  {b} {mid}: q={q:.0f} sells {fq:.0f} at {bid} = {pr:.2f} fee {f:.2f} net {pr - f:.2f} (cost basis {q * avg:.2f}); unsold {q - fq:.0f}')
    print(f'  {b}: proceeds {tot:.2f} fees {tf:.2f}; cash after {books[b][3] + tot - tf:.2f} -> P&L vs start {books[b][3] + tot - tf - acc[b]["start"]:+.2f} (vs mark-to-bid {eq(b, fr)[0] - acc[b]["start"]:+.2f})')
