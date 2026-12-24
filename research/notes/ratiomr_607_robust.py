"""RATIOMR-607 step 3: robustness, funding, sizing and trigger arithmetic for the multi-month gold/silver rule measured in
ratiomr_607_longrun.py. Same data, same seed discipline. Run from the repo root:  python3 -I research/notes/ratiomr_607_robust.py
Everything here is a SENSITIVITY of the pre-registered MAIN cell (W=120, z>=2.0, H=6, entries from 1973-01); nothing is re-tuned.
The one exploratory cell not in the pre-registration (side split) is labelled EXPLORATORY."""
import csv, math, json
import numpy as np
SEED = 6070
rng = np.random.default_rng(SEED)
COST = 4 * 12.0 + 0.83 + 1.89          # bps, 50.72

def load(path, d, p):
    return {r[d][:7]: float(r[p]) for r in csv.DictReader(open(path))}
au = load('research/notes/ratiomr_607_gold_monthly_processed.csv', 'Date', 'Price')
ag = load('research/notes/ratiomr_607_silver_monthly.csv', 'date', 'price_usd_per_troy_ounce')
months = [m for m in sorted(set(au) & set(ag)) if m >= '1960-01']
x = np.array([math.log(au[m] / ag[m]) for m in months])
idx = {m: i for i, m in enumerate(months)}

def zscores(x, W):
    z = np.full(len(x), np.nan)
    for t in range(W, len(x)):
        h = x[t - W:t]; z[t] = (x[t] - h.mean()) / h.std(ddof=1)
    return z
def walk(x, W, zin, H, first):
    z = zscores(x, W); out = []; t = first
    while t < len(x) - 1 - H - 1:
        if not np.isnan(z[t]) and abs(z[t]) >= zin:
            e, xi = t + 1, t + 1 + H
            path = -np.sign(z[t]) * 1e4 * (x[e:xi + 1] - x[e])
            out.append(dict(t=t, side=int(np.sign(z[t])), z=z[t], pnl=path[-1], mae=min(0.0, path.min()), mfe=max(0.0, path.max())))
            t = xi
        else:
            t += 1
    return out
i73, i83, i90 = idx['1973-01'], idx['1983-01'], idx['1990-01']
main = walk(x, 120, 2.0, 6, i73)
P = lambda tr: np.array([q['pnl'] for q in tr])
print("MAIN cell trades: n=%d mean %+.0f median %+.0f hit %d/%d" % (len(main), P(main).mean(), np.median(P(main)), (P(main) > 0).sum(), len(main)))

print("\n--- A. outlier / sub-period / independence checks (MAIN cell) ---")
p = P(main)
loo = [np.delete(p, i).mean() for i in range(len(p))]
print("leave-one-out mean range: %+.0f .. %+.0f ; drop the 1979-12 Hunt-era trade (+8213): mean %+.0f (n=%d)" % (min(loo), max(loo), np.delete(p, [i for i, q in enumerate(main) if months[q['t']] == '1979-12']).mean(), len(p) - 1))
s = np.sort(p); print("10%%-trimmed mean %+.0f ; worst trade %+.0f ; best %+.0f" % (s[1:-1].mean() if len(s) > 4 else float('nan'), s[0], s[-1]))
for lab, first in (("entries from 1983-01 (z window fully post-1973)", i83), ("entries from 1990-01", i90)):
    tr = walk(x, 120, 2.0, 6, first); pp = P(tr)
    bs = np.array([rng.choice(pp, len(pp)).mean() for _ in range(4000)])
    print("%-52s n=%d mean %+.0f median %+.0f hit %d/%d boot95 [%+.0f, %+.0f]" % (lab, len(tr), pp.mean(), np.median(pp), (pp > 0).sum(), len(pp), *np.quantile(bs, [.025, .975])))
# clusters: trades within 24 months of each other are one episode
cl = []; last = None
for q in main:
    if last is None or q['t'] - last > 24: cl.append([q])
    else: cl[-1].append(q)
    last = q['t']
