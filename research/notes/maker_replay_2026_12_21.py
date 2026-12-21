#!/usr/bin/env python3
"""Maker replay for MAKER-804 (research only; reads data/ , never writes it, no network).
Run from the repo root:  python3 research/notes/maker_replay_2026_12_21.py > out.txt
Replays post-only quotes through the broker's own print rules (engine/broker.py process_resting / _hits /
_queue_ahead, maker_print_fraction 0.5, queue ahead, per-tick floor of partial fills) on the recorder's
49 steps (2026-12-19 23:36Z .. 2026-12-21 00:01Z) and reports markouts for flat vs moving underlying."""
import json, gzip, glob, math, bisect, random, datetime, sys, os
from collections import defaultdict
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
sys.path.insert(0, R)
from engine.sdk import prob_above, realized_vol
YEAR_S = 365 * 86400.0
def hm(x): return datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime('%m-%d %H:%M:%S')
def c(x): return None if x is None else round(100 * x, 2)

# ---------------------------------------------------------------- load
steps = []
for dd in ('19', '20', '21'):
    for l in gzip.open(R + f'data/episodes/2026-12-{dd}/steps.jsonl.gz', 'rt'): steps.append(json.loads(l))
steps.sort(key=lambda s: s['ts'])
snaps = sorted((json.load(gzip.open(f)) for f in glob.glob(R + 'data/snaps/*/*.json.gz')), key=lambda s: s['ts'])
ticks = [json.loads(l) for l in open(R + 'data/ticks.jsonl')]
TAPE = json.load(open(R + 'data/meta/perp_tape.json'))
BARS = json.load(open(R + 'data/meta/perp_bars.json'))
CANDLES = json.load(open(R + 'data/cache/perp_candles.json'))['candles']
SERIES_FEES = json.load(open(R + 'data/cache/kalshi_series.json'))
N = len(snaps); ST = [s['ts'] for s in snaps]
assert N == len(steps) and all(abs(a - b['ts']) < 1e-6 for a, b in zip(ST, steps))
allp = {}
for s in steps:
    for p in s['trades']: allp.setdefault((p['t'], p['ts'], p['yp'], p['n'], p['side']), p)
P = sorted(allp.values(), key=lambda p: p['ts'])
PRINTS = defaultdict(list)
for p in P: PRINTS[p['t']].append(p)
BINS = [(t['ts'], t['ts'] + t.get('ms', 0) / 1000.0) for t in ticks]
SER = ['KXGOLDD', 'KXGOLDW', 'KXWTI', 'KXBRENTD', 'KXSILVERD', 'KXAAAGASD', 'KXAAAGASW', 'KXDIESELD', 'KXDIESELW']
PERP = {'KXGOLDD': 'P:KXGOLDPERP', 'KXGOLDW': 'P:KXGOLDPERP', 'KXWTI': 'P:KXWTIFUTURE', 'KXBRENTD': 'P:KXBRENTFUTURE', 'KXSILVERD': 'P:KXSILVERPERP'}
CS = {'KXGOLDPERP': 0.001, 'KXSILVERPERP': 0.1, 'KXWTIFUTURE': 0.01, 'KXBRENTFUTURE': 0.01}
MK = [{m['id'][2:]: m for m in s['markets'] if m['series'] in SER} for s in snaps]
BK = [s['books'] for s in steps]
def Sperp(k, ser):
    q = snaps[k]['perps'].get(PERP.get(ser)) if PERP.get(ser) else None
    return q['ref'] / q['cs'] if q and q.get('ref') else None
def perp_open(k, ser):
    q = snaps[k]['perps'].get(PERP.get(ser)) if PERP.get(ser) else None
    return bool(q and q.get('open'))
TT = {t: ([r[0] for r in rows], [r[4] for r in rows]) for t, rows in TAPE.items() if not t.startswith('_')}
def S_tape(ser, ts):
    tk = PERP[ser][2:]; xs, ys = TT[tk]; i = max(bisect.bisect_right(xs, ts) - 1, 0); return ys[i] / CS[tk]
def twosided(m): return m.get('yb') is not None and m.get('ya') is not None and m['ya'] > m['yb']
def mid(m): return (m['yb'] + m['ya']) / 2
def tyears(k, m): return max(m['close'] - ST[k], 60.0) / YEAR_S

# ---------------------------------------------------------------- broker print rules (engine/broker.py)
def hits(tok, L, pr):
    px = pr['yp'] if tok == 'Y' else round(1 - pr['yp'], 6)
    if pr['side'] != ('no' if tok == 'Y' else 'yes') or px > L + 1e-9: return False, False
    return True, abs(px - L) < 1e-6
