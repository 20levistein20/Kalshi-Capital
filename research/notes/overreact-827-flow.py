"""OVERREACT-827 step 2 of 2: does SIGNED TRADE FLOW (or a large print) in a ladder rung predict the rung's next 30 / 60 / 120 minute
mid move beyond what the perp move explains, and does any of it survive the taker fee ceil(0.07*C*P*(1-P)) plus the spread?
Run: python3 -I research/notes/overreact-827-flow.py   (read-only on data/, no network, seeded, deterministic)

PRE-REGISTRATION (frozen after research/notes/overreact-827-flow-counts.out.txt was read, before any outcome below was computed;
every constant below was set from counts, i.e. cell sizes and tape reconciliation, never from a mid move):
  Universe  the six perp-linked daily ladders (KXGOLDD KXSILVERD KXWTI KXBRENTD KXCOPPERD KXNATGASD, `greater` rungs), frames 12-19 23:36Z .. 12-22 12:07Z
            (CUT below), rung two-sided at frames i and i+1 with ask>bid and spread <= 4c at i, mid_i in [0.20, 0.80], 1 h <= hours to settle <= 24 h
            (WTI settle = close - 4 h, LADDERFAIR-104, unverified), frames i-1,i,i+1 each 20-40 min apart.
  Signal    window i = prints with ts in (ts_{i-1}, ts_i] (known at tick i's start, so before the frame's book is read).  F = sum n * (+1 yes-aggressor,
            -1 no-aggressor).  A rung-frame's tape is COMPLETE if the rung was recorded at i-1 and i and |printed - dVol| <= max(0.5, 2% of dVol),
            dVol = change of the cumulative `vol` field between the two frames (the tape is audited against the exchange's own volume count).
  Cells     C1 (PRIMARY, clean tape)  complete and |F| >= 50 contracts, s = sign(F).
            C2 (any tape)             |F| >= 50 whether or not the tape reconciles (F is then a partial sample).
            C3 (large print, clean)   complete and the largest single print in the window >= 100 contracts, s = side of that print.
            P3a (zero-tape proxy)     ANY rung of the six ladders (recorded or not) with dVol_i >= 20 contracts and last_i at/through the touch
                                      (last >= ask: s=+1, last <= bid: s=-1).  P3b = P3a with s * (mid_i - mid_{i-1}) <= 0 (flow sign not just the
                                      mid move already made).
  Outcome   Y_raw = s * 100 * (mid_j - mid_i) cents, j = i+1 (30 min, primary), i+2 (50-70 min), i+4 (105-135 min).
            Y_adj = Y_raw - s * 100 * delta * (S_j - S_i): the move the perp-implied re-centring does not explain (delta = d price / d S from the
            normal ladder fit at frame i, S = perp ref/cs at the frames, perp open at both).
  Taker net q = s (momentum, MOM) or q = -s (reversal, REV): buy YES at ask_i (q=+1) or sell YES at bid_i (q=-1); fee = ceil(0.07*100*p*(1-p)*100)/100
            cents/contract on a 100-lot at the price paid; marked at mid_j (primary) and at the exit-side touch at j (stricter).
  Pass bar  NET (MOM or REV) >= +1.0c per contract at the 30-minute mark in C1, AND the 90% lower bound > 0 with clusters = events (>= 8 events),
            AND Y_adj has the same sign (the flow carries information the perp does not).  Day clusters (G = 3) are printed as the instructed
            interval but cannot certify anything at G = 3 (t with 2 df).  If neither direction reaches +1.0c in C1 the verdict is FAIL (data refute at
            the power stated); if one does but the bound is not above 0 the verdict is INCONCLUSIVE and the idea is only a forward measurement.
  Looks     3 cells + 2 proxy cells x 2 directions x 3 horizons x 2 marks; only C1/30-min/mid-mark/MOM+REV decide.
"""
import gzip, glob, json, os, math, collections, datetime, bisect, hashlib
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm, t as tdist

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
CUT = 1797941249.4                     # last slow frame at freeze (12-22 12:07Z); later frames are ignored so re-runs reproduce
SERIES = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE',
          'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
