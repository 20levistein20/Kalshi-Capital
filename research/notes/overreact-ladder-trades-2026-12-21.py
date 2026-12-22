"""OVERREACT-806 test C: tradable markout of fading a LADDER-LEVEL basis shift, by whether the perp confirmed it.
Signal at frame k (uses frames k-1,k only): d_k = ln(c_k/S_k) - ln(c_{k-1}/S_{k-1}); overshoot_c = cents the ATM rung
moved because of d_k alone = |P(c_k;K) - P(c_k*exp(-d_k);K)| at the rung K nearest 50c (fit sigma, same t).
Trade: buy the side that reverses the shift (d<0: YES; d>0: NO) at the ASK of frame k (the earliest fill: the tick that
saw the frame), sell at the BID of frame k+h (taker) -> pays ceil(0.07 C P (1-P)) both ways (C=100 lots per order).
Only frames with t_to_close >= 2.0 h (the P8-03 hour excluded) and perp open at k-1,k,k+h; gap <= 35 min.
Reports every threshold tried. Read-only. Run: python3 -I research/notes/overreact-ladder-trades-2026-12-21.py
"""
import math, statistics as st, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location('lb', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overreact-ladder-basis-2026-12-21.py'))
lb = importlib.util.module_from_spec(spec); spec.loader.exec_module(lb)
SN, pab, fee_c = lb.SN, lb.pab, lb.fee_c
C_LOTS = 100
byev = lb.build()
import json, bisect
CAND = json.load(open(lb.R + 'data/cache/perp_candles.json'))['candles']
VOL_MODE = 'fit'
def candle_vol(und, ts):
    """trailing 7-day hourly vol from candle closes with label <= ts (the cache ends 12-21 00:00Z: later frames use the final 7 days).
    steps > 3960 s dropped from numerator and span; annualised on the span actually used."""
    rows = CAND[lb.PERP[und]]; xs = [r[0] for r in rows]
    j = bisect.bisect_right(xs, ts) - 1
    lo = bisect.bisect_left(xs, xs[j] - 7 * 86400)
    num = n = 0
    for i in range(max(lo, 1), j + 1):
        if xs[i] - xs[i - 1] > 3960 or rows[i][4] <= 0 or rows[i - 1][4] <= 0: continue
        r = math.log(rows[i][4] / rows[i - 1][4]); num += r * r; n += 1
    return math.sqrt(num / (n * 3600 / lb.YEAR)) if n >= 24 else None

def rung_at(d, id_):
    for K, yb, ya, bs, as_, rid in d['rungs']:
        if rid == id_: return (K, yb, ya, bs, as_)
    return None

def trades(theta_c, H, min_t=2.0, atm_band=(0.3, 0.7), max_spread=0.03, perp_gate=None):
    out = []
    for ev, d in byev.items():
        for k in sorted(d):
            if k - 1 not in d or k + H not in SN_IDX(d, k, H): continue
            a, b = d[k - 1], d[k]
            if b['ts'] - a['ts'] > 35 * 60 or b['t_h'] < min_t: continue
            if k + H not in d or d[k + H]['ts'] - b['ts'] > 35 * 60 * H: continue
            dd = b['b'] - a['b']
            t = max(b['close'] - b['ts'], 60) / lb.YEAR
            # rung nearest 50c, spread <= max_spread
            best = None
            for K, yb, ya, bs, as_, rid in b['rungs']:
                mid = (yb + ya) / 2
                if not (atm_band[0] <= mid <= atm_band[1]) or ya - yb > max_spread: continue
                if best is None or abs(mid - .5) < abs((best[1] + best[2]) / 2 - .5): best = (K, yb, ya, bs, as_, rid)
            if best is None: continue
            K = best[0]
            sg = b['s'] if VOL_MODE == 'fit' else candle_vol(b['und'], b['ts'])
            if sg is None: continue
            over = abs(pab(b['c'], K, t, sg) - pab(b['c'] * math.exp(-dd), K, t, sg))
            if over < theta_c: continue
            dS = math.log(b['S'] / a['S']); dc = math.log(b['c'] / a['c'])
            conf = 'same' if (dS * dd > 0 and abs(dS) >= 0.5 * abs(dc)) else ('flat' if abs(dS) < 0.25 * abs(dc) else 'other')
            if perp_gate and conf != perp_gate: continue
            nxt = rung_at(d[k + H], best[5])
            if nxt is None: continue
            _, nyb, nya, nbs, nas = nxt
            side = 'YES' if dd < 0 else 'NO'
            if side == 'YES': entry, exit_, mid0, mid1 = best[2], nyb, (best[1] + best[2]) / 2, (nyb + nya) / 2; qty_in = best[4]; qty_out = nbs
            else: entry, exit_, mid0, mid1 = 1 - best[1], 1 - nya, 1 - (best[1] + best[2]) / 2, 1 - (nyb + nya) / 2; qty_in = best[3]; qty_out = nas
            gross_mid = mid1 - mid0
            net = exit_ - entry - fee_c(entry, C_LOTS) - fee_c(exit_, C_LOTS)
            out.append(dict(ev=ev, und=b['und'], k=k, th=b['t_h'], over=over, conf=conf, side=side, entry=entry, exit=exit_, gross_mid=gross_mid,
                            net=net, spr_in=best[2] - best[1], dd=dd, qty_in=qty_in, qty_out=qty_out))
    return out

def SN_IDX(d, k, H): return d

def tstat(x):
    n = len(x)
    if n < 3: return float('nan')
    s = st.pstdev(x) * math.sqrt(n / (n - 1)); return st.mean(x) / (s / math.sqrt(n)) if s > 0 else float('nan')

def rep(name, L):
    if not L: print('  %-26s n=0' % name); return
    net = [x['net'] for x in L]; gm = [x['gross_mid'] for x in L]
    print('  %-26s n=%3d  mid-to-mid %+.2fc  net(bid/ask+2 fees) %+.2fc  t=%.2f  win%% %.0f  avg entry spread %.1fc  events=%d' % (
        name, len(L), 100 * st.mean(gm), 100 * st.mean(net), tstat(net), 100 * sum(1 for n in net if n > 0) / len(net), 100 * st.mean(x['spr_in'] for x in L), len(set((x['ev']) for x in L))))

def dedup(L, H):
    """one trade per ladder at a time: after a trigger on a ladder skip the next H frames (non-overlapping holds)"""
    out, last = [], {}
    for x in sorted(L, key=lambda x: (x['ev'], x['k'])):
        if x['ev'] in last and x['k'] <= last[x['ev']] + H: continue
        last[x['ev']] = x['k']; out.append(x)
    return out

def boot(L, n=4000, seed=7):
    """cluster bootstrap over ladders (events): mean net and 90% interval, resampling whole events"""
    import random
    random.seed(seed)
    ev = {}
    for x in L: ev.setdefault(x['ev'], []).append(x['net'])
    keys = list(ev)
    if len(keys) < 3: return None
    ms = []
    for _ in range(n):
        smp = [v for kk in (random.choice(keys) for _ in keys) for v in ev[kk]]
        ms.append(st.mean(smp))
    ms.sort(); return 100 * ms[int(.05 * n)], 100 * ms[int(.95 * n)]

if __name__ == '__main__':
    print('fees: ceil(0.07*100*P*(1-P)) cents per 100-lot order, each way; fee at P=.5 = 1.75c/ct -> 2c per ct at C=100 after ceil? computing:', fee_c(.5, 100))
    for H in (1, 2):
        print('\n=== hold H=%d frames (30 min each), min time to close 2.0 h ===' % H)
        for th in (0.01, 0.02, 0.03, 0.04, 0.06):
            L = trades(th, H)
            print(' overshoot >= %.0fc' % (100 * th)); rep('ALL', L)
            for g in ('flat', 'same', 'other'): rep('perp ' + g, [x for x in L if x['conf'] == g])
    print('\n=== by underlying, H=1, overshoot >= 2c ===')
    L = trades(0.02, 1)
    for u in sorted(set(x['und'] for x in L)): rep(u, [x for x in L if x['und'] == u])
    print('\n=== time-to-close buckets, H=1, overshoot >= 2c ===')
    for lo, hi in ((2, 4), (4, 8), (8, 30)): rep('%d-%d h' % (lo, hi), [x for x in L if lo <= x['th'] < hi])

    print('\n=== NON-OVERLAPPING (one open trade per ladder; lockout H frames), cluster-bootstrap over ladders, all perp states, min 2 h ===')
    for H in (1, 2):
        for th in (0.02, 0.03, 0.04):
            L = dedup(trades(th, H), H); rep('H=%d over>=%dc' % (H, 100 * th), L)
            b = boot(L)
            if b: print('      cluster-bootstrap 90%% interval of mean net: [%+.2fc, %+.2fc] over %d ladders' % (b[0], b[1], len(set(x['ev'] for x in L))))
    print('\n=== capacity: displayed lots at the entry price and at the exit bid, H=1 over>=3c ===')
    L = trades(0.03, 1)
    qi = sorted(x['qty_in'] for x in L); qo = sorted(x['qty_out'] for x in L)
    q = lambda v, f: v[int(f * (len(v) - 1))]
    print('  entry-side displayed lots p25/median/p75: %.0f / %.0f / %.0f ; exit-side bid lots p25/median/p75: %.0f / %.0f / %.0f (n=%d)' % (q(qi, .25), q(qi, .5), q(qi, .75), q(qo, .25), q(qo, .5), q(qo, .75), len(L)))
    print('\n=== optimistic ceiling: taker entry, exit at next-frame MID with NO exit fee/spread (a maker exit that always fills), H=1 ===')
    for th in (0.02, 0.03, 0.04):
        L = trades(th, 1)
        ce = [x['gross_mid'] - fee_c(x['entry'], C_LOTS) - x['spr_in'] / 2 for x in L]
        print('  over>=%dc n=%d ceiling %+.2fc/ct (mid reversion minus entry fee minus entry half-spread)' % (100 * th, len(L), 100 * st.mean(ce)))

    print('\n=== RE-PRICE the overshoot at a SECOND, independent vol (trailing 7-day hourly candle vol instead of the ladder-fit sigma) ===')
    VOL_MODE = 'candle'
    for und in ('GOLD', 'SILVER', 'WTI', 'BRENT', 'COPPER', 'NG'):
        print('  candle vol %s at 12-21 12:00Z: %.1f%%   ladder-fit sigma (median of frames): %.1f%%' % (und, 100 * candle_vol(und, 1797854400), 100 * st.median(r['s'] for d in byev.values() for r in d.values() if r['und'] == und)))
    for H in (1,):
        for th in (0.02, 0.03, 0.04):
            L = dedup(trades(th, H), H); rep('candle-vol H=%d over>=%dc' % (H, 100 * th), L)
            b = boot(L)
            if b: print('      cluster-bootstrap 90%% interval of mean net: [%+.2fc, %+.2fc] over %d ladders' % (b[0], b[1], len(set(x['ev'] for x in L))))