def simulate_buy(tok, L, qty, q_ahead, prints, t0, t1):
    out, o_ts, q, rem = [], t0, q_ahead, qty
    for tts, cut in BINS:                               # one process_resting call per engine tick
        if tts <= t0 or tts >= t1 + 1: continue
        pr = [p for p in prints if p['ts'] > o_ts and p['ts'] <= cut]
        if not pr: continue
        got = 0.0
        for p in pr:
            h, at = hits(tok, L, p)
            if not h: continue
            avail = 0.5 * p['n']
            if at:
                if q >= avail: q -= avail; continue
                avail -= q; q = 0.0
            got += min(avail, max(0.0, rem - got))
        take = math.floor(min(rem, got) + 1e-9)
        if take >= 1: out.append((tts, take, max(p['ts'] for p in pr))); rem -= take
        o_ts = max(p['ts'] for p in pr)
        if rem < 1: break
    return out
def queue_ahead(k, tid, tok, L):                        # engine/broker.py _queue_ahead
    b = BK[k].get(tid); m = MK[k][tid]
    if b: lv = b['yes'] if tok == 'Y' else b['no']
    else:
        px, sz = (m.get('yb'), m.get('ybs')) if tok == 'Y' else (m.get('nb'), m.get('nbs'))
        lv = [[px, sz]] if px else []
    best = lv[0][0] if lv else None
    for p, s in lv:
        if p is not None and abs(p - L) < 1e-6: return float(s or 0.0)
    if best is not None and L > best + 1e-9: return 0.0
    return float(lv[-1][1] or 0.0) if lv else 0.0

# ---------------------------------------------------------------- ladder fit (own sigma, leave-one-out)
def pabove(cen, K, t, s):
    sd = s * math.sqrt(t); return norm.cdf((np.log(cen / np.asarray(K, float)) - 0.5 * sd * sd) / sd)
def fit(Ks, mids, t, c0):
    Ks = np.asarray(Ks, float); mids = np.asarray(mids, float); best = None
    for s0 in (0.1, 0.2, 0.4):
        r = least_squares(lambda x: pabove(math.exp(x[0]), Ks, t, math.exp(x[1])) - mids, [math.log(c0), math.log(s0)], method='lm')
        if best is None or r.cost < best.cost: best = r
    return math.exp(best.x[0]), math.exp(best.x[1]), best.cost
def anchors(k, tids):
    return [t for t in tids if 0.03 <= mid(MK[k][t]) <= 0.97 and MK[k][t]['ya'] - MK[k][t]['yb'] <= 0.0501]
FAIR, FULL = {}, {}
for k in range(N):
    ev = defaultdict(list)
    for tid, m in MK[k].items():
        if twosided(m) and (m.get('strike') or {}).get('type') == 'greater' and m['strike'].get('floor') is not None: ev[m['event']].append(tid)
    for e, tids in ev.items():
        ser = MK[k][tids[0]]['series']
        if ser not in ('KXGOLDD', 'KXGOLDW', 'KXWTI', 'KXBRENTD', 'KXSILVERD'): continue
        an = anchors(k, tids)
        if len(an) < 6: continue
        t = tyears(k, MK[k][an[0]]); S = Sperp(k, ser)
        Ks = [MK[k][a]['strike']['floor'] for a in an]; md = [mid(MK[k][a]) for a in an]
        cc, ss, cost = fit(Ks, md, t, S or float(np.median(Ks)))
        FULL[(k, e)] = (cc, ss, (2 * cost / len(an)) ** .5, len(an), S)
        order = np.argsort(Ks); rank = {an[i]: r for r, i in enumerate(order)}
        for j, tid in enumerate(an):
            idx = [i for i in range(len(an)) if i != j]
            cj, sj, _ = fit([Ks[i] for i in idx], [md[i] for i in idx], t, cc)
            pos = 'bottom' if rank[tid] == 0 else ('top' if rank[tid] == len(an) - 1 else 'interior')
            FAIR[(k, tid)] = dict(F_loo=float(pabove(cj, MK[k][tid]['strike']['floor'], t, sj)), sig=sj, pos=pos, mid=mid(MK[k][tid]), t=t, F_perp=None)
def beta(k, e):                                          # ladder-centre minus perp basis from the 4 OLDER steps only
    d = [FULL[(k - m, e)][0] - FULL[(k - m, e)][4] for m in range(1, 5) if (k - m, e) in FULL and FULL[(k - m, e)][4]]
    return float(np.median(d)) if len(d) >= 2 else None
