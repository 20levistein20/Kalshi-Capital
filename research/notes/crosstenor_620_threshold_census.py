"""CROSSTENOR-620 census. Run: python3 -I research/notes/crosstenor_620_threshold_census.py  (read-only on data/).
Part A: ledger blind spot (no *THRESHOLD ids in any frame; series not in config universe).
Part B: KXBRENTD ladder spreads in US hours on 2026-12-23 (hedge cost of the one same-feed sibling).
Part C: connector census of the 2026-12-24 THRESHOLD events (hard-coded from get_event_odds/get_market/get_market_orderbook, fetched 09:11-09:14Z) and the settled 12-23 sets.
Part D: fee arithmetic: 3-leg exclusive-set wall and the Brent identity lock wall.
"""
import gzip, glob, json, math, time, statistics as st

# ---------- A
fs = sorted(glob.glob('data/snaps/*/*.json.gz'))
n_thr = 0; n_brentd_frames = 0
for f in fs:
    d = json.load(gzip.open(f))
    for m in d['markets']:
        if 'THRESHOLD' in m['id']: n_thr += 1
print(f"A. frames={len(fs)} first={fs[0]} last={fs[-1]}; markets with THRESHOLD in id across all frames = {n_thr}")
cfg = json.load(open('config/fund.json'))['universe']
allser = {s for v in cfg['series_by_pod'].values() for s in v}
print("A. series_only =", cfg['series_only'], "; any THRESHOLD series in series_by_pod =", any('THRESHOLD' in s for s in allser),
      "; prefixes_by_pod =", cfg['series_prefixes_by_pod'])
ks = json.load(open('data/cache/kalshi_series.json'))['v']
for s in ['KXBRENTTHRESHOLD','KXGOLDTHRESHOLD','KXSILVERTHRESHOLD','KXWTITHRESHOLD']:
    print("A. series fee record", s, ks.get(s))

# ---------- B
rows = []
for f in fs:
    day = f.split('/')[-2]
    if day != '2026-12-23': continue
    hhmm = f.split('/')[-1][:4]
    if not ('1300' <= hhmm <= '2130'): continue
    d = json.load(gzip.open(f))
    for m in d['markets']:
        if m['series'] == 'KXBRENTD' and m.get('yb') is not None and m.get('ya') is not None and 0.05 <= (m['yb']+m['ya'])/2 <= 0.95:
            rows.append((hhmm, m['id'], m['yb'], m['ya'], m.get('ybs'), m.get('yas')))
sp = [r[3]-r[2] for r in rows]
print(f"B. KXBRENTD rungs with 0.05<=mid<=0.95, 12-23 13:00-21:30Z: n={len(rows)} median spread={st.median(sp):.3f} p25={sorted(sp)[len(sp)//4]:.3f} p75={sorted(sp)[3*len(sp)//4]:.3f}" if rows else "B. no rows")
last = [r for r in rows if r[0] == max(x[0] for x in rows)]
for r in last: print("B.   latest frame", r)

# ---------- C (hard-coded connector values)
print("C. 12-24 THRESHOLD events (connector 09:11-09:14Z): legs with a YES bid = 0 of 12; with a YES ask = 1 of 12 (KXGOLDTHRESHOLD-24DEC26-BELOW 0.99 x 122.64)")
settled = {  # asset: {leg: (last, volume, result)}
 'BRENT 12-23 (91/92)': {'BELOW91': (0.99, 22.05, 'yes'), 'BETWEEN91-92': (0.01, 158.27, 'no'), 'ABOVE92': (0.07, 16.35, 'no')},
 'GOLD  12-23 (3590/3600)': {'BELOW3590': (0.30, 767.35, 'no'), 'BETWEEN': (0.01, 34.90, 'no'), 'ABOVE3600': (0.96, 991.46, 'yes')},
 'WTI   12-23 (84/85)': {'BELOW84': (0.94, 195.30, 'yes'), 'BETWEEN': (0.00, 0.00, 'no'), 'ABOVE85': (0.04, 385.61, 'no')},
 'SILVER 12-23 (41/42)': {'BELOW41': (0.01, 990.14, 'no'), 'BETWEEN41-42': (0.09, 1167.02, 'no'), 'ABOVE42': (0.96, 1253.39, 'yes')},
}
for a, legs in settled.items():
    s_last = sum(v[0] for v in legs.values()); n_yes = sum(v[2] == 'yes' for v in legs.values())
    print(f"C. {a}: sum of last prices={s_last:.2f}  (non-simultaneous prints)  legs resolved yes={n_yes} (must be 1)  volumes={[v[1] for v in legs.values()]}")
print("C. Brent 12-23 same-feed siblings KXBRENTD-26DEC2317: T90.50 no, T91 no, T91.50 no, T92 no  <->  THRESHOLD BELOW91 yes, ABOVE92 no (consistent)")

# ---------- D
def fee_lin(p): return 0.07*p*(1-p)
def fee_ceil(C,p): return math.ceil(0.07*C*p*(1-p)*100-1e-9)/100   # dollars, to the cent per order (engine/fees.py convention)
print("D. 3-leg exclusive-set taker wall (sum of 0.07 p(1-p) per contract), buy all three YES at asks a1,a2,a3 pays $1:")
for ps in [(1/3,1/3,1/3),(0.55,0.30,0.15),(0.80,0.15,0.05),(0.15,0.70,0.15),(0.96,0.03,0.01)]:
    w = sum(fee_lin(p) for p in ps)
    print(f"D.   asks {tuple(round(p,2) for p in ps)} sum={sum(ps):.2f}: wall={w*100:.2f}c -> need ask-sum <= {1-w:.4f}")
print("D. Brent identity lock: buy THRESHOLD-ABOVE YES at a + KXBRENTD T(K) NO at (1-b), pays exactly $1 (same feed/minute/strike/rounding); net=b-a-fees")
for a,b in [(0.13,0.15),(0.14,0.16),(0.40,0.43)]:
    for C in (10,100,500):
        fa=fee_ceil(C,a); fb=fee_ceil(C,1-b)
        print(f"D.   a={a} b={b} C={C}: gross={(b-a)*C:.2f} fees={fa+fb:.2f} net={(b-a)*C-fa-fb:+.2f} ({((b-a)*C-fa-fb)/C*100:+.2f}c/ct)")
print("D. Live KXBRENTD-26DEC2417 T89 (09:13Z): YES bid 0.05 x1, NO bids 0.17x882 -> YES ask 0.83; THRESHOLD ABOVE: no quotes. b-a undefined.")
