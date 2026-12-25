"""PASSTHROUGH-410 script 2 (bell E, 2026-12-25): fee arithmetic of the paper taker fee on the AAA/diesel books (candidates a and exit economics).
Run: python3 -I -W ignore research/notes/passthrough-20261225-e-fee-arithmetic.py   (reads engine/fees.py read-only and data/fills/*.jsonl, data/accounts/P4-*.json; no network)
PRE-DECLARED (before the first number printed):
  Claim F: some lot size C (1..1000) or price level P lowers the TAKER fee per contract by at least 0.10c below the fee of a plain 100-lot at the same price,
  beyond the smooth P(1-P) term, i.e. the ceil-to-the-cent structure is a lever of >= 0.10c.  Kill: max over (P in 0.01..0.99, C in 25..1000) of
  [fee/C at C=100 minus the minimum fee/C over C] < 0.10c  => rounding is not a lever.
  Claim G (exit): a fee-aware hold rule (exit only if fair < bid - fee(bid)) saves money relative to exiting whenever fair < bid.  Descriptive: the P4 ledger has 2 closed round trips.
"""
import sys, json, glob, math, statistics as st
sys.dont_write_bytecode = True
R = '/home/claude/kalshi-capital/'
sys.path.insert(0, R)
from engine.fees import kalshi_fee
from statistics import NormalDist
N = NormalDist()
cen = lambda x: 100.0 * x
print('== A. taker fee per contract (cents), engine/fees.py kalshi_fee (ceil to the cent per fill); last column = unrounded 0.07*P*(1-P) in cents')
Cs = (1, 2, 5, 10, 25, 50, 100, 149, 295, 1000)
Ps = (.02, .05, .10, .20, .30, .44, .50, .56, .80, .90, .97)
print('  P     ' + ''.join('C=%-6d' % c for c in Cs) + ' unrounded')
for p in Ps:
    print('  %.2f  ' % p + ''.join('%-8.3f' % (cen(kalshi_fee(p, c) / c)) for c in Cs) + ' %.3f' % (7 * p * (1 - p)))
print('\n== B. rounding overhead (cents per contract) = fee/C minus unrounded; bounded by 1c/C ==')
print('  P     ' + ''.join('C=%-6d' % c for c in Cs) + ' (bound 1/C c: ' + ' '.join('%.3f' % (100.0 / c / 100.0 * 100 / 100) for c in Cs) + ')')
for p in Ps:
    print('  %.2f  ' % p + ''.join('%-8.4f' % (cen(kalshi_fee(p, c) / c) - 7 * p * (1 - p)) for c in Cs))
print('\n== C. is any lot size a lever? best lot per price among C = 25..1000 vs a plain 100-lot (kill test for claim F) ==')
worst = 0.0; arg = None
rows = []
for p in [i / 100.0 for i in range(1, 100)]:
    f100 = cen(kalshi_fee(p, 100) / 100)
    best = min(range(25, 1001), key=lambda c: (kalshi_fee(p, c) / c, c))
    fb = cen(kalshi_fee(p, best) / best)
    gap = f100 - fb
    rows.append((p, f100, best, fb, gap))
    if gap > worst: worst, arg = gap, (p, best, f100, fb)
print('  max over P of [fee/ct at C=100 minus min fee/ct over C in 25..1000] = %.4f c at P=%.2f (best C=%d: %.4f c vs %.4f c at 100)' % (worst, arg[0], arg[1], arg[3], arg[2]))
for p in (.02, .05, .10, .25, .50, .75, .90, .97): 
    r = [x for x in rows if abs(x[0] - p) < 1e-9][0]
    print('  P=%.2f: C=100 %.4fc ; best C=%d %.4fc ; gap %.4fc' % (r[0], r[1], r[2], r[3], r[4]))
print('  claim F %s (gap %.4fc vs 0.10c bar)' % ('SURVIVES' if worst >= 0.10 else 'KILLED', worst))
print('\n== D. splitting a 100-lot into clips (fees are per fill, ceil per fill => splitting never helps) ==')
for p in (.05, .20, .50, .80):
    print('  P=%.2f: 1x100 $%.2f | 4x25 $%.2f | 10x10 $%.2f | 20x5 $%.2f | 100x1 $%.2f' % (p, kalshi_fee(p, 100), 4 * kalshi_fee(p, 25), 10 * kalshi_fee(p, 10), 20 * kalshi_fee(p, 5), 100 * kalshi_fee(p, 1)))
print('\n== E. fee per unit of centre-shift exposure (what a pass-through VIEW buys): rung at standardised distance z from the ladder centre ==')
print('   P = Phi(-z) (YES probability), density per unit of centre shift = phi(z)/sd ; cost columns in cents of probability; cost/phi = cents of cost per (unit of delta x sd)')
print('   z     P       fee(c, C=100)  phi(z)  fee/phi  (fee+0.5c)/phi  (fee+1.0c)/phi   (fee/phi relative to z=0)')
base = None
for z in (0, .25, .5, .75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0):
    p = N.cdf(-z); fee = cen(kalshi_fee(round(p, 4), 100) / 100); ph = N.pdf(z)
    if base is None: base = fee / ph
    print('  %.2f  %.4f   %.3f         %.4f   %.3f   %.3f           %.3f            %.2f' % (z, p, fee, ph, fee / ph, (fee + .5) / ph, (fee + 1.0) / ph, fee / ph / base))