for (k, tid), d in FAIR.items():
    m = MK[k][tid]; S = Sperp(k, m['series']); b = beta(k, m['event'])
    if S and b is not None and perp_open(k, m['series']):
        d['F_perp'] = float(pabove(S + b, m['strike']['floor'], d['t'], d['sig']))
def regime(k, m):
    if m['series'] not in PERP: return 'noperp'
    S0, S1 = Sperp(k, m['series']), Sperp(k + 1, m['series'])
    if not (S0 and S1): return 'flat'
    f = FULL.get((k, m['event'])); sig = f[1] if f else 0.2
    d = 0.3989 * abs(math.log(S1 / S0)) / (sig * math.sqrt(tyears(k, m)))   # ATM-rung price move implied by the perp move
    return 'moving' if (d >= 0.02 and perp_open(k, m['series']) and perp_open(k + 1, m['series'])) else 'flat'
def tmid(m, tok): y = (m['yb'] + m['ya']) / 2; return y if tok == 'Y' else 1 - y
def tbid(m, tok): return m.get('yb') if tok == 'Y' else m.get('nb')

def run(variant, series=SER, qty=200, fairsrc='perp', wings=False):
    rows = []; nq = defaultdict(int)
    for k in range(N - 1):
        t0, t1 = ST[k], ST[k + 1]
        for tid, m in MK[k].items():
            if m['series'] not in series or not twosided(m) or m['close'] <= t1: continue
            sp = m['ya'] - m['yb']; md = mid(m)
            if wings:
                if not (0.02 <= md <= 0.10 or 0.90 <= md <= 0.98): continue
            elif not (0.05 <= md <= 0.95): continue
            tick = m.get('tick') or 0.01; f = FAIR.get((k, tid)); toks = []
            if variant.startswith('naive'):
                if variant == 'naive_inside' and sp < 0.0199: continue
                toks = ['Y', 'N']
            else:
                F = f[('F_perp' if fairsrc == 'perp' else 'F_loo')] if f else None
                if F is None: continue
                if F - md > sp / 2: toks.append('Y')       # half the spread (+ maker fee = 0 on these series)
                if md - F > sp / 2: toks.append('N')
            for tok in toks:
                bb = m['yb'] if tok == 'Y' else m['nb']; ab = m['ya'] if tok == 'Y' else m['na']
                if bb is None or ab is None: continue
                L = round(bb + tick, 6) if (variant in ('naive_inside', 'fair_improve') and sp >= 2 * tick - 1e-9) else round(bb, 6)
                if L >= ab - 1e-9: continue
                reg = regime(k, m); nq[(m['series'], reg)] += 1
                for tts, take, lp in simulate_buy(tok, L, qty, queue_ahead(k, tid, tok, L), PRINTS.get(tid, []), t0, t1):
                    def mo(j):
                        mj = MK[k + j].get(tid) if k + j < N else None
                        if mj is None or not twosided(mj): return None, None
                        return tmid(mj, tok) - L, (tbid(mj, tok) - L if tbid(mj, tok) is not None else None)
                    m1, b1 = mo(1); m2, b2 = mo(2)
                    rows.append(dict(k=k, tid=tid, ser=m['series'], tok=tok, L=L, take=take, reg=reg, m1=m1, b1=b1, m2=m2, b2=b2, sp=sp, tts=tts, t0=t0))
    return rows, dict(nq)
def agg(L, h):
    v = [(r[h], r['take']) for r in L if r[h] is not None]; w = sum(t for _, t in v)
    return (round(100 * sum(a * t for a, t in v) / w, 2), int(w)) if w else (None, 0)
def table(rows, by=('ser', 'reg')):
    g = defaultdict(list)
    for r in rows: g[tuple(r[b] for b in by)].append(r)
    for key, rs in sorted(g.items(), key=lambda x: str(x[0])):
        print(f'  {str(key):38s} fills {len(rs):4d} contracts {sum(r["take"] for r in rs):6d} | +1step mid {agg(rs,"m1")} bid {agg(rs,"b1")} | +2steps mid {agg(rs,"m2")} bid {agg(rs,"b2")}')
def boot(L, h, B=2000, seed=1):
    random.seed(seed); cl = defaultdict(list)
    for r in L: cl[(r['k'], r['tid'])].append(r)
    keys = list(cl); out = []
    for _ in range(B):
        sm = w = 0
        for _ in keys:
            for r in cl[random.choice(keys)]:
                if r[h] is not None: sm += r[h] * r['take']; w += r['take']
        if w: out.append(100 * sm / w)
    return round(float(np.percentile(out, 2.5)), 2), round(float(np.percentile(out, 97.5)), 2), len(keys)

