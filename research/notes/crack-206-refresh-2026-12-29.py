"""crack-206-refresh-2026-12-29.py -- desk P4 quant refresh of CRACK-206 (KXUSGASCPI-27JAN13, December gasoline CPI-U SA). PAPER MONEY, read-only.
Run from the repo root:  python3 -I research/notes/crack-206-refresh-2026-12-29.py

DECLARED BEFORE ANY NUMBER OF THIS RUN WAS SEEN (the script runs exactly this):
 1. AAA daily national average: the exact 4-dp settlement print of every KXAAAGASD event, engine.panel.prints (history = Kalshi's own
    finalized rungs filed by the engine; later days = data/meta/settle_values.json). Cross-checked against (a) the finalized rungs
    (panel.outcomes: largest YES strike < print <= smallest NO strike), (b) gas_prints.csv brackets of CRACK-206 and (c) the AAA page
    prints in passthrough-406-fixture. No interpolation unless a day has no print (the script lists them; expected none).
 2. Model = dec_forecast.py / ladder_edge.py copied: SA_Dec = NSA_Nov * (DecMean/NovMean) * exp(e) * (SA/NSA)_Nov * r, e ~ N(0, 0.0055),
    r in {1.0509,1.0530,1.0552,1.0639} weights {.25,.35,.25,.15}. DecMean = 28 observed prints + 3 unobserved days (12-29,30,31):
    a random walk from the 12-28 print whose 1-day changes are bootstrapped from the observed 1-day AAA changes 2026-11-02..12-28
    (mean removed: zero drift; the Nov slide of -2.6c/day is not projected). Variants: December-only pool, raw (with drift) pool,
    and the ladder path (12-29 D-ladder crossing, 12-31 M-ladder crossing, newest snapshot).
    200,000 draws, seed 2929, the same draws for every scenario (common random numbers).
    Scenarios: base; r fixed at its 4-year min 1.0509; r fixed at max 1.0639; both again with e sd 0.0110; the CRACK-206 stress (e sd 0.0110, r shifted -0.015).
 3. Book: public get_event_odds KXUSGASCPI-27JAN13 (page 1, 12 rungs >320..>342, fetched 2026-12-29T03:11Z, saved as
    crack-206-refresh-2026-12-29-event_odds_20261229T0311Z.json) and the newest ledger snapshot / panel.frames for the time path.
    Net edge per contract of a taker = P_win - price - ceil(0.07*C*price*(1-price))/C (engine/fees.py kalshi_fee, fee multiplier 1: market fee ['k',1.0,0]),
    C = min(displayed size on that side, contracts a $500 worst case loss (cost + fee) allows). Best side = larger net edge.
    'Clears with room' = net edge >= 3c at C >= 20 contracts AND the sign survives every stress scenario (the 3c / 20-contract test of CRACK-206's rolling kill).
 4. Leave-one-out: normal on the index level, centre mu and scale sigma fitted by least squares on probabilities to the mids of the OTHER two-sided rungs
    (fit F1 = all two-sided rungs, F2 = core rungs 322-330 only), the dropped rung scored as P_LOO = 1-Phi((K-mu)/sigma).
    Compare |P_model - book mid| with |book mid - P_LOO| per rung.
 5. Mandate: config/fund.json universe.series_by_pod and fund/pods.json.
 Nothing was tuned after seeing outputs. No data/ edit; no account tool; only public reads.
"""
import sys, os, csv, json, math, random, gzip, glob, bisect, statistics as st, datetime as dt, calendar, time
from math import erf, sqrt
sys.path.insert(0, os.getcwd())
from engine import panel
from engine.fees import kalshi_fee

R = 'research/notes/'
DATA = 'data'
random.seed(2929)
PHI = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
D = dt.date

# ------------------------------------------------------------------------------------------------ 1. AAA prints
print('=' * 100); print('1. AAA DAILY NATIONAL AVERAGE, 2026-11-01 .. 2026-12-28 (exact 4-dp settlement prints)'); print('=' * 100)
pr = panel.prints(DATA)
out = panel.outcomes(DATA)
csvb = {r['date']: (float(r['lo']), float(r['hi']), r['source']) for r in csv.DictReader(open(R + 'p4-aaa-history-2026-12-22/gas_prints.csv'))}
fx = json.load(open(R + 'passthrough-406-fixture-2026-12-22.json'))
page = {}
for r in fx['aaa']:
    page.setdefault(r['date'], []).append(r['value'])
