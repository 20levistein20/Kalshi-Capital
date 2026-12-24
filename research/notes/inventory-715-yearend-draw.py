"""INVENTORY-715 (stdlib only; run: python3 -I research/notes/inventory-715-yearend-draw.py <repo>; deterministic, bootstrap seed 715)

Pre-registered model (written before looking at the 2026 W2 print, which does not exist yet):
  W2 = the EIA week whose Friday falls in [Dec 29, Jan 4] (the Friday snapshot nearest the Dec 31 ad-valorem tax-assessment date);
  W1 = the week before it (Friday Dec 22-28).  Forecast of the first-print change in commercial crude stocks (Mbbl):
  expanding-window mean of the same-week changes of all earlier years, sd = max(2.5, expanding sd).
DATA: first-print weekly changes (Mbbl, builds +) read from pages opened in the session, source tag per row in SRC below.
Years 2014-2025 are ALL the years I fetched; none dropped. 2024 W2 is DERIVED (414.6 on 2025-01-03 minus 415.6 on 2024-12-27).
"""
import sys, math, random, json, gzip, glob
repo = sys.argv[1]
Phi = lambda z: 0.5*(1+math.erf(z/math.sqrt(2)))
YEARS = list(range(2014, 2026))
#           W1 (Fri 12/22-12/28)  W2 (Fri 12/29-1/4)
W = {2014: (-1.754, -3.062), 2015: (2.629, -5.09), 2016: (0.6, -7.1), 2017: (-4.6, -7.4), 2018: (0.0, -1.7), 2019: (-11.5, 1.2),
     2020: (-6.06, -8.01), 2021: (-3.6, -2.1), 2022: (0.7, 1.7), 2023: (1.837, -5.5), 2024: (-1.2, -1.0), 2025: (-1.9, -3.8)}
SRC = {2014: 'oilandgas360 week ended 12/26/14 (1,754) and 1/2/15 (3,062)', 2015: 'oilandgas360 12/25/15 +2,629; streetinsider 1/1/16 -5.09',
       2016: 'ogj 12/23/16 +0.6; ogj 12/30/16 -7.1', 2017: 'fedprimerate blog 12/22/17 -4.6M; 12/29/17 -7.4M', 2018: 'fedprimerate blog 12/28/18 "No Change"; fxstreet "virtually unchanged"; ogj 1/4/19 -1.7',
       2019: 'oilandgas360 12/27/19 -11.5; 1/3/20 +1.2', 2020: 'S&P 12/25/20 -6.06; S&P 1/1/21 -8.01', 2021: 'dtnpf 12/24/21 -3.6; oilandgas360 12/31/21 -2.1',
       2022: 'argaam 12/23/22 +0.7 (418.2->419.0); oilandgas360 12/30/22 +1.7', 2023: 'okenergytoday 12/22/23 +1.837; oilandgas360 12/29/23 -5.5',
       2024: 'okenergytoday 12/27/24 -1.2; DERIVED 1/3/25 -1.0', 2025: 'fedprimerate pdf 12/26/25 -1.9; rigzone 1/2/26 -3.8'}
def mean(x): return sum(x)/len(x)
def sd(x):
    m = mean(x); return math.sqrt(sum((v-m)**2 for v in x)/(len(x)-1))
def binom_tail_le(k, n, p=0.5):  # P(X<=k)
    return sum(math.comb(n, i)*p**i*(1-p)**(n-i) for i in range(k+1))
def wilson(k, n, z=1.96):
    ph = k/n; d = 1+z*z/n; c = ph+z*z/(2*n); h = z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n)); return ((c-h)/d, (c+h)/d)
rng = random.Random(715)
def boot_ci(x, f=mean, B=20000):
    xs = sorted(f([rng.choice(x) for _ in x]) for _ in range(B)); return xs[int(.025*B)], xs[int(.975*B)]
