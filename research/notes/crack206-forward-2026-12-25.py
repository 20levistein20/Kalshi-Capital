"""CRACK-206 FORWARD LOG, 2026-12-25 (P4 quant). PAPER, read-only, measurement only; NOT an edge claim; ONE expiry (Dec 2026 gasoline CPI).
Run (repo root): python3 -I research/notes/crack206-forward-2026-12-25.py > research/notes/crack206-forward-2026-12-25.out.txt
Reads only: research/notes/p4-aaa-history-2026-12-22/gas_prints.csv, research/notes/p4-aaa-history-2026-12-24-d24/gas_prints.csv (cross-check only),
            research/notes/crack-206/kxusgascpi_event_20261222T1330Z.json (the 12-22 book, for the three wing rungs only), data/meta/settle_values.json,
            data/snaps/*/*.json.gz (ledger frames). Writes nothing. Model = research/notes/crack-206/ladder_edge.py UNCHANGED (seed 206, 200,000 draws,
            rs/weights, mapping sd 0.0055, stress = sd 0.0110 and r shift -0.015, NSA_Nov 337.531, SA_Nov 347.809, 1-day sd from the 51-day file in FILE ORDER).
New inputs (declared in the .md before results; not tuned): 24 observed days, 7 remaining days, new path() below.
No look-ahead: every quote/crossing used is from the frame named; the path uses only the latest frame (12-25 12:08Z) and prints settled at or before 12-24."""
import sys
sys.dont_write_bytecode = True
import csv, glob, gzip, json, math, random, statistics as st, datetime as dt
from statistics import NormalDist

R = 'research/notes/'
ND = NormalDist()
probit = lambda p: ND.inv_cdf(min(0.99, max(0.01, p)))           # same clamp as strategies/p4_fuel/p4_gas_ladder_drift.py
Z = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime('%m-%d %H:%MZ')


def fee(C, p):                                                   # Kalshi taker fee per order, as in ladder_edge.py
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100


# ---------------------------------------------------------------- 1. December AAA observed prints
print('=' * 100); print('1. DECEMBER AAA OBSERVED PRINTS'); print('=' * 100)
rows = list(csv.DictReader(open(R + 'p4-aaa-history-2026-12-22/gas_prints.csv')))
g = [float(r['mid']) for r in rows]
dif = [b - a for a, b in zip(g, g[1:])]
s1 = st.pstdev(dif)                                               # EXACTLY as declared: pstdev of consecutive differences in FILE order
print('51-day file rows: %d ; 1-day AAA change sd (file order, as declared in ladder_edge.py): %.4f $/gal  (declared run printed 0.0123)' % (len(g), s1))
srt = sorted(rows, key=lambda r: r['date'])
gs = [float(r['mid']) for r in srt]
print('  NOTE (information only, NOT used): the csv lists 12-21 before 12-19 and 12-20, so file-order differences include 12-18->12-21, 12-21->12-19, 12-19->12-20;'
      ' date-sorted pstdev = %.4f' % st.pstdev([b - a for a, b in zip(gs, gs[1:])]))
nov = [float(r['mid']) for r in rows if r['date'].startswith('2026-11')]
dec_csv = {r['date']: float(r['mid']) for r in rows if r['date'].startswith('2026-12')}
assert len(nov) == 30 and len(dec_csv) == 21
print('csv December rows: %d (%s .. %s); csv rows dated after 12-21: %d' % (len(dec_csv), min(dec_csv), max(dec_csv), sum(1 for d in dec_csv if d > '2026-12-21')))
SV = json.load(open('data/meta/settle_values.json'))
sv = {}
for k, v in SV.items():
    if k.startswith('K:KXAAAGASD-26DEC'):
        sv['2026-12-' + k[-2:]] = v['v']
print('settle_values.json KXAAAGASD December prints on file:', ', '.join('%s=%.4f' % (d, sv[d]) for d in sorted(sv)))
print('\nagreement check (csv vs settle_values), where both exist:')
for d in sorted(sv):
    if d in dec_csv:
        print('  %s csv mid %.4f (row source %s) vs settle %.4f  diff csv-settle %+.4f' % (d, dec_csv[d], next(r['source'] for r in rows if r['date'] == d)[:40], sv[d], dec_csv[d] - sv[d]))
    else:
        print('  %s not in the 51-day csv; settle %.4f  (taken from settle_values.json)' % (d, sv[d]))