F_TH, BIG_TH, MARGIN = 50.0, 100.0, 1.0
def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def day(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d')
def fee_c(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100        # cents per contract, 100-lot, taker
assert abs(fee_c(0.5) - 1.75) < 1e-12                                              # FUND/engine/fees.py check: 100 lots at 0.50 -> $1.75

SN = [s for s in sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts']) if s['ts'] <= CUT]
STEPS = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): STEPS.append(json.loads(l))
STEPS = sorted([s for s in STEPS if float(s['ts']) <= CUT], key=lambda s: float(s['ts']))
TS = [s['ts'] for s in SN]
assert [float(s['ts']) for s in STEPS] == TS
print(f'frames {len(SN)} {iso(TS[0])} .. {iso(TS[-1])}; script sha256[:12] {hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:12]}')

# ---- prints (within-step multiplicity kept, cross-step repeats dropped)
seen, PR = set(), []
for s in STEPS:
    c = collections.Counter((p['t'], p['ts'], p['yp'], p['n'], p['side']) for p in s['trades'])
    for key, m in c.items():
        if key in seen: continue
        seen.add(key); PR += [dict(t=key[0], ts=key[1], yp=key[2], n=key[3], side=key[4])] * m
by_rung = collections.defaultdict(list)
for p in PR: by_rung['K:' + p['t']].append(p)
for v in by_rung.values(): v.sort(key=lambda p: p['ts'])
def window(rid, i):
    ps = by_rung.get(rid, []); ts_ = [p['ts'] for p in ps]
    return ps[bisect.bisect_right(ts_, TS[i - 1]):bisect.bisect_right(ts_, TS[i])]

def rung_rows(i):
    return {m['id']: m for m in SN[i]['markets'] if m['series'] in SERIES and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None}
RR = [rung_rows(i) for i in range(len(SN))]
REC = [set('K:' + t for t in s['books']) for s in STEPS]
def settle_ts(ser, close): return close - 4 * 3600 if ser == 'KXWTI' else close
def two_sided(m): return m is not None and m.get('yb') is not None and m.get('ya') is not None and m['ya'] > m['yb']
def mid_of(m): return (m['ya'] + m['yb']) / 2

# ---- ladder fits (normal CDF on the rungs of one event; same construction as OVERREACT-816) and perp level per frame
def anchors(rows):
    A = []
    for m in rows:
        if two_sided(m) and m['ya'] - m['yb'] <= 0.05 + 1e-9 and 0.03 <= mid_of(m) <= 0.97: A.append((float(m['strike']['floor']), mid_of(m)))
    A.sort(); return A
def fit_norm(A):
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A]); rg = K[-1] - K[0]
    if rg <= 0: return None
    o = np.argsort(P); c0 = float(np.interp(0.5, P[o], K[o])); pad = max(rg, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]; best = None
    for wd_ in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rg / wd_, 2e-4 * abs(c0)), hi[1] * 0.99)
        try: r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception: continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, w = best.x
    onb = abs(c - lo[0]) < 1e-6 * pad or abs(c - hi[0]) < 1e-6 * pad or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), ok=bool(best.success) and not onb)
FIT = {}
for i in range(len(SN)):
    byev = collections.defaultdict(list)
    for m in RR[i].values(): byev[(m['series'], m['event'])].append(m)
    for (ser, ev), rows in byev.items():
        A = anchors(rows)
        if len(A) < 5: continue
        f = fit_norm(A)
        if f and f['ok']: FIT[(ev, i)] = f
def S_at(ser, i):
    pp = SN[i]['perps'].get('P:' + SERIES[ser]) or {}
    if not pp.get('open') or not pp.get('ref'): return None
    return pp['ref'] / (pp.get('cs') or 1)

# ---- outcomes for one (rung, frame, sign, horizon)
HZ = {1: (20, 40), 2: (50, 70), 4: (105, 135)}
def outcome(rid, i, s, h, rr):
    j = i + h
    if j >= len(SN): return None
    dtm = (TS[j] - TS[i]) / 60
    if not (HZ[h][0] <= dtm <= HZ[h][1]): return None
    a, b = RR[i][rid], RR[j].get(rid)
    if not two_sided(b): return None
    mi, mj = mid_of(a), mid_of(b); hs = (a['ya'] - a['yb']) / 2
    out = dict(y=100 * s * (mj - mi), hs=100 * hs, mi=mi, dtm=dtm)
    for tag, q in (('mom', s), ('rev', -s)):
        pe = a['ya'] if q > 0 else a['yb']; fee = fee_c(pe)
        out[f'net_{tag}'] = 100 * q * (mj - pe) - fee                                  # marked at the mid at j
        mk = b['yb'] if q > 0 else b['ya']
        out[f'netb_{tag}'] = 100 * q * (mk - pe) - fee                                 # marked at the exit-side touch at j
        out[f'fee_{tag}'] = fee
    ser, ev = a['series'], a['event']
    f = FIT.get((ev, i)); Si, Sj, Sp = S_at(ser, i), S_at(ser, j), S_at(ser, i - 1)
    out['adj'] = None; out['past'] = None
    if f and Si is not None:
        delta = norm.pdf((f['c'] - float(a['strike']['floor'])) / f['w']) / f['w']
        if Sj is not None: out['adj'] = out['y'] - s * 100 * delta * (Sj - Si)
        if Sp is not None: out['past'] = s * 100 * delta * (Si - Sp)
    return out