print('== A. Year-end weekly changes of EIA commercial crude (Mbbl, first print)')
print('year  W1      W2     source'); 
for y in YEARS: print(y, '%7.3f %7.3f  %s' % (W[y][0], W[y][1], SRC[y]))
for k, name in ((0, 'W1 (Fri 12/22-28)'), (1, 'W2 (Fri 12/29-1/4, contains the Dec-31 tax date)')):
    x = [W[y][k] for y in YEARS]
    neg = sum(v < 0 for v in x); le1 = sum(v <= -1.0 for v in x); le3 = sum(v <= -3.0 for v in x)
    lo, hi = boot_ci(x)
    print('%s: n=%d mean %.2f sd %.2f se %.2f t(mean=0) %.2f | boot95 mean [%.2f, %.2f] | negative %d/%d (sign test P=%.4f) | <=-1.0: %d/%d Wilson95 (%.2f,%.2f) | <=-3.0: %d/%d' %
          (name, len(x), mean(x), sd(x), sd(x)/math.sqrt(len(x)), mean(x)/(sd(x)/math.sqrt(len(x))), lo, hi, neg, len(x), binom_tail_le(len(x)-neg, len(x)), le1, len(x), *wilson(le1, len(x)), le3, len(x)))
print('W2 after dropping the single most extreme year (2020, -8.01): mean %.2f sd %.2f n=%d' % (mean([W[y][1] for y in YEARS if y != 2020]), sd([W[y][1] for y in YEARS if y != 2020]), 11))
print('W2 same-calendar years (Fri = Jan 1, i.e. 2016-01-01 and 2021-01-01): -5.09, -8.01')
# placebo: ordinary 2026 weeks from the P7 pair file (EIA levels read from an eia.gov cached page, thousand bbl)
ns = {}
src = open(repo+'/research/notes/code/p7_api_eia_pairs.py').read()
i0 = src.index('EIA = {'); i1 = src.index('}', i0); lv = eval(src[i0+6:i1+1])
ks = sorted(lv); ch = [(lv[ks[i]]-lv[ks[i-1]])/1000.0 for i in range(1, len(ks))]
print('\n== B. Placebo: all 2026 weeks 2026-01-02..2026-10-16 (n=%d): mean %.2f sd %.2f; share <= -1.0: %.2f; share <= -3.0: %.2f' % (len(ch), mean(ch), sd(ch), sum(v <= -1 for v in ch)/len(ch), sum(v <= -3 for v in ch)/len(ch)))
w2 = [W[y][1] for y in YEARS]
B = 20000; hits = 0
for _ in range(B):
    if mean([rng.choice(ch) for _ in w2]) <= mean(w2): hits += 1
print('P(mean of 12 random ordinary 2026 weeks <= W2 mean %.2f) = %.4f (bootstrap, %d draws; ordinary 2026 weeks are not seasonally matched, so this is a placebo, not a test)' % (mean(w2), hits/B, B))
print('\n== C. Walk-forward W2 forecast, expanding window from 2014 (forecast year -> prior years only)')
print('year  W2 actual  fcst  sd   err(model)  err(zero)  err(seed -1.0)')
em, e0, es = [], [], []
for j, y in enumerate(YEARS):
    if j < 3: continue
    tr = [W[t][1] for t in YEARS[:j]]; m = mean(tr); s = max(2.5, sd(tr)); a = W[y][1]
    em.append(a-m); e0.append(a); es.append(a+1.0)
    print(y, '%8.2f %8.2f %5.2f %9.2f %9.2f %9.2f' % (a, m, s, a-m, a, a+1.0))
