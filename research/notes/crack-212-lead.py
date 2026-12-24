"""CRACK-212 step 2: does a product / crude perp move LEAD the retail-fuel (AAA) event ladders, and is the lead executable
once the ladder's spread and Kalshi's taker fee are paid?  Same-frame data only (data/snaps frames, ~30 min apart).

Run:  python3 -I research/notes/crack-212-lead.py     (read only on data/; stdout only; seed fixed)

Definitions (all fixed before looking at outcomes):
  frame      one data/snaps/<day>/<hhmm>.json.gz; a step is valid only if the gap to the previous frame is <= 40 min.
  ladder centre c(t)   probit fit  z=Phi^-1(1-mid) = (K-c)/sd  over the two-sided rungs (spread <= 10c, 0.04<mid<0.96).
                       A change in centre between two frames is computed on the COMMON rung set of the two frames, so a
                       newly listed rung cannot move it (needs >= 3 common rungs).
  perp move  product perps: change in `ref` in cents per gallon; crude (Brent, WTI): change in `ref` in $/bbl / 42 -> c/gal.
  Thursday maintenance 07:55-10:10Z (OVERREACT-844) and any step where a perp's `open` flag is 0 are dropped.
Tests:
  T1  lag regression  dc_F(t) = a + sum_{k=0..4} b_k * dP(t-k)   (P = the matching product perp ref; 2nd run: crude ref).
      b_0 is contemporaneous; b_1..b_4 is the LEAD (the perp moved first).  Block bootstrap (blocks of 12 frames, 4000, seed 212).
  T2  crude-shock event study: shock = a frame step in which the mean of Brent and WTI mid log-changes is >= X in absolute value;
      shocks within 4 h are one episode (the first counts).  At the shock frame we trade at that frame's quotes:
        (a) product perp, taker: buy at ask / sell at bid, exit at the quotes h frames later, 12 bps x2 fills;
        (b) AAA W/M ladder rungs with mid 0.2-0.8: buy the rung in the shock direction at the ask, sell at the bid h frames later,
            taker fee ceil(0.07*C*P*(1-P)) per 100-lot on each leg.
  T3  wall arithmetic: how large a centre shift must a perp lead explain to pay the ladder's spread+fee, versus the largest product
      perp moves the ledger holds.
"""
import glob
import gzip
import json
import math
import statistics as st
import collections
import datetime
import numpy as np
from scipy.stats import norm

R = '/home/claude/kalshi-capital/'
FR = sorted(glob.glob(R + 'data/snaps/*/*.json.gz'))
LAD = {'KXAAAGASW': ('26DEC28', 'RBOB'), 'KXAAAGASM': ('26DEC31', 'RBOB'),
       'KXDIESELW': ('26DEC28', 'DIESEL'), 'KXDIESELMON': ('26DEC31', 'DIESEL'), 'KXDIESELYE': ('26DEC31', 'DIESEL')}
PERP = {'RBOB': 'P:KXRBOBFUTURE', 'DIESEL': 'P:KXDIESELFUTURE', 'WTI': 'P:KXWTIFUTURE', 'BRENT': 'P:KXBRENTFUTURE'}


def fee_pc(p, q=100):
    raw = 0.07 * q * p * (1 - p)
    return math.ceil(raw * 100 - 1e-9) / 100 / q if raw > 0 else 0.0


def strike(mid):
    s = mid.split('-')[-1]
    return float(s[1:] if s.startswith('T') else s)


def fit(pts):
    """pts: list of (K, p_above). returns (centre, sd)"""
    if len(pts) < 3:
        return None
    K = np.array([k for k, _ in pts])
    z = norm.ppf(1 - np.array([p for _, p in pts]))
    sl, ic = np.linalg.lstsq(np.vstack([K, np.ones_like(K)]).T, z, rcond=None)[0]
    if sl <= 0:
        return None
    return -ic / sl, 1 / sl


