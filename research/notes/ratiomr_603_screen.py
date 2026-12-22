"""RATIOMR-603 step 1: screen all pairs of the 11 perps for a unit root in the dollar-neutral log ratio.
Read-only. Run from the repo root:  python3 -I research/notes/ratiomr_603_screen.py
Every number in research/ideas/RATIOMR-603.md section 'Markets and data' comes from this output."""
import itertools, math, os, sys, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I removes the script dir from sys.path
from ratiomr_603_common import *

SEED = 603
rng = np.random.default_rng(SEED)
B = 4000
cand, bars, tape, cfg = load()
assert cfg["perps"]["fees"]["taker_bps"] == TAKER_BPS
closes = {t: hourly_close(cand, t) for t in TICKERS}
F = lambda ts: dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%Y-%m-%d %H:%M")

print("=== 0. DATA THE ENGINE HOLDS (files synced; candles fetched %s UTC)" % F(cand["ts"]))
print("ticker            hourly candles  first(UTC)         last(UTC)          30-min bars  first bar          last bar           2-min tape pts")
for t in TICKERS:
    ts = sorted(closes[t]); b = bars[t]; tp = tape[t]
    print("%-16s %6d          %s %s   %5d      %s %s   %5d" % (t, len(ts), F(ts[0]), F(ts[-1]), len(b), F(b[0][0]), F(b[-1][0]), len(tp)))
print("tape window %s -> %s" % (F(tape["KXGOLDPERP"][0][0]), F(tape["KXGOLDPERP"][-1][0])))
sp = {t: spread_bps(bars, t) for t in TICKERS}
print("median open-book spread of 30-min bars (bps of mid, n open bars):", {SHORT[t]: (round(v[0], 2), v[1]) for t, v in sp.items()})

# ---- pair list: 55 unordered pairs + 1 basket (sqrt(Pt*Pd)/Au)
pairs = list(itertools.combinations(TICKERS, 2))
print("\n=== 1. SCREEN: %d unordered pairs + 1 basket (sqrt(Pt*Pd)/Au) = family of %d hypotheses" % (len(pairs), len(pairs) + 1))
rows = []
def lr(t1, t2, grid=None):
    g = grid if grid is not None else common_grid(closes, [t1, t2])
    return g, np.log(np.array([closes[t1][k] for k in g])) - np.log(np.array([closes[t2][k] for k in g]))

def eval_series(name, ts, x, spr):
    u, y, ncons, ngap = consec_pairs(ts, x)
    a, b, t, se, sres = ar1_pairs(u, y)
    n = len(u)
    hl = halflife(b)
    phi_c = (1 + b) + (1 + 3 * (1 + b)) / n          # Kendall bias correction of phi
    bc = phi_c - 1
    hlc = halflife(bc) if bc < 0 else float("inf")
    lo, hi = b - 1.96 * se, b + 1.96 * se
    hl_hi = halflife(lo); hl_lo = halflife(hi) if hi < 0 else float("inf")
    tb = wild_null_t(x, ts, B, rng)[2]
    p = (1 + (tb <= t).sum()) / (B + 1)
    c5 = np.quantile(tb, 0.05)
    sd_eq = sres / math.sqrt(max(1e-12, 1 - (1 + b) ** 2)) if -1 < b < 0 else float("nan")
    # halves
    h = len(u) // 2
    t1 = ar1_pairs(u[:h], y[:h])[2]; t2 = ar1_pairs(u[h:], y[h:])[2]
    return dict(name=name, n=n, gaps=ngap, b=b, t=t, hl=hl, hl_lo=hl_lo, hl_hi=hl_hi, hlc=hlc, p=p, c5=c5,
                sd_eq=sd_eq * 1e4, sd_x=float(np.std(x)) * 1e4, step_sd=float(np.std(y)) * 1e4, t_h1=t1, t_h2=t2,
                cost=48.0 + spr, span_h=(ts[-1] - ts[0]) / 3600.0)
for t1, t2 in pairs:
    g, x = lr(t1, t2)
    rows.append(eval_series("%s/%s" % (SHORT[t1], SHORT[t2]), g, x, sp[t1][0] + sp[t2][0]))
