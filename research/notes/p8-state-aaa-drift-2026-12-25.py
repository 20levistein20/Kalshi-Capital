#!/usr/bin/env python3
"""P8 quant 2026-12-25: is the 45-state AAA daily CHANGE (KXAAAGASCD<ST>) predictable from public drift alone?
Read-only on data/meta/settle_values.json (the AAA settlement print per state-day, cents). No quotes are used:
the state books are not in the episode archive, so this measures only the SIZE of the prize a state-level fair could
chase, never an edge. Protocol fixed before the numbers were read:
  A. per day: cross-state median, sd, share of states in each of the 5 buckets (LD <=-1.5, SD -1.5..-0.5, MC -0.5..0.5, SI, LI >=1.5).
  B. persistence: corr(median_t, median_{t-1}) over days; corr(state deviation_t, deviation_{t-1}) pooled (state fixed effect?).
  C. fair F1 = normal(mu=previous day's cross-state median, sd=pooled within-day sd) -> bucket probabilities; score the realised
     bucket (log loss, Brier) against F0 = uniform 0.2 and F2 = previous day's bucket shares (a no-model empirical fair).
     Unit of independence = DAY (clusters), 5 scored days at most: reported as a count, not a significance.
"""
import json, math, statistics as st, re, collections, os
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sv = json.load(open(os.path.join(R, 'data/meta/settle_values.json')))
pat = re.compile(r'^K:KXAAAGASCD([A-Z]{2})-26DEC(\d\d)$')
D = collections.defaultdict(dict)
for k, r in sv.items():
    m = pat.match(k)
    if m: D[int(m.group(2))][m.group(1)] = r['v']
days = sorted(D)
print('days', days, 'states per day', [len(D[d]) for d in days])
def bucket(v):
    return 0 if v <= -1.5 else 1 if v < -0.5 else 2 if v <= 0.5 else 3 if v < 1.5 else 4
def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def probs(mu, sd):
    e = [-1e9, -1.5, -0.5, 0.5, 1.5, 1e9]
    return [Phi((e[i+1]-mu)/sd) - Phi((e[i]-mu)/sd) for i in range(5)]
med = {}; sdv = {}; share = {}
for d in days:
    v = list(D[d].values()); med[d] = st.median(v); sdv[d] = st.pstdev(v)
    c = collections.Counter(bucket(x) for x in v); share[d] = [c[i]/len(v) for i in range(5)]
    print(f'A day {d}: n {len(v)} median {med[d]:+.2f} mean {st.mean(v):+.2f} sd {sdv[d]:.2f} buckets LD/SD/MC/SI/LI = ' + '/'.join(f'{x:.2f}' for x in share[d]))
pairs = [(med[a], med[b]) for a, b in zip(days, days[1:]) if b == a + 1]
def corr(x, y):
    mx, my = st.mean(x), st.mean(y); sx = math.sqrt(sum((a-mx)**2 for a in x)); sy = math.sqrt(sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a, b in zip(x, y)) / (sx*sy) if sx and sy else float('nan')
print('B median persistence pairs', [(round(a,2), round(b,2)) for a, b in pairs], 'corr', round(corr([p[0] for p in pairs],[p[1] for p in pairs]), 3) if len(pairs) > 2 else 'n/a')
dx, dy = [], []
for a, b in zip(days, days[1:]):
    if b != a + 1: continue
    for s in D[a]:
        if s in D[b]: dx.append(D[a][s]-med[a]); dy.append(D[b][s]-med[b])
print('B state-deviation persistence pooled n', len(dx), 'corr', round(corr(dx, dy), 3))
pool_sd = st.mean(sdv.values())
print('pooled within-day sd', round(pool_sd, 3))
tot = collections.defaultdict(lambda: [0.0, 0.0, 0])
for a, b in zip(days, days[1:]):
    if b != a + 1: continue
    p1 = probs(med[a], pool_sd); p2 = [max(x, 0.02) for x in share[a]]; s2 = sum(p2); p2 = [x/s2 for x in p2]; p0 = [0.2]*5
    ll = {'F0 uniform': 0, 'F1 normal(prev median)': 0, 'F2 prev shares': 0}; br = dict.fromkeys(ll, 0.0)
    for s, v in D[b].items():
        k = bucket(v)
        for name, p in (('F0 uniform', p0), ('F1 normal(prev median)', p1), ('F2 prev shares', p2)):
            ll[name] += -math.log(max(p[k], 1e-9)); br[name] += sum((p[i] - (1 if i == k else 0))**2 for i in range(5))
    n = len(D[b])
    print(f'C scored day {b} (n {n}): ' + ' | '.join(f'{k} logloss {ll[k]/n:.3f} brier {br[k]/n:.3f}' for k in ll))
    for k in ll: tot[k][0] += ll[k]; tot[k][1] += br[k]; tot[k][2] += n
for k, (l, b, n) in tot.items(): print(f'C total {k}: n {n} state-days, logloss {l/n:.3f}, brier {b/n:.3f}  (days scored {len([1 for a,b2 in zip(days,days[1:]) if b2==a+1])})')
print('DAY-LEVEL OBSERVATIONS:', len(days), '-> any claim here rests on that many independent days, not on state-day counts')
