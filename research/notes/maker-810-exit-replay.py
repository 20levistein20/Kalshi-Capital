#!/usr/bin/env python3 -I
"""MAKER-810 pre-declared replay: would a resting post-only SELL (maker exit) have beaten the taker exit
the fund's bots actually made on event-contract inventory?  Read-only on data/.  Run: python3 -I <this>.

PRE-DECLARED (written before any number was printed):
 population : every ledger fill with side=sell, inst starting 'K:' and tag in {converged, edge gone, thesis flipped,
              exit reverted} (the bot's own voluntary exits; retired-by-pm / ladder / hedge exits are forced and excluded).
 decision   : the snapshot frame whose ts equals the fill ts (verified: frame ts - fill ts = 0.0 on every fill).
 taker cf   : proceeds at the frame's token bid b0, minus ceil(0.07*C*b0*(1-b0)) (the engine taker fee).
 policy J   : rest a post-only sell at the token ask a0 (join) for ONE frame (frame i -> i+1).
 policy I   : rest at a0 - 0.01 when ask-bid >= 0.02 (improve), else same as J.
 fill rule  : (certain) next frame's token bid >= our price -> full fill at our price;
              (print) recorded taker prints in (ts_i, ts_i+1] buying our token at >= our price count 50% of size,
              less queue ahead (displayed ask size for J, 0 for I); fraction capped at 1.
 unfilled   : sells the remainder at frame i+1 token bid with the taker fee (as the bot would on the next tick).
 gap rule   : if the market is missing from frame i+1 the exit is dropped (counted).
 statistic  : delta = policy proceeds - taker proceeds, cents per contract, contract-weighted; clusters = (bot, market).
 maker fee  : 0 on every series involved (data/cache/kalshi_series.json 'quadratic' mult 1.0).
"""
import gzip, json, glob, math, bisect, collections, random, datetime
R = '/home/claude/kalshi-capital/data/'
TAGS = ('converged', 'edge gone', 'thesis flipped', 'exit reverted')

def tfee(c, p):
    return math.ceil(round(0.07 * c * p * (1 - p), 6) * 100 - 1e-9) / 100.0