cm = np.array([np.mean([q['pnl'] for q in c]) for c in cl])
print("calendar clusters (trades <= 24 months apart merged): %d ; cluster-mean P&L: %s ; mean of clusters %+.0f, positive %d/%d" % (
    len(cl), " ".join("%s:%+.0f" % (months[c[0]['t']][:4], np.mean([q['pnl'] for q in c])) for c in cl), cm.mean(), (cm > 0).sum(), len(cm)))
print("INDEPENDENT episodes at the entry threshold (z>=2, H=6): %d trades, %d clusters" % (len(main), len(cl)))

print("\n--- B. EXPLORATORY side split (not pre-registered; motivated by the funding sign, but seen after the outcomes) ---")
for sd_, nm in ((1, "short gold / long silver (ratio high)"), (-1, "long gold / short silver (ratio low)")):
    tr = [q for q in main if q['side'] == sd_]; pp = P(tr)
    print("%-40s n=%d mean %+.0f median %+.0f hit %d/%d ; ex-1979-12: mean %+.0f" % (nm, len(tr), pp.mean(), np.median(pp), (pp > 0).sum(), len(pp),
          np.mean([q['pnl'] for q in tr if months[q['t']] != '1979-12'])))

print("\n--- C. sign-flip RW null for the forward-regression slope (all months, W=120, entries from 1973-01) ---")
def slope(xx, H, first):
    z = zscores(xx, 120)
    ts = [t for t in range(first, len(xx) - 1 - H) if not np.isnan(z[t])]
    yv = np.array([xx[t + 1 + H] - xx[t + 1] for t in ts]) * 1e4; zv = np.array([z[t] for t in ts])
    zc = zv - zv.mean(); return (zc @ (yv - yv.mean())) / (zc @ zc)
d = np.diff(x)
for H in (1, 2, 3, 6, 12, 24):
    obs = slope(x, H, i73)
    nul = []
    for _ in range(600):
        sg = rng.choice([-1.0, 1.0], len(d)); xs = np.concatenate([[x[0]], x[0] + np.cumsum(d * sg)]); nul.append(slope(xs, H, i73))
    nul = np.array(nul)
    print("H=%2d  observed slope %+.0f bps per unit z ; null mean %+.0f sd %.0f ; p(null <= obs) = %.3f" % (H, obs, nul.mean(), nul.std(), float(np.mean(nul <= obs))))

print("\n--- D. dose-response: non-overlapping 6-month windows, W=120, from 1973-01, forward 6-month ratio change by z bin ---")
z = zscores(x, 120)
ts = [t for t in range(i73, len(x) - 8, 7) if not np.isnan(z[t])]
fw = {t: 1e4 * (x[t + 7] - x[t + 1]) for t in ts}
bins = [(-9, -1.5), (-1.5, -0.5), (-0.5, 0.5), (0.5, 1.5), (1.5, 9)]
for lo, hi in bins:
    v = [fw[t] for t in ts if lo <= z[t] < hi]
    print("  z in [%+.1f, %+.1f): n=%2d mean forward change of ln(Au/Ag) %+.0f bps (negative = ratio falls)" % (lo, hi, len(v), np.mean(v) if v else float('nan')))

print("\n--- E. adverse excursion inside the 6-month hold (monthly marks; the bot ladder halves at -10% and retires at -15% of bot equity) ---")
mae = np.array([q['mae'] for q in main]); 
print("MAE (bps of one leg) mean %.0f, median %.0f, worst %.0f, share of trades with MAE worse than -1000 bps: %d/%d" % (mae.mean(), np.median(mae), mae.min(), (mae < -1000).sum(), len(mae)))

print("\n--- F. funding: net P&L per trade under carry scenarios (bps of one leg; 6 months = 182 days) ---")
cases = [("no funding", 0.0), ("real rule, measured mean (+2.39 bps/day to long-silver/short-gold)", 2.39), ("real rule, first-day (+12.44)", 12.44), ("paper rule, 4.4-day mean (+14.0)", 14.0),
         ("adverse: real rule reversed (-2.39)", -2.39), ("adverse: paper reversed (-14.0)", -14.0)]