# ---------------------------------------------------------------- load
frames = []
for f in FR:
    d = json.load(gzip.open(f))
    perps = {}
    for nm, k in PERP.items():
        p = d['perps'].get(k)
        if p and p.get('bid') and p.get('ask') and p.get('ref'):
            perps[nm] = dict(bid=p['bid'], ask=p['ask'], ref=p['ref'], open=p.get('open'), cs=p['cs'], bs=p['bs'], as_=p['as'])
    lad = collections.defaultdict(dict)   # series -> strike -> (yb, ya, ybs, yas)
    for m in d['markets']:
        s = m['series']
        if s in LAD and m['id'].split('-')[1] == LAD[s][0]:
            yb, ya = m.get('yb'), m.get('ya')
            if yb and ya and ya >= yb > 0 and ya < 1 and ya - yb <= 0.10:
                lad[s][strike(m['id'])] = (yb, ya, m.get('ybs') or 0, m.get('yas') or 0)
    frames.append(dict(t=d['ts'], perps=perps, lad=lad, day=datetime.datetime.fromtimestamp(d['ts'], datetime.UTC).strftime('%m-%d')))
print('frames', len(frames), 'from', datetime.datetime.fromtimestamp(frames[0]['t'], datetime.UTC).isoformat(),
      'to', datetime.datetime.fromtimestamp(frames[-1]['t'], datetime.UTC).isoformat())


def utc(t):
    return datetime.datetime.fromtimestamp(t, datetime.UTC)


def maint(t):
    u = utc(t)
    if u.weekday() == 3:   # Thursday
        m = u.hour * 60 + u.minute
        return 7 * 60 + 55 <= m <= 10 * 60 + 10
    return False


def to_cgal(nm, ref):
    """ref -> cents per gallon (or gallon-equivalent for crude)"""
    if nm in ('RBOB', 'DIESEL'):
        return ref * 100.0
    return ref / 0.01 / 42.0 * 100.0     # contract value / 0.01 = $/bbl ; /42 = $/gal ; x100 = c


def valid_step(i):
    a, b = frames[i], frames[i + 1]
    if b['t'] - a['t'] > 2400 or b['t'] - a['t'] < 600:
        return False
    if maint(a['t']) or maint(b['t']):
        return False
    for nm in ('RBOB', 'DIESEL', 'WTI', 'BRENT'):
        if nm not in a['perps'] or nm not in b['perps']:
            return False
        if not a['perps'][nm]['open'] or not b['perps'][nm]['open']:
            return False
    return True


V = [valid_step(i) for i in range(len(frames) - 1)]
print('valid 30-min steps: %d of %d' % (sum(V), len(V)), ' days with a valid step:', sorted({frames[i]['day'] for i in range(len(V)) if V[i]}))


def dperp(nm, i):
    return to_cgal(nm, frames[i + 1]['perps'][nm]['ref']) - to_cgal(nm, frames[i]['perps'][nm]['ref'])


def dcentre(s, i):
    a, b = frames[i]['lad'].get(s, {}), frames[i + 1]['lad'].get(s, {})
    com = sorted(k for k in a if k in b and 0.04 < (a[k][0] + a[k][1]) / 2 < 0.96 and 0.04 < (b[k][0] + b[k][1]) / 2 < 0.96)
    if len(com) < 3:
        return None
    fa = fit([(k, (a[k][0] + a[k][1]) / 2) for k in com])
    fb = fit([(k, (b[k][0] + b[k][1]) / 2) for k in com])
    if not fa or not fb:
        return None
    return (fb[0] - fa[0]) * 100.0, (fa[1] + fb[1]) / 2 * 100.0, len(com)   # cents, sd cents, rungs


# ---------------------------------------------------------------- T1
print('\n' + '=' * 100)
print('T1  lag regression of the ladder-centre change (cents) on the perp ref change (cents/gal), k = frames the perp moved EARLIER')
rng = np.random.default_rng(212)
NL = 5


def design(s, pn):
    rows = []
    for i in range(NL - 1, len(frames) - 1):
        if not all(V[i - k] for k in range(NL)):
            continue
        dc = dcentre(s, i)
        if dc is None:
            continue
        x = [dperp(pn, i - k) for k in range(NL)]
        rows.append((i, dc[0], x))
    return rows


