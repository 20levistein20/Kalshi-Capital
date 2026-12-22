"""OVERREACT-823: does a rung's idiosyncratic residual vs its own ladder neighbours revert by the next 30-min frame?
Read-only on data/snaps. Run: python3 -I research/notes/overreact-823-rung-residual-2026-12-22.py
Pre-declared (before any output was seen): trigger |resid| >= D=3.0c; target spread <= 2c; neighbour spread <= 4c;
neighbour strike gap <= 3 grid steps each side; target mid in [0.05,0.95]; frame gap 20..45 min; entry at the ask (cheap) or bid (rich)
at t, exit at the opposite touch at t+1 (LESSONS: bid-mark), taker fee ceil(0.07*C*P*(1-P)) per 100 lots both legs.
Exploration = frames before 2026-12-21T12:00Z; confirmation = frames after. Clusters = (event, UTC date).
"""
import gzip, json, glob, math, random, collections, datetime, sys
from statistics import NormalDist
N = NormalDist()
D = 0.03
def cl(p): return min(max(p, 1e-4), 1 - 1e-4)
def fee100(p):  # dollars per contract for a 100-lot order, ceil to the cent
    return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if not d.get('ok', True): continue
    ev = collections.defaultdict(list)
    for m in d['markets']:
        if m.get('cat') != 'commodities': continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None: continue
        if not (m['ya'] > m['yb'] > 0): continue
        ev[m['event']].append(dict(id=m['id'], k=st['floor'], b=m['yb'], a=m['ya'], mid=(m['yb'] + m['ya']) / 2, bs=m.get('ybs', 0), as_=m.get('yas', 0)))
    for e in ev: ev[e].sort(key=lambda r: r['k'])
    frames.append((d['ts'], ev))
print('frames', len(frames), datetime.datetime.utcfromtimestamp(frames[0][0]), datetime.datetime.utcfromtimestamp(frames[-1][0]))

def step_of(rs):
    ks = sorted(set(r['k'] for r in rs)); gaps = [b - a for a, b in zip(ks, ks[1:])]
    return min(gaps) if gaps else None

def loo(rs):
    """per interior rung: probit-linear interpolation between nearest two-sided neighbours (LOO)."""
    st = step_of(rs); out = {}
    if not st: return out
    for i in range(1, len(rs) - 1):
        lo, hi, r = rs[i - 1], rs[i + 1], rs[i]
        if hi['k'] - r['k'] > 3.01 * st or r['k'] - lo['k'] > 3.01 * st: continue
        if (lo['a'] - lo['b']) > 0.04 or (hi['a'] - hi['b']) > 0.04: continue
        if not (hi['mid'] < r['mid'] < lo['mid'] or abs(lo['mid'] - hi['mid']) < 1e-9): pass
        z1, z2 = N.inv_cdf(cl(lo['mid'])), N.inv_cdf(cl(hi['mid']))
        w = (r['k'] - lo['k']) / (hi['k'] - lo['k'])
        fit = N.cdf(z1 + w * (z2 - z1))
        out[r['id']] = (r, fit)
    return out

rows = []  # one row per trigger
allres = []
trigset=set()
for fi, ((t0, e0), (t1, e1)) in enumerate(zip(frames, frames[1:])):
    dt = (t1 - t0) / 60
    if not (20 <= dt <= 45): continue
    for e, rs in e0.items():
        if e not in e1: continue
        L0 = loo(rs); L1 = loo(e1[e])
        for rid, (r, fit) in L0.items():
            if rid not in L1: continue
            r1, fit1 = L1[rid]
            if not (0.05 <= r['mid'] <= 0.95): continue
            res0 = r['mid'] - fit; res1 = r1['mid'] - fit1
            allres.append((res0, res1 - res0))
            if abs(res0) >= D: trigset.add((e, rid, fi))
            if (r['a'] - r['b']) > 0.02 + 1e-9: continue
            if abs(res0) < D: continue
            if res0 < 0:   # rung cheap vs neighbours: buy at ask, sell at bid at t+1
                pin, pout, side = r['a'], r1['b'], 'buy'
                gross = pout - pin
            else:          # rung rich: sell at bid (= buy NO at 1-b), exit buy back at ask
                pin, pout, side = r['b'], r1['a'], 'sell'
                gross = pin - pout
            fees = fee100(pin if side == 'buy' else 1 - pin) + fee100(pout if side == 'buy' else 1 - pout)
            rows.append(dict(t=t0, e=e, id=rid, res0=res0, dres=res1 - res0, side=side, gross=gross, net=gross - fees,
                             day=datetime.datetime.utcfromtimestamp(t0).strftime('%m-%d'), fi=fi, size=min(r['as_'] if side == 'buy' else r['bs'], 1e9),
                             series=e.split('-')[0][2:], mid_move=r1['mid'] - r['mid'], spread=r['a'] - r['b']))