# basket
g = common_grid(closes, ["KXPLATINUMPERP", "KXPALLADIUMPERP", "KXGOLDPERP"])
pt = np.log([closes["KXPLATINUMPERP"][k] for k in g]); pdm = np.log([closes["KXPALLADIUMPERP"][k] for k in g]); au = np.log([closes["KXGOLDPERP"][k] for k in g])
rows.append(eval_series("sqrt(PLAT*PALL)/GOLD", g, 0.5 * (pt + pdm) - au, 0.5 * sp["KXPLATINUMPERP"][0] + 0.5 * sp["KXPALLADIUMPERP"][0] + sp["KXGOLDPERP"][0]))

N = len(rows)
ps = np.array([r["p"] for r in rows])
order = np.argsort(ps)
holm = np.empty(N); run = 0.0
for rank, i in enumerate(order):
    run = max(run, min(1.0, (N - rank) * ps[i])); holm[i] = run
bh = np.empty(N); run = 1.0
for rank in range(N - 1, -1, -1):
    i = order[rank]; run = min(run, ps[i] * N / (rank + 1)); bh[i] = run
for i, r in enumerate(rows):
    r["holm"] = holm[i]; r["bh"] = bh[i]; r["bonf"] = min(1.0, ps[i] * N)
print("wild-bootstrap (Rademacher on the pair's own steps, B=%d, seed %d) one-sided p for H0 unit root; Holm / Bonferroni / BH-FDR over N=%d" % (B, SEED, N))
print("%-22s %4s %4s %8s %6s %7s %7s %17s %7s %7s %6s %6s %7s %6s %6s %6s %6s" % ("pair", "n", "gaps", "b", "t", "hl(h)", "hl_bc", "hl Wald 95% (h)", "p", "Holm", "BH", "crit5", "sd_eq", "t_h1", "t_h2", "cost", "sd_eq/c"))
for r in sorted(rows, key=lambda r: r["p"]):
    print("%-22s %4d %4d %8.4f %6.2f %7.1f %7.1f %8.1f-%-8.1f %7.4f %7.3f %6.3f %6.2f %7.0f %6.2f %6.2f %6.1f %6.1f" % (
        r["name"], r["n"], r["gaps"], r["b"], r["t"], r["hl"], r["hlc"], r["hl_lo"], r["hl_hi"], r["p"], r["holm"], r["bh"], r["c5"], r["sd_eq"], r["t_h1"], r["t_h2"], r["cost"], r["sd_eq"] / r["cost"]))
print("n = consecutive 1-hour pairs used; gaps = dropped non-consecutive steps; hl_bc = Kendall bias-corrected half-life; crit5 = 5th pct of null t")
print("rows with raw p<0.05: %d of %d (expected by chance under all-null: %.1f)" % ((ps < 0.05).sum(), N, 0.05 * N))
print("rows with Holm<0.10: %d ; BH-FDR<0.10: %d" % ((holm < 0.10).sum(), (bh < 0.10).sum()))

# ---- maxT FWER on the 9-asset block (common grid, joint wild bootstrap preserves the cross-correlation)
print("\n=== 2. MAX-T FAMILY-WISE TEST on the 9 perps with ~20-30 d of hourly candles (all but RBOB, diesel)")
blk = [t for t in TICKERS if t not in ("KXRBOBFUTURE", "KXDIESELFUTURE")]
gb = common_grid(closes, blk)
LP = np.log(np.array([[closes[t][k] for t in blk] for k in gb]))     # (N, 9)
mb = np.diff(gb) == 3600
print("common grid of the 9: %d hourly rows %s -> %s, %d consecutive pairs, %d dropped gaps" % (len(gb), F(gb[0]), F(gb[-1]), mb.sum(), (~mb).sum()))
Bj = 3000
D = np.diff(LP, axis=0)                                  # (N-1, 9)
eps = rng.choice([-1.0, 1.0], size=(Bj, len(D), 1))
DD = D[None] * eps
LPs = np.concatenate([np.zeros((Bj, 1, len(blk))), np.cumsum(DD, axis=1)], axis=1) + LP[0]
names, obs_t, null_t = [], [], []
def stat_series(Xobs, Xnull):
    u, y = Xobs[:-1][mb], np.diff(Xobs)[mb]
    t_obs = ar1_pairs(u, y)[2]
    U = Xnull[:, :-1][:, mb]; Y = np.diff(Xnull, axis=1)[:, mb]
    return t_obs, ar1_uy(U, Y)[2]