def ols(rows):
    y = np.array([r[1] for r in rows])
    X = np.array([[1.0] + r[2] for r in rows])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    return b


def boot(rows, B=4000, L=12):
    n = len(rows)
    out = []
    for _ in range(B):
        idx = []
        while len(idx) < n:
            s0 = rng.integers(0, n)
            idx.extend(range(s0, min(n, s0 + L)))
        idx = idx[:n]
        try:
            b = ols([rows[j] for j in idx])
        except Exception:
            continue
        out.append(b)
    return np.array(out)


for pname in ('own product perp', 'crude (mean of Brent and WTI)'):
    print('\n-- regressor: %s' % pname)
    for s, (ev, pn) in LAD.items():
        rows = design(s, pn if pname.startswith('own') else 'BRENT')
        if pname.startswith('crude'):
            # replace x by the mean of Brent and WTI c/gal moves
            rows = []
            for i in range(NL - 1, len(frames) - 1):
                if not all(V[i - k] for k in range(NL)):
                    continue
                dc = dcentre(s, i)
                if dc is None:
                    continue
                rows.append((i, dc[0], [(dperp('BRENT', i - k) + dperp('WTI', i - k)) / 2 for k in range(NL)]))
        if len(rows) < 30:
            print('   %-12s n=%d  too few usable steps' % (s, len(rows)))
            continue
        b = ols(rows)
        bb = boot(rows)
        lead = bb[:, 2:].sum(axis=1)
        print('   %-12s n=%3d steps (%d days) sd_dc %.2fc | b0 %+.3f [%+.3f,%+.3f] | b1 %+.3f b2 %+.3f b3 %+.3f b4 %+.3f | LEAD sum(b1..b4) %+.3f [%+.3f,%+.3f]'
              % (s, len(rows), len({frames[r[0]]['day'] for r in rows}), st.pstdev([r[1] for r in rows]),
                 b[1], np.percentile(bb[:, 1], 2.5), np.percentile(bb[:, 1], 97.5), b[2], b[3], b[4], b[5],
                 b[2:].sum(), np.percentile(lead, 2.5), np.percentile(lead, 97.5)))

# ---------------------------------------------------------------- T2
print('\n' + '=' * 100)
print('T2  crude-shock episodes: what does the product perp and the retail ladder do next, and what survives the costs?')


def crude_move(i):
    a, b = frames[i]['perps'], frames[i + 1]['perps']
    out = []
    for nm in ('BRENT', 'WTI'):
        ma, mb = (a[nm]['bid'] + a[nm]['ask']) / 2, (b[nm]['bid'] + b[nm]['ask']) / 2
        out.append(math.log(mb / ma))
    return sum(out) / 2


def spr_bps(p):
    return (p['ask'] - p['bid']) / ((p['ask'] + p['bid']) / 2) * 1e4


