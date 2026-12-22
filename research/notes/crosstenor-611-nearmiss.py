#!/usr/bin/env python3
"""CROSSTENOR-611 section C: the only exclusive sets whose YES bids ever summed above $1 (KXHORMUZMAX-26DEC20 and a few
KXAAAGASCD<state> days). For each: persistence in 30-min frames, gross, fee under three fee models, and the depth from the
5-level episode books (data/episodes) when the event's legs are all in the book at that step.

Fee models (all on the NO purchase = hitting each YES bid; P = 1 - yes_bid):
  F1 cent-rounded, ceil(0.07*C*P*(1-P)) per leg order (the paper broker, engine/fees.py; conservative vs Kalshi's centicent)
  F2 unrounded 0.07*P*(1-P) per contract (lower bound on any taker fee)
  F3 zero (what a maker-only version with maker multiplier 0 would pay; NOT a lock: legs must be filled by resting orders)
Run: python3 -I research/notes/crosstenor-611-nearmiss.py
"""
import gzip, json, glob, math, os
from collections import defaultdict
from datetime import datetime, timezone
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FR = sorted(glob.glob(ROOT + '/data/snaps/*/*.json.gz'))
EPD = sorted(glob.glob(ROOT + '/data/episodes/*'))

def fee1(C, p): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0
def fee2(C, p): return 0.07 * C * p * (1 - p)

T = lambda ts: datetime.fromtimestamp(ts, timezone.utc).strftime('%m-%d %H:%MZ')
frames = [json.load(gzip.open(f)) for f in FR]

def best_subset(legs, C):
    """legs: list of (yb, size). top-k by bid; returns best net per set under F1/F2/F3 and k."""
    legs = sorted(legs, key=lambda x: -x[0])
    out = {}
    for name in ('F1', 'F2', 'F3'):
        best = None
        for k in range(2, len(legs) + 1):
            S = legs[:k]
            gross = sum(b for b, _ in S) - 1
            if name == 'F1': f = sum(fee1(C, 1 - b) for b, _ in S) / C
            elif name == 'F2': f = sum(fee2(C, 1 - b) for b, _ in S) / C
            else: f = 0.0
            if best is None or gross - f > best[0]: best = (gross - f, gross, k)
        out[name] = best
    return out

print('C1. KXHORMUZMAX-26DEC20 (7 days Dec 14-20, exactly one is the max-transit day) per 30-min frame: top-of-book bid-sum lock at C = min(100, smallest bid size in the subset)')
rows = []
for i, d in enumerate(frames):
    ms = [m for m in d['markets'] if m['event'] == 'K:KXHORMUZMAX-26DEC20']
    legs = [(m['yb'], m.get('ybs') or 0) for m in ms if m.get('yb')]
    if len(legs) < 2: continue
    srt = sorted(legs, key=lambda x: -x[0])
    # capacity-aware: choose k, C = min size of the subset (cap 100)
    best = None
    for k in range(2, len(srt) + 1):
        S = srt[:k]; C = int(min(100, min(s for _, s in S)))
        if C < 1: continue
        gross = sum(b for b, _ in S) - 1
        f1 = sum(fee1(C, 1 - b) for b, _ in S) / C; f2 = sum(fee2(C, 1 - b) for b, _ in S) / C
        cand = (gross - f1, gross, gross - f2, k, C)
        if best is None or cand[0] > best[0]: best = cand
    rows.append((i, T(d['ts']), sum(b for b, _ in legs), len(legs), best))
g = [r for r in rows if r[4] and r[4][1] > 0]
print(f'  frames with >=2 bids: {len(rows)}; gross>0 (sum of bids > 1): {len(g)}; net>0 under F1: {sum(1 for r in rows if r[4] and r[4][0]>0)}; net>0 under F2 (unrounded): {sum(1 for r in rows if r[4] and r[4][2]>0)}')
if g:
    flags = [bool(r[4] and r[4][1] > 0) for r in rows]
    runs = []; cur = 0
    for fl in flags:
        if fl: cur += 1
        else:
            if cur: runs.append(cur)
            cur = 0
    if cur: runs.append(cur)
    print(f'  gross>0 first {g[0][1]} (frame {g[0][0]}) last {g[-1][1]} (frame {g[-1][0]}); frames in that span {g[-1][0]-g[0][0]+1}; runs of consecutive gross>0 frames: {runs} (longest {max(runs)} = {max(runs)*30} min)')
    gs = [r[4][1] for r in g]; n1 = [r[4][0] for r in g]; n2 = [r[4][2] for r in g]
    print(f'  gross c: min {100*min(gs):.1f} median {100*sorted(gs)[len(gs)//2]:.1f} max {100*max(gs):.1f} | net F1 c: min {100*min(n1):.2f} median {100*sorted(n1)[len(n1)//2]:.2f} max {100*max(n1):.2f} | net F2 c: min {100*min(n2):.2f} median {100*sorted(n2)[len(n2)//2]:.2f} max {100*max(n2):.2f}')
    print('  best 5 frames by F1 net: ', [(r[1], f'net {100*r[4][0]:+.2f}c gross {100*r[4][1]:+.1f}c k={r[4][3]} C={r[4][4]}') for r in sorted(g, key=lambda r: -r[4][0])[:5]])

print('\nC2. depth from 5-level episode books (YES bids = what the NO buyer hits), legs of KXHORMUZMAX-26DEC20, per step, buy NO on all 7 legs at C = 25 / 100 contracts per leg')
allres = []
for day in EPD:
    meta = json.load(open(day + '/metadata.json'))['markets']
    for line in gzip.open(day + '/steps.jsonl.gz', 'rt'):
        s = json.loads(line)
        tk = [t for t in s['books'] if t.startswith('KXHORMUZMAX-26DEC20-')]
        if len(tk) < 7: continue
        res = {}
        for C in (25, 100):
            tot_gross = 0.0; fee_f1 = 0.0; ok = True; detail = []
            for t in tk:
                lv = s['books'][t].get('yes') or []
                need = C; got = 0.0
                for p, q in lv:
                    take = min(q, need); got += take * p; need -= take
                    if need <= 0: break
                if need > 0: ok = False; break
                vw = got / C; tot_gross += vw; fee_f1 += fee1(C, 1 - vw)
            if ok: res[C] = ((tot_gross - 1) - fee_f1 / C, tot_gross - 1)
        if res:
            allres.append((s['ts'], res))
            print(' ', T(s['ts']), ' '.join(f'C={c}: net {100*v[0]:+.2f}c (gross {100*v[1]:+.1f}c)' for c, v in res.items()))

r25 = [res[25] for _, res in allres if 25 in res]
print('  steps with all 7 legs deep enough for C=25:', len(r25), '| best net at C=25: %.2fc' % (100 * max(x[0] for x in r25)),
      '| steps with net>0 at C=25:', sum(1 for x in r25 if x[0] > 0), '| steps with gross>0 at C=25:', sum(1 for x in r25 if x[1] > 0))