# ---- rung-frame table (signal side only: nothing below this block reads a mid after frame i)
rows, fun = [], collections.Counter()
for i in range(1, len(SN) - 1):
    if not (20 <= (TS[i] - TS[i - 1]) / 60 <= 40 and 20 <= (TS[i + 1] - TS[i]) / 60 <= 40): continue
    for rid, m in RR[i].items():
        a, b = RR[i - 1].get(rid), RR[i + 1].get(rid)
        if b is None or not (two_sided(m) and two_sided(b)): continue
        sp = m['ya'] - m['yb']; mid = mid_of(m)
        if sp > 0.04 + 1e-9 or not 0.20 <= mid <= 0.80: continue
        if not 1.0 <= (settle_ts(m['series'], m['close']) - TS[i]) / 3600 <= 24.0: continue
        dv = (m['vol'] - a['vol']) if (a is not None and a.get('vol') is not None and m.get('vol') is not None) else None
        a_ok = two_sided(a); w = window(rid, i)
        recd = rid in REC[i] and rid in REC[i - 1]
        V = sum(p['n'] for p in w); F = sum(p['n'] * (1 if p['side'] == 'yes' else -1) for p in w)
        big = max(w, key=lambda p: p['n']) if w else None
        rows.append(dict(rid=rid, ser=m['series'], ev=m['event'], i=i, day=day(TS[i]), recd=recd, dv=dv, V=V, F=F,
                         complete=bool(recd and dv is not None and abs(V - dv) <= max(0.5, 0.02 * dv)), a_ok=a_ok, bigs=(big['n'] * (1 if big['side'] == 'yes' else -1)) if big else 0.0,
                         last=m.get('last'), yb=m['yb'], ya=m['ya'], prev_mid=mid_of(a) if a_ok else None, mid=mid))
def sgn(x): return 1 if x > 0 else -1
CELLS = {}
CELLS['C1 complete & |F|>=50'] = [(r, sgn(r['F'])) for r in rows if r['complete'] and abs(r['F']) >= F_TH]
CELLS['C2 any tape & |F|>=50'] = [(r, sgn(r['F'])) for r in rows if r['recd'] and abs(r['F']) >= F_TH]
CELLS['C3 complete & largest print>=100'] = [(r, sgn(r['bigs'])) for r in rows if r['complete'] and abs(r['bigs']) >= BIG_TH]
def psign(r):
    if r['last'] is None: return 0
    return 1 if r['last'] >= r['ya'] - 1e-9 else (-1 if r['last'] <= r['yb'] + 1e-9 else 0)
P3 = [(r, psign(r)) for r in rows if r['a_ok'] and r['dv'] is not None and r['dv'] >= 20 and psign(r) != 0]
CELLS['P3a proxy: dVol>=20 & last at/through touch'] = P3
CELLS['P3b proxy, s*(mid_i-mid_i-1)<=0'] = [(r, s) for r, s in P3 if s * (r['mid'] - r['prev_mid']) <= 1e-12]
print('\nFROZEN CELL COUNTS (must equal the counts script): ' + ', '.join(f'{k}: {len(v)}' for k, v in CELLS.items()))
assert [len(v) for v in CELLS.values()][:3] == [33, 74, 19] and len(P3) == 486, 'cells differ from the pre-registered counts'