MON = {11: 'NOV', 12: 'DEC'}
P = {}; SRC = {}
days = [D(2026, 11, 1) + dt.timedelta(k) for k in range((D(2026, 12, 28) - D(2026, 11, 1)).days + 1)]
missing = []
for d in days:
    ev = f'K:KXAAAGASD-26{MON[d.month]}{d.day:02d}'
    if ev in pr:
        P[d] = pr[ev]['v']; SRC[d] = 'print/' + pr[ev].get('src', 'settle_values.json')
    else:
        missing.append(d)
print('days with a print:', len(P), ' missing (would need interpolation):', [str(x) for x in missing])
assert not missing
bad_rung = []; bad_csv = []; bad_page = []; nrung = 0
for d, v in P.items():
    ev = f'K:KXAAAGASD-26{MON[d.month]}{d.day:02d}'
    rungs = [(float(k.rsplit('-', 1)[1]), o[0]) for k, o in out.items() if k.startswith(ev + '-')]
    ys = [K for K, r in rungs if r == 1]; ns = [K for K, r in rungs if r == 0]
    lo = max(ys) if ys else None; hi = min(ns) if ns else None
    nrung += len(rungs)
    if (lo is not None and not v > lo) or (hi is not None and not v <= hi):
        bad_rung.append((str(d), v, lo, hi))
    if str(d) in csvb:
        a, b, s = csvb[str(d)]
        if not (a - 1e-9 <= v <= b + 0.0051):   # CRACK-206 brackets are (lo, hi]; the 12-21 fixture one is a bracket too
            bad_csv.append((str(d), v, a, b))
    for pv in page.get(str(d), []):
        if abs(pv - v) > 0.0006:
            bad_page.append((str(d), v, pv))
print(f'consistency vs {nrung} finalized rungs: {len(bad_rung)} breaches {bad_rung}')
print(f'consistency vs gas_prints.csv brackets (51 days 11-01..12-21): {len(bad_csv)} outside {bad_csv}')
print(f'consistency vs AAA page prints in passthrough-406 fixture ({sum(1 for d in P if str(d) in page)} days overlap): {len(bad_page)} differ by >0.0006 {bad_page}')
print('\ndate        print    chg(c)  source')
prev = None
for d in days:
    if d.month == 12 or d >= D(2026, 11, 25):
        print(f'{d}  {P[d]:.4f}  {"" if prev is None else f"{100*(P[d]-prev):+.2f}":>6}  {SRC[d]}')
    prev = P[d]
nov = [P[d] for d in days if d.month == 11]; dec = [P[d] for d in days if d.month == 12]
assert len(nov) == 30 and len(dec) == 28
csv_nov = [(float(r['mid'])) for r in csv.DictReader(open(R + 'p4-aaa-history-2026-12-22/gas_prints.csv')) if r['date'].startswith('2026-11')]
print(f'\nDecember days observed: {len(dec)} of 31 (12-01..12-28; all exact prints, 0 interpolated). Unobserved: 12-29, 12-30, 12-31.')
print(f'Nov mean {st.mean(nov):.4f} (30 prints; CRACK-206 used bracket mids: {st.mean(csv_nov):.4f}).  Dec mean to date {st.mean(dec):.4f} (28 prints).')
chg = [(d, P[d] - P[d - dt.timedelta(1)]) for d in days[1:]]
c_all = [c for d, c in chg]; c_dec = [c for d, c in chg if d.month == 12]; c_last14 = [c for d, c in chg][-14:]
for nm, c in (('Nov2-Dec28', c_all), ('Dec1-28', c_dec), ('last 14d', c_last14)):
    print(f'1-day change {nm}: n={len(c)} mean {100*st.mean(c):+.3f}c sd {100*st.stdev(c):.3f}c min {100*min(c):+.2f} max {100*max(c):+.2f}')
print('(CRACK-206 used the 51-day sd of bracket-mid changes 1.23c.)')
# Dec 29 / Dec 31 ladder crossings, newest snapshot
t0 = calendar.timegm((2026, 12, 29, 0, 0, 0))
last = None
for fr in panel.frames(DATA, start=t0):
    last = fr
