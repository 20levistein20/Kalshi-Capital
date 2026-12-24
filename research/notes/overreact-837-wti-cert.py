"""OVERREACT-837 measurement: does the WTI perp tape at the ICE-settle minute (19:30Z) certify the KXWTI daily's far rungs, and what did the
daily book quote in the 4 h before its 23:30Z close? Read-only. Frame window used: data/snaps frames with ts >= 12-23 19:32Z (after the decision read).
Decision input: the perp_tape row at 19:30:04Z (bid, ask) only. Outcome: connector get_market results (hand-entered, below). python3 -I -W ignore from repo root."""
import gzip, json, glob, datetime, math
U = lambda t: datetime.datetime.utcfromtimestamp(t)
DAY = (2026, 12, 23)
# connector results 2026-12-24T01:26Z (get_market, status finalized): T80.99 yes, T81.49 no  => settle in (80.99, 81.49]
LO, HI = 80.99, 81.49
tape = json.load(open('data/meta/perp_tape.json'))['KXWTIFUTURE']
row = [r for r in tape if U(r[0]).day == 23 and U(r[0]).hour == 19 and U(r[0]).minute == 30][0]
mid = (row[1] + row[2]) / 2 * 100
print('perp tape row', U(row[0]).strftime('%H:%M:%S'), 'bid/ask', row[1], row[2], 'last', row[3], 'ref', row[4], '-> mid %.3f ref %.3f' % (mid, row[4] * 100))
print('settle bracket (%.2f, %.2f]; mid inside: %s; distance to nearest edge %.3f' % (LO, HI, LO < mid <= HI, min(mid - LO, HI - mid)))
fee = lambda c, p: math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100  # dollars for the order
for thr in (0.50, 0.35):
    print('\n== threshold |K - perp| >= %.2f  (perp %.3f)' % (thr, mid))
    for f in sorted(glob.glob('data/snaps/2026-12-23/*.json.gz')):
        d = json.load(gzip.open(f)); t = U(d['ts'])
        if t.hour * 60 + t.minute < 19 * 60 + 32 or t.hour * 60 + t.minute > 23 * 60 + 29: continue
        out = []
        for m in d['markets']:
            if m['series'] != 'KXWTI' or '26DEC2318' not in m['id']: continue
            K = m['strike']['floor']
            if abs(K - mid) < thr: continue
            if K < mid:   # buy YES, pays 1 if settle > K (true: settle > LO >= K when K <= LO)
                p = m.get('ya'); sz = m.get('yas'); side = 'YES'; win = K < LO + 1e-9 or K <= LO
            else:
                p = m.get('na'); sz = m.get('ybs'); side = 'NO'; win = K >= HI
            if p is None: continue
            net = (1 - p) - fee(100, p) / 100
            out.append((K, side, p, sz, round(net * 100, 2), win))
        if out:
            print(t.strftime('%H:%M'), ' | '.join('%s%s ask %.2f x%s net %+.2fc%s' % (k, s, p, sz, n, '' if w else ' LOSS') for k, s, p, sz, n, w in out))