# ---- statistics
def clmean(y, cl):
    """pooled mean with cluster-robust (CR0) SE and t(G-1) 90% interval."""
    y = np.asarray(y, float); n = len(y)
    if n == 0: return None
    g = collections.defaultdict(float)
    for v, c in zip(y, cl): g[c] += v - y.mean()
    G = len(g); se = math.sqrt(sum(v * v for v in g.values())) / n if G > 1 else float('nan')
    tc = tdist.ppf(0.95, G - 1) if G > 1 else float('nan')
    return dict(m=float(y.mean()), se=se, G=G, lo=y.mean() - tc * se, hi=y.mean() + tc * se, n=n, sd=float(y.std(ddof=1)) if n > 1 else float('nan'))
def fmt(d): return 'n/a' if d is None else f'{d["m"]:+.2f}c [{d["lo"]:+.2f},{d["hi"]:+.2f}] G={d["G"]}'

def run_cell(name, cell, h):
    out = []
    for r, s in cell:
        o = outcome(r['rid'], r['i'], s, h, RR)
        if o: out.append((r, s, o))
    return out

def report(name, cell, h, primary=False):
    res = run_cell(name, cell, h)
    print(f'\n--- {name} | horizon {h * 30} min nominal | rung-frames with an outcome {len(res)} of {len(cell)}')
    if len(res) < 3: print('    too few'); return None
    cl_d = [r['day'] for r, _, _ in res]; cl_e = [r['ev'] for r, _, _ in res]; cl_f = [(r['ev'], r['i']) for r, _, _ in res]
    stats = {}
    for lab, key in (('Y_raw (move in flow direction)', 'y'), ('NET MOM  (trade with flow, mid mark)', 'net_mom'), ('NET REV  (fade flow, mid mark)', 'net_rev'),
                     ('NET MOM  (exit-touch mark)', 'netb_mom'), ('NET REV  (exit-touch mark)', 'netb_rev')):
        v = [o[key] for _, _, o in res]
        stats[key] = clmean(v, cl_e)
        print(f'  {lab:40s} {np.mean(v):+7.2f}c   event-cluster 90%: {fmt(stats[key])}   day-cluster: {fmt(clmean(v, cl_d))}   (event,frame)-cluster: {fmt(clmean(v, cl_f))}')
    adj = [(o['adj'], r['ev'], r['day']) for r, _, o in res if o['adj'] is not None]
    if len(adj) >= 3:
        v = [a for a, _, _ in adj]
        print(f'  {"Y_adj (perp-implied part removed)":40s} {np.mean(v):+7.2f}c   event-cluster 90%: {fmt(clmean(v, [e for _, e, _ in adj]))}   day-cluster: {fmt(clmean(v, [d for _, _, d in adj]))}   (n={len(v)})')
        stats['adj'] = clmean(v, [e for _, e, _ in adj])
    pa = [o['past'] for _, _, o in res if o['past'] is not None]
    if pa:
        ya_ = [(o['past'], o['y']) for _, _, o in res if o['past'] is not None]
        print(f'  prior-window perp-implied move in flow direction: mean {np.mean(pa):+.2f}c (n={len(pa)}); corr with Y_raw {np.corrcoef(*zip(*ya_))[0, 1]:+.2f}')
    hs = np.mean([o['hs'] for _, _, o in res]); fm = np.mean([o['fee_mom'] for _, _, o in res]); fr = np.mean([o['fee_rev'] for _, _, o in res])
    print(f'  cost per entry: half-spread {hs:.2f}c + fee {fm:.2f}c (MOM) / {fr:.2f}c (REV) = {hs + fm:.2f}c / {hs + fr:.2f}c;  clusters: days {len(set(cl_d))}, events {len(set(cl_e))}, (event,frame) {len(set(cl_f))}; by series {dict(collections.Counter(r["ser"] for r, _, _ in res))}')
    print(f'  by day (Y_raw): ' + ' '.join(f'{d}: {np.mean([o["y"] for r, _, o in res if r["day"] == d]):+.2f}c (n={sum(r["day"] == d for r, _, _ in res)})' for d in sorted(set(cl_d))))
    # sign-flip permutation over (event,frame) clusters (null: flow sign carries no information, so Y is symmetric)
    rng = np.random.default_rng(827)
    keys = sorted(set(cl_f), key=str); idx = {k: n for n, k in enumerate(keys)}
    ci = np.array([idx[c] for c in cl_f]); yv = np.array([o['y'] for _, _, o in res]); obs = yv.mean(); cnt = 0; B = 20000
    for _ in range(B):
        fl = rng.choice([-1.0, 1.0], len(keys))[ci]
        cnt += abs((yv * fl).mean()) >= abs(obs) - 1e-12
    print(f'  sign-flip permutation (cluster-level, {B} draws) p(|mean Y_raw| >= observed) = {(cnt + 1) / (B + 1):.3f}')
    # power: minimum detectable net edge for this cell at the event-cluster and (event,frame)-cluster SE
    for lab, cl in (('event', cl_e), ('(event,frame)', cl_f)):
        d = clmean([o['net_mom'] for _, _, o in res], cl)
        if d and d['G'] > 1 and not math.isnan(d['se']):
            df = d['G'] - 1; mde = (tdist.ppf(0.95, df) + tdist.ppf(0.80, df)) * d['se']
            print(f'  power ({lab} clusters G={d["G"]}, SE {d["se"]:.2f}c, df {df}): one-sided 5% / 80% minimum detectable net edge {mde:.2f}c')
    return stats