snap_ts = last['ts']
print('\nnewest ledger frame:', time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(snap_ts)))
def crossing(frame, ev):
    ms = sorted([m for m in frame['markets'] if m.get('event') == ev], key=lambda m: m['strike']['floor'])
    pts = []
    for m in ms:
        yb, ya = m.get('yb'), m.get('ya')
        if yb is not None and ya is not None:
            pts.append((m['strike']['floor'], (yb + ya) / 2))
        elif yb is not None and yb >= 0.99:
            pts.append((m['strike']['floor'], 0.995))
        elif ya is not None and ya <= 0.01:
            pts.append((m['strike']['floor'], 0.005))
    c = None
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            c = k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return c, pts
c29, pts29 = crossing(last, 'K:KXAAAGASD-26DEC29')
c31, pts31 = crossing(last, 'K:KXAAAGASM-26DEC31')
print(f'D-26DEC29 ladder crossing (P(print>K)=0.5 on mids, LADDER CROSSING NOT A PRINT): {c29:.4f}; rungs {[(k, round(p,3)) for k,p in pts29 if 3.31<=k<=3.34]}')
print(f'M-26DEC31 ladder crossing (same convention as CRACK-206 "M-31"; LADDER CROSSING NOT A PRINT): {c31:.4f}; rungs {[(k, round(p,3)) for k,p in pts31 if 3.30<=k<=3.36]}')
print(f'12-28 print {P[D(2026,12,28)]:.4f}; D-ladder 12-29 minus 12-28 print: {100*(c29-P[D(2026,12,28)]):+.2f}c; M-ladder 12-31 minus 12-28 print {100*(c31-P[D(2026,12,28)]):+.2f}c')

# ------------------------------------------------------------------------------------------------ 2. model
print('\n' + '=' * 100); print('2. CRACK-206 MODEL RE-RUN (same mapping, same r spread, MC)'); print('=' * 100)
NSA_NOV, SA_NOV = 337.531, 347.809
F = SA_NOV / NSA_NOV
rs = [1.0509, 1.0530, 1.0552, 1.0639]; ws = [.25, .35, .25, .15]
print(f'(SA/NSA)_Nov = {F:.5f}; r candidates {rs} weights {ws} (BLS Dec/Nov SA/NSA ratio 2025 x2 vintages, 2024, 2023; bls_inputs.md); e sd 0.0055 base')
NOVM = st.mean(nov); SUMDEC = sum(dec); P28 = P[D(2026, 12, 28)]
N = 200000
pool_all = [c - st.mean(c_all) for c in c_all]
pool_dec = [c - st.mean(c_dec) for c in c_dec]
pool_raw = c_dec[:]
z_e = [random.gauss(0, 1) for _ in range(N)]
u_r = [random.choices(range(4), ws)[0] for _ in range(N)]
idx3 = [[random.randrange(10**9) for _ in range(3)] for _ in range(N)]   # shared bootstrap indices
def decmean(pool, start=P28):
    out_ = []
    for i in range(N):
        a, b, c = (pool[j % len(pool)] for j in idx3[i])
        l1 = start + a; l2 = l1 + b; l3 = l2 + c
        out_.append((SUMDEC + l1 + l2 + l3) / 31)
    return out_
def run(ms, sd_e, rfix=None, shift=0.0):
    o = []
    for i in range(N):
        r = (rfix if rfix is not None else rs[u_r[i]]) + shift
        o.append(NSA_NOV * ms[i] / NOVM * math.exp(sd_e * z_e[i]) * F * r)
    return sorted(o)
def q(v, p): return v[min(len(v) - 1, int(p * len(v)))]
def pgt(v, K): return 1 - bisect.bisect_right(v, K) / len(v)
M_base = decmean(pool_all)
SC = {
 'base': run(M_base, 0.0055),
 'r=min': run(M_base, 0.0055, 1.0509),
 'r=max': run(M_base, 0.0055, 1.0639),
 'r=min,e.011': run(M_base, 0.0110, 1.0509),
 'r=max,e.011': run(M_base, 0.0110, 1.0639),
 'C206 stress': run(M_base, 0.0110, None, -0.015),
}
print('\nscenario        mean    p5     median  p95     (90% interval p5..p95)')
for k, v in SC.items():
    print(f'{k:14s} {st.mean(v):7.2f} {q(v,.05):7.2f} {q(v,.5):7.2f} {q(v,.95):7.2f}   [{q(v,.05):.2f}, {q(v,.95):.2f}]')
