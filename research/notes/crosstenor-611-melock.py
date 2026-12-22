#!/usr/bin/env python3
"""CROSSTENOR-611 section B: mutually-exclusive-set locks on every recorded frame (30-min cadence).

Exclusive set = a Kalshi event with mutually_exclusive true (`mx`==1 in data/snaps): exactly one outcome pays $1
(KXWTIW range buckets + 2 tails; KXAAAGASCD<state> 5 change buckets; KXHORMUZMAX 7 days; KXGOLDVSSILVER and
KXWTIVSBRENT 2 outcomes).

  ASK lock  (needs an EXHAUSTIVE set, all N legs bought): buy YES on every leg, payoff exactly $1:
              net/set = 1 - sum(ask_i) - sum(fee_i)/C
  BID lock  (needs only exclusivity; any subset S of s legs): buy NO on every leg of S, worst-case payoff s-1:
              net/set = sum_S(yes_bid_i) - 1 - sum(fee_i)/C ; best subset = the top-k bids.
  fee_i = ceil(0.07*C*P*(1-P)) in whole cents, P = price paid on that leg (YES ask, or NO price 1-yes_bid), C contracts;
  (Kalshi fee schedule; see CROSSTENOR-611 Sources). C = min displayed size over the legs, capped at 100. Executable
  needs C >= 10 on every leg. NO-leg size = YES-bid size (snaps keep no NO-side sizes; equal by the YES/NO bid convention).

Incomplete recorded sets: the recorder drops markets with vol24 == 0, so an unrecorded leg is unknown. For the BID lock the
recorded legs are a valid subset (unrecorded legs can only add), so the bid census is exact for the legs seen. For the ASK
lock an unrecorded leg is bounded below by one tick (0.01): `ask_lb` = recorded asks + 0.01 * unrecorded legs, and the ask
lock is only possible where ask_lb < 1.
Run: python3 -I research/notes/crosstenor-611-melock.py
"""
import gzip, json, glob, math, os, re
from collections import defaultdict, Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FR = sorted(glob.glob(ROOT + '/data/snaps/*/*.json.gz'))
CAP = 100

def fee(C, p):
    """ceil(0.07*C*p*(1-p)) in cents -> dollars"""
    x = 0.07 * C * p * (1 - p) * 100
    return math.ceil(x - 1e-9) / 100.0

# full leg count per exclusive event class (verified: WTIW live get_event_odds 27 legs; AAA state 5 = LD/LI/MC/SD/SI by id;
# HORMUZMAX 7 days of the listed week; head-to-heads 2)
def nfull(series, event):
    if series == 'KXWTIW': return 27
    if series.startswith('KXAAAGASCD'): return 5
    if series == 'KXHORMUZMAX': return 7
    if series in ('KXGOLDVSSILVER', 'KXWTIVSBRENT'): return 2
    return None

frames = [json.load(gzip.open(f)) for f in FR]
T = lambda d: datetime.fromtimestamp(d['ts'], timezone.utc).strftime('%m-%d %H:%MZ')

rows = []   # one row per (frame, event)
for i, d in enumerate(frames):
    ev = defaultdict(list)
    for m in d['markets']:
        if m.get('mx') == 1 and m['series'] != 'KXHORMUZGASCOMBO':
            ev[(m['series'], m['event'])].append(m)
    for (s, e), ms in ev.items():
        N = nfull(s, e)
        if N is None: continue
        fam = 'AAAGASCD' if s.startswith('KXAAAGASCD') else s
        legs_b = sorted([m for m in ms if m.get('yb') is not None and m['yb'] > 0], key=lambda m: -m['yb'])
        legs_a = [m for m in ms if m.get('ya') is not None]
        # bid lock: best top-k subset
        best_b = None
        for k in range(2, len(legs_b) + 1):
            S = legs_b[:k]
            C = int(min(CAP, min(m.get('ybs') or 0 for m in S)))
            Cc = max(C, 1)
            gross = sum(m['yb'] for m in S) - 1
            f = sum(fee(Cc, 1 - m['yb']) for m in S) / Cc
            net = gross - f
            ex = C >= 10
            cand = (net, gross, k, C, ex)
            if best_b is None or cand[0] > best_b[0]: best_b = cand
        # also single-leg "subset": yb > 1 impossible
        # ask lock
        n_rec = len(ms); n_ask = len(legs_a)
        ask_lb = sum(m['ya'] for m in legs_a) + 0.01 * max(0, N - n_ask)
        ask_complete = (n_ask == N)
        ask_net = None
        if ask_complete:
            C = int(min(CAP, min(m.get('yas') or 0 for m in legs_a))); Cc = max(C, 1)
            gross = 1 - sum(m['ya'] for m in legs_a)
            f = sum(fee(Cc, m['ya']) for m in legs_a) / Cc
            ask_net = (gross - f, gross, C)
        rows.append(dict(i=i, t=T(d), fam=fam, series=s, event=e, N=N, n_rec=n_rec, n_ask=n_ask, n_bid=len(legs_b),
                         ask_lb=ask_lb, ask_complete=ask_complete, ask_net=ask_net, best_b=best_b,
                         sumya=sum(m['ya'] for m in legs_a), sumyb=sum(m['yb'] for m in legs_b)))

