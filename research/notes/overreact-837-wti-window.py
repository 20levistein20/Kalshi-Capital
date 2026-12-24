"""OVERREACT-837: the 19:30Z-23:30Z window of every KXWTI daily the ledger holds a settled bracket for (12-21, 12-22, 12-23).
For each frame >= 19:31Z, every rung the SETTLED bracket decides (K <= LO -> YES certain, K >= HI -> NO certain; hindsight, this is the upper bound on
what any certificate could reach) is listed with the best ask of its winning side, displayed size and net cents per contract after the taker fee at 100 lots.
Brackets: 12-21 (81.49,81.99] from settled.json; 12-22 (83.99,84.49] from research/notes/p8-prereg-settle-2026-12-22.result.md (boundary rungs read
with public get_market there); 12-23 (80.99,81.49] get_market 2026-12-24T01:26Z. Read-only; python3 -I -W ignore from repo root."""
import gzip, json, glob, datetime, math
U = lambda t: datetime.datetime.utcfromtimestamp(t)
BR = {'2026-12-21': ('26DEC2118', 81.49, 81.99), '2026-12-22': ('26DEC2218', 83.99, 84.49), '2026-12-23': ('26DEC2318', 80.99, 81.49)}
fee = lambda p: math.ceil(0.07 * 100 * p * (1 - p) - 1e-9) / 100   # dollars per contract at C=100 (fee rounded on the 100-lot order)
tot = {}
for day, (ev, LO, HI) in BR.items():
    print('\n=== %s %s settle in (%.2f, %.2f]' % (day, ev, LO, HI))
    nfr = 0; nstale = 0
    for f in sorted(glob.glob('data/snaps/%s/*.json.gz' % day)):
        d = json.load(gzip.open(f)); t = U(d['ts']); mins = t.hour * 60 + t.minute
        if mins < 19 * 60 + 31 or mins > 23 * 60 + 29: continue
        rows = []
        for m in d['markets']:
            if m['series'] != 'KXWTI' or ev not in m['id']: continue
            K = m['strike']['floor']
            if K <= LO + 1e-9: p, sz, s = m.get('ya'), m.get('yas'), 'Y'
            elif K >= HI - 1e-9: p, sz, s = m.get('na'), m.get('ybs'), 'N'
            else: continue
            rows.append((K, s, p, sz))
        nfr += 1
        have = [(K, s, p, sz, round(100 * (1 - p - fee(p)), 2)) for K, s, p, sz in rows if p is not None]
        stale = [h for h in have if h[4] >= 1.0 and (h[3] or 0) >= 100]
        if stale: nstale += 1
        print(t.strftime('%H:%M'), 'decided rungs %d, with a winning-side ask %d' % (len(rows), len(have)), '| best:', sorted(have, key=lambda h: -h[4])[:3])
    print('frames', nfr, 'frames with a decided-side ask netting >=1.0c and >=100 lots:', nstale)
    tot[day] = (nfr, nstale)
print('\nSUMMARY', tot)