for i, j in itertools.combinations(range(len(blk)), 2):
    to, tn = stat_series(LP[:, i] - LP[:, j], LPs[:, :, i] - LPs[:, :, j])
    names.append("%s/%s" % (SHORT[blk[i]], SHORT[blk[j]])); obs_t.append(to); null_t.append(tn)
ip, id_, ig = blk.index("KXPLATINUMPERP"), blk.index("KXPALLADIUMPERP"), blk.index("KXGOLDPERP")
to, tn = stat_series(0.5 * (LP[:, ip] + LP[:, id_]) - LP[:, ig], 0.5 * (LPs[:, :, ip] + LPs[:, :, id_]) - LPs[:, :, ig])
names.append("sqrt(PLAT*PALL)/GOLD"); obs_t.append(to); null_t.append(tn)
obs_t = np.array(obs_t); null_t = np.array(null_t)            # (37,), (37, Bj)
minnull = null_t.min(axis=0)
print("null distribution of the MIN t over %d statistics: 5th pct %.2f, 10th pct %.2f, median %.2f" % (len(names), np.quantile(minnull, .05), np.quantile(minnull, .10), np.median(minnull)))
o = np.argsort(obs_t)
print("%-22s %7s %9s %9s" % ("pair (common grid)", "t", "p single", "p maxT(FWER)"))
for i in o[:10]:
    ps_ = (1 + (null_t[i] <= obs_t[i]).sum()) / (Bj + 1)
    pf = (1 + (minnull <= obs_t[i]).sum()) / (Bj + 1)
    print("%-22s %7.2f %9.4f %9.4f" % (names[i], obs_t[i], ps_, pf))
print("reference: gold/silver (602) and copper/gold (702) on the same grid:")
for nm in ("GOLD/SILVER", "COPERP/GOLD"):
    k = [i for i, n_ in enumerate(names) if n_ == nm or n_ == "/".join(nm.split("/")[::-1])]
    for i in k:
        print("  %-18s t %.2f  p single %.4f  p maxT %.4f" % (names[i], obs_t[i], (1 + (null_t[i] <= obs_t[i]).sum()) / (Bj + 1), (1 + (minnull <= obs_t[i]).sum()) / (Bj + 1)))
print("Wild-bootstrap 5%% critical t of the max-T family: %.2f (a single-pair test would use about %.2f)" % (np.quantile(minnull, .05), np.quantile(null_t[0], .05)))

# ---- power of the unit-root test at these sample sizes
print("\n=== 3. POWER of the t-test (5 pct single-pair critical value = null of the first statistic in the block, ALUMINUM/BRENT, and the maxT family critical value) against a TRUE half-life h")
crit_single = np.quantile(null_t[0], .05); crit_fw = np.quantile(minnull, .05)
for n in (170, 480, 700):
    line = []
    for h in (6, 12, 24, 48, 72, 120, 240):
        phi = math.exp(-math.log(2) / h); sdinn = 1.0
        sd_st = sdinn / math.sqrt(1 - phi * phi)
        Xs = np.empty((2000, n + 1)); Xs[:, 0] = rng.normal(0, sd_st, 2000)
        e = rng.normal(0, sdinn, (2000, n))
        for k in range(n):
            Xs[:, k + 1] = phi * Xs[:, k] + e[:, k]
        tt = ar1_batch(Xs)[2]
        line.append("hl %3dh: %.2f / %.2f" % (h, (tt < crit_single).mean(), (tt < crit_fw).mean()))
    print("n=%3d hourly steps  power(single crit %.2f / maxT crit %.2f):  %s" % (n, crit_single, crit_fw, " | ".join(line)))