d24 = {r['date']: float(r['mid']) for r in csv.DictReader(open(R + 'p4-aaa-history-2026-12-24-d24/gas_prints.csv'))}
print('\nsecond source: p4-aaa-history-2026-12-24-d24/gas_prints.csv (mids of 0.5c brackets, rebuilt 12-24) vs settle_values for 12-20..12-24:')
for d in ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24']:
    print('  %s d24-csv %.4f settle %.4f diff %+.4f' % (d, d24[d], sv[d], d24[d] - sv[d]))
print('and the d24 csv vs the 51-day csv for 12-01..12-21: max |diff| = %.4f' % max(abs(d24[d] - dec_csv[d]) for d in dec_csv))
new_days = ['2026-12-22', '2026-12-23', '2026-12-24']
assert all(d in sv for d in new_days) and '2026-12-25' not in sv
dec = [dec_csv[d] for d in sorted(dec_csv)] + [sv[d] for d in new_days]   # 21 csv mids (unchanged from the declared run) + 3 settlement prints
assert len(dec) == 24
nov_mean = st.mean(nov)
print('\nobserved December days: %d (12-01..12-21 from the csv as declared, 12-22..12-24 from settle_values.json); observed mean %.5f ; sum %.4f' % (len(dec), st.mean(dec), sum(dec)))
print('Nov mean (30 csv days) %.5f ; 21-day Dec mean used on 12-22 %.5f' % (nov_mean, st.mean(dec[:21])))
swap = sum(sv[d] - dec_csv[d] for d in ('2026-12-20', '2026-12-21') if d in dec_csv)
print('arithmetic only (not a run): replacing the csv 12-20/12-21 mids by their settlement prints changes the 31-day Dec mean by %+.6f $ and the model centre by about %+.3f index pts (326 x %.6f/3.4)'
      % (swap / 31, 326 * swap / 31 / 3.4, swap / 31))

hw = sum(float(r['width']) / 2 for r in rows if r['date'].startswith('2026-12') and r['source'].startswith('fixture') and float(r['width']) > 0)
print('arithmetic only: the %d bracket-width fixture rows in December (width>0, source fixture) carry half-widths summing to %.4f $; if all had the same sign the 31-day Dec mean moves %.5f $ = about %.2f index pts (326 x that / 3.40)' % (
    sum(1 for r in rows if r['date'].startswith('2026-12') and r['source'].startswith('fixture') and float(r['width']) > 0), hw, hw / 31, 326 * hw / 31 / 3.4))

# ---------------------------------------------------------------- 2. every frame with KXUSGASCPI rungs
print('\n' + '=' * 100); print('2. EVERY LEDGER FRAME WITH KXUSGASCPI RUNGS (yes bid / yes ask (bid size / ask size); rung = strike)'); print('=' * 100)
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
frames = []
for f in files:
    d = json.load(gzip.open(f))
    frames.append({'f': f, 'ts': d['ts'], 'markets': d['markets']})
frames.sort(key=lambda x: x['ts'])
print('ledger frames on file: %d (%s .. %s)' % (len(frames), Z(frames[0]['ts']), Z(frames[-1]['ts'])))
EV_C = 'K:KXUSGASCPI-27JAN13'
def cpi_rungs(fr):
    out = {}
    for m in fr['markets']:
        if m['event'] == EV_C:
            out[int(m['strike']['floor'])] = m
    return out
cf = [(fr, cpi_rungs(fr)) for fr in frames]
cf = [(fr, r) for fr, r in cf if r]
print('frames containing >=1 KXUSGASCPI rung: %d ; first %s ; last %s ; frames with >=2 rungs: %d ; with 5 rungs: %d' % (
    len(cf), Z(cf[0][0]['ts']), Z(cf[-1][0]['ts']), sum(1 for _, r in cf if len(r) >= 2), sum(1 for _, r in cf if len(r) >= 5)))
