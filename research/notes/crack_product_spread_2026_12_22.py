"""Diesel-RBOB (HO-RB) spread vs diesel crack and RBOB crack on hourly candle closes 2026-12-10 16:00Z..12-21 00:00Z. READ-ONLY.
OLS ds = a + b*s_{t-1}; half-life, t-stat, stationary sd; cost gate. Candle closes (last trade) = noisy; weekends dropped by requiring volume and non-flat."""
import json, math, statistics as st, datetime as dt
c = json.load(open('data/cache/perp_candles.json'))['candles']
cs = {'WTI': ('KXWTIFUTURE', 100.0), 'D': ('KXDIESELFUTURE', 42.0), 'R': ('KXRBOBFUTURE', 42.0)}
S = {k: {r[0]: r[4]*m/(1 if k == 'WTI' else 1) for r in c[t]} for k, (t, m) in cs.items()}
# WTI price/0.01 -> *100 ; product price*42 -> $/bbl
ts = sorted(set(S['WTI']) & set(S['D']) & set(S['R']))
H = lambda x: dt.datetime.fromtimestamp(x, dt.UTC)
def ols(y, x):
    n = len(x); mx, my = sum(x)/n, sum(y)/n
    sxx = sum((a-mx)**2 for a in x); b = sum((a-mx)*(d-my) for a, d in zip(x, y))/sxx; a0 = my-b*mx
    res = [d-a0-b*a for a, d in zip(x, y)]; s2 = sum(r*r for r in res)/(n-2)
    return a0, b, b/math.sqrt(s2/sxx), math.sqrt(s2)
def run(name, f, cost_bbl):
    # keep consecutive hourly pairs only, drop weekend and flat hours
    pts = [(t, f(t)) for t in ts]
    x, y = [], []
    for (t0, s0), (t1, s1) in zip(pts, pts[1:]):
        if t1-t0 != 3600: continue
        if H(t1).weekday() >= 5 or (H(t0).weekday() == 4 and H(t0).hour >= 21): continue
        x.append(s0); y.append(s1-s0)
    a, b, t, se = ols(y, x)
    phi = 1+b
    hl = math.log(2)/-math.log(phi) if 0 < phi < 1 else float('nan')
    sd = se/math.sqrt(1-phi**2) if 0 < phi < 1 else float('nan')
    allsd = st.pstdev([p[1] for p in pts])
    print(f'{name:14s} n={len(x)} mean={st.mean([p[1] for p in pts]):8.2f} allsd={allsd:5.2f} b={b:+.3f} t={t:+.2f} hl={hl:5.1f}h stat.sd={sd:5.2f}  cost gate(RT)=${cost_bbl:.2f} -> needs |z|>= {0.3+cost_bbl/sd if sd==sd else float("nan"):.2f}')
S0 = {k: v for k, v in S.items()}
wti = lambda t: S0['WTI'][t]*1.0   # r[4]*100 = $/bbl
dsl = lambda t: S0['D'][t]; rb = lambda t: S0['R'][t]
# costs: 4 fills x 12 bps on two legs of ~$ values + ~8 bps spread RT (medians from earlier note), reported not tuned
def cost(a, b): return 4*12e-4*(a+b)/2*2/2 + 0.0008*(a+b)/2   # = 2 fills/leg x 2 legs ... approx; see md
vals = {'D': st.median(S0['D'].values()), 'R': st.median(S0['R'].values()), 'W': st.median(S0['WTI'].values())}
print('median $/bbl', {k: round(v, 2) for k, v in vals.items()})
cc = lambda a, b: (4*12e-4*(a+b)/2) + 0.0010*(a+b)  # 4 taker fills (2 per leg) at avg leg value + 5 bps spread per leg round trip... conservative
run('diesel crack', lambda t: dsl(t)-wti(t), cc(vals['D'], vals['W']))
run('RBOB crack', lambda t: rb(t)-wti(t), cc(vals['R'], vals['W']))
run('diesel-RBOB', lambda t: dsl(t)-rb(t), cc(vals['D'], vals['R']))