HZ = (1, 2, 4, 8)
for X in (0.003, 0.005, 0.0075):
    shocks = [i for i in range(len(frames) - 1) if V[i] and abs(crude_move(i)) >= X]
    eps = []
    for i in shocks:
        if eps and frames[i]['t'] - frames[eps[-1]]['t'] < 4 * 3600:
            continue
        eps.append(i)
    print('\n-- shock threshold %.2f%% on the mean Brent/WTI 30-min move: %d shock steps, %d episodes (>=4 h apart), days %s'
          % (X * 100, len(shocks), len(eps), sorted({frames[i]['day'] for i in eps})))
    for h in HZ:
        res = {k: [] for k in ('rbob_gross', 'rbob_net', 'dsl_gross', 'dsl_net', 'rbob_follow', 'dsl_follow')}
        for i in eps:
            j = i + 1 + h        # decide at frame i+1 (the first frame that shows the shock); exit h frames later
            if j >= len(frames) or any(not V[q] for q in range(i + 1, j) if q < len(V)) or frames[j]['t'] - frames[i + 1]['t'] > h * 2700:
                continue
            sg = 1 if crude_move(i) > 0 else -1
            for nm, key in (('RBOB', 'rbob'), ('DIESEL', 'dsl')):
                a, b = frames[i + 1]['perps'][nm], frames[j]['perps'].get(nm)
                if not b or not b['open']:
                    continue
                if sg > 0:    # long: buy ask, sell bid
                    gross = math.log(b['bid'] / a['ask'])
                else:         # short: sell bid, buy ask
                    gross = math.log(a['bid'] / b['ask'])
                mid_move = sg * math.log(((b['bid'] + b['ask']) / 2) / ((a['bid'] + a['ask']) / 2))
                res[key + '_gross'].append(gross * 1e4)        # already after crossing both spreads
                res[key + '_net'].append(gross * 1e4 - 24.0)   # 12 bps x 2 fills
                res[key + '_follow'].append(mid_move * 1e4)
        out = []
        for k in ('rbob_follow', 'rbob_gross', 'rbob_net', 'dsl_follow', 'dsl_gross', 'dsl_net'):
            v = res[k]
            out.append('%s n=%d mean %+.1f sd %.1f' % (k, len(v), st.mean(v) if v else float('nan'), st.pstdev(v) if len(v) > 1 else float('nan')))
        print('   h=%d frames (%.1f h): ' % (h, h * 0.5) + ' | '.join(out))

    # ladders: executable P&L per contract on rungs with mid 0.2-0.8
    for h in (2, 4, 8):
        for s in ('KXAAAGASW', 'KXAAAGASM', 'KXDIESELW', 'KXDIESELMON'):
            pnl, n_ep, n_tr = [], 0, 0
            for i in eps:
                j = i + 1 + h
                if j >= len(frames):
                    continue
                sg = 1 if crude_move(i) > 0 else -1
                A, Bq = frames[i + 1]['lad'].get(s, {}), frames[j]['lad'].get(s, {})
                tr = []
                for k, (yb, ya, ybs, yas) in A.items():
                    if k not in Bq or not 0.2 <= (yb + ya) / 2 <= 0.8:
                        continue
                    yb2, ya2 = Bq[k][0], Bq[k][1]
                    if sg > 0:     # buy YES at ask, sell YES at bid later
                        ent, ex = ya, yb2
                        tr.append(ex - ent - fee_pc(ent) - fee_pc(ex))
                    else:          # buy NO at 1-yb, sell NO at 1-ya2
                        ent, ex = 1 - yb, 1 - ya2
                        tr.append(ex - ent - fee_pc(ent) - fee_pc(ex))
                if tr:
                    n_ep += 1
                    pnl.append(st.mean(tr) * 100)
                    n_tr += len(tr)
            if pnl:
                print('   ladder %-12s h=%d: %d episodes (%d rung trades) mean net %+.2f c/contract (episode sd %.2f)'
                      % (s, h, n_ep, n_tr, st.mean(pnl), st.pstdev(pnl) if len(pnl) > 1 else float('nan')))

# ---------------------------------------------------------------- T3
print('\n' + '=' * 100)
print('T3  wall arithmetic: required centre shift to pay spread+fee vs the biggest product-perp moves the ledger holds')
print('   ATM density = 1/(sd*sqrt(2*pi)) probability per cent of centre shift; wall (price cents) = (ask-mid) + taker fee at the ask, cheapest side;')
print('   centre shift needed (cents of AAA price) = (wall/100)/density')
for s in ('KXAAAGASW', 'KXAAAGASM', 'KXDIESELW', 'KXDIESELMON', 'KXDIESELYE'):
    sds, walls = [], []
    for fr in frames:
        L = fr['lad'].get(s, {})
        pts = [(k, (v[0] + v[1]) / 2) for k, v in L.items() if 0.04 < (v[0] + v[1]) / 2 < 0.96]
        ft = fit(pts)
        if not ft:
            continue
        sds.append(ft[1] * 100)
        for k, (yb, ya, ybs, yas) in L.items():
            mid = (yb + ya) / 2
            if 0.35 <= mid <= 0.65:
                wy = (ya - mid) + fee_pc(ya)
                wn = ((1 - yb) - (1 - mid)) + fee_pc(1 - yb)
                walls.append(min(wy, wn) * 100)
    if not sds:
        continue
    sd = st.median(sds)
    dens = 1 / (sd * math.sqrt(2 * math.pi))
    w = st.median(walls) if walls else float('nan')
    print('   %-12s median fitted sd %.2f c  ATM density %.3f /c | median ATM wall %.2f c (n %d rung-frames) -> centre shift needed one way = %.2f c; round trip (exit at bid + 2nd fee) about %.2f c'
          % (s, sd, dens, w, len(walls), (w / 100) / dens, 2 * (w / 100) / dens))

