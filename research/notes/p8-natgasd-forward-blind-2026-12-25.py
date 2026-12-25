import sys, math, os
sys.path.insert(0, os.getcwd())
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.stats import norm
from scipy.optimize import least_squares
from engine import panel

data = Path('data')
SER = 'KXNATGASD'
prints = {k: v for k, v in panel.prints(data).items() if v.get('series') == SER}
# per event: list of (ts, [markets of that event]) from recorded frames
ev_frames = defaultdict(list)
nframes = 0; notok = 0
for f in panel.frames(data):
    nframes += 1
    if not f.get('ok', True): notok += 1
    by = defaultdict(list)
    for m in f['markets']:
        if m.get('series') == SER:
            by[m['event']].append(m)
    for e, ms in by.items():
        ev_frames[e].append((f['ts'], ms, f.get('ok', True)))
print(f"frames total {nframes}, not ok {notok}")
print(f"natgas daily events with prints: {len(prints)}")
withframes = [e for e in prints if e in ev_frames]
print(f"natgas daily events with prints AND recorded frames: {len(withframes)}")
print("events with prints but no frames:", len(prints) - len(withframes))
print("events with frames but no print:", sorted(set(ev_frames) - set(prints)))

def fit(Ks, mids):
    Ks = np.array(Ks); mids = np.array(mids)
    def res(p):
        c, ls = p
        return (1 - norm.cdf((Ks - c) / math.exp(ls))) - mids
    best = None
    cs = np.linspace(Ks.min() - 0.1, Ks.max() + 0.1, 41)
    for c0 in cs:
        for s0 in (0.005, 0.01, 0.02, 0.04, 0.08, 0.15):
            try:
                r = least_squares(res, [c0, math.log(s0)], xtol=1e-14, ftol=1e-14, gtol=1e-14, x_scale=[0.01, 0.3])
            except Exception:
                continue
            if best is None or r.cost < best.cost - 1e-15:
                best = r
    return best.x[0], math.exp(best.x[1]), 2 * best.cost

rows = []; skips = []; odd = []
for e in sorted(prints):
    if e not in ev_frames:
        continue
    pr = prints[e]; close = pr['close']; v = pr['v']
    fl = ev_frames[e]
    for h in (1, 2, 4):
        tgt = close - h * 3600
        cand = [x for x in fl if x[0] <= tgt]
        if not cand:
            skips.append((e, h, 'no recorded frame at or before target')); continue
        ts, ms, ok = cand[-1]
        if ts < tgt - 1800:
            skips.append((e, h, f'last frame {(tgt-ts)/60:.0f} min before target (>30 min stale)')); continue
        inter = []
        for m in ms:
            yb = m.get('yb') or 0; ya = m.get('ya') or 0
            if yb > 0 and ya > 0:
                mid = (yb + ya) / 2
                if 0.03 < mid < 0.97:
                    inter.append((m['strike']['floor'], mid))
        if len(inter) < 4:
            skips.append((e, h, f'only {len(inter)} interior rungs (<4)')); continue
        c, s, sse = fit([k for k, _ in inter], [x for _, x in inter])
        ntr = 0; cost = 0.0; fees = 0.0; pnl = 0.0
        for m in ms:
            yb = m.get('yb') or 0; ya = m.get('ya') or 0
            if not (yb > 0 and ya > 0): continue
            K = m['strike']['floor']; mid = (yb + ya) / 2
            if yb > ya: odd.append((e, h, K, yb, ya, 'crossed'))
            if (K - c) / s >= 1.5 and mid < 0.15:
                q = min(100, math.floor(0.5 * (m.get('ybs') or 0)))
                if q < 1: continue
                p = 1 - yb
                fee = math.ceil(round(0.07 * q * p * (1 - p) * 100, 9)) / 100
                payoff = 1.0 if v <= K else 0.0
                pnl += q * (payoff - p) - fee
                cost += q * p; fees += fee; ntr += 1
        rows.append((e, h, c, s, ntr, cost, fees, pnl, len(inter), sse, ts, tgt))

print()
print("event | h | c | s | n_rungs_traded | total_cost | fees | net_pnl | n_interior | fit_SSE | frame_age_min")
for r in rows:
    print(f"{r[0]} | {r[1]} | {r[2]:.4f} | {r[3]:.4f} | {r[4]} | {r[5]:.2f} | {r[6]:.2f} | {r[7]:+.2f} | {r[8]} | {r[9]:.4f} | {(r[11]-r[10])/60:.1f}")
print()
for h in (1, 2, 4):
    t = [r for r in rows if r[1] == h and r[4] > 0]
    print(f"h={h}: fitted events {sum(1 for r in rows if r[1]==h)}, traded events {len(t)}, losing events {sum(1 for r in t if r[7] < 0)}, total net P&L {sum(r[7] for r in t):+.2f}, total cost {sum(r[5] for r in t):.2f}")
print("\nSKIPPED (event, h, reason):")
for s_ in skips: print(s_)
print("\nODD crossed books (event,h,K,yb,ya):", odd[:20], len(odd))
# data sanity
cl = set()
for e in withframes:
    for ts, ms, ok in ev_frames[e]:
        for m in ms:
            if abs(m['close'] - prints[e]['close']) > 1: cl.add(e)
print("events where market close != print close:", sorted(cl))

# ---- diagnostics
print("\nDIAGNOSTICS")
import datetime as dt
for e in withframes:
    fl = ev_frames[e]
    print(e, 'print', prints[e]['v'], 'src', prints[e].get('src'), 'close', dt.datetime.utcfromtimestamp(prints[e]['close']), 'nframes', len(fl),
          'first', dt.datetime.utcfromtimestamp(fl[0][0]), 'last', dt.datetime.utcfromtimestamp(fl[-1][0]))
    gaps = [ (fl[i+1][0]-fl[i][0])/60 for i in range(len(fl)-1)]
    print('  max gap min', max(gaps) if gaps else None, 'median gap', sorted(gaps)[len(gaps)//2] if gaps else None)
    ts, ms, _ = fl[-1]
    ks = sorted(m['strike']['floor'] for m in ms)
    print('  last frame rungs', len(ms), 'strike range', ks[0], ks[-1], 'dups', len(ks)-len(set(ks)), 'statuses', sorted({m.get('status') for m in ms}))
for r in rows:
    e,h = r[0], r[1]
    if r[4] == 0: continue
    ts, ms, _ = [x for x in ev_frames[e] if x[0] == r[10]][0]
    c, s = r[2], r[3]
    print('TRADES', e, h, f'c={c:.4f} s={s:.4f}')
    for m in sorted(ms, key=lambda m: m['strike']['floor']):
        yb = m.get('yb') or 0; ya = m.get('ya') or 0; K = m['strike']['floor']
        if yb > 0 and ya > 0 and (K - c)/s >= 1.5 and (yb+ya)/2 < 0.15:
            print(f"   K={K} yb={yb} ya={ya} ybs={m.get('ybs')} z={(K-c)/s:.2f} resolves {'NO' if prints[e]['v'] <= K else 'YES'}")
# zero-bid / empty-book counts in used frames
zb = 0; tot = 0
for r in rows:
    ts, ms, _ = [x for x in ev_frames[r[0]] if x[0] == r[10]][0]
    for m in ms:
        tot += 1
        if not (m.get('yb') or 0) > 0 or not (m.get('ya') or 0) > 0: zb += 1
print('rungs in used frames with a zero/missing side', zb, 'of', tot)
