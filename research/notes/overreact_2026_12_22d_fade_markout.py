"""Markout of each P8 fade/maker entry against the recorded 30-min frames (read-only). python3 -I <this>.
For each entry fill: held-side mid and bid at the frame before the fill (F-1), at the fill frame (F0) and at F+1..F+4,
plus the last frame before the market's close. 'Fade direction' = held-side mid rises after the entry."""
import json, glob, gzip, datetime as dt
ROOT = '/home/claude/kalshi-capital/'
frames = []
for f in sorted(glob.glob(ROOT + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if d.get('ok'): frames.append((d['ts'], {m['id']: m for m in d['markets']}))
frames.sort(key=lambda x: x[0])
print('frames', len(frames), dt.datetime.fromtimestamp(frames[0][0], dt.UTC), '->', dt.datetime.fromtimestamp(frames[-1][0], dt.UTC))
def held(m, side):
    if m is None: return None
    if side == 'Y': b, a = m.get('yb'), m.get('ya')
    else: b, a = m.get('nb'), m.get('na')
    if b is None or a is None: return None
    return round(b, 3), round(a, 3), round((a + b) / 2, 4)
bots = {'P8-01', 'P8-02', 'P8-03'}
ent = {}
for f in sorted(glob.glob(ROOT + 'data/fills/*.jsonl')):
    for l in open(f):
        r = json.loads(l)
        if r['bot'] in bots and r['side'] == 'buy':
            ent.setdefault((r['bot'], r['inst']), []).append(r)
for (b, inst), rs in ent.items():
    tok, side = inst.rsplit(':', 1)
    ts0 = rs[0]['ts']; q = sum(x['qty'] for x in rs); avg = sum(x['qty'] * x['px'] for x in rs) / q
    i0 = max(i for i, (t, _) in enumerate(frames) if t <= ts0 + 20)   # frame whose tick produced the fill
    print('\n%s %s qty %d avg %.4f first fill %s  (frame F0 = %s)' % (b, inst, q, avg, dt.datetime.fromtimestamp(ts0, dt.UTC).strftime('%m-%d %H:%M:%S'), dt.datetime.fromtimestamp(frames[i0][0], dt.UTC).strftime('%m-%d %H:%M')))
    print('   %-7s %-20s %-26s %s' % ('frame', 'utc', 'held bid/ask/mid', 'mid - fill px'))
    for k in range(-1, 6):
        i = i0 + k
        if i < 0 or i >= len(frames): continue
        h = held(frames[i][1].get(tok), side)
        close = frames[i][1].get(tok, {}).get('close') if frames[i][1].get(tok) else None
        mins = (close - frames[i][0]) / 60 if close else None
        print('   F%+d    %-20s %-26s %s   mins_to_close=%s' % (k, dt.datetime.fromtimestamp(frames[i][0], dt.UTC).strftime('%m-%d %H:%M'), h, ('%+.3f / bid %+.3f' % (h[2] - avg, h[0] - avg)) if h else '-', '%.0f' % mins if mins is not None else '-'))