print('\n   largest product-perp ref moves held in the ledger (cents/gal, valid steps only; rolling sums over h frames):')
for nm in ('RBOB', 'DIESEL', 'BRENT', 'WTI'):
    for h in (1, 4, 8, 48):
        best = 0.0
        for i in range(len(frames) - h):
            if all(V[q] for q in range(i, i + h)):
                m = to_cgal(nm, frames[i + h]['perps'][nm]['ref']) - to_cgal(nm, frames[i]['perps'][nm]['ref'])
                best = max(best, abs(m))
        print('     %-7s h=%2d frames (%4.1f h): max |move| %.1f c/gal' % (nm, h, h * 0.5, best))
print('   (a pass-through of 1.0 is the generous bound; the P4 notes find a 0.5-0.75 slope on a 5-8 day lag, unidentified: PASSTHROUGH-406)')

# ---------------------------------------------------------------- T4  robustness of the only non-null T1 result (gas ladders)
print('\n' + '=' * 100)
print('T4  robustness of the lead sum(b1..b4): own-lag controls, leave-one-day-out, circular-shift placebo (perp series shifted 6-36 h)')


def design2(s, pn, own=0, shift=0):
    rows = []
    n = len(frames) - 1
    for i in range(NL - 1 + own, n):
        if not all(V[i - k] for k in range(NL + own)):
            continue
        dc = dcentre(s, i)
        if dc is None:
            continue
        xs = []
        for k in range(NL):
            j = (i - k + shift) % n
            xs.append(dperp(pn, j) if V[j] else 0.0)
        for k in range(1, own + 1):
            d1 = dcentre(s, i - k)
            xs.append(d1[0] if d1 else 0.0)
        rows.append((i, dc[0], xs))
    return rows


for s in ('KXAAAGASW', 'KXAAAGASM', 'KXDIESELW'):
    pn = LAD[s][1]
    base = design2(s, pn)
    b = ols(base)
    lead = b[2:2 + NL - 1].sum()
    b2 = ols(design2(s, pn, own=2))
    lead2 = b2[2:2 + NL - 1].sum()
    days = sorted({frames[r[0]]['day'] for r in base})
    loo = []
    for dday in days:
        rr = [r for r in base if frames[r[0]]['day'] != dday]
        if len(rr) > 20:
            bb = ols(rr)
            loo.append('%s %+.3f' % (dday, bb[2:2 + NL - 1].sum()))
    plc = []
    for sh in range(12, 73, 2):
        rr = design2(s, pn, shift=sh)
        if len(rr) > 30:
            plc.append(ols(rr)[2:2 + NL - 1].sum())
    plc = np.array(plc)
    print('   %-10s lead %+.3f | with 2 own-lag controls %+.3f | leave-one-day-out: %s | placebo (n=%d shifts) mean %+.3f sd %.3f, share >= observed %.2f, share |.|>=|obs| %.2f'
          % (s, lead, lead2, '; '.join(loo), len(plc), plc.mean(), plc.std(), (plc >= lead).mean(), (np.abs(plc) >= abs(lead)).mean()))