print('rungs ever seen in a frame:', sorted({k for _, r in cf for k in r}))
print('(the recorder keeps only rungs with 24h volume; the 15-rung ladder of the 12-22 idea is NOT in the ledger. 12-20/12-21 frames hold only T314, 12-22 15:13Z..12-23 only T324.)\n')
fmt = lambda m: '%s/%s(%s/%s)' % ('%.2f' % m['yb'] if m.get('yb') is not None else '--', '%.2f' % m['ya'] if m.get('ya') is not None else '--', '%g' % (m.get('ybs') or 0), '%g' % (m.get('yas') or 0))
print('every frame, all rungs in the frame (%d lines):' % len(cf))
for fr, r in cf:
    print('%s | ' % Z(fr['ts']) + ' | '.join('T%d %s' % (k, fmt(r[k])) for k in sorted(r)))

print('\nper-rung stale/live statistics over ALL frames where the rung is present (changes counted between consecutive frames in which the rung is present):')
print('rung | frames | first | last | #yb changes | #ya changes | distinct (yb,ya) states | median spread | ya min..max | yb min..max | last-trade px (first -> last) | vol24 first->last | vol last | oi last')
for K in sorted({k for _, r in cf for k in r}):
    seq = [(fr['ts'], r[K]) for fr, r in cf if K in r]
    ybs_ = [m.get('yb') for _, m in seq]; yas_ = [m.get('ya') for _, m in seq]
    chb = sum(1 for a, b in zip(ybs_, ybs_[1:]) if a != b); cha = sum(1 for a, b in zip(yas_, yas_[1:]) if a != b)
    stt = len({(m.get('yb'), m.get('ya')) for _, m in seq})
    sp = [m['ya'] - m['yb'] for _, m in seq if m.get('yb') is not None and m.get('ya') is not None]
    nn = lambda xs: [x for x in xs if x is not None]
    print('T%d | %d | %s | %s | %d | %d | %d | %.2f | %.2f..%.2f | %.2f..%.2f | %s -> %s | %s -> %s | %s | %s' % (
        K, len(seq), Z(seq[0][0]), Z(seq[-1][0]), chb, cha, stt, st.median(sp) if sp else float('nan'),
        min(nn(yas_)), max(nn(yas_)), min(nn(ybs_)), max(nn(ybs_)), seq[0][1].get('last'), seq[-1][1].get('last'),
        seq[0][1].get('vol24'), seq[-1][1].get('vol24'), seq[-1][1].get('vol'), seq[-1][1].get('oi')))
print('\nfee field on a CPI rung (engine/fees.py reads it as [kind, multiplier, maker flag]):', cf[-1][1][max(cf[-1][1])].get('fee'))

# 12-25 only: how much did the book move in the 24 frames of the day
d25 = [(fr, r) for fr, r in cf if Z(fr['ts']).startswith('12-25')]
print('\n12-25 frames: %d (%s .. %s). Per rung, frames in which the best bid / best ask is unchanged from the previous frame, and max one-frame jump:' % (len(d25), Z(d25[0][0]['ts']), Z(d25[-1][0]['ts'])))
for K in sorted(d25[-1][1]):
    yb_ = [r[K].get('yb') for _, r in d25]; ya_ = [r[K].get('ya') for _, r in d25]
    print('  T%d: bid unchanged %d/%d, ask unchanged %d/%d ; bid range %.2f..%.2f ; ask range %.2f..%.2f ; max one-frame |d bid| %.2f, |d ask| %.2f' % (
        K, sum(1 for a, b in zip(yb_, yb_[1:]) if a == b), len(yb_) - 1, sum(1 for a, b in zip(ya_, ya_[1:]) if a == b), len(ya_) - 1,
        min(yb_), max(yb_), min(ya_), max(ya_), max(abs(b - a) for a, b in zip(yb_, yb_[1:])), max(abs(b - a) for a, b in zip(ya_, ya_[1:]))))