print('rung-frame pairs with LOO residual', len(allres))
# unconditional reversion slope
xs = [a for a, b in allres]; ys = [b for a, b in allres]
mx = sum(xs) / len(xs); my = sum(ys) / len(ys)
sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
print('pooled slope d(resid)/resid = %.3f  (-1 = full one-frame reversion; 0 = none)  n=%d' % (sxy / sxx, len(xs)))
big = [(a, b) for a, b in allres if abs(a) >= D]
print('|resid|>=3c pairs:', len(big), ' mean resid0 %.4f mean d(resid) %.4f' % (sum(a for a, b in big) / len(big), sum(b for a, b in big) / len(big)))

def summarize(name, rs, seed=1):
    if not rs: print(name, 'n=0'); return
    cls = collections.defaultdict(list)
    for r in rs: cls[(r['e'], r['day'])].append(r)
    keys = list(cls)
    def mean_by(ks, fld):
        v = [x[fld] for k in ks for x in cls[k]]
        return sum(v) / len(v)
    rnd = random.Random(seed); bs = []
    for _ in range(4000):
        ks = [rnd.choice(keys) for _ in keys]; bs.append(mean_by(ks, 'net'))
    bs.sort()
    print('%-34s triggers %4d clusters %3d | gross %+.2fc net %+.2fc | 90%% cluster-bootstrap net [%+.2f, %+.2f]c | share net>0 %.0f%% | median depth %s' % (
        name, len(rs), len(keys), 100 * mean_by(keys, 'gross') if False else 100 * sum(x['gross'] for x in rs) / len(rs),
        100 * sum(x['net'] for x in rs) / len(rs), 100 * bs[200], 100 * bs[3800], 100 * sum(1 for x in rs if x['net'] > 0) / len(rs),
        sorted(x['size'] for x in rs)[len(rs) // 2]))
CUT = datetime.datetime(2026, 12, 21, 12).timestamp()
summarize('ALL', rows)
summarize('exploration (<12-21 12Z)', [r for r in rows if r['t'] < CUT])
summarize('confirmation (>=12-21 12Z)', [r for r in rows if r['t'] >= CUT])
summarize('buy only', [r for r in rows if r['side'] == 'buy'])
summarize('sell only', [r for r in rows if r['side'] == 'sell'])
for s in sorted(set(r['series'] for r in rows)):
    summarize('series ' + s, [r for r in rows if r['series'] == s])
# placebo: same trigger, sign flipped (momentum)
print('mean next-frame mid move in the direction of reversion (c): %.2f' % (100 * sum((r['mid_move'] if r['side'] == 'buy' else -r['mid_move']) for r in rows) / max(1, len(rows))))
print('mean residual at trigger |c|: %.2f' % (100 * sum(abs(r['res0']) for r in rows) / max(1, len(rows))))
# how often is the trigger a persistent standing quote (same rung triggered again next frame)?
ids = collections.Counter((r['e'], r['id']) for r in rows)
print('distinct rungs triggered', len(ids), 'rungs triggering >=3 frames', sum(1 for v in ids.values() if v >= 3), 'share of triggers on those', round(sum(v for v in ids.values() if v >= 3) / max(1, len(rows)), 2))

# ---- robustness cuts added after the first run (declared here, same trigger rule) ----
for r in rows: r['fresh'] = (r['e'], r['id'], r['fi'] - 1) not in trigset
PERP = {'KXWTI','KXBRENTD','KXBRENTW','KXGOLDD','KXGOLDW','KXSILVERD','KXSILVERW','KXCOPPERD','KXNATGASD','KXNATGASW'}
print('--- robustness ---')
summarize('fresh triggers (not triggered at t-1)', [r for r in rows if r['fresh']])
summarize('perp-backed D/W series', [r for r in rows if r['series'] in PERP])
summarize('perp-backed AND fresh', [r for r in rows if r['series'] in PERP and r['fresh']])
summarize('fresh, |resid| 3-6c', [r for r in rows if r['fresh'] and abs(r['res0']) < 0.06])
fr = [r for r in rows if r['fresh']]
if fr: print('fresh: mean reversion captured at mid, direction of reversion (c): %.2f ; mean |resid| %.2f' % (100 * sum((r['mid_move'] if r['side'] == 'buy' else -r['mid_move']) for r in fr) / len(fr), 100 * sum(abs(r['res0']) for r in fr) / len(fr)))
for nm, sub in (('ALL', rows), ('fresh', fr)):
    if sub:
        v = [ (r['mid_move'] if r['side']=='buy' else -r['mid_move']) - r['spread']/2 - fee100(0.5) for r in sub]
        print('best case (exit at t+1 MID, entry half-spread + one fee at p=.5) %s: %+.2fc per contract, n=%d' % (nm, 100*sum(v)/len(v), len(v)))
