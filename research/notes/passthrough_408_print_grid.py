"""PASSTHROUGH-408 - does AAA's print precision / the 0.5c strike grid create a tie, rounding or threshold-grid
mispricing on the AAA day-ahead ladders (KXAAAGASD / KXDIESELD)?

PRE-DECLARED (written before any number below was printed).  Premise under test: "AAA prints at 0.1c, so a
'strictly greater than K' rung on a 0.5c grid has a tie mass (print == K resolves NO) that continuous-price
quoters ignore, i.e. each at-the-money rung is worth about half a print tick of density too much YES".
  T1  settlement convention: for every date with BOTH an exact AAA figure (research/notes/passthrough-406-fixture-
      2026-12-22.json, 4-dp values read from AAA pages by the 406 author) and a Kalshi rung bracket
      (p4-aaa-history-2026-12-24/gas_prints.csv, built from connector `result` fields), count the dates where
      rounding the figure to 3 dp would change a rung result ("discriminating dates") and how many of them the
      Kalshi bracket matches under 4-dp vs 3-dp reading.
  T2  tie mass: share of distinct 4-dp prints exactly on the 0.5c strike lattice, and the position of each print
      inside its half-cent bin (10 cells, chi-square against uniform) - is there a lattice-hugging pattern?
  T3  size of the effect if it existed: on every D event frame in the last 3 h before close (data/snaps),
      the steepest adjacent-rung density d = (mid_k - mid_k+1)/0.5c (probability per cent) and the probability
      shift of half a print tick (0.005c for a 4-dp print, 0.05c for the hypothesised 3-dp print) versus the
      one-way wall (taker fee at C=30 plus half the quoted spread at that rung).
  KILL (declared): REJECT the premise if T1 shows the settlement uses the 4-dp figure (>= 3 discriminating dates,
      all matching 4-dp) OR if the half-tick shift in T3 is below the wall on every event.  Reopen only if a
      discriminating date ever resolves like the 3-dp reading.
Reads only repo files; descriptive (no forecasting, so no look-ahead issue).
Run: python3 -I -W ignore research/notes/passthrough_408_print_grid.py   (from the repo root; stdlib + engine/fees.py)
"""
import csv, glob, gzip, json, math, os, re, sys, collections
sys.path.insert(0, os.getcwd())
from engine.fees import kalshi_fee

fx = json.load(open('research/notes/passthrough-406-fixture-2026-12-22.json'))
vals = collections.defaultdict(set)
for x in fx['aaa']:
    vals[x['date']].add(x['value'])
rows = list(csv.DictReader(open('research/notes/p4-aaa-history-2026-12-24/gas_prints.csv')))
br = {r['date']: (round(float(r['lo']), 4), round(float(r['hi']), 4)) for r in rows}

print('=' * 100)
print('T1. settlement convention: 4-dp figure vs 3-dp rounding, against the Kalshi rung bracket (lo, hi]')
disc = []
cnt = 0
for dt in sorted(vals):
    if dt not in br or dt < '2026-10-27':
        continue
    lo, hi = br[dt]
    if hi - lo > 0.0051 or hi - lo < 0.0049:      # keep only exact 0.5c brackets (a rung pair either side)
        continue
    for v in sorted(vals[dt]):
        cnt += 1
        r3 = round(v + 1e-9, 3)
        in4 = lo < v <= hi + 1e-9
        in3 = lo < r3 <= hi + 1e-9
        if in4 != in3:
            disc.append((dt, v, r3, (lo, hi), in4, in3))
print('dates with an exact 4-dp figure and a 0.5c Kalshi bracket: %d' % cnt)
print('discriminating dates (3-dp rounding would put the figure outside the Kalshi bracket): %d' % len(disc))
for d in disc:
    print('  %s figure %.4f -> 3dp %.3f  bracket (%.3f,%.3f]  4dp inside: %s   3dp inside: %s' % (d[0], d[1], d[2], d[3][0], d[3][1], d[4], d[5]))
print('matches under 4-dp: %d of %d; under 3-dp: %d of %d' % (sum(1 for d in disc if d[4]), len(disc), sum(1 for d in disc if d[5]), len(disc)))
allin4 = sum(1 for dt in vals if dt in br and dt >= '2026-10-27' and 0.0049 < br[dt][1]-br[dt][0] < 0.0051 for v in vals[dt] if br[dt][0] < v <= br[dt][1]+1e-9)
print('all %d exact-bracket dates: 4-dp figure inside bracket on %d' % (cnt, allin4))