flat = (SUMDEC + 3 * P28) / 31
print(f'\nflat-from-12-28 centre (r=1.0530, e=0): {NSA_NOV*flat/NOVM*F*1.0530:.2f}; with the Nov mean of CRACK-206 bracket mids instead: {NSA_NOV*flat/st.mean(csv_nov)*F*1.0530:.2f}')
ladder_path = [c29, c29 + (c31 - c29) / 2, c31]
lp = (SUMDEC + sum(ladder_path)) / 31
print(f'ladder-path centre (12-29 {c29:.4f}, 12-30 {ladder_path[1]:.4f}, 12-31 {c31:.4f}; r=1.0530, e=0): {NSA_NOV*lp/NOVM*F*1.0530:.2f}; Dec mean {lp:.4f} vs flat {flat:.4f}')
print('centre by fixed r, e=0, flat path: ' + ', '.join(f'r={r}: {NSA_NOV*flat/NOVM*F*r:.2f}' for r in rs))
sm = sorted(M_base)
print(f'Dec AAA mean (base MC): p5 {q(sm,.05):.4f} median {q(sm,.5):.4f} p95 {q(sm,.95):.4f}  (3 unobserved days)')
VAR = {'Dec-only pool': run(decmean(pool_dec), 0.0055), 'raw Dec pool (drift)': run(decmean(pool_raw), 0.0055),
       'ladder path': run([lp] * N, 0.0055)}
print('\nvariants of the remaining-day path (base e, r mixture):')
for k, v in VAR.items():
    print(f'{k:22s} mean {st.mean(v):.2f} p5 {q(v,.05):.2f} median {q(v,.5):.2f} p95 {q(v,.95):.2f}')
Ks = list(range(320, 344, 2))
print('\nP(SA index > K), scenarios (K=320..330 asked; 332..342 for the book table)')
print('K     ' + ''.join(f'{k:>14s}' for k in SC))
for K in Ks:
    print(f'{K:<6d}' + ''.join(f'{pgt(v,K):14.4f}' for v in SC.values()))
print('\nsame, variants of the remaining path:')
print('K     ' + ''.join(f'{k:>22s}' for k in VAR))
for K in range(320, 332, 2):
    print(f'{K:<6d}' + ''.join(f'{pgt(v,K):22.4f}' for v in VAR.values()))
print('\nCRACK-206 on 2026-12-22 (ladder_edge.out.txt, 21 days observed): base median 326.73, p5 323.20, p95 330.94; P(>324) .896, P(>326) .627, P(>328) .294, P(>330) .096')

# ------------------------------------------------------------------------------------------------ 3. book
print('\n' + '=' * 100); print('3. LIVE BOOK BESIDE THE MODEL (get_event_odds KXUSGASCPI-27JAN13, fetched 2026-12-29T03:11:01Z)'); print('=' * 100)
ev = json.load(open(R + 'crack-206-refresh-2026-12-29-event_odds_20261229T0311Z.json'))
print('coverage:', ev['coverage']['outcomes_returned'], 'open outcomes, page', ev['coverage']['page'], 'more_available', ev['coverage']['more_available'],
      '(second page: the cursor was rejected by the connector as invalid/expired; not retried. Rungs 314/316/318 of CRACK-206 are not in page 1.)')
print('metadata_updated_at of the rungs (a record stamp, NOT a quote time):', sorted({m['metadata_updated_at'][:10] for m in ev['markets']}))
fl = lambda x: None if x in (None, '') else float(x)
book = {}
for m in ev['markets']:
    K = int(m['ticker'].rsplit('-T', 1)[1])
    book[K] = dict(yb=fl(m['yes_bid_dollars']), ya=fl(m['yes_ask_dollars']), ybs=int((fl(m['yes_bid_size_fp']) or 0) + 1e-9),
                   yas=int((fl(m['yes_ask_size_fp']) or 0) + 1e-9), v24=fl(m['volume_24h_fp']), oi=fl(m['open_interest_fp']),
                   vol=fl(m['volume_fp']), last=fl(m['last_price_dollars']))
base = SC['base']
Pm = {K: pgt(base, K) for K in book}
Pscen = {K: [pgt(v, K) for v in SC.values()] for K in book}
CAP = 500.0
def c_cap(px):
    c = int(CAP / px)
    while c > 0 and c * px + kalshi_fee(px, c) > CAP + 1e-9:
        c -= 1
    return c
def net(pwin, px, C):
    if C <= 0: return None
    return pwin - px - kalshi_fee(px, C) / C