print('frames', len(frames), T(frames[0]), '->', T(frames[-1]), '| fee = ceil(0.07*C*P*(1-P)) per leg, C = min size capped', CAP)
print('rows (frame x exclusive event):', len(rows))
by = defaultdict(list)
for r in rows: by[r['fam']].append(r)

print('\nB1. BID lock (buy NO on a subset; net = sum(yes bids) - 1 - fees/C), best subset per frame-event')
print(f'{"family":16s}{"frame-events":>13s}{"events":>7s}{"max sumyb":>10s}{"gross>0":>8s}{"net>0":>7s}{"net>0 & C>=10":>14s}  best (net c, gross c, k legs, C)')
for fam, rs in sorted(by.items()):
    evs = len({r['event'] for r in rs})
    g = [r for r in rs if r['best_b'] and r['best_b'][1] > 0]
    n = [r for r in rs if r['best_b'] and r['best_b'][0] > 0]
    nx = [r for r in n if r['best_b'][4]]
    mx = max((r['sumyb'] for r in rs), default=0)
    bb = max((r for r in rs if r['best_b']), key=lambda r: r['best_b'][0], default=None)
    s = f'{100*bb["best_b"][0]:+.2f}c, {100*bb["best_b"][1]:+.2f}c, k={bb["best_b"][2]}, C={bb["best_b"][3]} @{bb["t"]} {bb["event"][2:]}' if bb else '-'
    print(f'{fam:16s}{len(rs):13d}{evs:7d}{mx:10.3f}{len(g):8d}{len(n):7d}{len(nx):14d}  {s}')

print('\nB2. ASK lock (buy YES on EVERY leg of an exhaustive set; net = 1 - sum(ask) - fees/C)')
print(f'{"family":16s}{"frame-events":>13s}{"all legs recorded+ask":>22s}{"ask_lb<1":>9s}{"complete gross>0":>17s}{"net>0":>7s}{"net>0 & C>=10":>14s}  best complete (net c, gross c, C)')
for fam, rs in sorted(by.items()):
    comp = [r for r in rs if r['ask_complete']]
    lb = [r for r in rs if r['ask_lb'] < 1]
    g = [r for r in comp if r['ask_net'][1] > 0]
    n = [r for r in comp if r['ask_net'][0] > 0]
    nx = [r for r in n if r['ask_net'][2] >= 10]
    bb = max(comp, key=lambda r: r['ask_net'][0], default=None)
    s = f'{100*bb["ask_net"][0]:+.2f}c, {100*bb["ask_net"][1]:+.2f}c, C={bb["ask_net"][2]} @{bb["t"]} {bb["event"][2:]} sumya={bb["sumya"]:.3f}' if bb else '-'
    print(f'{fam:16s}{len(rs):13d}{len(comp):22d}{len(lb):9d}{len(g):17d}{len(n):7d}{len(nx):14d}  {s}')

# B3 distributions for context: how far is the typical set from 1?
print('\nB3. distribution of complete-set ask sums and of recorded bid sums (quantiles over frame-events)')
def q(xs, ps=(0, .1, .5, .9, 1)):
    xs = sorted(xs)
    return ' '.join(f'{xs[min(len(xs)-1, int(p*(len(xs)-1)+.5))]:.3f}' for p in ps) if xs else '-'
