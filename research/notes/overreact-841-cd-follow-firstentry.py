"""OVERREACT-841 step 3: the bot-realistic version of rule R1 (any spread, and the spread<10 and 0.30-0.70 sub-cells of step 2):
ONE entry per (state-day, rung) at the FIRST frame where the rule fires, size = displayed ask size capped at 25 contracts,
hold to settlement, fee ceil(0.07*q*P*(1-P)) per entry (engine rule: ceil to the cent on the order).  Date and state-day clusters.
Same labels / CUT as steps 1-2.  Read-only on data/."""
import gzip, json, glob, re, collections, datetime, math, random, statistics as st
CUT = 3.0
files = sorted(glob.glob('data/snaps/*/*.json.gz')); frames = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'): frames.append((d['ts'], {m['id']: m for m in d['markets'] if m['series'].startswith('KXAAAGASCD')}))
def pub(e): return datetime.datetime(2026, 12, int(re.search(r'-26DEC(\d\d)', e).group(1)), 9, 0, tzinfo=datetime.timezone.utc).timestamp()
lastf = {}
for t, a in frames:
    ev = collections.defaultdict(list)
    for m in a.values(): ev[m['event']].append(m)
    for e, r in ev.items(): lastf[e] = (t, r)
lab = {}
for e, (t, r) in lastf.items():
    if t < pub(e) - 5400: continue
    w = [m for m in r if (m.get('last') or 0) >= 0.9]
    if len(w) == 1: lab[e] = w[0]['id'].rsplit('-', 1)[1]
def efee(p, q): return math.ceil(round(0.07 * q * p * (1 - p) * 100, 6)) / 100
def run(name, cond):
    seen = set(); ent = []
    for (t0, a), (t1, b) in zip(frames, frames[1:]):
        if t1 - t0 > 3000: continue
        for i, m in a.items():
            e = m['event']
            if e not in lab or i in seen: continue
            n = b.get(i)
            if not n or n.get('ya') is None or n.get('yb') is None or (pub(e) - t1) / 3600 < CUT: continue
            flow = (n['vol'] or 0) - (m['vol'] or 0)
            if flow <= 0 or m.get('yb') is None or m.get('ya') is None or n.get('last') is None: continue
            if n['last'] < (m['yb'] + m['ya']) / 2: continue
            sp = (n['ya'] - n['yb']) * 100
            if not cond(sp, n['ya']): continue
            q = min(n.get('yas') or 0, 25)
            if q < 1: continue
            seen.add(i); o = 1.0 if lab[e] == i.rsplit('-', 1)[1] else 0.0
            ent.append(dict(day=e[-5:], sd=m['series'] + e[-5:], q=q, pnl=q * (o - n['ya']) - efee(n['ya'], q), ya=n['ya'], o=o))
    if not ent: print(name, 'none'); return
    Q = sum(x['q'] for x in ent); P = sum(x['pnl'] for x in ent)
    random.seed(8413)
    def bs(key):
        cl = collections.defaultdict(list)
        for x in ent: cl[x[key]].append(x)
        ks = list(cl); out = []
        for _ in range(3000):
            s = [x for k in random.choices(ks, k=len(ks)) for x in cl[k]]
            out.append(sum(x['pnl'] for x in s) / sum(x['q'] for x in s) * 100)
        out.sort(); return out[75], out[2925]
    a, b2 = bs('sd'); c, d = bs('day')
    per = {dd: (sum(x['pnl'] for x in ent if x['day'] == dd), sum(x['q'] for x in ent if x['day'] == dd)) for dd in sorted({x['day'] for x in ent})}
    print('%-28s entries %4d state-days %3d contracts %7.1f  net $%8.2f  per-contract %+6.2fc  CI(st-day)[%+.1f,%+.1f] CI(date)[%+.1f,%+.1f]  dates>0: %d/%d' % (
        name, len(ent), len({x['sd'] for x in ent}), Q, P, P / Q * 100, a, b2, c, d, sum(1 for v in per.values() if v[0] > 0), len(per)))
    print('    per date $/contracts:', {k: (round(v[0], 2), round(v[1])) for k, v in per.items()})
run('R1 any spread', lambda sp, ya: True)
run('R1 spread<10', lambda sp, ya: sp < 10)
run('R1 spread<10, ask .30-.70', lambda sp, ya: sp < 10 and .30 <= ya < .70)
run('R1 ask .30-.70 any spread', lambda sp, ya: .30 <= ya < .70)
run('R1 ask .10-.90 any spread', lambda sp, ya: .10 <= ya <= .90)