# ---------------------------------------------------------------- crossings (the bot's definition) and ladder fits
def rung_value(yb, ya):                                         # strategies/p4_fuel/p4_gas_ladder_drift.py rung_value
    if yb is not None and ya is not None: return 0.5 * (yb + ya)
    if yb is not None and yb >= 0.5: return yb
    return None
def crossing(rws):                                              # same definition as the bot's crossing(): probit-linear 0.5 crossing between adjacent rungs; rws = [(strike, yb, ya)] sorted
    vals = [(k, rung_value(b, a)) for k, b, a in rws]
    for i, (kb, vb) in enumerate(vals):
        if vb is None or vb >= 0.5: continue
        ka, va = vals[i - 1] if i else (None, None)
        if va is None or va < 0.5: return None
        za, zb = probit(va), probit(vb)
        return ka + (kb - ka) * za / (za - zb)
    return None
def event_rows(fr, ev):
    o = []
    for m in fr['markets']:
        if m['event'] == ev and m.get('strike'):
            s = m['strike']; K = s['floor'] if s['type'] == 'greater' else s['cap']
            o.append((float(K), m.get('yb'), m.get('ya')))
    return sorted(o)
def ols_probit(pts):                                            # pts [(K, mid)] -> (a, b) with probit(P(>K)) = a + b K ; centre = -a/b, sd = -1/b
    xs = [k for k, _ in pts]; ys = [probit(p) for _, p in pts]
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b

# check: the bot's crossing reproduces the 12-22 numbers used in the declared path()
f0622 = next(fr for fr in frames if Z(fr['ts']) == '12-22 06:29Z')
print('\nCROSSING DEFINITION CHECK (frame 12-22 06:29Z, the frame the declared path was read from): W-28 %.4f (declared 3.3633), M-31 %.4f (declared 3.3693) -> the declared path used this probit-linear crossing; reused unchanged.' % (
    crossing(event_rows(f0622, 'K:KXAAAGASW-26DEC28')), crossing(event_rows(f0622, 'K:KXAAAGASM-26DEC31'))))

LAST = frames[-1]
assert LAST in [fr for fr, _ in cf]
print('\nLATEST FRAME: %s (file %s)' % (Z(LAST['ts']), LAST['f']))
aaa_ev = sorted({m['event'] for m in LAST['markets'] if m['event'].startswith(('K:KXAAAGASD-', 'K:KXAAAGASW-', 'K:KXAAAGASM-'))})
print('AAA D/W/M events present in the latest frame:', aaa_ev, '(no KXAAAGASD event: D-25 closed 04:59Z on 12-25 and D-26 is not listed yet in this frame)')
CW = crossing(event_rows(LAST, 'K:KXAAAGASW-26DEC28')); CM = crossing(event_rows(LAST, 'K:KXAAAGASM-26DEC31'))
print('latest-frame crossings (bot definition): W-28 (12-28 print) %.4f ; M-31 (12-31 print) %.4f' % (CW, CM))
f0430 = next(fr for fr in frames if Z(fr['ts']) == '12-25 04:30Z')
CD25 = crossing(event_rows(f0430, 'K:KXAAAGASD-26DEC25'))
print('information only (NOT used in the run): last D-25 crossing on file, frame 12-25 04:30Z, %.4f' % CD25)

# ---------------------------------------------------------------- 3. the declared model, new path (a NEW INPUT, not tuned)
print('\n' + '=' * 100); print('3. DECLARED MODEL RE-RUN (unchanged parameters) WITH 24 OBSERVED DAYS AND THE NEW PATH'); print('=' * 100)
NSA_NOV, SA_NOV = 337.531, 347.809; F = SA_NOV / NSA_NOV
rs = [1.0509, 1.0530, 1.0552, 1.0639]; ws = [.25, .35, .25, .15]
P24 = sv['2026-12-24']
def path_new(k):                                                # NEW INPUT. k = December day 25..31. 12-24 print -> W-28 crossing at k=28 (linear) -> M-31 crossing at k=31 (linear).
    return P24 + (CW - P24) * (k - 24) / 4 if k <= 28 else CW + (CM - CW) * (k - 28) / 3