for fam, rs in sorted(by.items()):
    print(f'  {fam:16s} complete ask-sum min/10/50/90/max: {q([r["sumya"] for r in rs if r["ask_complete"]])}   | bid-sum (recorded legs): {q([r["sumyb"] for r in rs])}   | n_rec median {sorted(r["n_rec"] for r in rs)[len(rs)//2]} of N={rs[0]["N"]}')

# B4 persistence of any positive-net bid/ask row (consecutive frames per event)
print('\nB4. positive-net rows (net>0 after fees), with frame index; persistence = consecutive frames')
pos = [r for r in rows if (r['best_b'] and r['best_b'][0] > 0) or (r['ask_net'] and r['ask_net'][0] > 0)]
print('  count', len(pos))
for r in pos[:60]:
    kind = 'bid' if (r['best_b'] and r['best_b'][0] > 0) else 'ask'
    v = r['best_b'] if kind == 'bid' else r['ask_net']
    print(f'  {r["t"]} {r["event"][2:]:28s} {kind} net {100*v[0]:+.2f}c gross {100*v[1]:+.2f}c  legs rec {r["n_rec"]}/{r["N"]} C {v[3] if kind=="bid" else v[2]}')

print('\nB5. every frame-event with GROSS > 0 (before fees) that is NOT KXHORMUZMAX (that set is in crosstenor-611-nearmiss.py)')
gr = [r for r in rows if r['fam'] != 'KXHORMUZMAX' and ((r['best_b'] and r['best_b'][1] > 0) or (r['ask_net'] and r['ask_net'][1] > 0))]
print('  count', len(gr))
for r in gr:
    parts = []
    if r['best_b'] and r['best_b'][1] > 0: parts.append(f'BID gross {100*r["best_b"][1]:+.0f}c net {100*r["best_b"][0]:+.2f}c k={r["best_b"][2]} C={r["best_b"][3]}')
    if r['ask_net'] and r['ask_net'][1] > 0: parts.append(f'ASK gross {100*r["ask_net"][1]:+.0f}c net {100*r["ask_net"][0]:+.2f}c C={r["ask_net"][2]}')
    print(f'  {r["t"]} {r["event"][2:]:26s} ' + ' | '.join(parts))

# B6 sensitivity: Kalshi's published schedule rounds fee + position cost to a centicent (not to a whole cent), so the cent-rounded
# paper-broker fee above is an upper bound on the real fee. Re-run both locks with the UNROUNDED fee 0.07*P*(1-P) per contract
# (a lower bound on any taker fee) and with zero fee (maker multiplier 0 on these series; NOT executable as a lock).
print('\nB6. sensitivity to the fee model (all families, all frame-events): net>0 counts')
def raw(p): return 0.07 * p * (1 - p)
n_raw = n_zero = n_raw_c10 = 0; best_raw = None
for r in rows:
    i = r['i']
    ms = [m for m in frames[i]['markets'] if m['event'] == r['event'] and m.get('mx') == 1]
    legs = sorted([m for m in ms if m.get('yb')], key=lambda m: -m['yb'])
    for k in range(2, len(legs) + 1):
        S = legs[:k]; C = int(min(CAP, min(m.get('ybs') or 0 for m in S)))
        g = sum(m['yb'] for m in S) - 1
        fr = sum(raw(1 - m['yb']) for m in S)
        if g > 0: n_zero += 1
        if g - fr > 0:
            n_raw += 1
            if C >= 10: n_raw_c10 += 1
        if best_raw is None or g - fr > best_raw[0]: best_raw = (g - fr, g, k, C, r['t'], r['event'])
    if r['ask_complete']:
        A = [m for m in ms if m.get('ya') is not None]
        g = 1 - sum(m['ya'] for m in A); fr = sum(raw(m['ya']) for m in A)
        C = int(min(CAP, min(m.get('yas') or 0 for m in A)))
        if g > 0: n_zero += 1
        if g - fr > 0:
            n_raw += 1
            if C >= 10: n_raw_c10 += 1
        if best_raw is None or g - fr > best_raw[0]: best_raw = (g - fr, g, 0, C, r['t'], r['event'])
print(f'  gross>0 (zero-fee) subset/set observations: {n_zero}; net>0 with unrounded taker fee: {n_raw} (of which C>=10: {n_raw_c10}); best unrounded net {100*best_raw[0]:+.2f}c gross {100*best_raw[1]:+.1f}c k={best_raw[2]} C={best_raw[3]} @{best_raw[4]} {best_raw[5][2:]}')