bz = min((N.cdf(-z / 100.0) and ((cen(kalshi_fee(round(N.cdf(-z / 100.0), 4), 100) / 100) + 0.5) / N.pdf(z / 100.0), z / 100.0) for z in range(0, 301, 5)))
bz1 = min((((cen(kalshi_fee(round(N.cdf(-z / 100.0), 4), 100) / 100) + 1.0) / N.pdf(z / 100.0), z / 100.0) for z in range(0, 301, 5)))
print('  argmin_z of (fee + 0.5c half-spread)/phi: z = %.2f (%.3f) ; with 1.0c half-spread: z = %.2f (%.3f)' % (bz[1], bz[0], bz1[1], bz1[0]))
print('  break-even centre shift b* (cents) at the body (z=0) for ladder sd s: b* = (fee+half spread)/100 * s / phi(0)')
for lab, s in (('D at 2-6h to close, sd 0.4c', 0.4), ('W 5 days out, sd 1.6c', 1.6), ('W/M body, sd 3.0c', 3.0)):
    w = cen(kalshi_fee(0.5, 100) / 100) + 0.5
    print('   %-30s wall %.2fc (1.75c fee + 0.5c half-spread)  b* = %.3fc' % (lab, w, w / 100.0 * s / N.pdf(0)))
print('\n== F. P4 ledger fills (data/fills/*.jsonl, pod P4): recomputed fee vs ledger fee ==')
fills = []
for f in sorted(glob.glob(R + 'data/fills/*.jsonl')):
    for l in open(f):
        r = json.loads(l)
        if r['pod'] == 'P4': fills.append(r)
tot_exc = 0.0; tot_fee = 0.0
for r in fills:
    ref = kalshi_fee(r['px'], r['qty']); raw = 0.07 * r['qty'] * r['px'] * (1 - r['px'])
    tot_exc += r['fee'] - raw; tot_fee += r['fee']
    print('  %s %-4s %-44s qty %3d px %.2f ledger fee $%.2f engine $%.2f unrounded $%.4f  %s' % (r['bot'], r['side'], r['inst'].replace('K:', ''), r['qty'], r['px'], r['fee'], ref, raw, 'MATCH' if abs(ref - r['fee']) < 1e-9 else 'DIFF'))
print('  7 fills: ledger fees $%.2f, unrounded $%.4f, rounding excess $%.4f = %.2f%% of fees' % (tot_fee, tot_fee - tot_exc, tot_exc, 100 * tot_exc / tot_fee))
print('\n== G. the two closed P4-06 round trips (entry/exit fills above): fee share of the gross move ==')
rt = [('3.34 N, 295 ct', 295, .20, .44), ('3.36 N, 149 ct', 149, .40, .79)]
G = 0.0; Fe = 0.0; Fx = 0.0
for lab, q, e, x in rt:
    fe = kalshi_fee(e, q); fx = kalshi_fee(x, q); g = q * (x - e)
    G += g; Fe += fe; Fx += fx
    print('  %-16s gross $%.2f  entry fee $%.2f (%.2fc/ct)  exit fee $%.2f (%.2fc/ct)  fees = %.1f%% of gross' % (lab, g, fe, 100 * fe / q, fx, 100 * fx / q, 100 * (fe + fx) / g))
print('  both: gross $%.2f, entry fees $%.2f, exit fees $%.2f (%.1f%% of gross); holding to settlement would have saved the exit fee ONLY if the rung settled the way the bot first held it' % (G, Fe, Fx, 100 * Fx / G))
print('  the thesis-flip re-entry (118 YES @0.56 and 14 YES @0.19) paid a further $%.2f + $%.2f' % (kalshi_fee(.56, 118), kalshi_fee(.19, 14)))
print('\n== H. fee-aware exit rule (claim G): sell a long token at bid b (pays fee f(b)) only if fair < b - f(b)/C ; else hold (no exit fee at settlement) ==')
print('  bid    fee/ct at C=100 (c)   exit if fair <   i.e. hysteresis band (c)')
for b in (.05, .10, .20, .30, .44, .50, .60, .79, .90, .95):
    f = kalshi_fee(b, 100) / 100
    print('  %.2f   %.3f                 %.4f           %.3f' % (b, 100 * f, b - f, 100 * f))
print('\n== I. the paper per-cent ceil vs Kalshi\'s own rule (docs.kalshi.com fee_rounding, opened by MAKER-808): the real exchange rounds to 1e-6 and rebates the accumulated excess in cent steps, so the paper ceil can only OVERCHARGE small clips. Not an edge: it is the engine\'s accounting.')