def path_old(k, a=3.3524, b=3.3633, c=3.3693):                  # the declared 12-22 path, verbatim from ladder_edge.py
    return a + (b - a) * (k - 22) / 6 if k <= 28 else b + (c - b) * (k - 28) / 3
print('NEW path (c/day levels, $/gal): ' + ', '.join('12-%d %.4f' % (k, path_new(k)) for k in range(25, 32)))
print('  anchors: 12-24 settled print %.4f; W-28 crossing %.4f at 12-28 (linear over 4 days); M-31 crossing %.4f at 12-31 (linear over 3 days).' % (P24, CW, CM))
print('  info only: 12-25 path value %.4f vs the D-25 crossing at 04:30Z %.4f (diff %+.4f)' % (path_new(25), CD25, path_new(25) - CD25))
def sim(obs, days, pathf, sd_map, shift, n=200000):
    out = []
    so = sum(obs); tot_days = len(obs) + len(days)
    for _ in range(n):
        lev = 0.0; tot = so
        for k in days:
            lev += random.gauss(0, s1)
            tot += pathf(k) + lev
        m = tot / tot_days
        r = random.choices(rs, ws)[0] + shift
        out.append(NSA_NOV * m / nov_mean * math.exp(random.gauss(0, sd_map)) * F * r)
    return sorted(out)