print('\n==================== PRIMARY AND SECONDARY CELLS, 30-MINUTE HORIZON ====================')
S = {}
for name, cell in CELLS.items():
    S[name] = report(name, cell, 1)
print('\n==================== LONGER HORIZONS (descriptive; fewer rung-frames) ====================')
for name in list(CELLS)[:2] + [list(CELLS)[3]]:
    for h in (2, 4): report(name, CELLS[name], h)

# ---- verdict by the frozen rule
c1 = S['C1 complete & |F|>=50']
print('\n==================== VERDICT BY THE FROZEN RULE (C1, 30 min, mid mark) ====================')
if c1 is None: print('C1 has too few outcomes: UNTESTABLE')
else:
    mom, rev = c1['net_mom'], c1['net_rev']
    print(f'MOM net {mom["m"]:+.2f}c (event-cluster 90% lower {mom["lo"]:+.2f}, G={mom["G"]});  REV net {rev["m"]:+.2f}c (lower {rev["lo"]:+.2f}, G={rev["G"]});  margin +{MARGIN:.1f}c')
    best = max((mom, 'MOM'), (rev, 'REV'), key=lambda x: x[0]['m'])
    if best[0]['m'] < MARGIN: print('VERDICT: FAIL - neither direction reaches +1.0c net per contract in the clean-tape cell; the data refute any flow edge above the stated power.')
    elif best[0]['lo'] > 0 and best[0]['G'] >= 8: print(f'VERDICT: PASS-CANDIDATE ({best[1]}) - forward test required before any bot.')
    else: print(f'VERDICT: INCONCLUSIVE ({best[1]} point estimate clears +1.0c, but the lower bound is not above 0 or G < 8): only a forward measurement.')

# ---- ADDED AFTER THE OUTCOMES WERE SEEN (reporting only, does not change any cell, bar or verdict above): what a decisive test needs
print('\n==================== DATA REQUIREMENT FOR A DECISIVE TEST (added after the outcomes; arithmetic only) ====================')
span_days = (TS[-1] - TS[0]) / 86400
for nm in ('C1 complete & |F|>=50', 'C2 any tape & |F|>=50'):
    res = run_cell(nm, CELLS[nm], 1)
    v = np.array([o['net_mom'] for _, _, o in res]); vr = np.array([o['net_rev'] for _, _, o in res]); n = len(v)
    sd = max(v.std(ddof=1), vr.std(ddof=1))
    k = (norm.ppf(0.95) + norm.ppf(0.80)) * sd
    per_day = n / span_days
    print(f'{nm}: n={n}, sd of per-rung-frame net {sd:.2f}c; clusters needed for a minimum detectable net edge of 1.0c: {(k / 1.0) ** 2:.0f}; of 2.0c: {(k / 2.0) ** 2:.0f}; '
          f'rung-frames per calendar day in this sample {per_day:.1f} -> days at this yield for 1.0c: {(k / 1.0) ** 2 / per_day:.0f}, for 2.0c: {(k / 2.0) ** 2 / per_day:.0f} (assumes independent rung-frames, which they are not)')
act = [r for r in rows if r['recd'] and r['dv'] is not None and r['dv'] > 0.5]
print(f'tape reconciliation among eligible rung-frames with dVol>0.5 (recorded at i-1,i): {sum(r["complete"] for r in act)} of {len(act)} = {np.mean([r["complete"] for r in act]):.3f}; '
      f'so a tape that reconciles in ~100% of them would multiply the clean-tape cell by about {1 / max(np.mean([r["complete"] for r in act]), 1e-9):.1f} (upper bound, depends on |F| thresholds)')