rows = []
print('\nK    yb(size)      ya(size)       vol24      oi    last | P_model | YES side: px   C   net(base) worst | NO side: px   C   net(base) worst | best |  mid   P-mid')
for K in sorted(book):
    b = book[K]; res = {}
    if b['ya'] is not None:
        px = b['ya']; C = min(b['yas'], c_cap(px)); Ce = max(C, 1)
        res['YES'] = (px, b['yas'], c_cap(px), C, net(Pm[K], px, Ce), min(net(p, px, Ce) for p in Pscen[K]))
    if b['yb'] is not None:
        px = round(1 - b['yb'], 4); C = min(b['ybs'], c_cap(px)); Ce = max(C, 1)
        res['NO'] = (px, b['ybs'], c_cap(px), C, net(1 - Pm[K], px, Ce), min(net(1 - p, px, Ce) for p in Pscen[K]))
    best = max(res, key=lambda s: res[s][4]) if res else None
    mid = (b['yb'] + b['ya']) / 2 if (b['yb'] is not None and b['ya'] is not None) else None
    rows.append((K, b, res, best, mid))
    f = lambda s: (f'{res[s][0]:.2f} {res[s][3]:>5d} {res[s][4]:+.3f} {res[s][5]:+.3f}' if s in res else 'none')
    yb_s = f'{b["yb"]:.2f}({b["ybs"]})' if b['yb'] is not None else 'none'
    ya_s = f'{b["ya"]:.2f}({b["yas"]})' if b['ya'] is not None else 'none'
    print(f'{K}  {yb_s:>13s} {ya_s:>13s} {b["v24"]:7.0f} {b["oi"]:7.0f} {b["last"]:5.2f} | {Pm[K]:.4f}  | {f("YES")} | {f("NO")} | {best} | {"" if mid is None else f"{mid:.3f}"} {"" if mid is None else f"{Pm[K]-mid:+.3f}"}')
print(f'\nContracts allowed by the $500 loss cap (cost + exact fee <= $500, 0.5% of $100,000) at each price: ' +
      ', '.join(f'{px:.2f}:{c_cap(px)}' for px in (0.01, 0.02, 0.03, 0.04, 0.15, 0.31, 0.38, 0.69, 0.93, 0.99)))
print('Displayed size = the connector size floored to whole contracts (the "x.01" fixed-point residue dropped); where displayed size is 0 the net edge shown is for a 1-lot and no fill is displayed.')
print('Fee check: kalshi_fee(0.03,500)=%.2f  kalshi_fee(0.69,2)=%.2f  kalshi_fee(0.38,2)=%.2f (ceil(0.07*C*p*(1-p)) to the cent)' % (kalshi_fee(0.03, 500), kalshi_fee(0.69, 2), kalshi_fee(0.38, 2)))
print('\nSides with net edge > 0 after exact fee at the tradable size (clears fee + half-spread); "room" = net >= 3c, C >= 20, positive in all 6 scenarios:')
anyc = False
for K, b, res, best, mid in rows:
    for s, v in res.items():
        px, disp, cap, C, n0, nw = v
        if n0 is not None and n0 > 0:
            anyc = True
            room = (n0 >= 0.03 and C >= 20 and nw > 0)
            print(f'  >{K} {s}: price {px:.2f}, displayed {disp}, $500-cap {cap}, tradable C={C}, net(base) {n0:+.4f}/contract = ${n0*max(C,1):+.2f} on {max(C,1)}, worst stress {nw:+.4f}; room? {room}')
if not anyc: print('  none')
print('\nledger copy of the same rungs (newest snapshot', time.strftime('%m-%d %H:%MZ', time.gmtime(snap_ts)) + ') vs live:')
for m in last['markets']:
    if 'KXUSGASCPI' in m['id']:
        K = int(m['id'].rsplit('-T', 1)[1]); b = book[K]
        print(f'  >{K}: ledger yb {m.get("yb")} ({m.get("ybs")}) ya {m.get("ya")} ({m.get("yas")}) vol24 {m.get("vol24")} oi {m.get("oi")}  | live yb {b["yb"]} ({b["ybs"]}) ya {b["ya"]} ({b["yas"]}) vol24 {b["v24"]} oi {b["oi"]}')
