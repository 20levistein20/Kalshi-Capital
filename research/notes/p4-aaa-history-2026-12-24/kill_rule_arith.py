# Arithmetic around the PASSTHROUGH-405 kill rule. Changes NO threshold. Run from repo root: python3 -I <this file>
# Predictions below are COPIED from research/ideas/PASSTHROUGH-405.md (table, written 2026-12-22 before these two prints were read);
# observed brackets are from gas_prints.csv in this directory.
import csv, statistics as st
D = 'research/notes/p4-aaa-history-2026-12-24/'
G = {r['date']: (float(r['lo']), float(r['hi'])) for r in csv.DictReader(open(D + 'gas_prints.csv'))}
pred = {  # rule -> {date: value}
 'R random walk (last print 12-21 = 3.3424)': {'2026-12-22': 3.3424, '2026-12-23': 3.3424},
 'E exp margin 0.75': {'2026-12-22': 3.3385, '2026-12-23': 3.3356},
 'E exp margin 0.93': {'2026-12-22': 3.3426, '2026-12-23': 3.3448},
 'E exp margin 1.014 (7-day)': {'2026-12-22': 3.3468, '2026-12-23': 3.3530},
 'S slew 1.15c/day': {'2026-12-22': 3.3539, '2026-12-23': 3.3654},
 'slew 2.3c/day (rockets)': {'2026-12-22': 3.3654, '2026-12-23': 3.3884},
 'full lag-6 pass-through': {'2026-12-22': 3.4296, '2026-12-23': 3.4721},
 'L ladder D22 crossing (04:57Z frame)': {'2026-12-22': 3.3524},
}
print('observed brackets (lo, hi] and mid:')
for d in ('2026-12-21', '2026-12-22', '2026-12-23'): lo, hi = G[d]; print('  %s (%.4f, %.4f] mid %.4f' % (d, lo, hi, (lo+hi)/2))
print('\nrule predictions vs observed bracket (error = pred - mid, c; "in" = prediction inside the bracket):')
for r, p in pred.items():
    cells = []
    for d, v in p.items():
        lo, hi = G[d]; cells.append('%s pred %.4f err %+.2fc %s' % (d[5:], v, (v-(lo+hi)/2)*100, 'in' if lo < v <= hi else ('above' if v > hi else 'below')))
    print('  %-44s %s' % (r, ' | '.join(cells)))
mid = lambda d: sum(G[d])/2
p21, p22, p23 = mid('2026-12-21'), mid('2026-12-22'), mid('2026-12-23')
print('\nrealised up-moves: 12-22 %+.2fc, 12-23 %+.2fc (mean %.2fc/day; 1.11c = the 405 fall speed, so %.2fx)' % ((p22-p21)*100, (p23-p22)*100, (p23-p21)*50, (p23-p21)*50/1.11))
print('\nWHAT THE 12-28 THRESHOLDS NOW REQUIRE (thresholds unchanged: beats ladder > 3.393, supported >= 3.405, falsified <= 3.380), from the 12-23 mid %.4f, 5 days to 12-28:' % p23)
for lab, x in (('S beats L: x > 3.393', 3.393), ('supported: x >= 3.405', 3.405), ('falsified: x <= 3.380', 3.380), ('S point 3.4229', 3.4229), ('L 3.3633', 3.3633)):
    need = (x-p23)*100
    print('  %-26s needs %+5.2fc over 5 days = %+.2fc/day  (%.2fx the 1.11c fall speed)' % (lab, need, need/5, need/5/1.11))
print('  rule 2 rockets (p22 mid %.4f, 6 days to 12-28): r = ((x-p22)/6)/1.11c;  r=0.5 at x=%.4f, r=1.5 at x=%.4f; S point 3.4229 -> r=%.2f; x=3.393 -> r=%.2f; x=3.405 -> r=%.2f' % (
    p22, p22+0.5*1.11*6/100, p22+1.5*1.11*6/100, ((3.4229-p22)*100/6)/1.11, ((3.393-p22)*100/6)/1.11, ((3.405-p22)*100/6)/1.11))
print('  bracket-width caveat: p22 is a 0.5c bracket so r carries about +-%.2f of rounding' % ((0.25/6)/1.11))
print('  (the settled-bracket midpoint of the 12-28 D rung carries the same +-0.25c rounding)')