# ---------------------------------------------------------------- T5  threshold scan: how often does a signal big enough to pay the round trip occur?
print('\n' + '=' * 100)
print('T5  signal scan: product-perp ref move over the previous 4 frames (2 h) of at least theta c/gal; trade the matching W/M gas|diesel ladder rung (mid 0.2-0.8) at the frame that shows it,')
print('    exit at the bid/ask 8 frames (4 h) later, taker fee both legs.  Episodes = signals >= 4 h apart.')
for pn, sers in (('RBOB', ('KXAAAGASW', 'KXAAAGASM')), ('DIESEL', ('KXDIESELW', 'KXDIESELMON'))):
    for th in (1.0, 2.0, 3.0, 4.0, 5.0):
        eps = []
        for i in range(4, len(frames) - 9):
            if not all(V[q] for q in range(i - 4, i + 8)):
                continue
            mv = to_cgal(pn, frames[i]['perps'][pn]['ref']) - to_cgal(pn, frames[i - 4]['perps'][pn]['ref'])
            if abs(mv) >= th:
                if eps and frames[i]['t'] - frames[eps[-1][0]]['t'] < 4 * 3600:
                    continue
                eps.append((i, mv))
        line = '   %-6s theta %.0f c/gal: %d episodes (days %s)' % (pn, th, len(eps), sorted({frames[i]['day'] for i, _ in eps}))
        for s in sers:
            pnl = []
            gross_centre = []
            for i, mv in eps:
                A, Bq = frames[i]['lad'].get(s, {}), frames[i + 8]['lad'].get(s, {})
                tr = []
                for k, (yb, ya, ybs, yas) in A.items():
                    if k not in Bq or not 0.2 <= (yb + ya) / 2 <= 0.8:
                        continue
                    if mv > 0:
                        tr.append(Bq[k][0] - ya - fee_pc(ya) - fee_pc(Bq[k][0]))
                    else:
                        e_, x_ = 1 - yb, 1 - Bq[k][1]
                        tr.append(x_ - e_ - fee_pc(e_) - fee_pc(x_))
                if tr:
                    pnl.append(st.mean(tr) * 100)
            if pnl:
                line += ' | %s: n=%d net %+.2f c/contract' % (s, len(pnl), st.mean(pnl))
        print(line)

# ---------------------------------------------------------------- T6  the 0.3% crude-shock episodes one by one (is the product follow-through crude's own momentum, or a product lag?)
print('\n' + '=' * 100)
print('T6  each 0.30% crude-shock episode: sign-aligned mid moves (bps) of crude and the products over the next 4 h (8 frames) from the frame that shows the shock')
shocks = [i for i in range(len(frames) - 1) if V[i] and abs(crude_move(i)) >= 0.003]
eps = []
for i in shocks:
    if eps and frames[i]['t'] - frames[eps[-1]]['t'] < 4 * 3600:
        continue
    eps.append(i)


def mid(fr, nm):
    p = fr['perps'][nm]
    return (p['bid'] + p['ask']) / 2


rows = []
for i in eps:
    j = i + 1 + 8
    if j >= len(frames) or any(not V[q] for q in range(i + 1, j)):
        continue
    sg = 1 if crude_move(i) > 0 else -1
    f = {nm: sg * math.log(mid(frames[j], nm) / mid(frames[i + 1], nm)) * 1e4 for nm in ('BRENT', 'WTI', 'RBOB', 'DIESEL')}
    pre = {nm: sg * math.log(mid(frames[i + 1], nm) / mid(frames[i], nm)) * 1e4 for nm in ('BRENT', 'WTI', 'RBOB', 'DIESEL')}
    rows.append((i, sg, pre, f))
    print('   %s UTC %s shock %+5.0f bps (Brent %+5.0f WTI %+5.0f, products same step: RBOB %+5.0f DIESEL %+5.0f) | next 4 h: Brent %+5.0f WTI %+5.0f RBOB %+5.0f DIESEL %+5.0f'
          % (utc(frames[i]['t']).strftime('%m-%d %H:%M'), '+' if sg > 0 else '-', crude_move(i) * 1e4 * sg, pre['BRENT'], pre['WTI'], pre['RBOB'], pre['DIESEL'],
             f['BRENT'], f['WTI'], f['RBOB'], f['DIESEL']))
for nm in ('BRENT', 'WTI', 'RBOB', 'DIESEL'):
    v = [r[3][nm] for r in rows]
    d = collections.defaultdict(list)
    for r in rows:
        d[frames[r[0]]['day']].append(r[3][nm])
    dm = [st.mean(x) for x in d.values()]
    print('   %-7s n=%d mean %+.1f bps sd %.1f | by UTC day (clusters %d): %s' % (nm, len(v), st.mean(v), st.pstdev(v), len(dm), ', '.join('%s %+.0f' % (k, st.mean(x)) for k, x in sorted(d.items()))))