rm = lambda e: math.sqrt(mean([v*v for v in e]))
print('n=%d  RMSE model %.2f | zero-change %.2f | seed-like -1.0 %.2f ; mean abs err model %.2f zero %.2f seed %.2f' % (len(em), rm(em), rm(e0), rm(es), mean([abs(v) for v in em]), mean([abs(v) for v in e0]), mean([abs(v) for v in es])))
dd = [abs(a)-abs(b) for a, b in zip(em, e0)]
print('paired |err| model - zero: mean %.2f, boot95 [%.2f, %.2f], model better in %d of %d years' % (mean(dd), *boot_ci(dd), sum(v < 0 for v in dd), len(dd)))
def fee(p, C=100): return math.ceil(round(0.07*C*p*(1-p)*100, 6))/100.0   # dollars, whole order, rounded up to the cent
print('\n== D. Ladder economics under an ASSUMED seed (the seed at the 2027-01-06 listing is unknown; 12-23 and 12-30 seeds were ~422.0, sd ~3.4-3.9)')
print('Rule: buy NO on the rung at the seed median m* (YES settles on level > K; NO wins iff change <= m*), 100 contracts, taker, hold to settlement; trade only if model P(NO) - cost - fee >= 0.05.')
print('model for year y = expanding-window W2 mean/sd (as above); outcome = actual W2 change; cost = 0.50 + half-spread; fee = ceil(0.07*C*p*(1-p)) per 100.')
for half in (0.05, 0.005):
    print('-- half-spread %.3f (%s)' % (half, 'seed-style 10c-wide book' if half == 0.05 else '1c-wide book'))
    print('   seed median m*  trades  wins  mean net/contract  boot95')
    for ms in (-0.5, -1.0, -1.5, -2.0, -3.0, -4.0):
        pl = []; wins = 0
        for j, y in enumerate(YEARS):
            if j < 3: continue
            tr = [W[t][1] for t in YEARS[:j]]; m = mean(tr); s = max(2.5, sd(tr))
            pno = Phi((ms-m)/s); cost = 0.5+half; f = fee(cost)/100.0
            if pno-cost-f >= 0.05:
                win = 1.0 if W[y][1] <= ms else 0.0; wins += win; pl.append(win-cost-f)
        if pl:
            lo, hi = boot_ci(pl); print('   %5.1f %8d %5d %12.3f      [%.3f, %.3f]' % (ms, len(pl), wins, mean(pl), lo, hi))
        else: print('   %5.1f %8d' % (ms, 0))
print('fee check: C=100 at p=0.55 -> $%.2f (%.2fc/contract); p=0.505 -> $%.2f; p=0.10 -> $%.2f' % (fee(.55), fee(.55), fee(.505), fee(.10)))
print('\n== E. The live ladder KXEIACRUDEW-26DEC30 (week ending Dec 25; W1; 12 rungs read by connector get_event_odds 2026-12-24T04:18:06Z)')
ev = json.load(open(repo+'/research/notes/inventory-715-eiacrudew-26dec30-event-20261224.json'))
rows = []
for m in ev['markets']:
    k = int(m['ticker'].split('-T')[1]); yb = float(m['yes_bid_dollars']); ya = float(m['yes_ask_dollars']); rows.append((k, yb, ya))
rows.sort(); mids = {k: (b+a)/2 for k, b, a in rows}
def fit(sd_fixed=None):
    bestv = None
    for c in range(41500, 43000, 5):
        for s in ([sd_fixed*10] if sd_fixed else range(20, 70)):
            sdv = s/10; err = sum((v-(1-Phi((k-c/100)/sdv)))**2 for k, v in mids.items())
            if bestv is None or err < bestv[0]: bestv = (err, c/100, sdv)
    return bestv
bf = fit(); print('free fit of the 12 rung mids: centre %.2f sd %.2f rms %.3f' % (bf[1], bf[2], math.sqrt(bf[0]/12)))
L = 423.309
print('last print L = %.3f (week ending Dec 18, 12-23 first print); implied change at the seed centre %.2f' % (L, bf[1]-L))
for k, b, a in rows: print('  T%d yes bid %.2f ask %.2f  (spread %.0fc)' % (k, b, a, (a-b)*100))
x1 = [W[y][0] for y in YEARS]; m1, s1 = mean(x1), sd(x1)
print('W1 model (all 12 years, in-sample, N(mean, sd)): mean %.2f sd %.2f -> P(level > 422) = %.3f vs YES ask 0.55 / bid 0.45; P(> 424) = %.3f vs ask .35/bid .25; P(> 420) = %.3f vs ask .76/bid .66' %
      (m1, s1, 1-Phi((422-L-m1)/s1), 1-Phi((424-L-m1)/s1), 1-Phi((420-L-m1)/s1)))
print('=> W1 sits within about one spread of the seed: no trade claimed for the live DEC30 event.')