frames = []
for f in sorted(glob.glob(R + 'snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    frames.append((d['ts'], {m['id']: m for m in d['markets']}))
ts = [t for t, _ in frames]
# tape: dedupe prints
seen = set(); prints = collections.defaultdict(list)
for f in sorted(glob.glob(R + 'episodes/*/steps.jsonl.gz')):
    for line in gzip.open(f, 'rt'):
        e = json.loads(line)
        for t in e['trades']:
            k = (t['t'], t['ts'], t['yp'], t['n'], t['side'])
            if k in seen: continue
            seen.add(k); prints[t['t']].append((t['ts'], t['yp'], t['n'], t['side']))
rows = []
for f in sorted(glob.glob(R + 'fills/*.jsonl')):
    for l in open(f):
        l = l.strip()
        if l: rows.append(json.loads(l))
ex = [r for r in rows if r['side'] == 'sell' and r['inst'].startswith('K:') and r['tag'] in TAGS]
print('voluntary event-contract exit fills:', len(ex), 'contracts', sum(r['qty'] for r in ex))

def tok(m, side, kind):
    if side == 'Y': return m.get('yb' if kind == 'bid' else 'ya')
    return m.get('nb' if kind == 'bid' else 'na')

res = []; drop = collections.Counter()
for r in ex:
    mk, side = r['inst'][2:].rsplit(':', 1); mid_ = 'K:' + mk
    i = bisect.bisect_left(ts, r['ts'] - 0.5)
    if i >= len(ts) or abs(ts[i] - r['ts']) > 1 or i + 1 >= len(ts): drop['noframe'] += 1; continue
    m0 = frames[i][1].get(mid_); m1 = frames[i + 1][1].get(mid_)
    if not m0 or not m1: drop['market_missing'] += 1; continue
    b0, a0, b1 = tok(m0, side, 'bid'), tok(m0, side, 'ask'), tok(m1, side, 'bid')
    if None in (b0, a0, b1): drop['nullquote'] += 1; continue
    gap_h = (ts[i + 1] - ts[i]) / 60
    if gap_h > 45: drop['gap>45min'] += 1; continue
    qa = (m0.get('yas') if side == 'Y' else m0.get('ybs')) or 0.0   # displayed size at our token's ask
    c = r['qty']; tk = c * b0 - tfee(c, b0)
    out = {'bot': r['bot'], 'mk': mk, 'side': side, 'c': c, 'b0': b0, 'a0': a0, 'b1': b1, 'px': r['px'], 'tag': r['tag'],
           'taker': tk}
    for name, price in (('J', a0), ('I', round(a0 - 0.01, 2) if a0 - b0 >= 0.0199 else a0)):
        q = qa if (name == 'J' or price == a0) else 0.0
        if b1 >= price - 1e-9: f_cert = 1.0
        else: f_cert = 0.0
        vol = 0.0
        for (pts, yp, n, ts_side) in prints.get(mk, []):
            if not (ts[i] < pts <= ts[i + 1]): continue
            if side == 'Y' and ts_side == 'yes' and yp >= price - 1e-9: vol += n
            if side == 'N' and ts_side == 'no' and (1 - yp) >= price - 1e-9: vol += n
        f_pr = max(f_cert, min(1.0, max(0.0, 0.5 * vol - q) / c))
        for lab, f in (('cert', f_cert), ('print', f_pr)):
            fill = f * c * price
            rest = (1 - f) * c
            tail = rest * b1 - (tfee(rest, b1) if rest > 0 else 0.0)
            out[name + lab] = (fill + tail, f)
    res.append(out)
print('dropped:', dict(drop), ' replayed exit fills:', len(res), 'contracts', sum(o['c'] for o in res))
print('actual fill px equals frame bid b0 on', sum(1 for o in res if abs(o['px'] - o['b0']) < 1e-9), 'of', len(res))

def summarize(key):
    num = sum(o[key][0] - o['taker'] for o in res); den = sum(o['c'] for o in res)
    fr = sum(o[key][1] * o['c'] for o in res) / den
    cl = collections.defaultdict(lambda: [0.0, 0.0])
    for o in res:
        k = (o['bot'], o['mk']); cl[k][0] += o[key][0] - o['taker']; cl[k][1] += o['c']
    ks = list(cl)
    rnd = random.Random(810)
    bs = []
    for _ in range(4000):
        s = [ks[rnd.randrange(len(ks))] for _ in ks]
        n_ = sum(cl[k][0] for k in s); d_ = sum(cl[k][1] for k in s)
        bs.append(100 * n_ / d_)
    bs.sort()
    return 100 * num / den, fr, bs[100], bs[3900], len(ks)

print('\nTaker mean proceeds c/ct (b0 net of fee):', round(100 * sum(o['taker'] for o in res) / sum(o['c'] for o in res), 3))
for key in ('Jcert', 'Jprint', 'Icert', 'Iprint'):
    d, f, lo, hi, nk = summarize(key)
    print('policy %-7s delta %+7.3f c/ct  filled-share %.3f  cluster-bootstrap 95%% [%+.2f, %+.2f]  clusters %d' % (key, d, f, lo, hi, nk))
print('\nper-exit detail (c=contracts): bot market side c b0 a0 b1 | J cert fill, J print fill, delta_cert c/ct')
for o in res:
    print(o['bot'], o['mk'], o['side'], o['c'], o['b0'], o['a0'], o['b1'], '| %.2f %.2f | %+.2f' % (o['Jcert'][1], o['Jprint'][1], 100 * (o['Jcert'][0] - o['taker']) / o['c']))
# what happened to the held position: next-frame bid change vs exit bid (value of speed)
print('\nmean (b1-b0) c/ct contract-weighted (price path after exit):', round(100 * sum((o['b1'] - o['b0']) * o['c'] for o in res) / sum(o['c'] for o in res), 3))
print('share of contracts where b1 < b0 (price kept falling):', round(sum(o['c'] for o in res if o['b1'] < o['b0']) / sum(o['c'] for o in res), 3))
