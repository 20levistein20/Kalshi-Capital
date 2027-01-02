"""INVENTORY-850: the release-ladder shoulder cell, pooled over the four weekly release ladders (in sample; paper-only measurement).

Run: python3 -I research/notes/code/inventory850_shoulder.py        (read-only; deterministic; no network)

PRE-DECLARED BEFORE ANY P&L WAS COMPUTED (written from the direction brief and from what the 12-30 P7 notes say about width; I had NOT
computed a shoulder number on these series; P7's descriptive tables (p7-eia-history-2026-12-30.md 3, p7-hormuz-history-2026-12-30.md 1-2) had shown
ladders 'too wide' at z std 0.5-0.6 (Hormuz weekly) and 65-85c YES rungs winning more often than priced on EIA, so the direction is NOT blind):
  CELL   at h = 24 h before the close (newest frame with time to close in [23.5, 24.5]), every rung with both sides quoted and spread <= 10c:
         YES mid in [0.65, 0.85]  -> buy YES at the ask;   YES mid in [0.15, 0.35] -> buy NO at 1 - yes_bid.   Held to the settlement.
         net per contract = payout - price - fee, fee = ceil(0.07*100*p*(1-p))/100 on a 100-lot (engine.fees.kalshi_fee).
  UNIT   one (series, event) = one bet = the mean of the net over its qualifying rungs (nested rungs of one print are one bet). The pooled
         test averages the bets of one UTC close day first (W and PEAK of a week close the same day) and takes t over close days.
  SERIES KXHORMUZWEEKLY, KXHORMUZPEAK, KXEIACRUDEW, KXSPRLVL (all four declared; none dropped after seeing results).
  SAMPLE 'candle' (hourly closing quotes, size 0) and 'rec' (recorded 30-min frames) reported apart; the verdict line is the candle pool.
  KILL   (for the claim 'the release ladders are too wide at 24 h') if the pooled mean <= 0 or t < 2.0 on the close days, or the first half and
         second half (time order) differ in sign, or removing the best close day leaves the mean <= 0.
  TRIED  counted at the end (the printed list of every cell evaluated).
"""
import collections, math, sys
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
from inventory850_lib import *

H = 24.0
MAXSPR = 0.10
LO_A, HI_A = 0.65, 0.85
LO_B, HI_B = 0.15, 0.35
tried = []


def event_net(e, h=H, band_a=(LO_A, HI_A), band_b=(LO_B, HI_B), sides='AB', maxspr=MAXSPR):
    p = pick(e, h)
    if p is None:
        return None
    ts, src, d, ttc = p
    nets = []
    for K, (yb, ya, ybs, yas, mid, cl) in d.items():
        if yb is None or ya is None or ya <= yb or ya - yb > maxspr + 1e-9 or K not in e['res']:
            continue
        m = (yb + ya) / 2.0
        r = e['res'][K]
        if 'A' in sides and band_a[0] <= m <= band_a[1]:
            nets.append((r - ya - fee_c(ya), 'A', K, m))
        if 'B' in sides and band_b[0] <= m <= band_b[1]:
            px = 1.0 - yb
            nets.append(((1 - r) - px - fee_c(px), 'B', K, m))
    if not nets:
        return None
    return dict(net=sum(x[0] for x in nets) / len(nets), n=len(nets), src=src, ttc=ttc, rungs=nets)


def pool(ev, label, series=None, src='candle', **kw):
    bets = []
    for e in sorted(ev.values(), key=lambda x: x['close']):
        if series and e['series'] not in series:
            continue
        r = event_net(e, **kw)
        if r is None or r['src'] != src:
            continue
        bets.append((e['day'], e['series'], e['event'], r))
    tried.append(label)
    byday = collections.OrderedDict()
    for d, s, en, r in bets:
        byday.setdefault(d, []).append(r['net'])
    days = [(d, sum(v) / len(v)) for d, v in byday.items()]
    dm = [x[1] for x in days]
    n = len(dm)
    mean = sum(dm) / n if n else float('nan')
    t = t_stat(dm)
    half = n // 2
    h1 = sum(dm[:half]) / half if half else float('nan')
    h2 = sum(dm[half:]) / (n - half) if n - half else float('nan')
    lose = sum(1 for x in dm if x < 0)
    best_drop = (sum(dm) - max(dm)) / (n - 1) if n > 1 else float('nan')
    print(f'{label:58s} bets {len(bets):3d} days {n:3d}  mean {100*mean:+7.2f}c t {t:+5.2f}  halves {100*h1:+6.2f}/{100*h2:+6.2f}  losing days {lose:2d}  drop-best {100*best_drop:+6.2f}c')
    return bets, days


if __name__ == '__main__':
    ev = load()
    print('events loaded:', collections.Counter(e['series'] for e in ev.values()))
    print('== MAIN (pre-declared): h 24, both shoulders, spread <= 10c, candle pool ==')
    bets, days = pool(ev, 'POOL all four series')
    for s in SERIES:
        pool(ev, f'  {s}', series=(s,))
    print('-- the same cell on the recorded (30-min) frames, apart --')
    pool(ev, 'POOL recorded', src='rec')
    print('== bets (candle pool): day series event net n rungs ==')
    for d, s, en, r in bets:
        print(d, s, en.split(':')[1], f"net {100*r['net']:+7.2f}c  rungs {r['n']}  ttc {r['ttc']:.2f}h", ' '.join(f"{x[1]}{x[2]:g}@{x[3]:.2f}:{100*x[0]:+.0f}" for x in r['rungs']))
    print('== sides apart (same frames), pooled ==')
    pool(ev, 'POOL side A only (YES 65-85)', sides='A')
    pool(ev, 'POOL side B only (NO on YES 15-35)', sides='B')
    print('== mirror (wrong-way shoulders: YES on 15-35, NO on 65-85): should lose about twice the fee+spread if the claim is one-sided ==')
    # mirror implemented by swapping the sides' bands
    def mirror_net(e, h=H):
        p = pick(e, h)
        if p is None: return None
        ts, src, d, ttc = p
        nets = []
        for K, (yb, ya, ybs, yas, mid, cl) in d.items():
            if yb is None or ya is None or ya <= yb or ya - yb > MAXSPR + 1e-9 or K not in e['res']: continue
            m = (yb + ya) / 2.0; r = e['res'][K]
            if LO_B <= m <= HI_B: nets.append(r - ya - fee_c(ya))
            if LO_A <= m <= HI_A:
                px = 1 - yb; nets.append((1 - r) - px - fee_c(px))
        return sum(nets) / len(nets) if nets else None
    byday = collections.OrderedDict()
    for e in sorted(ev.values(), key=lambda x: x['close']):
        p = pick(e, H)
        if p is None or p[1] != 'candle': continue
        x = mirror_net(e)
        if x is not None: byday.setdefault(e['day'], []).append(x)
    dm = [sum(v) / len(v) for v in byday.values()]
    tried.append('mirror')
    print(f'{"mirror pool":58s} days {len(dm):3d} mean {100*sum(dm)/len(dm):+7.2f}c t {t_stat(dm):+5.2f}')
    print('== horizons (robustness, NOT pre-declared claims) ==')
    for h in (6.0, 48.0, 72.0):
        pool(ev, f'POOL h={h:g}', h=h)
    print('== band width (robustness) ==')
    pool(ev, 'POOL spread<=5c', maxspr=0.05)
    pool(ev, 'POOL spread<=20c', maxspr=0.20)
    print('TRIED cells evaluated in this script:', len(tried))
