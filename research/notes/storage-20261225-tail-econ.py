"""storage-20261225-tail-econ: on release days vs control days, what does a taker earn, held to settlement, on the wings of the
KXNATGASD ladder at the last hourly frame <= 10:00 ET?  Also a paired (same-week) width/z^2 comparison.
Run from repo root: python3 -I research/notes/storage-20261225-tail-econ.py
DECLARED BEFORE FIRST RUN. Frame, labels, rung filter exactly as storage-20261225-preprint-ladder.py (two-sided, spread <= 0.10).
 OTM leg  = buy the side priced <= 0.20 at the ask (YES at ya if ya<=0.20; NO at 1-yb if 1-yb<=0.20).
 ITM leg  = buy the side priced >= 0.80 at the ask (YES at ya if ya>=0.80; NO at 1-yb if 1-yb>=0.80).
 net/contract = payoff - price - ceil(0.07*C*P*(1-P)) at C=100 (engine.fees.fee_per_contract). Unit = event (mean over its rungs),
 group mean over events, SE = sd/sqrt(n_events). Hypothesis H1: OTM net(release) - OTM net(control) > 0 (wings cheap on release day).
 Kill if release-minus-control OTM difference < +1.0c, or SE-based z < 1.
"""
import sys, math, random, datetime as dt, statistics as st
from zoneinfo import ZoneInfo
sys.path.insert(0, '.')
from engine import panel
from engine.fees import fee_per_contract
ET = ZoneInfo('America/New_York')
P = panel.prints('data'); O = panel.outcomes('data')
GAS_REL = {dt.date(2026,11,25), dt.date(2026,12,23)}
def label(d):
    if d in GAS_REL: return 'R'
    if d in (dt.date(2026,11,26), dt.date(2026,12,24)): return None
    return 'R' if d.weekday() == 3 else ('C' if d.weekday() in (1, 2) else None)
t0 = dt.datetime(2026,10,20,tzinfo=dt.UTC).timestamp(); t1 = dt.datetime(2026,12,25,23,tzinfo=dt.UTC).timestamp()
byev = {}
for f in panel.history_frames('data', start=t0, end=t1):
    for m in f['markets']:
        if m.get('series') == 'KXNATGASD': byev.setdefault(m['event'], {}).setdefault(f['ts'], []).append(m)
for f in panel.frames('data', start=t0, end=t1):
    for m in f.get('markets', []):
        if m.get('series') == 'KXNATGASD' and f.get('ok', True): byev.setdefault(m['event'], {}).setdefault(f['ts'], []).append(m)
res = []
for ev, fr in sorted(byev.items()):
    pr = P.get(ev)
    if not pr: continue
    cl = dt.datetime.fromtimestamp(pr['close'], dt.UTC).astimezone(ET); lab = label(cl.date())
    if lab is None: continue
    cut = cl.replace(hour=10, minute=0, second=0, microsecond=0).timestamp()
    ts = [t for t in fr if cut - 3*3600 < t <= cut]
    if not ts: continue
    t = max(ts); otm = []; itm = []; nr = 0
    for m in fr[t]:
        s = m.get('strike') or {}
        if s.get('type') != 'greater' or m.get('yb') is None or m.get('ya') is None or m['ya'] - m['yb'] > 0.10: continue
        r = O.get(m['id'])
        if r is None: continue
        y = r[0]; nr += 1
        for side, px in (('Y', m['ya']), ('N', 1 - m['yb'])):
            if not (0.01 <= px <= 0.99): continue
            pay = y if side == 'Y' else 1 - y
            net = (pay - px - fee_per_contract(None, m, px)) * 100
            if px <= 0.20: otm.append(net)
            elif px >= 0.80: itm.append(net)
    if nr >= 8:
        res.append((cl.date(), lab, nr, st.mean(otm) if otm else None, len(otm), st.mean(itm) if itm else None, len(itm)))
print("event-level (cents per contract, taker at ask, fee included, hold to settlement):")
for r in res: print(f"  {r[0]} {r[1]} rungs {r[2]:2d} OTM {r[3] if r[3] is None else round(r[3],1)} (n{r[4]})  ITM {r[5] if r[5] is None else round(r[5],1)} (n{r[6]})")
def grp(ix, lab):
    return [r[ix] for r in res if r[1] == lab and r[ix] is not None]
rnd = random.Random(1)
for nm, ix in (("OTM (buy <=0.20 side)", 3), ("ITM (buy >=0.80 side)", 5)):
    a, b = grp(ix, 'R'), grp(ix, 'C')
    se = math.sqrt(st.variance(a)/len(a) + st.variance(b)/len(b))
    pool = a + b; obs = st.mean(a) - st.mean(b); c = 0
    for _ in range(20000):
        rnd.shuffle(pool); c += st.mean(pool[:len(a)]) - st.mean(pool[len(a):]) >= obs
    print(f"{nm}: release n={len(a)} mean {st.mean(a):+.2f}c | control n={len(b)} mean {st.mean(b):+.2f}c | diff {obs:+.2f}c SE {se:.2f} z {obs/se:+.2f} perm p(rel>ctl) {c/20000:.3f}")
print("pooled all events: OTM %+.2fc  ITM %+.2fc" % (st.mean([r[3] for r in res if r[3] is not None]), st.mean([r[5] for r in res if r[5] is not None])))