if __name__ == '__main__':
    print('# A. data'); print('steps', N, hm(ST[0]), '->', hm(ST[-1]), '| unique prints', len(P), '| engine ticks', len(ticks))
    print('fees: maker fee on every series below is zero:', {s: SERIES_FEES['v'].get(s) for s in SER + ['KXAAAGASM']})
    print('perp ref (underlying) per step, last 5:', [(hm(ST[k])[3:8], round(Sperp(k, 'KXGOLDD'), 1), round(Sperp(k, 'KXSILVERD'), 3), round(Sperp(k, 'KXWTI'), 2), round(Sperp(k, 'KXBRENTD'), 2)) for k in range(N - 5, N)])
    print('\n# B. replay fidelity: P8-01 ledger fills vs this replay (broker rules)')
    led = [json.loads(l) for l in open(R + 'data/fills/2026-12-20.jsonl')]
    led = [f for f in led if f['bot'] == 'P8-01' and f['inst'].endswith('T3648:Y')]
    sim = simulate_buy('Y', 0.59, 508, 0.91, PRINTS['KXGOLDD-26DEC2117-T3648'], 1797800221.3, 1797800221.3 + 4 * 1800)
    sim = [x for x in sim if x[0] <= 1797803921.5]
    print('ledger fills', [(hm(f['ts'])[6:], f['qty']) for f in led], sum(f['qty'] for f in led))
    print('replay fills', [(hm(x[0])[6:], x[1]) for x in sim], sum(x[1] for x in sim))
    s2 = simulate_buy('N', 0.58, 576, 0.0, PRINTS['KXGOLDD-26DEC2117-T3678'], ST[47], ST[47] + 4 * 1800)
    print('T3678:N ledger 15 @ 23:59:10 ; replay', [(hm(x[0])[6:], x[1]) for x in s2])

    print('\n# C. P8-01 inputs (bot formula re-computed from perp_bars exactly as strategies/p8_flow/p8_perp_ladder_maker.py)')
    bars = BARS['KXGOLDPERP']
    slow = {t['n']: t['ts'] for t in ticks if t.get('slow')}
    def bot_vol(ts, vp=0.16, cs=0.001, key='KXGOLDPERP'):
        bs = [(b[0], b[2] / cs) for b in BARS[key] if b[0] <= ts][-96:]; v = realized_vol(bs)
        vol = vp if v is None else 0.5 * vp + 0.5 * v; return max(0.5 * vp, min(2 * vp, vol)), v
    T = 'KXGOLDD-26DEC2117-T3648'
    for n in (43, 44, 45, 46, 47, 48, 49):
        k = n - 1; vb, rv = bot_vol(ST[k]); S = Sperp(k, 'KXGOLDD'); m = MK[k][T]; t = (m['close'] - ST[k]) / YEAR_S
        print(f'tick {n} {hm(ST[k])} S {S:.1f} T {t*YEAR_S/3600:.1f}h realised {rv:.4f} blend {vb:.4f} -> bot fair {prob_above(S, 3648, t, vb):.4f} | rung mid {mid(m):.3f} bid {m["yb"]} | ladder sigma {FULL[(k,"K:KXGOLDD-26DEC2117")][1]:.3f} LOO fair {FAIR[(k,T)]["F_loo"]:.3f}')
    stat = defaultdict(list); stat2 = defaultdict(list)
    for k in range(30, N):
        vb, _ = bot_vol(ST[k]); S = Sperp(k, 'KXGOLDD')
        for tid, m in MK[k].items():
            if m['series'] != 'KXGOLDD' or not twosided(m) or not (0.05 <= mid(m) <= 0.95): continue
            Fb = prob_above(S, m['strike']['floor'], (m['close'] - ST[k]) / YEAR_S, vb); z = S - m['strike']['floor']
            b = 'ITM>30' if z > 30 else ('ITM10-30' if z > 10 else ('ATM+-10' if z > -10 else ('OTM10-30' if z > -30 else 'OTM>30')))
            ph = 'weekend k30-45' if k <= 45 else 'post-reopen k46-48'
            stat[(ph, b)].append((Fb - mid(m)) * 100)
            if (k, tid) in FAIR: stat2[(ph, b)].append((FAIR[(k, tid)]['F_loo'] - mid(m)) * 100)
    print('bot fair minus rung mid (c) by moneyness; LOO ladder fair minus mid for comparison')
    for key in sorted(stat):
        v = np.array(stat[key]); w = np.array(stat2[key])
        print(f'  {key} n {len(v)} bot mean {v.mean():+.1f}c share|gap|>5c {np.mean(np.abs(v)>5):.2f} | LOO mean {w.mean():+.2f}c MAE {np.abs(w).mean():.2f}c')
    fl = sorted(led, key=lambda f: f['ts']); tot = defaultdict(float); w = 0
    for f in fl:
        k = bisect.bisect_left(ST, f['ts']); q = f['qty']; w += q
        for j, nm in ((0, 'm1'), (0, 'b1'), (1, 'm2'), (1, 'b2')):
            mm = MK[k + j][T]; tot[nm] += (mid(mm) if nm[0] == 'm' else mm['yb'] - 0) * q - 0.59 * q
    print(f'P8-01 K3648 YES 12 fills 227 contracts @0.59: contract-weighted markout at next recorded step: mid {100*tot["m1"]/w:+.2f}c bid {100*tot["b1"]/w:+.2f}c ; two steps: mid {100*tot["m2"]/w:+.2f}c bid {100*tot["b2"]/w:+.2f}c')
    print('mark-to-bid at', hm(ST[-1]), 'K3648 bid', MK[N-1][T]['yb'], '-> +$%.2f on 227 ; booked fair 0.6861 edge +9.61c ; LOO fair at tick 43: %.3f' % (227 * (MK[N-1][T]['yb'] - 0.59), FAIR[(42, T)]['F_loo']))
    f42, f48 = FULL[(42, 'K:KXGOLDD-26DEC2117')], FULL[(48, 'K:KXGOLDD-26DEC2117')]
    print('K3648 price: step42 fit %.3f ; step42 centre held, time decay only %.3f ; step48 centre with step42 sigma %.3f ; actual mid step48 %.3f' % (pabove(f42[0], 3648, tyears(42, MK[42][T]), f42[1]), pabove(f42[0], 3648, tyears(48, MK[48][T]), f42[1]), pabove(f48[0], 3648, tyears(48, MK[48][T]), f42[1]), mid(MK[48][T])))

    print('\n# D. held-out (leave-one-out) error of the self-consistent fair, c, by position')
    ag = defaultdict(list)
    for (k, tid), d in FAIR.items():
        ag[(MK[k][tid]['series'], d['pos'])].append(abs(d['F_loo'] - d['mid']))
    for key in sorted(ag): print(f'  {key} n {len(ag[key])} MAE {100*np.mean(ag[key]):.2f}c')
    print('ladder-implied centre minus perp ref ($) at steps 44..48:', [(k, round(FULL[(k, 'K:KXGOLDD-26DEC2117')][0] - Sperp(k, 'KXGOLDD'), 1)) for k in range(44, N)])
    print('anchors (two-sided rungs spread<=5c mid 3-97c) per event, AAA/diesel at last step:', {MK[N-1][t]['event']: len(anchors(N-1, [x for x in MK[N-1] if MK[N-1][x]['event'] == MK[N-1][t]['event'] and twosided(MK[N-1][x])])) for t in MK[N-1] if MK[N-1][t]['series'] in ('KXAAAGASD', 'KXAAAGASW', 'KXDIESELD', 'KXDIESELW')})

    print('\n# E. regimes (window k->k+1, ATM-rung move implied by the perp ref >= 2c = moving)')
    for k in range(44, N - 1):
        print(' ', k, hm(ST[k]), {s: (regime(k, next(m for m in MK[k].values() if m['series'] == s)) if any(m['series'] == s for m in MK[k].values()) else None) for s in ('KXGOLDD', 'KXSILVERD', 'KXWTI', 'KXBRENTD')})
    nflat = sum(1 for k in range(N - 1) if regime(k, next(m for m in MK[k].values() if m['series'] == 'KXGOLDD')) == 'flat')
    print('gold daily windows flat', nflat, 'moving', N - 1 - nflat)

    for variant, src in (('naive_inside', None), ('naive_join', None), ('fair_join', 'perp'), ('fair_join', 'loo'), ('fair_improve', 'loo')):
        rows, nq = run(variant, fairsrc=src or 'perp')
        print(f'\n# F. quote replay: {variant} {src or ""}  fills {len(rows)}  eligible quote-sides (series,regime) {nq}')
        table(rows)
    rw, nq = run('naive_join', wings=True); print('\n# G. wing quotes (mid 2-10c or 90-98c) join: fills', len(rw), 'quote-sides', sum(nq.values())); table(rw, by=('ser',))
    rw, nq = run('naive_inside', wings=True); print('   wing inside +1c: fills', len(rw)); table(rw, by=('ser',))

    print('\n# H. gold (daily+weekly) flat vs moving, join and gates')
    rj, _ = run('naive_join', series=['KXGOLDD', 'KXGOLDW']); ri, _ = run('naive_inside', series=['KXGOLDD', 'KXGOLDW'])
    for nm, rr in (('join', rj), ('inside', ri)):
        fl_ = [r for r in rr if r['reg'] == 'flat']; mv = [r for r in rr if r['reg'] == 'moving']
        print(f'  {nm}: flat contracts {sum(r["take"] for r in fl_)} m1 {agg(fl_,"m1")} CI{boot(fl_,"m1")} b1 {agg(fl_,"b1")} CI{boot(fl_,"b1")} | moving contracts {sum(r["take"] for r in mv)} fills {len(mv)} m1 {agg(mv,"m1")} b1 {agg(mv,"b1")}')
    def sgn(r): return 1 if r['tok'] == 'Y' else -1
    for nm, rr in (('join', rj), ('inside', ri)):
        X, Y, W = [], [], []
        for r in rr:
            if r['m1'] is None: continue
            x = sgn(r) * math.log(S_tape(r['ser'], r['tts'] - 120) / S_tape(r['ser'], r['t0'])) * 100
            X.append(x); Y.append(100 * r['m1']); W.append(r['take'])
        X, Y, W = map(np.array, (X, Y, W)); A = np.vstack([X, np.ones_like(X)]).T
        sl = np.linalg.lstsq(A * np.sqrt(W)[:, None], Y * np.sqrt(W), rcond=None)[0]
        print(f'  regression {nm}: markout(c) = {sl[1]:+.2f} + {sl[0]:.1f} x (signed perp move since post, %); n {len(X)} fills {int(W.sum())} contracts corr {np.corrcoef(X, Y)[0,1]:.2f}')
    for tau in (0.03, 0.05, 0.10):
        kept = [r for r in rj if sgn(r) * math.log(S_tape(r['ser'], r['tts'] - 120) / S_tape(r['ser'], r['t0'])) * 100 > -tau]
        av = [r for r in rj if r not in kept]
        print(f'  join, drop fills when the perp has moved {tau}% against the bid one tick earlier: kept {sum(r["take"] for r in kept)} contracts m1 {agg(kept,"m1")} b1 {agg(kept,"b1")} (flat {agg([r for r in kept if r["reg"]=="flat"],"m1")}, moving {agg([r for r in kept if r["reg"]=="moving"],"m1")}); avoided {sum(r["take"] for r in av)} m1 {agg(av,"m1")}')
    byt = defaultdict(int)
    for r in rj:
        if r['reg'] == 'flat': byt[r['tid'][-5:]] += r['take']
    tt = sum(byt.values()); print('  flat join fills concentration by rung', {k: round(v / tt, 2) for k, v in sorted(byt.items(), key=lambda x: -x[1])[:4]})
    for src in ('F_loo', 'F_perp'):
        bins = defaultdict(list)
        for r in rj:
            f = FAIR.get((r['k'], r['tid']))
            if r['reg'] != 'flat' or not f or f[src] is None: continue
            md = mid(MK[r['k']][r['tid']]); e = (f[src] - md) if r['tok'] == 'Y' else (md - f[src])
            bins['fair says token cheap >1c' if e > 0.01 else ('fair says rich <-1c' if e < -0.01 else 'within 1c')].append(r)
        print(f'  does {src} predict the markout? (gold flat join fills)', {b: (sum(r['take'] for r in L), agg(L, 'm1'), agg(L, 'b1')) for b, L in bins.items()})
    tot_ = elig = 0
    for k in range(N - 1):
        for tid, m in MK[k].items():
            if m['series'] in ('KXGOLDD', 'KXGOLDW') and twosided(m) and 0.05 <= mid(m) <= 0.95 and (k, tid) in FAIR:
                tot_ += 2; F = FAIR[(k, tid)]['F_loo']; hs = (m['ya'] - m['yb']) / 2
                elig += (F - mid(m) > hs) + (mid(m) - F > hs)
    print(f'  quote-sides with a LOO fair {tot_}; passing |F-mid| > half-spread (+0 fee): {elig} = {100*elig/tot_:.0f}%')

    print('\n# I. taker markout per print (taker perspective, mid-based, rung mid 5-95c), contract-weighted')
    trows = []
    for tid, pr in PRINTS.items():
        ser = tid.split('-')[0]
        if ser not in SER: continue
        for p in pr:
            k = bisect.bisect_left(ST, p['ts']) - 1
            if k < 0 or k + 1 >= N: continue
            m = MK[k].get(tid); m1 = MK[k + 1].get(tid); m2 = MK[k + 2].get(tid) if k + 2 < N else None
            if m is None or not twosided(m) or not (0.05 <= mid(m) <= 0.95): continue
            tok = 'Y' if p['side'] == 'yes' else 'N'; price = p['yp'] if tok == 'Y' else 1 - p['yp']
            trows.append((ser, regime(k, m), p['n'], (tmid(m1, tok) - price) if m1 and twosided(m1) else None, (tmid(m2, tok) - price) if m2 and twosided(m2) else None))
    g = defaultdict(list)
    for r in trows: g[(r[0], r[1])].append(r)
    for key, rs in sorted(g.items()):
        def a(i):
            v = [(r[i], r[2]) for r in rs if r[i] is not None]; w = sum(x for _, x in v)
            return (round(100 * sum(m * x for m, x in v) / w, 2), round(w)) if w else None
        print(f'  {key} prints {len(rs)} +1 {a(3)} +2 {a(4)}')
    print('\n# J. coverage of the tape (prints vs change in cumulative vol) and volume by window')
    for s in SER:
        first, last = {}, {}
        for k in range(N):
            for tid, m in MK[k].items():
                if m['series'] == s and m.get('vol') is not None:
                    first.setdefault(tid, m['vol']); last[tid] = m['vol']
        dv = sum(last[t] - first[t] for t in first); pc = sum(p['n'] for t, pr in PRINTS.items() if t.split('-')[0] == s and t in first for p in pr)
        print(f'  {s} vol delta {dv:.0f} prints {pc:.0f} coverage {100*pc/dv if dv>0 else 0:.0f}%')
    vols = [sum(max(0, MK[k + 1][t]['vol'] - m['vol']) for t, m in MK[k].items() if m['series'] == 'KXGOLDD' and t in MK[k + 1]) for k in range(N - 1)]
    print('  gold daily contracts per window: median flat window (k<=45)', round(float(np.median(vols[:46]))), '; windows 46, 47:', round(vols[46]), round(vols[47]))

    print('\n# K. weekday vs weekend vs reopen, perp_candles.json (hourly candles; ts labels the hour end)')
    for t in ('KXGOLDPERP', 'KXSILVERPERP', 'KXWTIFUTURE', 'KXBRENTFUTURE'):
        rows_ = CANDLES[t]; wk, we = [], []
        for a, b in zip(rows_, rows_[1:]):
            if b[0] - a[0] == 3600 and a[4] and b[4]:
                dt = datetime.datetime.fromtimestamp(b[0], datetime.timezone.utc); (wk if dt.weekday() < 5 else we).append(math.log(b[4] / a[4]))
        wk, we = np.array(wk), np.array(we)
        eq = 0.3989 * np.abs(wk) / (0.2 * math.sqrt(18 / 8760))
        print(f'  {t}: weekday hourly bars {len(wk)} mean|ret| {100*np.abs(wk).mean():.3f}% ann.vol {wk.std()*math.sqrt(8760):.3f} ; weekend bars {len(we)} mean|ret| {(100*np.abs(we).mean() if len(we) else float("nan")):.3f}% ; weekday ATM-rung move per hour (sigma .2, 18h left): mean {100*eq.mean():.1f}c, share>=2c {np.mean(eq>=0.02):.2f}')
    for r_ in CANDLES['KXGOLDPERP']:
        dt = datetime.datetime.fromtimestamp(r_[0], datetime.timezone.utc)
        if dt.weekday() == 0 and dt.hour == 0: print('  gold first hour after the Sunday 23:00Z reopen (candle labelled', dt.strftime('%m-%d %H:%M'), ') open->close %.3f%%' % (100 * math.log(r_[4] / r_[1])))
    print('\n# L. replay.py drop check: prints stamped after their own step ts:', sum(1 for s in steps for p in s['trades'] if p['ts'] > s['ts']), 'of', sum(len(s['trades']) for s in steps), 'recorded (incl. duplicates)')

    print('\n# M. extra checks quoted in MAKER-804')
    for nm, rr in (('join', rj),):
        for rg in ('flat', 'moving'):
            L_ = [r for r in rr if r['reg'] == rg]
            print(f'  gold daily+weekly {nm} {rg}: fill events {len(L_)} contracts {sum(r["take"] for r in L_)} m1 {agg(L_,"m1")} b1 {agg(L_,"b1")} m2 {agg(L_,"m2")} b2 {agg(L_,"b2")}')
    for src in ('perp', 'loo'):
        rf_, _ = run('fair_join', series=['KXGOLDD', 'KXGOLDW'], fairsrc=src)
        for rg in ('flat', 'moving'):
            L_ = [r for r in rf_ if r['reg'] == rg]
            print(f'  gold daily+weekly fair_join({src}) {rg}: fill events {len(L_)} contracts {sum(r["take"] for r in L_)} m1 {agg(L_,"m1")} b1 {agg(L_,"b1")}')
    spg = [m['ya'] - m['yb'] for k in range(N - 1) for m in MK[k].values() if m['series'] in ('KXGOLDD', 'KXGOLDW') and twosided(m) and 0.05 <= mid(m) <= 0.95]
    print(f'  gold daily+weekly rung-steps (mid 5-95c) {len(spg)}: median spread {100*np.median(spg):.1f}c mean {100*np.mean(spg):.2f}c share 1c wide {np.mean(np.array(spg)<0.0101):.2f}; contract-weighted spread of join fills {100*sum(r["sp"]*r["take"] for r in rj)/sum(r["take"] for r in rj):.2f}c')
    fl_ = [r for r in rj if r['reg'] == 'flat']; mv_ = [r for r in rj if r['reg'] == 'moving']
    print('  flat join $ at mid %.2f at bid %.2f over %.1f h ; moving join $ at mid %.2f at bid %.2f' % (sum(r['take'] * r['m1'] for r in fl_ if r['m1'] is not None), sum(r['take'] * r['b1'] for r in fl_ if r['b1'] is not None), (ST[46] - ST[0]) / 3600, sum(r['take'] * r['m1'] for r in mv_ if r['m1'] is not None), sum(r['take'] * r['b1'] for r in mv_ if r['b1'] is not None)))
    for r in mv_: print('   moving fill', hm(r['tts']), r['tid'][-5:], r['tok'], 'L', r['L'], 'take', r['take'], 'm1 %.1fc' % (100 * r['m1']))
    wq = defaultdict(list)
    for k in range(N - 1):
        for tid, m in MK[k].items():
            if m['series'] in ('KXGOLDD', 'KXGOLDW', 'KXSILVERD', 'KXWTI', 'KXBRENTD') and twosided(m) and (0.02 <= mid(m) <= 0.10 or 0.90 <= mid(m) <= 0.98):
                for tok, bb in (('Y', m['yb']), ('N', m['nb'])): wq[m['series']].append(queue_ahead(k, tid, tok, bb))
    print('  wing join queue ahead (lots) per series:', {s_: (len(v), float(np.median(v)), round(float(np.mean(np.array(v) >= 100)), 2)) for s_, v in wq.items()})
    print('  gold daily rungs two-sided in snap vs with a depth book in the episode step:', {k: (sum(1 for t, m in MK[k].items() if m['series'] == 'KXGOLDD' and twosided(m)), sum(1 for t, m in MK[k].items() if m['series'] == 'KXGOLDD' and twosided(m) and t in BK[k])) for k in (42, 46, 47, 48)})
    m_ = MK[46][T]; print('  K3648 at step 46 summary', m_['yb'], m_['ya'], m_.get('ybs'), '| depth', BK[46][T] if T in BK[46] else None)
    bar = BARS['KXWTIFUTURE']; bs = [(b[0], b[2] / 0.01) for b in bar if b[0] <= ST[48]][-96:]; rv = realized_vol(bs); vb = max(0.17, min(0.68, 0.5 * 0.34 + 0.5 * rv)); S = Sperp(48, 'KXWTI'); m_ = MK[48]['KXWTI-26DEC2118-T81.99']
    print('  WTI T81.99 at step 48: S %.2f bot vol %.3f bot YES fair %.3f LOO YES fair %.3f mid %.3f (resting NO bid 0.75, booked YES fair 0.127)' % (S, vb, prob_above(S, 81.99, (m_['close'] - ST[48]) / YEAR_S, vb), FAIR[(48, 'KXWTI-26DEC2118-T81.99')]['F_loo'], mid(m_)))
    from pathlib import Path
    from engine.replay import episode_snapshots
    d_ = Path(R + 'data/episodes/2026-12-20'); _, sn = episode_snapshots(d_)
    rows_ = [json.loads(l) for l in gzip.open(d_ / 'steps.jsonl.gz', 'rt')]
    print('  engine/replay.py on the 2026-12-20 episode: recorded prints', sum(len(r['trades']) for r in rows_), 'replayed', sum(len(v) for s_ in sn for v in s_['trades'].values()))
    f_ = [f for f in led]; print('  ledger edge field on the 12 fills:', sorted(set((f['fair'], f['edge'], f['fee'], f['maker']) for f in f_)))