print('\nTIME PATH of each rung the recorder keeps (panel.frames 12-22..12-29): last frame of each UTC day (frames exist only while the market is recorded: vol24>0 or two-sided)')
t1 = calendar.timegm((2026, 12, 22, 0, 0, 0))
path = {}
for fr in panel.frames(DATA, start=t1):
    for m in fr['markets']:
        if 'KXUSGASCPI' in m['id']:
            path.setdefault(m['id'], []).append((fr['ts'], m.get('yb'), m.get('ya'), m.get('ybs'), m.get('yas'), m.get('vol24'), m.get('oi'), m.get('vol')))
for k, v in sorted(path.items(), key=lambda kv: int(kv[0].rsplit('-T', 1)[1])):
    byday = {}
    for r in v: byday.setdefault(time.strftime('%m-%d', time.gmtime(r[0])), []).append(r)
    print(f' {k}: {len(v)} frames {time.strftime("%m-%d %H:%MZ", time.gmtime(v[0][0]))}..{time.strftime("%m-%d %H:%MZ", time.gmtime(v[-1][0]))}')
    for dd, rr in byday.items():
        r = rr[-1]
        mids = [(x[1] + x[2]) / 2 for x in rr if x[1] is not None and x[2] is not None]
        print(f'    {dd} n={len(rr):3d} last {time.strftime("%H:%MZ", time.gmtime(r[0]))} yb {r[1]} ({r[3]}) ya {r[2]} ({r[4]}) vol24 {r[5]} oi {r[6]} vol {r[7]}' + (f' | mid range {min(mids):.3f}..{max(mids):.3f}' if mids else ''))

# ------------------------------------------------------------------------------------------------ 3b. what the middle/wing probabilities depend on
print('\n' + '=' * 100); print('3b. P(>K) CONDITIONAL ON EACH r (e sd 0.0055, same draws): the wing and middle rungs are a bet on which r is true'); print('=' * 100)
cond = {r: run(M_base, 0.0055, r) for r in rs}
print('K     ' + ''.join(f'  r={r}' for r in rs) + '   mixture(base)')
for K in range(322, 334, 2):
    print(f'{K:<6d}' + ''.join(f'{pgt(cond[r],K):10.4f}' for r in rs) + f'   {pgt(base,K):.4f}')
# break-even weight on r=1.0639 for T330 YES at 0.03 with the other weights rescaled proportionally
px = 0.03; fee_pc = kalshi_fee(px, 4975) / 4975
need = px + fee_pc
p_lo = sum(w * pgt(cond[r], 330) for r, w in zip(rs[:3], ws[:3])) / sum(ws[:3])
p_hi = pgt(cond[rs[3]], 330)
w_be = (need - p_lo) / (p_hi - p_lo)
print(f'\n>330 YES at 0.03 (C=4975, fee/contract {fee_pc:.4f}): break-even P = {need:.4f}; P(>330 | r in 2023-less set, weights renormalised) {p_lo:.4f}; P(>330 | r=1.0639) {p_hi:.4f}; '
      f'break-even weight on r=1.0639 = {w_be:.3f} (declared weight 0.15)')
C = 4975
cost = C * px; fee_t = kalshi_fee(px, C)
print(f'>330 YES taker at the full displayed ask: {C} x 0.03 = ${cost:.2f} + fee ${fee_t:.2f} = worst-case loss ${cost+fee_t:.2f} (cap $500); win pays ${C*(1-px)-fee_t:.2f}; '
      f'EV at model base P {Pm[330]:.4f}: ${C*(Pm[330]-px)-fee_t:+.2f}; probability of losing everything staked: {1-Pm[330]:.3f}')
# 12-18 print sensitivity
alt = SUMDEC - P[D(2026, 12, 18)] + 3.3597
print(f'\nsensitivity: if the 12-18 print were the fixture page figure 3.3597 instead of 3.3662 (equal to the 12-17 print), Dec mean to date moves '
      f'{(alt-SUMDEC)/28:+.5f}$ and the flat centre by {NSA_NOV*((alt+3*P28)/31-flat)/NOVM*F*1.0530:+.3f} index points')