# replication of the 12-22 declared run with its OWN inputs (21 days, 10-day old path): must give median 326.73 / P(>324) 0.8962 if this code is the declared code
random.seed(206)
rep = sim(dec[:21], list(range(22, 32)), path_old, 0.0055, 0.0, n=200000)
print('\nREPLICATION of the declared 12-22 base run with the 12-22 inputs (21 obs days, old path), seed 206: median %.2f (declared 326.73), P(>324) %.4f (declared 0.8962), P(>330) %.4f (declared 0.0961)' % (
    rep[len(rep) // 2], sum(1 for x in rep if x > 324) / len(rep), sum(1 for x in rep if x > 330) / len(rep)))
random.seed(206)
S = {'base': sim(dec, list(range(25, 32)), path_new, 0.0055, 0.0), 'stress': sim(dec, list(range(25, 32)), path_new, 0.0110, -0.015)}
dec_mean_path = st.mean(dec + [path_new(k) for k in range(25, 32)])
print('\nDec AAA mean on the path with zero noise: %.5f ; ratio to Nov mean %.5f ; deterministic centre NSA x ratio x F x r(=1.0530 mid) = %.2f' % (
    dec_mean_path, dec_mean_path / nov_mean, NSA_NOV * dec_mean_path / nov_mean * F * 1.0530))
for k, v in S.items():
    print(k, 'median %.2f  p1 %.2f p5 %.2f p95 %.2f p99 %.2f' % (v[len(v) // 2], v[len(v) // 100], v[len(v) // 20], v[-len(v) // 20], v[-len(v) // 100]))
MED = S['base'][len(S['base']) // 2]
SD_MODEL = (S['base'][-len(S['base']) // 20] - S['base'][len(S['base']) // 20]) / 3.2897

# ---------------------------------------------------------------- 4. per-rung table on the latest frame
print('\n' + '=' * 100); print('4. PER-RUNG TABLE, LATEST FRAME %s' % Z(LAST['ts'])); print('=' * 100)
LR = cpi_rungs(LAST)
Pm = lambda key, K: sum(1 for x in S[key] if x > K) / len(S[key])
print('fee per order = ceil(0.07*C*p*(1-p)*100)/100 ; "1 lot" = C=1 (fee rounds up to 1c) ; "n lots" = C=min(floor(displayed size),100), fee/C per contract; sizes <1 displayed -> n/a')
print('BUY YES at ask: EV = P - ask - fee/C ; SELL YES at bid (= buy NO at 1-bid): EV = bid - P - fee/C (NO size = displayed yes-bid size).')
print('P_model is the SAME draw for all rows; "stress" = mapping sd 0.0110 and r shifted -0.015.\n')
hdr = 'rung | bid(size) | ask(size) | last | P base | P stress | BUY YES@ask 1 lot b/s | BUY YES n lots b/s | SELL YES@bid 1 lot b/s | SELL YES n lots b/s'
print(hdr)
def evs(K, m):
    pb, ps = Pm('base', K), Pm('stress', K)
    yb, ya, ybs, yas = m.get('yb'), m.get('ya'), m.get('ybs') or 0, m.get('yas') or 0
    cell = lambda f: '%+.3f/%+.3f' % f
    b1 = cell((pb - ya - fee(1, ya) , ps - ya - fee(1, ya))) if ya is not None else 'n/a'
    Ca = min(int(math.floor(yas + 1e-9)), 100)
    bn = ('%s [C=%d]' % (cell((pb - ya - fee(Ca, ya) / Ca, ps - ya - fee(Ca, ya) / Ca)), Ca)) if (ya is not None and Ca >= 1) else 'n/a'
    s1_ = cell((yb - pb - fee(1, yb), yb - ps - fee(1, yb))) if yb is not None else 'n/a'
    Cb = min(int(math.floor(ybs + 1e-9)), 100)
    sn = ('%s [C=%d]' % (cell((yb - pb - fee(Cb, yb) / Cb, yb - ps - fee(Cb, yb) / Cb)), Cb)) if (yb is not None and Cb >= 1) else 'n/a'
    return pb, ps, b1, bn, s1_, sn
for K in sorted(LR):
    m = LR[K]; pb, ps, b1, bn, s1_, sn = evs(K, m)
    print('T%d | %.2f(%g) | %.2f(%g) | %s | %.4f | %.4f | %s | %s | %s | %s' % (K, m['yb'], m['ybs'], m['ya'], m['yas'], m.get('last'), pb, ps, b1, bn, s1_, sn))
print('\nThe three wings claimed on 12-22 (>314,>316,>318) and >320: NOT in the latest frame (recorder keeps rungs with 24h volume). Last time T314 is in any frame: %s (%s). T316/T318/T320 appear in no frame.' % (
    Z(max(fr['ts'] for fr, r in cf if 314 in r)), fmt(next(r[314] for fr, r in reversed(cf) if 314 in r))))
print('Model P for them under the new inputs and EV against the STALE 12-22 13:17Z book (idea file; NOT a current price, shown only to see whether the wing claim still stands IF that quote were live):')
d22 = json.load(open(R + 'crack-206/kxusgascpi_event_20261222T1330Z.json'))
for m in sorted(d22['markets'], key=lambda m: int(m['ticker'].split('-T')[-1])):
    K = int(m['ticker'].split('-T')[-1])
    if K in (314, 316, 318, 320):
        a = float(m['yes_ask_dollars']); sz = float(m['yes_ask_size_fp'] or 0); pb, ps = Pm('base', K), Pm('stress', K)
        CL = {314: '+0.040 / +0.026', 316: '+0.030 / -0.020', 318: '+0.030 / -0.105', 320: '-0.001 / -0.283'}[K]   # crack-206/ladder_edge.out.txt, 12-22 run
        print('  T%d  12-22 ask %.2f(%g)  P base %.4f / stress %.4f  EV buy 1 lot @ask base %+.3f / stress %+.3f   (12-22 run: %s)' % (
            K, a, sz, pb, ps, pb - a - fee(1, a), ps - a - fee(1, a), CL))
print('Model P(>K) for the rest of the strike grid (no quote in the ledger): ' + ', '.join('>%d %.4f/%.4f' % (K, Pm('base', K), Pm('stress', K)) for K in range(314, 344, 2) if K not in LR))

# ---------------------------------------------------------------- leave-one-out
print('\n' + '=' * 100); print('LEAVE-ONE-OUT CROSS-CHECK (King\'s letter W51; LESSONS): fit the ladder\'s own centre/spread from the OTHER rungs\' mids, score the dropped rung'); print('=' * 100)
print('Fit: ordinary least squares of probit(mid) on strike over the other two-sided rungs, P(>K)=Phi(a+bK) (centre -a/b, spread -1/b). Mid = (bid+ask)/2; probit clamp [0.01,0.99].')
tw = {K: m for K, m in LR.items() if m.get('yb') is not None and m.get('ya') is not None}
mid = {K: 0.5 * (m['yb'] + m['ya']) for K, m in tw.items()}
print('rungs used (two-sided): ' + ', '.join('T%d mid %.3f (spread %.2f)' % (K, mid[K], tw[K]['ya'] - tw[K]['yb']) for K in sorted(tw)))
print('WARNING: spreads are 0.03 to 0.44; a mid of a 0.44-wide book is not a price. The LOO fit is therefore only as good as these mids.')
print('\nrung | mid | LOO fit P | LOO P - mid | LOO P inside [bid,ask]? | model P base - LOO P | EV buy YES@ask 1 lot if LOO P true | EV sell YES@bid 1 lot if LOO P true | LOO centre (other rungs) | LOO spread')
errs = []
for K in sorted(tw):
    other = [(k, mid[k]) for k in sorted(tw) if k != K]
    a, b = ols_probit(other)
    pl = ND.cdf(a + b * K); m = tw[K]
    errs.append(pl - mid[K])
    print('T%d | %.3f | %.3f | %+.3f | %s | %+.3f | %+.3f | %+.3f | %.2f | %.2f' % (K, mid[K], pl, pl - mid[K], 'yes' if m['yb'] <= pl <= m['ya'] else 'NO', Pm('base', K) - pl,
          pl - m['ya'] - fee(1, m['ya']), m['yb'] - pl - fee(1, m['yb']), -a / b, -1 / b))
print('LOO error (fit - mid) over the %d rungs: mean %+.3f, mean abs %.3f, max abs %.3f' % (len(errs), st.mean(errs), st.mean(abs(e) for e in errs), max(abs(e) for e in errs)))
pts = [(k, mid[k]) for k in sorted(tw)]
a, b = ols_probit(pts)
CEN_FIT, SD_FIT = -a / b, -1 / b
CEN_X = crossing([(K, LR[K].get('yb'), LR[K].get('ya')) for K in sorted(LR)])
print('\nLADDER CENTRE, latest frame: (i) 0.5 crossing of rung mids, bot definition (declared as the primary for the kill test) = %.2f ; (ii) all-rung OLS probit fit median = %.2f, spread (sd) %.2f index pts' % (CEN_X, CEN_FIT, SD_FIT))
lasts = {K: LR[K].get('last') for K in sorted(LR)}
print('   for reference only (last-trade prices, not quotes): ' + ', '.join('T%d %.2f' % (K, v) for K, v in lasts.items()) + ' (T328 last 0.59 > T326 last 0.41: the last prints are not monotone in strike, so they are not used)')
print('MODEL CENTRE (base MC median, new inputs) = %.2f ; model sd from (p95-p5)/3.29 = %.2f index pts' % (MED, SD_MODEL))
print('MODEL CENTRE - LADDER CENTRE: vs crossing %+.2f index pts ; vs OLS fit %+.2f index pts   (kill test 4 threshold: |gap| > 2.00)' % (MED - CEN_X, MED - CEN_FIT))
print('   12-22 comparison (idea text only, NOT verified from a frame, no 12-22 13:17Z frame is in the ledger): model 326.3-326.7 vs book median "about 326".')

print('\nladder centre by frame on 12-25 (frames with >=3 two-sided rungs): crossing / OLS-fit centre / spread')
for fr, r in d25:
    t = {K: m for K, m in r.items() if m.get('yb') is not None and m.get('ya') is not None}
    if len(t) >= 3:
        a_, b_ = ols_probit([(k, 0.5 * (m['yb'] + m['ya'])) for k, m in sorted(t.items())])
        cx = crossing([(K, r[K].get('yb'), r[K].get('ya')) for K in sorted(r)])
        print('  %s  rungs %d  crossing %s  OLS centre %.2f  sd %.2f  | model centre minus crossing %s' % (Z(fr['ts']), len(t), '%.2f' % cx if cx else 'None', -a_ / b_, -1 / b_, '%+.2f' % (MED - cx) if cx else 'n/a'))
print('\nDONE')