print('   RBOB minus crude-average follow (the part that is a product lag rather than crude momentum): mean %+.1f bps; DIESEL: %+.1f bps'
      % (st.mean([r[3]['RBOB'] - (r[3]['BRENT'] + r[3]['WTI']) / 2 for r in rows]), st.mean([r[3]['DIESEL'] - (r[3]['BRENT'] + r[3]['WTI']) / 2 for r in rows])))
print('   placebo: same 8-frame sign-aligned follow-through after EVERY valid step whose crude move is at least 0.05%% (not only shocks): ', end='')
allv = []
for i in range(len(frames) - 10):
    if V[i] and abs(crude_move(i)) >= 0.0005 and all(V[q] for q in range(i + 1, i + 9)):
        sg = 1 if crude_move(i) > 0 else -1
        allv.append((sg * math.log(mid(frames[i + 9], 'RBOB') / mid(frames[i + 1], 'RBOB')) * 1e4,
                     sg * math.log(mid(frames[i + 9], 'BRENT') / mid(frames[i + 1], 'BRENT')) * 1e4))
print('n=%d RBOB mean %+.1f bps, Brent mean %+.1f bps' % (len(allv), st.mean(a for a, b in allv), st.mean(b for a, b in allv)))

# ---------------------------------------------------------------- T7  EV arithmetic per contract and size under the 0.5% per-market cap
print('\n' + '=' * 100)
print('T7  best-case EV per contract if the lead were real: lead x (largest 2-h product-perp move in the ledger) x ATM density - round-trip wall')
CAP = 100000 * 0.005
for s in ('KXAAAGASW', 'KXAAAGASM', 'KXDIESELW'):
    pn = LAD[s][1]
    base = design2(s, pn)
    b_nc = ols(base)
    lead_nc = b_nc[2:2 + NL - 1].sum()
    b_c = ols(design2(s, pn, own=2))
    lead_c = b_c[2:2 + NL - 1].sum()
    sds, walls, asks = [], [], []
    for fr in frames:
        L = fr['lad'].get(s, {})
        ft = fit([(k, (v[0] + v[1]) / 2) for k, v in L.items() if 0.04 < (v[0] + v[1]) / 2 < 0.96])
        if not ft:
            continue
        sds.append(ft[1] * 100)
        for k, (yb, ya, ybs, yas) in L.items():
            mid_ = (yb + ya) / 2
            if 0.35 <= mid_ <= 0.65:
                walls.append(min((ya - mid_) + fee_pc(ya), ((1 - yb) - (1 - mid_)) + fee_pc(1 - yb)) * 100)
                asks.append(yas)
    dens = 1 / (st.median(sds) * math.sqrt(2 * math.pi))
    wall = st.median(walls)
    best = 0.0
    for i in range(len(frames) - 4):
        if all(V[q] for q in range(i, i + 4)):
            best = max(best, abs(to_cgal(pn, frames[i + 4]['perps'][pn]['ref']) - to_cgal(pn, frames[i]['perps'][pn]['ref'])))
    rt_shift = 2 * wall / 100 / dens
    for tag, lead in (('no controls', lead_nc), ('2 own-lag controls', lead_c)):
        gross = lead * best * dens * 100            # cents per contract
        net = gross - 2 * wall
        need = rt_shift / lead if lead > 0 else float('inf')
        n_c = int(CAP / (0.5 + fee_pc(0.5)))
        print('   %-10s %-18s lead %+.3f c/c | ATM density %.3f/c wall %.2f c | largest 2-h move %.1f c/gal -> shift %.2f c -> gross %.2f c, net of round trip %.2f c per contract | signal needed %s c/gal | cap %d contracts at P=0.50 (median ATM ask size %.0f) -> best-case $%.1f per trade'
              % (s, tag, lead, dens, wall, best, lead * best, gross, net, ('%.1f' % need) if need < 1e5 else 'never', n_c, st.median(asks), net / 100 * n_c))