for nm, c in cases:
    net = []
    for q in main:
        carry = c * 182 * (1 if q['side'] == 1 else -1)     # side +1 = short gold/long silver collects c when c>0
        net.append(q['pnl'] - COST + carry)
    net = np.array(net)
    print("  %-70s mean net %+6.0f  median %+6.0f  positive %2d/%d" % (nm, net.mean(), np.median(net), (net > 0).sum(), len(net)))
print("  break-even carry on the low-ratio side (long gold pays): MAIN mean gross %+.0f minus cost %.1f = %.0f bps / 182 d = %.1f bps/day ; excluding 1979-12: %.1f bps/day" % (
    np.mean([q['pnl'] for q in main if q['side'] == -1]), COST, np.mean([q['pnl'] for q in main if q['side'] == -1]) - COST,
    (np.mean([q['pnl'] for q in main if q['side'] == -1]) - COST) / 182,
    (np.mean([q['pnl'] for q in main if q['side'] == -1 and months[q['t']] != '1979-12']) - COST) / 182))

print("\n--- G. capacity and dollars (fund/risk.py stress rule, config idio gold 3%, silver 7%, pod $100,000) ---")
cap = 100000.0
n_mkt_ag = 0.005 * cap / 0.07; n_mkt_au = 0.005 * cap / 0.03; n_subj = 0.015 * cap / (0.07 + 0.03)
print("per-market limit: silver %.0f, gold %.0f ; per-subject pair stress 0.10 x N <= %.0f -> N <= %.0f ; cash-collateralised bot of $10,000 with two legs: N <= $5,000 per leg" % (n_mkt_ag, n_mkt_au, 0.015 * cap, n_subj))
N = min(n_mkt_ag, 5000.0)
fr = {}
for lab, first in (("1973-", i73), ("1990-", i90)):
    tr = walk(x, 120, 2.0, 6, first); yrs = (len(x) - first) / 12
    gm = P(tr).mean()
    fr[lab] = (len(tr), yrs, gm)
    print("  MAIN z>=2 H=6 entries %s: %d trades in %.1f years = %.2f per year ; mean gross %+.0f bps -> per trade at N=$%d: $%.0f gross, $%.0f net of the %.1f bps wall ; per year $%.0f net" % (
        lab, len(tr), yrs, len(tr) / yrs, gm, N, gm * N / 1e4, (gm - COST) * N / 1e4, COST, (gm - COST) * N / 1e4 * len(tr) / yrs))
tr15 = walk(x, 120, 1.5, 6, i73); yrs = (len(x) - i73) / 12
print("  z>=1.5 H=6 since 1973: %d trades = %.2f/yr, mean gross %+.0f -> per year $%.0f net at N=$%d" % (len(tr15), len(tr15) / yrs, P(tr15).mean(), (P(tr15).mean() - COST) * N / 1e4 * len(tr15) / yrs, N))
print("  for scale: one weekly-ranking drawdown floor is 1% of $100,000 = $1,000; Amber is 2.5% = $2,500")

print("\n--- H. where is the trigger now ---")
x_now_m = x[-1]; w = x[-120:]
mu, sd = w.mean(), w.std(ddof=1)
# W=120 window for the next signal month = the last 120 months through 2026-11 (current month excluded when it is decided)
cg = json.load(open('data/cache/perp_candles.json'))['candles']
g = cg['KXGOLDPERP'][-1]; s = cg['KXSILVERPERP'][-1]
ratio_perp = (g[4] / 0.001) / (s[4] / 0.1)
print("monthly avg ratio 2026-11 %.1f; 120-month mean ratio %.1f (geometric), sd of ln ratio %.3f" % (math.exp(x_now_m), math.exp(mu), sd))
print("perp ratio at the last hourly candle (ts %d): gold %.4f/0.001 over silver %.4f/0.1 = %.2f -> z vs the same window %+.2f (mixed frequency: spot vs monthly average)" % (g[0], g[4], s[4], ratio_perp, (math.log(ratio_perp) - mu) / sd))
for zz in (-2, -1.5, 1.5, 2):
    print("  ratio level for z = %+.1f : %.1f  (%+.1f%% from the perp ratio now)" % (zz, math.exp(mu + zz * sd), 100 * (math.exp(mu + zz * sd) / ratio_perp - 1)))
