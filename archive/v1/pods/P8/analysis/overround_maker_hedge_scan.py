import gzip, json, glob, collections, math
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
tf = lambda p: math.ceil(0.07 * p * (1 - p) * 100) / 100     # per-contract taker fee, 1-lot rounding (worst case)
tf_bulk = lambda p: 0.07 * p * (1 - p)
mf = lambda p: 0.0175 * p * (1 - p)
hits = []; fam = collections.Counter(); evs = set(); n = 0
for f in files:
    d = json.load(gzip.open(f)); ts = d['ts']; ev = collections.defaultdict(list)
    for m in d['markets']:
        if m.get('mx') and m.get('status') == 'active': ev[m['event']].append(m)
    for e, ms in ev.items():
        if len(ms) < 2: continue
        n += 1
        yb = [m.get('yb') or 0 for m in ms]; ya = [m.get('ya') or 1 for m in ms]
        best = None
        for i, m in enumerate(ms):
            if ya[i] - yb[i] < 0.02: continue          # need room to post one tick inside the spread
            q = yb[i] + 0.01                          # our YES sell (NO bid at 1-q), post-only inside
            rest = sum(yb[j] for j in range(len(ms)) if j != i)
            edge = q + rest - 1 - mf(q) - sum(tf_bulk(yb[j]) for j in range(len(ms)) if j != i)
            depth = min((ms[j].get('ybs') or 0) for j in range(len(ms)) if j != i)
            if best is None or edge > best[0]: best = (edge, m['id'], depth)
        if best and best[0] > 0:
            hits.append((round(best[0], 4), e, round(best[2]), ts)); fam[ms[0]['series']] += 1; evs.add(e)
print(f'event-snaps {n}; hybrid maker-leg+taker-hedge positive: {len(hits)} ({len(hits)/n:.2%}) in {len(evs)} events')
print('families:', fam.most_common(10))
print('edge>=1c:', sum(h[0] >= 0.01 for h in hits), ' edge>=1c & hedge depth>=50:', sum(h[0] >= 0.01 and h[2] >= 50 for h in hits))
for h in sorted(hits, reverse=True)[:12]: print(h)
