"""OVERREACT-837 arithmetic and the perp-vs-bracket check at frame resolution (12-21, 12-22: the 2-min tape has rolled off; 12-23: exact tape row in overreact-837-wti-cert.py).
Read-only; python3 -I -W ignore from repo root."""
import gzip, json, glob, datetime, math
U = lambda t: datetime.datetime.utcfromtimestamp(t)
BR = {'2026-12-21': (81.49, 81.99), '2026-12-22': (83.99, 84.49), '2026-12-23': (80.99, 81.49)}
for day, (lo, hi) in BR.items():
    for f in sorted(glob.glob('data/snaps/%s/*.json.gz' % day)):
        d = json.load(gzip.open(f)); t = U(d['ts']); mins = t.hour * 60 + t.minute
        if 19 * 60 + 5 <= mins <= 19 * 60 + 55:
            p = d['perps']['P:KXWTIFUTURE']
            mid = (p['bid'] + p['ask']) / 2 * 100
            print(day, t.strftime('%H:%M:%S'), 'perp mid %.3f ref %.3f' % (mid, p['ref'] * 100), 'bracket (%.2f, %.2f] inside(mid): %s' % (lo, hi, lo < mid <= hi))
print()
for C, p in ((500, .97), (500, .98), (500, .99), (515, .97)):
    fee = math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100
    print('C=%d ask %.2f: order fee $%.2f = %.3fc/ct; gross %.1fc; net %.2fc/ct; net $%.2f' % (C, p, fee, 100 * fee / C, 100 * (1 - p), 100 * ((1 - p) - fee / C), C * (1 - p) - fee))
print('0.5%% of $100,000 = $%.0f -> %.0f contracts at 0.97' % (500, 500 / 0.97))
print('12-21 post-print tape, 5-120 min (3,314.7 @5.76c + 7,838.8 @3.34c + 47,134.6 @2.85c): $%.0f at tape sizes, net' % ((3314.7 * 5.76 + 7838.8 * 3.34 + 47134.6 * 2.85) / 100))
print('12-22+12-23 same bins 15-120 min: %.0f contracts, $%.0f net' % (26830 + 976 + 7366.6 + 6750 + 6000 + 4500, (26830 * .21 + 976 * 0 + 7366.6 * .07) / 100))
