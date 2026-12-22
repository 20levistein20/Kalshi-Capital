"""STORAGE-306: noise floor of the STORAGE-305 K2 statistic. Over consecutive recorded frames with the HH perp open at both ends and the same KXNATGASD event
(>= 4 two-sided rungs, spread <= 4c, bracketing 0.5 at both ends, >= 3 h to close), regress d(ladder median) on d(perp ref/cs) through the origin and report the residual sd.
Read-only; python3 -I from the repo root. Descriptive: 30-min pairs, one Monday and one Tuesday morning of open-perp frames."""
import json, gzip, glob, re, math, statistics as st, collections
def med4(ms):
    pts = []
    for m in ms:
        if not (m.get('yb') and m.get('ya') and m['ya'] < 1) or m['ya'] - m['yb'] > 0.04: continue
        pts.append((float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)), (m['yb'] + m['ya']) / 2))
    pts.sort()
    for i in range(1, len(pts)):
        if pts[i][1] > pts[i-1][1]: pts[i] = (pts[i][0], pts[i-1][1])
    if len(pts) < 4: return None
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1: return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt')); p = d['perps'].get('P:KXHHGASFUTURE') or {}
    if not (p.get('open') and p.get('ref') and p.get('cs')): rows.append(None); continue
    evs = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] == 'KXNATGASD': evs[m['event']].append(m)
    ch = None
    for e in sorted(evs):
        cl = evs[e][0].get('close')
        if cl and cl - d['ts'] >= 3 * 3600: ch = e; break
    rows.append({'t': d['ts'], 'ev': ch, 'med': med4(evs[ch]) if ch else None, 'perp': p['ref'] / p['cs']})
pairs = [(b['med'] - a['med'], b['perp'] - a['perp']) for a, b in zip(rows, rows[1:]) if a and b and a['ev'] == b['ev'] and a['med'] and b['med'] and b['t'] - a['t'] < 2100]
x = [p[1] for p in pairs]; y = [p[0] for p in pairs]
beta = sum(a*b for a, b in zip(x, y)) / sum(a*a for a in x)
res = [b - beta*a for a, b in zip(x, y)]
print('consecutive open-perp pairs, same event, valid medians: n=%d' % len(pairs))
print('sd d(perp ref) %.4f ; sd d(median) %.4f ; slope through origin %.2f ; residual sd %.4f (1c = 0.01)' % (st.pstdev(x), st.pstdev(y), beta, st.pstdev(res)))
big = [(a, b) for a, b in pairs if abs(a) >= 0.01]
print('pairs with |d perp| >= 0.01: n=%d, ratio d(median)/d(perp) mean %.2f sd %.2f' % (len(big), st.mean(b/a for a, b in big), st.pstdev([b/a for a, b in big])) if big else 'no pairs >= 1c')
print('one release = one ratio: with residual sd s and |d perp| = D, the ratio has noise about s/D: at D = 1c %.2f, at D = 3c %.2f' % (st.pstdev(res)/0.01, st.pstdev(res)/0.03))
