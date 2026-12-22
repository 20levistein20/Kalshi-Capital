"""OVERREACT-828: does a perp delta hedge make the ladder overreaction fade measurable, and does the hedge cost swallow the edge?
stdlib only, read-only on data/.  Run: python3 -I research/notes/overreact-828-delta-hedged-fade.py   (add --arith for Part 1 only)

PRE-REGISTRATION (this docstring is hashed and printed; it was fixed BEFORE any exit price or P&L was computed; Part 1 and the
trigger counts only use entry-time information: the frame book, the perp quote and bars up to the frame time)
------------------------------------------------------------------------------------------------------------------------
Hedge formula.  For one Kalshi lot (payoff $1) on 'above K' with underlying S (perp ref / contract size cs), vol sigma, tau years:
   d = (ln(S/K) - sigma^2 tau/2) / (sigma sqrt(tau));  P = Phi(d);   f = dP/dS = phi(d) / (S sigma sqrt(tau))   [$ of YES value per $ of S]
   hedge notional per lot  N = f * S = phi(d) / (sigma sqrt(tau))  dollars of perp;   perp contracts per lot  x = f / cs
   a long-YES lot is hedged SHORT x perp contracts, a long-NO lot LONG x.  sigma = the bot's blend (OVERREACT-802: 0.5 prior + 0.5 realised
   from the last 96 30-min bars, clamped to [0.5, 2] x prior; priors gold .16, WTI .34, Brent .32).  Ladder-implied variant L:
   f_L = (mid(K-) - mid(K+)) / (K+ - K-) from the two adjacent rungs of the same event at the same frame (the rung's own mid is excluded).
   The hedge is static (set at entry, closed at exit); paper broker: taker at the frame's perp bid/ask, 12 bps of notional per fill
   (config perps.fees), funding per engine/perps.py at 05:00, 13:00, 21:00 UTC (US Eastern 0/8/16 in December), deadband 1 bp.
   Sensitivity: perp maker 5 bps (Kalshi docs example) and 2 bps (config) - the paper broker has NO perp maker fills, so these are bounds, not fills.
Cells (all on series KXGOLDD, KXWTI, KXBRENTD with their perps; both sides; entry = frame ask, exit = frame bid, Kalshi taker fee both ways):
   T0  = the exact OVERREACT-802 default trigger at frame resolution: jump_min .04, |excess| >= .04 in the jump direction, margin .03 over
         (ask + taker fee), f_now in [.10,.90], |f_now - mid_prev| <= .20, spread <= .06, 40 min <= time to close <= 30 h, ask < .97, perp open,
         previous recorded frame <= 90 min old, one fade per rung, at most 4 open fades; exit = the bot's rule at frame resolution
         (reverted 60% of the jump on the mid, else 6 frames, else 15 min to close, else stop: bid < entry - .12), sold at the bid, taker fee.
   T1  = same with jump_min .025 and margin .015 (the edges of the bot's BANDS) - more samples, weaker trigger.
   N1  = null population: every two-sided rung-frame, ask in [.15,.85], 40 min..30 h to close, both sides, held exactly 2 frames (1 h), exit at bid.
   N3  = same, held 6 frames (3 h).  (N1 and N3 answer the variance question without a trigger; their MEAN is a cost, not an edge.)
Metrics.  Per lot, in dollars: U_gross = bid_exit - ask_entry; U_net = U_gross - Kalshi fees; H_gross = U_gross + perp price P&L (bid/ask crossed,
   no fees); H_net = U_net + perp P&L - perp fees - funding.  Variance ratio VR = Var(H_gross)/Var(U_gross).  Intervals: 90% bootstrap over
   ladder-event clusters (series x settle date) and, separately, over UTC entry days; 4000 resamples, seed 828.
Pass bars (all must hold for status 'open'; the first failure that is arithmetic is dispositive):
   A  (arithmetic, entry-time only)  median over T0 and T1 candidates of [hedge round trip = 2 x 12 bps x N + perp spread crossing] / [booked edge
      fs - (ask + taker fee)] <= 0.5 AND at least half of the candidates individually <= 0.5.  Prediction written before running: A FAILS by a
      factor of 5-10 inside 12 h of close (N is about $130 per lot at the money 3 h out, against a 3-6c booked edge).
   B  (variance) VR <= 0.5 on N1 with the 90% event-cluster upper bound <= 0.7.
   C  (edge) mean H_net > 0 on T0 or T1 with the 90% event-cluster lower bound > 0, n >= 30, >= 6 event clusters, and H_net mean > U_net mean.
Power statement is computed, not asserted: minimum detectable net edge = 2.92 x sd / sqrt(n_eff) with n_eff = clusters (conservative) and n.
Kill (for the idea file): see research/ideas/OVERREACT-828.md.
"""
import gzip, glob, json, math, os, sys, datetime, random, collections, hashlib, statistics

HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '..', '..'))
U_ = datetime.timezone.utc
YEAR_S = 365.0 * 86400.0
ARITH_ONLY = '--arith' in sys.argv
def iso(t): return datetime.datetime.fromtimestamp(t, U_).strftime('%m-%d %H:%M:%SZ')
def day(t): return datetime.datetime.fromtimestamp(t, U_).strftime('%m-%d')
def ncdf(x): return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
def npdf(x): return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)
def fee_pl(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100     # $ per lot, engine/fees.py on a 100-lot order
print('prereg sha256 (docstring):', hashlib.sha256((__doc__ or '').encode()).hexdigest()[:16])

PARAMS = dict(series={'KXGOLDD': 'KXGOLDPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE'},
              vol_prior={'KXGOLDD': 0.16, 'KXWTI': 0.34, 'KXBRENTD': 0.32}, vol_n=96, vol_w=0.5, max_spread=0.06, p_lo=0.10, p_hi=0.90,
              max_gap=0.20, stop_min=40.0, max_open=4, revert_frac=0.6, horizon=6, stop=0.10)
CELLS = {'T0': dict(jump_min=0.04, margin=0.03), 'T1': dict(jump_min=0.025, margin=0.015)}
PERP_TAKER_BPS, PERP_MAKER_BPS_DOC, PERP_MAKER_BPS_CFG = 12.0, 5.0, 2.0

# ---------------------------------------------------------------- load (read only)
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
BARS = json.load(open(os.path.join(R, 'data', 'meta', 'perp_bars.json')))      # ticker -> [ts, mid, ref, spread, open]
PQ = [{k[2:]: v for k, v in s['perps'].items()} for s in SN]                    # frame -> ticker -> quote
RUNG = collections.defaultdict(dict)                                           # (event, K) -> {frame: market}
EVK = collections.defaultdict(lambda: collections.defaultdict(dict))           # event -> frame -> {K: market}
for i, s in enumerate(SN):
    for m in s['markets']:
        if m['series'] not in PARAMS['series']: continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or st.get('floor') is None or m.get('yb') is None or m.get('ya') is None or m['ya'] <= m['yb']: continue
        if s['ts'] >= m['close']: continue
        K = float(st['floor']); RUNG[(m['event'], K)][i] = m; EVK[m['event']][i][K] = m

def und(q, key='ref'):
    v = q.get(key)
    return v / (q.get('cs') or 1.0) if v else None

def real_vol(series):
    acc = span = 0.0; n = 0
    for (t0, a), (t1, b) in zip(series, series[1:]):
        if a and b and a > 0 and b > 0 and t1 > t0: acc += math.log(b / a) ** 2; span += t1 - t0; n += 1
    return None if n < 3 or span <= 0 else math.sqrt(acc / span * YEAR_S)

def vol_at(ser, perp, t, cs):
    prior = PARAMS['vol_prior'][ser]
    h = [(r[0], r[2] / cs) for r in BARS.get(perp, []) if r[0] <= t and r[2]][-PARAMS['vol_n']:]
    v = real_vol(h)
    return prior if v is None else max(0.5 * prior, min(2.0 * prior, (1 - PARAMS['vol_w']) * prior + PARAMS['vol_w'] * v))

def p_above(S, K, tau, vol):
    sd = vol * math.sqrt(tau)
    return ncdf((math.log(S / K) - 0.5 * sd * sd) / sd)

def delta_f(S, K, tau, vol):
    """dP/dS, $ of YES value per $ of underlying, and d."""
    sd = vol * math.sqrt(tau); d = (math.log(S / K) - 0.5 * sd * sd) / sd
    return npdf(d) / (S * sd)

def ladder_f(ev, i, K):
    ks = sorted(EVK[ev][i]);
    if K not in ks: return None
    j = ks.index(K)
    if j == 0 or j == len(ks) - 1: return None
    lo, hi = EVK[ev][i][ks[j - 1]], EVK[ev][i][ks[j + 1]]
    if hi['ya'] - hi['yb'] > 0.10 or lo['ya'] - lo['yb'] > 0.10: return None
    f = ((lo['yb'] + lo['ya']) / 2 - (hi['yb'] + hi['ya']) / 2) / (ks[j + 1] - ks[j - 1])
    return f if f > 0 else None

# ---------------------------------------------------------------- candidate generation (entry-time information only)
def candidates(cell):
    """cell: dict(jump_min, margin) for a trigger cell or None for the null population (all rungs). Returns list of entry dicts."""
    out = []
    for (ev, K), fm in RUNG.items():
        idx = sorted(fm)
        for pos, i in enumerate(idx):
            m = fm[i]; s = SN[i]; ser = m['series']; perp = PARAMS['series'][ser]
            q = PQ[i].get(perp)
            if not q or not q.get('open') or not q.get('bid') or not q.get('ask'): continue
            S = und(q); cs = q['cs']
            if not S: continue
            tl = m['close'] - s['ts']
            if tl < PARAMS['stop_min'] * 60 or tl > 30 * 3600: continue
            if m['ya'] - m['yb'] > PARAMS['max_spread']: continue
            vol = vol_at(ser, perp, s['ts'], cs); tau = tl / YEAR_S
            f_now = p_above(S, K, tau, vol)
            if cell is None:
                sides = []
                for side in ('Y', 'N'):
                    ask = m['ya'] if side == 'Y' else 1 - m['yb']
                    if 0.15 <= ask <= 0.85: sides.append((side, ask, f_now if side == 'Y' else 1 - f_now, None))
                if not sides: continue
                jump = excess = None
            else:
                if pos == 0: continue
                ip = idx[pos - 1]; mp = fm[ip]
                dt = s['ts'] - SN[ip]['ts']
                if dt > 5400 or dt <= 0: continue
                mid_prev, mid_now = (mp['yb'] + mp['ya']) / 2, (m['yb'] + m['ya']) / 2
                jump = mid_now - mid_prev
                if abs(jump) < cell['jump_min']: continue
                qp = PQ[ip].get(perp); Sp = und(qp) if qp else None
                if not Sp: continue
                f_prev = p_above(Sp, K, max(mp['close'] - SN[ip]['ts'], 1.0) / YEAR_S, vol)
                excess = jump - (f_now - f_prev)
                if abs(excess) < cell['jump_min'] or excess * jump <= 0: continue
                if not (PARAMS['p_lo'] <= f_now <= PARAMS['p_hi']) or abs(f_now - mid_prev) > PARAMS['max_gap']: continue
                side = 'N' if excess > 0 else 'Y'
                ask = m['ya'] if side == 'Y' else 1 - m['yb']
                if ask >= 0.97: continue
                fs = f_now if side == 'Y' else 1 - f_now
                if fs - (ask + fee_pl(ask)) < cell['margin']: continue
                sides = [(side, ask, fs, (ip, mid_prev, mid_now))]
            for side, ask, fs, pv in sides:
                f = delta_f(S, K, tau, vol); fL = ladder_f(ev, i, K)
                out.append(dict(ev=ev, ser=ser, perp=perp, K=K, i=i, ts=s['ts'], side=side, sg=1 if side == 'Y' else -1, ask=ask, fs=fs,
                                fee_in=fee_pl(ask), booked=fs - (ask + fee_pl(ask)), S=S, cs=cs, vol=vol, tl=tl, f=f, fL=fL,
                                N=f * S, pbid=q['bid'], pask=q['ask'], pv=pv, jump=jump, excess=excess, close=m['close']))
    out.sort(key=lambda e: (e['ts'], e['ev'], e['K'], e['side']))
    return out

def q50(a): return statistics.median(a) if a else float('nan')
def pct(a, p):
    a = sorted(a)
    if not a: return float('nan')
    k = (len(a) - 1) * p; lo = int(math.floor(k)); hi = min(lo + 1, len(a) - 1)
    return a[lo] + (a[hi] - a[lo]) * (k - lo)
def hb(h): return '<1.5h' if h < 1.5 else '1.5-3h' if h < 3 else '3-6h' if h < 6 else '6-12h' if h < 12 else '12-30h'
HBS = ('<1.5h', '1.5-3h', '3-6h', '6-12h', '12-30h')

def hedge_rt_cost(e, bps=PERP_TAKER_BPS):
    """dollars per Kalshi lot: two perp fills + crossing the perp spread once (round trip), from entry-time quotes only."""
    spr = (e['pask'] - e['pbid']) / ((e['pask'] + e['pbid']) / 2)
    return 2 * bps / 1e4 * e['N'] + spr * e['N']

CAND = {k: candidates(v) for k, v in CELLS.items()}
CAND['NULL'] = candidates(None)
print(f"frames {len(SN)} ({iso(SN[0]['ts'])} .. {iso(SN[-1]['ts'])}); rungs {len(RUNG)}; candidates before position limits: " +
      ', '.join(f'{k} {len(v)}' for k, v in CAND.items()))

# ================================================================ PART 1: arithmetic (no outcomes)
print('\n=== PART 1  Hedge arithmetic (entry-time information only) ===')
print('Analytic: hedge notional per lot N = phi(d)/(sigma sqrt(tau)) at the money (d~0): dollars of perp per $1 digital')
print('  hours | sigma .16 (gold) N  RT@12bps  RT@5bps  RT@2bps | sigma .34 (WTI) N  RT@12bps  RT@2bps   (RT = 2 fills, cents per lot; spread not included)')
for h in (0.7, 1, 1.5, 3, 6, 12, 24, 30, 72, 168):
    tau = h / 8760.0; r = []
    for sg in (0.16, 0.34):
        N = 0.3989 / (sg * math.sqrt(tau)); r.append((N, 100 * 2 * 12e-4 * N, 100 * 2 * 5e-4 * N, 100 * 2 * 2e-4 * N))
    print(f'  {h:5.1f} | {r[0][0]:9.0f}  {r[0][1]:8.1f}c {r[0][2]:7.1f}c {r[0][3]:7.1f}c |  {r[1][0]:9.0f}  {r[1][1]:8.1f}c {r[1][3]:7.1f}c')
for sg, nm in ((0.16, 'gold .16'), (0.34, 'WTI .34'), (0.32, 'Brent .32')):
    for edge in (0.05, 0.10):
        # RT = 2*bps*0.3989/(sg*sqrt(tau)) <= edge  ->  sqrt(tau) >= 2*bps*0.3989/(sg*edge)
        row = []
        for bps in (12, 5, 2):
            rt = 2 * bps * 1e-4 * 0.3989 / (sg * edge); row.append(f'{bps}bps {rt * rt * 8760:7.0f} h')
        print(f'  break-even time to close for an ATM hedge round trip = {edge * 100:.0f}c ({nm}): ' + ', '.join(row))
print('\nMeasured on the actual candidates (entry-time): N = hedge notional per lot; RT12 = 2 x 12 bps x N + perp spread (cents per lot); booked = fs - (ask+fee), cents')
for cell in ('T0', 'T1', 'NULL'):
    C = CAND[cell]
    if not C: print(f'  {cell}: no candidates'); continue
    print(f'  {cell}: n {len(C)}, events {len({e["ev"] for e in C})}; median N ${q50([e["N"] for e in C]):.0f} (q10 ${pct([e["N"] for e in C], .1):.0f}, q90 ${pct([e["N"] for e in C], .9):.0f}); '
          f'median RT12 {100 * q50([hedge_rt_cost(e) for e in C]):.1f}c; median booked {100 * q50([e["booked"] for e in C]):.1f}c; '
          f'median Kalshi entry fee {100 * q50([e["fee_in"] for e in C]):.1f}c (x2 for a round trip, before spread)')
    if cell != 'NULL':
        ratios = [hedge_rt_cost(e) / e['booked'] for e in C if e['booked'] > 0]
        okf = sum(1 for r in ratios if r <= 0.5) / len(ratios)
        print(f'     RT12 / booked: median {q50(ratios):.1f}x (q10 {pct(ratios, .1):.1f}x, min {min(ratios):.1f}x); share of candidates with RT12 <= 0.5 x booked: {okf:.1%}  -> bar A {"PASS" if q50(ratios) <= 0.5 and okf >= 0.5 else "FAIL"}')
        for bps, nm in ((PERP_MAKER_BPS_DOC, 'maker 5 bps'), (PERP_MAKER_BPS_CFG, 'maker 2 bps')):
            rr = [hedge_rt_cost(e, bps) / e['booked'] for e in C if e['booked'] > 0]
            print(f'     same at {nm} (no maker fills exist in the paper broker; bound only): median {q50(rr):.1f}x, min {min(rr):.1f}x')
    print('     by hours to close:  ' + '; '.join(f'{b}: n {sum(1 for e in C if hb(e["tl"] / 3600) == b)} medN ${q50([e["N"] for e in C if hb(e["tl"] / 3600) == b]):.0f} RT12 {100 * q50([hedge_rt_cost(e) for e in C if hb(e["tl"] / 3600) == b]):.1f}c'
                                        for b in HBS if any(hb(e['tl'] / 3600) == b for e in C)))
    print('     by series:          ' + '; '.join(f'{s}: n {sum(1 for e in C if e["ser"] == s)} medN ${q50([e["N"] for e in C if e["ser"] == s]):.0f}' for s in PARAMS['series'] if any(e['ser'] == s for e in C)))

print('\nCapacity (cash-collateralised perps, no leverage: |q| x entry price locked in free cash; RISK.md "Perps"; stress cap per market 0.5% x pod capital / idio, per group 1.5% x capital / (shock+idio)):')
medN = q50([e['N'] for e in CAND['NULL'] if 1.5 <= e['tl'] / 3600 <= 6])
print(f'  median hedge notional per lot, 1.5-6 h to close, mid-zone: ${medN:.0f} (Kalshi premium per lot about $0.50)')
for slot in (1250, 2500, 5000, 10000):
    print(f'  slot ${slot}: at most {slot / medN:5.1f} hedged lots by cash alone; unhedged survivable size (OVERREACT-821, 3-6 h q01 183 lots per $1000) = {183 * slot / 1000:5.0f} lots; hedged lots are {100 * slot / medN / (183 * slot / 1000):.1f}% of that')
for nm, cap, shock in (('gold/PRECIOUS (shock .07 + idio .03)', 1500.0, 0.10), ('WTI/Brent CRUDE (.12 + .03)', 1500.0, 0.15)):
    print(f'  pod ($100k) {nm}: group-stress cap -> max perp notional ${cap / shock:,.0f} -> {cap / shock / medN:.0f} hedged lots; per-market cap 0.5% x 100k / idio .03 = ${500 / 0.03:,.0f} -> {500 / 0.03 / medN:.0f} lots')
if ARITH_ONLY:
    print('\n[--arith: stopping before any outcome is computed]'); sys.exit(0)

# ================================================================ PART 2: replay with outcomes (exit prices first read below)
import bisect
print('\n=== PART 2  Replay: unhedged vs delta-hedged, frame resolution (outcomes) ===')
TS = [s['ts'] for s in SN]
FUND_UTC_H = (5, 13, 21)          # US Eastern 0/8/16 in December (EST = UTC-5)
def fund_rate(q):
    bid, ask, ref = q.get('bid'), q.get('ask'), q.get('ref')
    if not (bid and ask and ref): return 0.0
    prem = ((bid + ask) / 2 - ref) / ref
    return 0.0 if abs(prem) <= 0.0001 else max(-0.02, min(0.02, prem))
def funding_between(perp, qty, t0, t1):
    """dollars PAID by a signed position qty (contracts) over funding instants in (t0, t1], paper-broker rule (frame quote at the first frame >= instant)."""
    tot = 0.0; d0 = int(t0 // 86400) - 1
    for d in range(d0, int(t1 // 86400) + 2):
        for h in FUND_UTC_H:
            u = d * 86400 + h * 3600
            if t0 < u <= t1:
                k = bisect.bisect_left(TS, u)
                if k >= len(TS): continue
                q = PQ[k].get(perp)
                if not q: continue
                px = q.get('mark') or q.get('ref') or q.get('last')
                tot += qty * px * fund_rate(q)
    return tot

def side_bid(m, side): return m['yb'] if side == 'Y' else 1 - m['ya']
def side_mid(m): return (m['yb'] + m['ya']) / 2

def resolve(e, rule):
    """Fill in the exit. rule: ('bot',) or ('hold', H). Sets e['j'], e['why'] or e['cens']."""
    fm = RUNG[(e['ev'], e['K'])]; i = e['i']; sg = e['sg']
    if rule[0] == 'hold':
        j = i + rule[1]; m = fm.get(j)
        if m is None: e['cens'] = 'gap/close'; return
        e['j'], e['why'] = j, 'hold'
    else:
        ip, pre, jm = e['pv']; epx = e['ask']; found = None
        for k in range(1, PARAMS['horizon'] + 1):
            j = i + k; m = fm.get(j)
            if m is None: e['cens'] = 'gap/close'; return
            t = TS[j]; why = None
            if (side_mid(m) - jm) * sg >= abs(jm - pre) * PARAMS['revert_frac']: why = 'reverted'
            elif k >= PARAMS['horizon']: why = 'horizon'
            elif m['close'] - t < 900.0: why = 'near close'
            elif side_bid(m, e['side']) < epx - PARAMS['stop'] - 0.02: why = 'stop'
            if why: found = (j, why); break
        e['j'], e['why'] = found
    j = e['j']; m = fm[j]; q = PQ[j].get(e['perp'])
    if not q or not q.get('open') or not q.get('bid') or not q.get('ask'): e['cens'] = 'perp closed at exit'; e.pop('j'); return
    bx = side_bid(m, e['side']); e['bid_out'] = bx; e['fee_out'] = fee_pl(min(max(bx, 0.01), 0.99))
    e['tx'] = TS[j]; e['pbid_x'], e['pask_x'] = q['bid'], q['ask']
    e['Ugross'] = bx - e['ask']; e['Unet'] = e['Ugross'] - e['fee_in'] - e['fee_out']

def hedge(e, f, tag):
    """perp leg for model delta f: returns (price pnl crossed, fee at 12 bps, funding paid, notional in, notional out, mid-to-mid pnl)."""
    x = f / e['cs']; sg = e['sg']
    if sg > 0: px_in, px_out = e['pbid'], e['pask_x']; pnl = x * (px_in - px_out); qty = -x      # short perp against a long-YES lot
    else: px_in, px_out = e['pask'], e['pbid_x']; pnl = x * (px_out - px_in); qty = x           # long perp against a long-NO lot
    notional = x * (px_in + px_out)
    mid = -sg * x * ((e['pbid_x'] + e['pask_x']) / 2 - (e['pbid'] + e['pask']) / 2)
    return pnl, notional, funding_between(e['perp'], qty, e['ts'], e['tx']), mid

def finish(e):
    if 'Ugross' not in e: return
    e['hp'], e['hnot'], e['hfund'], e['hmid'] = hedge(e, e['f'], 'N')
    e['hgross'] = e['Ugross'] + e['hp']
    for bps, nm in ((12.0, '12'), (PERP_MAKER_BPS_DOC, '5'), (PERP_MAKER_BPS_CFG, '2')):
        e['hnet' + nm] = e['Unet'] + e['hp'] - bps / 1e4 * e['hnot'] - e['hfund']
    if e['fL']:
        e['hpL'], e['hnotL'], e['hfundL'], e['hmidL'] = hedge(e, e['fL'], 'L'); e['hgrossL'] = e['Ugross'] + e['hpL']

def run_cell(name, cands, rule, limit):
    C = [dict(e) for e in cands]
    for e in C: resolve(e, rule)
    if limit:                                       # one open fade per rung, at most max_open open, chronological; censored fades hold their slot to close
        acc, open_ = [], []
        for e in C:
            open_ = [(x_ts, k) for (x_ts, k) in open_ if x_ts > e['ts']]
            key = (e['ev'], e['K'])
            if any(k == key for _, k in open_) or len(open_) >= PARAMS['max_open']: e['skip'] = True; continue
            open_.append((e.get('tx', e['close']), key)); acc.append(e)
        C = acc
    cens = collections.Counter(e['cens'] for e in C if 'cens' in e)
    D = [e for e in C if 'Ugross' in e]
    for e in D: finish(e)
    return C, D, cens

def mean(a): return sum(a) / len(a) if a else float('nan')
def var(a):
    if len(a) < 2: return float('nan')
    m = mean(a); return sum((x - m) ** 2 for x in a) / (len(a) - 1)
def sd(a): return math.sqrt(var(a)) if len(a) > 1 else float('nan')
def boot(D, stat, key, B=4000, seed=828):
    cl = collections.defaultdict(list)
    for e in D: cl[key(e)].append(e)
    ks = list(cl); rnd = random.Random(seed); out = []
    for _ in range(B):
        pool = []
        for k in (rnd.choice(ks) for _ in ks): pool += cl[k]
        v = stat(pool)
        if v == v: out.append(v)
    out.sort()
    return (out[int(0.05 * len(out))], out[int(0.95 * len(out)) - 1]) if len(out) > 20 else (float('nan'), float('nan')), len(ks)
def ek(e): return e['ev']
def dk(e): return day(e['ts'])
def c(x): return f'{100 * x:+.2f}c'
def vr(P, g='hgross'): return var([e[g] for e in P]) / var([e['Ugross'] for e in P]) if len(P) > 2 and var([e['Ugross'] for e in P]) > 0 else float('nan')

RES = {}
for nm in ('T0', 'T1'):
    RES[nm] = run_cell(nm, CAND[nm], ('bot',), True)
RES['N1'] = run_cell('N1', CAND['NULL'], ('hold', 2), False)
RES['N3'] = run_cell('N3', CAND['NULL'], ('hold', 6), False)

for nm in ('T0', 'T1', 'N1', 'N3'):
    C, D, cens = RES[nm]
    print(f'\n--- {nm}: candidates {len(CAND["T0" if nm == "T0" else "T1" if nm == "T1" else "NULL"])}, entered {len(C)}, with an observed exit {len(D)}, censored {dict(cens)}; events {len({e["ev"] for e in D})}, UTC days {len({day(e["ts"]) for e in D})}')
    if len(D) < 3: print('   too few'); continue
    for lab, g in (('U_gross (bid_exit - ask)', 'Ugross'), ('U_net  (- Kalshi fees both ways)', 'Unet'), ('H_gross (+ perp P&L, spread crossed, no fees)', 'hgross'),
                   ('H_net  perp taker 12 bps + funding', 'hnet12'), ('H_net  perp 5 bps (bound, not fillable)', 'hnet5'), ('H_net  perp 2 bps (bound, not fillable)', 'hnet2')):
        a = [e[g] for e in D]
        (lo, hi), ncl = boot(D, lambda P, g=g: mean([e[g] for e in P]), ek)
        (dlo, dhi), ndl = boot(D, lambda P, g=g: mean([e[g] for e in P]), dk)
        print(f'   {lab:48s} mean {c(mean(a)):>9s}  sd {100 * sd(a):6.2f}c  90% CI event-cluster [{c(lo)}, {c(hi)}] (k={ncl}), day-cluster [{c(dlo)}, {c(dhi)}] (k={ndl})')
    hf = [e['hp'] for e in D]; fe = [12e-4 * e['hnot'] for e in D]; fu = [e['hfund'] for e in D]
    spr = [e['hp'] - e['hmid'] for e in D]
    print(f'   hedge leg per lot: mid-to-mid P&L {c(mean([e["hmid"] for e in D]))}, spread crossing {c(mean(spr))}, taker fees {c(-mean(fe))}, funding {c(-mean(fu))}; median notional in+out ${q50([e["hnot"] for e in D]):.0f}; Kalshi fees both ways {c(-mean([e["fee_in"] + e["fee_out"] for e in D]))}')
    V = vr(D); (vlo, vhi), ncl = boot(D, vr, ek); (dvlo, dvhi), ndl = boot(D, vr, dk)
    print(f'   variance ratio Var(H_gross)/Var(U_gross) = {V:.3f}  90% CI event-cluster [{vlo:.3f}, {vhi:.3f}] (k={ncl}), day-cluster [{dvlo:.3f}, {dvhi:.3f}] (k={ndl})')
    VL = [e for e in D if e.get('fL')]
    if len(VL) > 5:
        print(f'   ladder-implied delta (matched n={len(VL)}): VR model-delta {vr(VL):.3f} vs ladder-delta {vr(VL, "hgrossL"):.3f}; hedge notional model median ${q50([e["hnot"] for e in VL]):.0f} vs ladder ${q50([e["hnotL"] for e in VL]):.0f}')
    # best static linear hedge in-sample (oracle): U_gross on the mid-to-mid hedge P&L (model delta) -> slope and R^2
    xs = [e['hmid'] for e in D]; ys = [e['Ugross'] for e in D]; vx = var(xs)
    if vx > 0:
        mx, my = mean(xs), mean(ys); b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1) / vx   # hmid is NEGATIVE of the unhedged exposure
        r2 = (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (len(xs) - 1)) ** 2 / (vx * var(ys))
        print(f'   oracle regression of U_gross on the hedge mid P&L: slope {b:+.3f} (-1.0 would be a perfect model delta), in-sample R^2 {r2:.3f}')
    print('   hedge fraction h (static, gross, no fees): ' + ', '.join(f'h={h}: Var ratio {var([e["Ugross"] + h * e["hp"] for e in D]) / var([e["Ugross"] for e in D]):.3f} / perp fees+spread {100 * h * mean([12e-4 * e["hnot"] - (e["hp"] - e["hmid"]) for e in D]):.2f}c' for h in (0.25, 0.5, 0.75, 1.0)))

# by hours / series for N1 (variance question)
print('\n--- N1 (1 h hold, no trigger) variance ratio by time to close and by series (n, VR, mean U_net, mean H_net12):')
D = RES['N1'][1]
for b in HBS:
    P = [e for e in D if hb(e['tl'] / 3600) == b]
    if len(P) > 5: print(f'   {b:7s} n {len(P):4d} ev {len({e["ev"] for e in P}):2d}  VR {vr(P):.3f}  sd U {100 * sd([e["Ugross"] for e in P]):.2f}c  sd H {100 * sd([e["hgross"] for e in P]):.2f}c  U_net {c(mean([e["Unet"] for e in P]))}  H_net12 {c(mean([e["hnet12"] for e in P]))}')
for s_ in PARAMS['series']:
    P = [e for e in D if e['ser'] == s_]
    if len(P) > 5: print(f'   {s_:8s} n {len(P):4d} ev {len({e["ev"] for e in P}):2d}  VR {vr(P):.3f}  sd U {100 * sd([e["Ugross"] for e in P]):.2f}c  sd H {100 * sd([e["hgross"] for e in P]):.2f}c')
for dd in sorted({day(e['ts']) for e in D}):
    P = [e for e in D if day(e['ts']) == dd]
    if len(P) > 5: print(f'   day {dd}  n {len(P):4d}  VR {vr(P):.3f}')

# trade list for the exact trigger (small n: print everything)
print('\n--- T0 trades (exact 802 trigger, all observed exits):')
for e in RES['T0'][1]:
    print(f"   {iso(e['ts'])} {e['ser']:8s} K{e['K']:g} {e['side']} ask {e['ask']:.2f} booked {100 * e['booked']:+.1f}c excess {e['excess']:+.3f} tl {e['tl'] / 3600:4.1f}h N ${e['N']:.0f} exit {e['why']:8s} bid {e['bid_out']:.2f} U_gross {c(e['Ugross'])} perp {c(e['hp'])} H_gross {c(e['hgross'])} H_net12 {c(e['hnet12'])}")

# ---------------------------------------------------------------- verdict against the pre-registered bars
print('\n=== VERDICT vs pre-registered bars ===')
for nm in ('T0', 'T1'):
    Cn = CAND[nm]; ratios = [hedge_rt_cost(e) / e['booked'] for e in Cn if e['booked'] > 0]
    ok = q50(ratios) <= 0.5 and sum(1 for r in ratios if r <= 0.5) / len(ratios) >= 0.5
    print(f'Bar A ({nm}): median RT12/booked {q50(ratios):.2f}x, share <= 0.5x {sum(1 for r in ratios if r <= 0.5) / len(ratios):.1%} -> {"PASS" if ok else "FAIL"}')
D = RES['N1'][1]; V = vr(D); (vlo, vhi), _ = boot(D, vr, ek)
print(f'Bar B (N1): VR {V:.3f}, 90% event-cluster upper {vhi:.3f} -> {"PASS" if V <= 0.5 and vhi <= 0.7 else "FAIL"}')
for nm in ('T0', 'T1'):
    D = RES[nm][1]
    if len(D) < 3: print(f'Bar C ({nm}): n {len(D)}'); continue
    (lo, hi), ncl = boot(D, lambda P: mean([e['hnet12'] for e in P]), ek)
    ok = mean([e['hnet12'] for e in D]) > 0 and lo > 0 and len(D) >= 30 and ncl >= 6 and mean([e['hnet12'] for e in D]) > mean([e['Unet'] for e in D])
    print(f'Bar C ({nm}): n {len(D)}, clusters {ncl}, H_net12 mean {c(mean([e["hnet12"] for e in D]))}, 90% lower {c(lo)}, U_net mean {c(mean([e["Unet"] for e in D]))} -> {"PASS" if ok else "FAIL"}')
    s_ = sd([e['hgross'] for e in D]); s_u = sd([e['Ugross'] for e in D]); neff = ncl
    print(f'   power ({nm}): sd of per-lot P&L unhedged {100 * s_u:.1f}c hedged {100 * s_:.1f}c; minimum detectable mean (2.92 sd/sqrt(n)): unhedged {100 * 2.92 * s_u / math.sqrt(len(D)):.1f}c, hedged {100 * 2.92 * s_ / math.sqrt(len(D)):.1f}c with n={len(D)} (iid); with {neff} clusters as the effective n: unhedged {100 * 2.92 * s_u / math.sqrt(neff):.1f}c, hedged {100 * 2.92 * s_ / math.sqrt(neff):.1f}c')

# ================================================================ PART 3: diagnostics (NOT pre-registered; labelled exploratory, no claim rests on them)
print('\n=== PART 3  Decomposition of the unhedged trigger P&L (exploratory, after seeing Part 2) ===')
for nm in ('T0', 'T1'):
    D = RES[nm][1]
    if len(D) < 3: continue
    eps = {(e['ser'], e['i']) for e in D}
    ug, hm = mean([e['Ugross'] for e in D]), mean([e['hmid'] for e in D])
    print(f'--- {nm}: n {len(D)} trades, {len(eps)} distinct (series, frame) episodes, {len({e["ev"] for e in D})} ladder events')
    print(f'   unhedged gross {c(ug)}; of which the underlying move after entry (-hedge mid P&L) = {c(-hm)} ({100 * -hm / ug:.0f}%), remainder (ladder mid moving against the perp) {c(ug + hm)}')
    # underlying move into and after entry, in bps, signed so that + = in the direction of the ladder's jump
    into, after = [], []
    for e in D:
        ip = e['pv'][0]; qp = PQ[ip].get(e['perp']); q_i = PQ[e['i']].get(e['perp']); q_x = PQ[e['j']].get(e['perp'])
        sgn = 1 if e['jump'] > 0 else -1
        into.append(sgn * (und(q_i) / und(qp) - 1) * 1e4); after.append(sgn * ((q_x['bid'] + q_x['ask']) / (q_i['bid'] + q_i['ask']) - 1) * 1e4)
    print(f'   perp move INTO the entry frame in the ladder-jump direction: mean {mean(into):+.1f} bps; AFTER entry in the jump direction: mean {mean(after):+.1f} bps (negative = the perp itself reverses)')
    (lo, hi), k = boot(D, lambda P: mean([(1 if e['jump'] > 0 else -1) * ((PQ[e['j']][e['perp']]['bid'] + PQ[e['j']][e['perp']]['ask']) / (PQ[e['i']][e['perp']]['bid'] + PQ[e['i']][e['perp']]['ask']) - 1) * 1e4 for e in P]), ek)
    print(f'   after-entry perp move, 90% event-cluster CI [{lo:+.1f}, {hi:+.1f}] bps (k={k}); the perp round-trip taker fee is 24 bps, so this is {abs(mean(after)) / 24:.2f} of it')
    # episode-level view: average within (series, frame), then across episodes
    byep = collections.defaultdict(list)
    for e in D: byep[(e['ser'], e['i'])].append(e)
    em = [mean([x['Ugross'] for x in v]) for v in byep.values()]; eh = [mean([x['hgross'] for x in v]) for v in byep.values()]
    print(f'   episode means: U_gross {c(mean(em))} (sd {100 * sd(em):.1f}c, n {len(em)}), H_gross {c(mean(eh))} (sd {100 * sd(eh):.1f}c); positive U episodes {sum(1 for x in em if x > 0)}/{len(em)}, positive H episodes {sum(1 for x in eh if x > 0)}/{len(eh)}')
    ex = [e for e in D if not (e['ser'] == 'KXGOLDD' and e['tl'] < 3600)]
    print(f'   leaving out the sub-1h gold trade (the P8-03-type entry): n {len(ex)}, U_net {c(mean([e["Unet"] for e in ex]))}, H_gross {c(mean([e["hgross"] for e in ex]))}, H_net12 {c(mean([e["hnet12"] for e in ex]))}')
    print(f'   exits: {dict(collections.Counter(e["why"] for e in D))}; entries dropped for censoring {sum(RES[nm][2].values())} (rung gap or close before an exit frame: unobserved outcomes, could be losers)')
print('Recording artefact check: the ladder book and the perp quote in one snapshot are fetched separately (no per-market timestamps in data/snaps); a perp read that is stale or early by seconds in an 0.1-1% move produces exactly this kind of next-frame "catch-up". It cannot be separated here.')