print('=' * 100)
print('T2. tie mass and position inside the half-cent bin (distinct dated 4-dp figures, 2025-10..2026-12)')
fig = {}
four_months = ('2025-10', '2025-11', '2025-12', '2026-08', '2026-09', '2026-10', '2026-11', '2026-12')
# months where >= 80% of the fixture's values carry a 4th decimal (Feb-Jul 2026 are 3-dp press releases, so they
# are excluded; inside the kept months a value that ends in 0 is a 4-dp figure that happens to end in 0, so it
# is kept - filtering on "has a 4th decimal" would delete exactly the lattice ties being counted)
for dt, s in vals.items():
    if dt[:7] in four_months:
        fig[dt] = sorted(s)[-1]
n = len(fig)
lat = sum(1 for v in fig.values() if abs((v * 10000) % 50) < 1e-6 or abs((v * 10000) % 50 - 50) < 1e-6)
print('distinct dates in the 4-dp months: %d; exactly on the 0.5c lattice: %d (expected under uniform 4-dp: %.1f)' % (n, lat, n / 50.0))
cells = [0] * 10
for v in fig.values():
    pos = ((v * 10000) % 50) / 50.0
    cells[min(9, int(pos * 10))] += 1
exp = n / 10.0
chi = sum((c - exp) ** 2 / exp for c in cells)
print('position inside the 0.5c bin, 10 cells: %s' % cells)
print('chi-square vs uniform %.2f (9 dof; 5%% critical 16.9)' % chi)
last = collections.Counter(int(round(v * 10000)) % 10 for v in fig.values())
print('last-digit counts (data-quality check): %s' % [last.get(i, 0) for i in range(10)])
within = sum(1 for v in fig.values() if 0 < ((v * 10000) % 50) <= 5)
print('prints within 0.05c ABOVE a strike (where a 3-dp rounding would have flipped the rung): %d of %d = %.1f%%' % (within, n, 100.0 * within / n))

print('=' * 100)
print('T3. size of a half-tick effect on the D ladders (last 3 h before close, two-sided rungs, spread <= 4c)')
def parse(i):
    m = re.match(r'K:(KXAAAGASD|KXDIESELD)-(\w+)-T?([\d.]+)$', i)
    return (m.group(1), m.group(2), float(m.group(3))) if m else None
best = {}      # event -> (density per c, frame ts, strike lo, mid_lo, mid_hi, wall_c)
nfr = 0
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    ev = collections.defaultdict(dict)
    for x in d['markets']:
        p = parse(x['id'])
        if not p or x.get('close') is None:
            continue
        lead = x['close'] - d['ts']
        if not (0 <= lead <= 3 * 3600):
            continue
        yb, ya = x.get('yb'), x.get('ya')
        if yb is None or ya is None or ya - yb > 0.04 or ya <= yb - 1e-9:
            continue
        ev[(p[0], p[1])][p[2]] = (yb, ya)
    for k, rg in ev.items():
        ks = sorted(rg)
        for a, b in zip(ks, ks[1:]):
            if abs((b - a) - 0.005) > 1e-6:
                continue
            ma, mb = sum(rg[a]) / 2, sum(rg[b]) / 2
            dens = (ma - mb) / 0.5
            if 0.25 < ma < 0.9 or 0.1 < mb < 0.75:           # a rung in the body, not a floor-tick wing
                mid = (ma + mb) / 2
                fee_c = kalshi_fee(mid, 30) / 30.0 * 100
                hs = ((rg[a][1] - rg[a][0]) + (rg[b][1] - rg[b][0])) / 4 * 100
                wall = fee_c + hs
                if k not in best or dens > best[k][0]:
                    best[k] = (dens, d['ts'], a, ma, mb, wall)
        nfr += 1
print('frames scanned with a D event inside 3 h of close: %d' % nfr)
print('%-26s %-9s %-8s %-10s %-9s %-14s %-14s %-8s' % ('event', 'density', 'strike', 'mid lo/hi', 'wall (c)', 'shift 0.005c', 'shift 0.05c', 'verdict'))
anyabove = False
for k in sorted(best, key=lambda z: z[1]):
    dens, ts, a, ma, mb, wall = best[k]
    s4 = dens * 0.005 * 100       # probability points (cents of probability) per half 4-dp tick
    s3 = dens * 0.05 * 100
    v = 'below wall' if s3 < wall else 'ABOVE wall (hypothetical 3-dp tick only)'
    if s4 >= wall:
        anyabove = True
    print('%-26s %-9.2f %-8.3f %.2f/%.2f   %-9.2f %-14.2f %-14.2f %s' % ('%s %s' % k, dens, a, ma, mb, wall, s4, s3, v))
print('half-tick (0.005c) shift above the wall on any event: %s' % anyabove)