print('\n== F. Recency, shrinkage arithmetic and capacity (W2)')
for lab, ys in (('all 12 (2014-25)', YEARS), ('last 7 (2019-25)', YEARS[-7:]), ('last 5 (2021-25)', YEARS[-5:]), ('first 7 (2014-20)', YEARS[:7])):
    x = [W[y][1] for y in ys]; print('  W2 %-18s n=%2d mean %6.2f sd %.2f  <=-1.0: %d/%d' % (lab, len(x), mean(x), sd(x), sum(v <= -1 for v in x), len(x)))
M, S = mean(w2), sd(w2)
print('Model: W2 change ~ N(-3.49, 3.25) shrunk toward the seed median m* = -1.0 by lambda (lambda=1 no shrink); sd = 3.25 + 0.5*(1-lambda)... held at max(3.25, 3.5) for lambda<1')
print(' lambda  model mean  sd    P(NO wins)   edge @10c-wide seed (cost .55, fee 1.74c)   edge @1c-wide (cost .505, fee 1.75c)')
for lam in (1.0, 0.75, 0.5, 0.25, 0.0):
    mm = -1.0*(1-lam)+M*lam; ss = S if lam == 1.0 else max(S, 3.5); p = Phi((-1.0-mm)/ss)
    print(' %5.2f %9.2f %6.2f %9.3f %18.3f %32.3f' % (lam, mm, ss, p, p-0.55-fee(0.55)/100*1.0, p-0.505-fee(0.505)/100))
mbe = -1.0-(0.55+fee(.55)/100-0.5)/0.3989*0+0  # placeholder replaced below
z = 0.0
lo_, hi_ = -3.0, 3.0
for _ in range(60):
    z = (lo_+hi_)/2
    if Phi(z) < 0.55+fee(.55)/100: lo_ = z
    else: hi_ = z
print('break-even model mean at m* = -1.0, sd 3.25, 10c-wide seed: %.2f (z = %.3f)' % (-1.0-z*3.25, z))
print('capacity: worst-case loss cap 0.5%% of $100,000 = $500 per market; NO cost 0.55 -> %d contracts; seed depth 200 per rung on 12-30 (5 adjacent NO rungs = ~1,000) -> binding cap is $500 risk, one ladder = one subject' % int(500/0.55))
print('expected $ at lambda 1.0 / 0.5 with 900 contracts: %.0f / %.0f ; at lambda 0 : %.0f' % (900*(Phi((-1.0-M)/S)-0.55-0.0174), 900*(Phi((-1.0-(-1.0*0.5+M*0.5))/3.5)-0.55-0.0174), 900*(0.5-0.55-0.0174)))
print('MDE: one live event per year (n_eff = 1/yr); historical n=12 years, se of the mean %.2f -> 80%%-power one-sided MDE of the W2 mean %.2f Mbbl' % (S/math.sqrt(12), 2.486*S/math.sqrt(12)))
print('pre-registered 2027-01-06 print (week ending Jan 1): point %.1f, 80%% interval [%.1f, %.1f] (N(-3.49, 3.25)); P(change <= -1.0) = %.2f' % (M, M-1.2816*S, M+1.2816*S, Phi((-1.0-M)/S)))

print('\n== G. Does a big W1 draw front-load the effect (W2 on W1)?  n=12')
x = [W[y][0] for y in YEARS]; yv = [W[y][1] for y in YEARS]
mx, my = mean(x), mean(yv)
sxx = sum((a-mx)**2 for a in x); sxy = sum((a-mx)*(b-my) for a, b in zip(x, yv)); syy = sum((b-my)**2 for b in yv)
b = sxy/sxx; r = sxy/math.sqrt(sxx*syy); res = [b_-(my+b*(a-mx)) for a, b_ in zip(x, yv)]
se = math.sqrt(sum(v*v for v in res)/(len(x)-2)/sxx)
print('W2 = a + b*W1: b %.3f (se %.3f), corr %.2f, n=%d  -> W1 carries no usable information about W2 (|t| = %.2f)' % (b, se, r, len(x), abs(b/se)))