# ------------------------------------------------------------------------------------------------ 4. leave-one-out
print('\n' + '=' * 100); print('4. LEAVE-ONE-OUT LADDER CHECK (normal on the index level, fit to mids of the other two-sided rungs)'); print('=' * 100)
def fit(pts):
    best_ = (9e9, None, None)
    def sse(mu, sg): return sum((p - (1 - PHI((K - mu) / sg))) ** 2 for K, p in pts)
    mu0 = 318.0
    while mu0 <= 334.0:
        sg = 0.4
        while sg <= 8.0:
            s = sse(mu0, sg)
            if s < best_[0]: best_ = (s, mu0, sg)
            sg += 0.1
        mu0 += 0.1
    _, m1, s1 = best_
    for dm in [x * 0.01 for x in range(-12, 13)]:
        for ds in [x * 0.01 for x in range(-12, 13)]:
            if s1 + ds > 0.1:
                s = sse(m1 + dm, s1 + ds)
                if s < best_[0]: best_ = (s, m1 + dm, s1 + ds)
    return best_[1], best_[2], best_[0]
two = {K: (b['yb'] + b['ya']) / 2 for K, b in book.items() if b['yb'] is not None and b['ya'] is not None}
print('two-sided rungs and their mids:', {K: round(v, 3) for K, v in sorted(two.items())})
print('(wing rungs 332/340/342 sit at the 1c/2c tick floor with vol24 0: a 1.5c mid there is a tick, not a quote of a probability)')
core = {K: v for K, v in two.items() if 322 <= K <= 330}
for name, S in (('F1 all two-sided', two), ('F2 core 322-330', core)):
    mu, sg, s = fit(sorted(S.items()))
    print(f'\n{name}: full-ladder fit mu {mu:.2f} sigma {sg:.2f} (rmse {math.sqrt(s/len(S)):.4f}, n={len(S)})')
    print('  rung   book mid  P_model  P_LOO(mu,sigma)         |model-book|  |book-LOO|  model gap > LOO gap?')
    for K in sorted(S):
        o = [(k, v) for k, v in sorted(S.items()) if k != K]
        m2, s2, _ = fit(o)
        pl = 1 - PHI((K - m2) / s2)
        g1 = abs(Pm[K] - S[K]); g2 = abs(S[K] - pl)
        print(f'  >{K}   {S[K]:.3f}    {Pm[K]:.3f}    {pl:.3f} ({m2:.2f},{s2:.2f})     {g1:.3f}        {g2:.3f}      {"YES" if g1 > g2 else "no"}')
mm = {K: Pm[K] for K in (322, 324, 326, 328, 330)}
mu_m, sg_m, _ = fit(sorted(mm.items()))
print(f'\nmodel P(>K) base fitted the same way on K=322..330: mu {mu_m:.2f} sigma {sg_m:.2f}; model median {q(base,.5):.2f}, sd of draws {st.pstdev(base):.2f}')
mu_b, sg_b, _ = fit(sorted(core.items()))
print(f'book core fit (322-330 mids): mu {mu_b:.2f} sigma {sg_b:.2f}  -> centre difference model median - book = {q(base,.5)-mu_b:+.2f} index points ({(q(base,.5)-mu_b)/q(base,.5)*100:+.2f}%)')
if 326 in two and 328 in two:
    print(f'book mid-crossing (P=0.5) by linear interpolation of the 326/328 mids: {326 + 2*(two[326]-0.5)/(two[326]-two[328]):.2f}')
lt = {K: b['last'] for K, b in book.items() if b['v24'] and b['v24'] > 0}
print('\nlast-trade prices of rungs with vol24>0:', lt, ' vs mids', {K: round(two.get(K, float('nan')), 3) for K in lt})
mu_l, sg_l, s_l = fit(sorted(lt.items()))
print(f'last-trade fit (rungs with vol24>0): mu {mu_l:.2f} sigma {sg_l:.2f} (last prints are of different times; weak evidence)')

# ------------------------------------------------------------------------------------------------ 5. mandate
print('\n' + '=' * 100); print('5. MANDATE CHECK'); print('=' * 100)
cfg = json.load(open('config/fund.json')); pods = json.load(open('fund/pods.json'))
print('config/fund.json universe.series_by_pod holding KXUSGASCPI:', [p for p, v in cfg['universe']['series_by_pod'].items() if 'KXUSGASCPI' in v])
print('fund/pods.json P4 mandate text:', pods['pods']['P4']['mandate'])
mtxt = pods['pods']['P4']['mandate']
print('mandate text mentions KXUSGASCPI/CPI/BLS/FRED:', any(w in mtxt for w in ('KXUSGASCPI', 'CPI', 'BLS', 'FRED')), '; says settlement on AAA national averages:', "AAA's published national averages" in mtxt)
print('pods whose mandate text mentions CPI:', [p for p, v in pods['pods'].items() if 'CPI' in v['mandate']])
