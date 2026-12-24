"""STORAGE-311 step 2: path of the KXEIACRUDEW-26DEC23 ladder from 12-20 to the 15:29Z close, from data/snaps only.
Outcome used for scoring: first EIA print for week ending 12-18 lies in (423, 424] (connector get_market results,
2026-12-24T02:36Z: T420 yes, T422 yes, T423 yes, T424 no) -> rung k settles YES iff k <= 423.
Usage: python3 -I storage311_release_ladder_path.py <repo>"""
import sys, json, gzip, glob, math, datetime, collections
repo = sys.argv[1]
sys.path.insert(0, repo)
from engine.fees import kalshi_fee
UTC = datetime.UTC
CLOSE = datetime.datetime(2026, 12, 23, 15, 29, tzinfo=UTC).timestamp()
API = datetime.datetime(2026, 12, 22, 21, 30, tzinfo=UTC).timestamp()
def outcome(k): return 1.0 if k <= 423 else 0.0
def Phi(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
frames = []
for f in sorted(glob.glob(repo + '/data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    ms = [m for m in d['markets'] if m.get('event') == 'K:KXEIACRUDEW-26DEC23' and m.get('strike')]
    if ms and d['ts'] <= CLOSE + 60:
        frames.append((d['ts'], sorted(ms, key=lambda m: m['strike']['floor'])))
print('frames of the DEC23 ladder up to close:', len(frames))
print('\n== 1. spread and depth by phase (rungs with both sides quoted) ==')
def phase(ts):
    return 'pre-API (<21:30Z 12-22)' if ts < API else ('API..+2h' if ts < API + 7200 else ('+2h..close-3h' if ts < CLOSE - 10800 else 'last 3h'))
agg = collections.defaultdict(list)
for ts, ms in frames:
    sp = [(m['ya'] - m['yb']) for m in ms if m.get('yb') is not None and m.get('ya') is not None]
    n_ok = sum(1 for s in sp if s <= 0.06)
    agg[phase(ts)].append((len(ms), len(sp), n_ok, sorted(sp)[len(sp)//2] if sp else None))
for ph in ['pre-API (<21:30Z 12-22)', 'API..+2h', '+2h..close-3h', 'last 3h']:
    v = agg[ph]
    med = sorted(x[3] for x in v if x[3] is not None)
    print('%-26s frames %3d  mean rungs %.1f  mean rungs with <=6c spread %.1f  median-of-median spread %.2f' % (ph, len(v), sum(x[0] for x in v)/len(v), sum(x[2] for x in v)/len(v), med[len(med)//2]))
print('\n== 2. last frame before close: quotes vs outcome (strictly pre-close information) ==')
ts, ms = frames[-1]
print('frame', datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ'), '(%.0f min before close)' % ((CLOSE-ts)/60))
for m in ms:
    k = m['strike']['floor']
    print('  T%-4d bid %s ask %s last %s vol24 %s oi %s  settles %d' % (k, m.get('yb'), m.get('ya'), m.get('last'), m['vol24'], m['oi'], outcome(k)))
# PIT-style: use 'last' prices for rungs 420..426 as the market's last word
pts = [(m['strike']['floor'], m['last']) for m in ms if m.get('last') is not None and 418 <= m['strike']['floor'] <= 426]
print('last prices:', pts)
best = None
for mu10 in range(4150, 4300):
    for sd10 in range(3, 80):
        mu, sd = mu10/10, sd10/10
        e = sum((Phi((mu-K)/sd)-p)**2 for K, p in pts if 0.03 < p < 0.97)
        if best is None or e < best[0]: best = (e, mu, sd)
print('normal fit to last prices strictly between .03 and .97:', 'mu %.1f sd %.1f' % best[1:], '(rungs used: %s)' % [K for K, p in pts if 0.03 < p < 0.97])
print('\n== 3. traded volume after the API print: per frame, rungs whose vol rose; buyer P&L vs the realised outcome ==')
prev = {}
rows = []
for ts, ms in frames:
    for m in ms:
        v = m['vol']; k = m['strike']['floor']
        if m['id'] in prev and v - prev[m['id']] > 0 and ts > API:
            q = v - prev[m['id']]; p = m.get('last')
            if p is not None:
                rows.append((ts, k, q, p, outcome(k) - p))
        prev[m['id']] = v
print('volume increments after 21:30Z with a last price:', len(rows), 'contracts', round(sum(r[2] for r in rows), 1))
by = collections.defaultdict(lambda: [0, 0])
for ts, k, q, p, pl in rows:
    by[k][0] += q; by[k][1] += q*pl
for k in sorted(by): print('  T%d  contracts %.1f  YES-buyer P&L per contract at last price %.3f (before fees)' % (k, by[k][0], by[k][1]/by[k][0]))
tot = sum(r[2] for r in rows); wsum = sum(r[2]*r[4] for r in rows)
print('volume-weighted YES-buyer P&L per contract: %.3f  (n_rungs %d, ONE settled release)' % (wsum/tot, len(by)))
print('\n== 4. centre path from the last-price ladder per frame (rungs with last in .03-.97), for context only ==')
for ts, ms in frames[::6] + [frames[-1]]:
    pts = [(m['strike']['floor'], m['last']) for m in ms if m.get('last') is not None and 0.03 < m['last'] < 0.97]
    if len(pts) >= 3:
        best = None
        for mu10 in range(4100, 4300):
            for sd10 in range(5, 80):
                mu, sd = mu10/10, sd10/10
                e = sum((Phi((mu-K)/sd)-p)**2 for K, p in pts)
                if best is None or e < best[0]: best = (e, mu, sd)
        print('  ', datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ'), 'n', len(pts), 'mu %.1f sd %.1f' % best[1:])
