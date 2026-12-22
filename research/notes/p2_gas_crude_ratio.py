#!/usr/bin/env python3
"""P2 natural gas against crude: Henry Hub perp (KXHHGASFUTURE) vs WTI perp (KXWTIFUTURE), optionally vs Brent.

Read-only: reads data/cache/perp_candles.json, data/meta/perp_bars.json, data/meta/perp_tape.json; prints to stdout.
    python3 research/notes/p2_gas_crude_ratio.py > research/notes/p2_gas_crude_ratio.out.txt
No Kalshi call of any kind, nothing written under data/.  Every figure in the note is printed by this script.

Conventions
  * Candle ts = END of the hourly period (engine/adapters/perps.py prefers end_period_ts); the close stamped T is
    known at T.  A signal at T uses closes with ts <= T only.
  * Prices are dollars per contract.  underlying = price / cs: WTI 0.01 ($/bbl), Brent 0.01, HH 0.1 ($/MMBtu)
    (docs/PERPS_SPEC.md lines 17-20).  The dollar-neutral series is s = ln(HH_px / WTI_px); it differs from
    ln(HH_und / WTI_und) by the constant ln(0.1).  The energy-equivalent ratio ER = WTI_und / (HH_und * 5.8)
    obeys ln ER = -s + const, so the two are the same time series up to sign and a constant.
  * Open-book hourly series: a joint bar exists only when both legs have a candle.  The weekend (Fri 22:00 -> Mon
    00:00), the nightly crude break (no candle ending 23:00) and a Thursday 09:00-10:00 hole are simply missing
    bars.  Every regression, covariance and variance ratio uses only exactly-consecutive 1-hour steps
    (ts[i]-ts[i-1] == 3600), so no step spans a closed period.
  * Costs (paper broker, config/fund.json perps.fees.taker_bps = 12): a two-leg round trip is 4 fills = 48 bps of
    per-leg notional, plus each leg's full quoted spread once (half crossed at entry, half at exit).
  * No look-ahead: every rolling statistic at bar t uses bars <= t.
"""
import json
import math
import sys
from datetime import datetime, timezone

import numpy as np
from scipy import stats as sps

ROOT = "/home/claude/kalshi-capital"
CAND, BARS, TAPE = (ROOT + "/data/cache/perp_candles.json", ROOT + "/data/meta/perp_bars.json",
                    ROOT + "/data/meta/perp_tape.json")
HH, WTI, BRT = "KXHHGASFUTURE", "KXWTIFUTURE", "KXBRENTFUTURE"
CS = {HH: 0.1, WTI: 0.01, BRT: 0.01}
FEE = 12.0
FILLS = 4
SEED = 20261222


def fmt(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%a %m-%d %H:%M")


def hr(t):
    return datetime.fromtimestamp(t, timezone.utc).hour


def dow(t):
    return datetime.fromtimestamp(t, timezone.utc).weekday()


def H(s):
    print("\n" + "=" * 100 + "\n" + s + "\n" + "=" * 100)


# ----------------------------------------------------------------------------------------------- data
raw = json.load(open(CAND))
bars_raw = json.load(open(BARS))
tape_raw = json.load(open(TAPE))
C = {k: {r[0]: r for r in v} for k, v in raw["candles"].items() if k in (HH, WTI, BRT)}


def joint(legs):
    ts = sorted(set.intersection(*[set(C[k]) for k in legs]))
    return np.array(ts, dtype=float)


TS = joint([HH, WTI])
N = len(TS)
hh = np.array([C[HH][t][4] for t in TS])
wt = np.array([C[WTI][t][4] for t in TS])
hh_hi = np.array([C[HH][t][2] for t in TS])
hh_lo = np.array([C[HH][t][3] for t in TS])
hh_vol = np.array([C[HH][t][5] for t in TS])
wt_hi = np.array([C[WTI][t][2] for t in TS])
wt_lo = np.array([C[WTI][t][3] for t in TS])
S = np.log(hh / wt)
CONS = np.concatenate([[False], np.diff(TS) == 3600])           # CONS[i]: step i-1 -> i is exactly 1 hour
REOPEN = np.concatenate([[True], np.diff(TS) > 3600])           # first bar after a closed period

H("0. DATA AND CONVENTIONS")
print("candle file fetched (ts):", fmt(raw["ts"]), "| errors:", raw.get("err"))
for k in (HH, WTI, BRT):
    v = raw["candles"][k]
    print(f"  {k}: {len(v)} hourly candles {fmt(v[0][0])} -> {fmt(v[-1][0])}, contract size {CS[k]}, "
          f"o=h=l=c candles: {sum(1 for r in v if r[1] == r[2] == r[3] == r[4])}, zero-volume: {sum(1 for r in v if r[5] == 0)}")
print(f"joint HH+WTI bars: {N}  ({fmt(TS[0])} -> {fmt(TS[-1])}); consecutive 1-h steps: {int(CONS.sum())}; "
      f"steps spanning a closed period: {int((~CONS[1:]).sum())}")
gaps = [(fmt(TS[i - 1]), fmt(TS[i])) for i in range(1, N) if TS[i] - TS[i - 1] > 3600]
from collections import Counter
gk = Counter()
for i in range(1, N):
    g = int((TS[i] - TS[i - 1]) / 3600)
    if g > 1:
        gk[(dow(TS[i - 1]), hr(TS[i - 1]), g)] += 1
print("gap types (weekday of last bar, hour of last bar end-UTC, gap hours): count")
for k, v in sorted(gk.items()):
    print(f"   dow {k[0]} hour {k[1]:02d} gap {k[2]} h: {v}")
print(f"s = ln(HH_px/WTI_px): mean {S.mean():.4f}  sd {S.std():.4f}  min {S.min():.4f}  max {S.max():.4f}")
ER = (wt / CS[WTI]) / ((hh / CS[HH]) * 5.8)
print(f"energy-equivalent ratio WTI/(HH*5.8): first {ER[0]:.3f}  last {ER[-1]:.3f}  min {ER.min():.3f}  max {ER.max():.3f}  "
      f"(last HH ${hh[-1] / CS[HH]:.3f}/MMBtu, WTI ${wt[-1] / CS[WTI]:.2f}/bbl)")
print("check: ln(ER) + s is constant ->", f"{np.ptp(np.log(ER) + S):.2e} (range)")

# hourly returns
rh = np.full(N, np.nan); rw = np.full(N, np.nan)
rh[1:] = np.diff(np.log(hh)); rw[1:] = np.diff(np.log(wt))
rh[~CONS] = np.nan; rw[~CONS] = np.nan
ds = np.full(N, np.nan); ds[1:] = np.diff(S); ds[~CONS] = np.nan
S_ST = np.concatenate([[S[0]], S[0] + np.cumsum(np.where(CONS[1:], np.diff(S), 0.0))])   # closed-period steps removed
gap_steps = np.diff(S)[~CONS[1:]]
print(f"closed-period steps (weekend, nightly crude break, Thursday hole): n {len(gap_steps)}, sd of those steps {gap_steps.std() * 1e4:.0f} bps "
      f"vs sd of 1-h open steps {np.nanstd(ds) * 1e4:.0f} bps")
print(f"1-h log-return sd (bps): HH {np.nanstd(rh) * 1e4:.1f}  WTI {np.nanstd(rw) * 1e4:.1f}  s {np.nanstd(ds) * 1e4:.1f}; "
      f"corr(HH,WTI) {np.corrcoef(rh[CONS], rw[CONS])[0, 1]:.3f}")
print("largest |1-h step of s| (bps): ts | ds | HH ret | WTI ret")
for i in np.argsort(-np.nan_to_num(np.abs(ds), nan=0))[:8]:
    print(f"   {fmt(TS[i])} | {ds[i] * 1e4:+7.0f} | {rh[i] * 1e4:+7.0f} | {rw[i] * 1e4:+7.0f}")


# ----------------------------------------------------------------------------------------------- AR(1)
def ols_ar1(s, mask_pairs):
    """pairs (i-1, i) with mask_pairs[i]; y = s_i - s_{i-1}, x = s_{i-1}.  returns dict."""
    idx = np.where(mask_pairs)[0]
    x = s[idx - 1]; y = s[idx] - s[idx - 1]
    n = len(x)
    xm, ym = x.mean(), y.mean()
    sxx = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / sxx
    a = ym - b * xm
    res = y - a - b * x
    rv = (res ** 2).sum() / (n - 2)
    se = math.sqrt(rv / sxx)
    phi = 1 + b
    out = dict(n=n, a=a, b=b, se=se, t=b / se, phi=phi, rv=rv)
    if 0 < phi < 1:
        out["hl"] = math.log(2) / -math.log(phi)
        out["sd"] = math.sqrt(rv / (1 - phi ** 2))
        out["mu"] = -a / b
    else:
        out["hl"] = float("inf"); out["sd"] = float("nan"); out["mu"] = float("nan")
    return out


def fast_t(s, pair_idx):
    x = s[pair_idx - 1]; y = s[pair_idx] - x
    xm, ym = x.mean(), y.mean()
    sxx = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / sxx
    res = y - ym - b * (x - xm)
    rv = (res ** 2).sum() / (len(x) - 2)
    return b, b / math.sqrt(rv / sxx)


def mad_flag(ds_arr, k=6.0):
    d = ds_arr[~np.isnan(ds_arr)]
    med = np.median(d); mad = np.median(np.abs(d - med))
    return np.abs(ds_arr - med) > k * mad


H("1. IS log(HH/WTI) MEAN-REVERTING?  AR(1) on the open-book hourly series, OLS ds = a + b s")
print("Pairs use only exactly-consecutive hours.  t-stat is the plain OLS t on b (a Dickey-Fuller statistic, NOT t-distributed):\n"
      "asymptotic DF 5% critical value with constant = -2.86, 1% = -3.43; the finite-sample null is simulated below.\n")
pairs_all = CONS.copy()
reopen_adj = np.zeros(N, bool)                    # pair touches a first-bar-after-gap
for i in range(1, N):
    if CONS[i] and (REOPEN[i - 1]):
        reopen_adj[i] = True
spike = np.zeros(N, bool)
fl = mad_flag(ds)
spike[~np.isnan(ds)] = fl[~np.isnan(ds)]
variants = [("all consecutive pairs (primary)", pairs_all),
            ("drop pairs starting at a reopen bar", pairs_all & ~reopen_adj),
            ("drop |ds| > 6 MAD steps", pairs_all & ~spike),
            ("drop 11-24 and 11-25 (suspected NG expiry)", pairs_all & ~((TS >= datetime(2026, 11, 24, tzinfo=timezone.utc).timestamp()) & (TS < datetime(2026, 11, 26, tzinfo=timezone.utc).timestamp()))),
            ("drop reopen-start pairs and 6-MAD steps", pairs_all & ~reopen_adj & ~spike)]
print(f"{'variant':44s} {'n':>5s} {'b':>9s} {'t':>7s} {'phi':>7s} {'HL (h)':>8s} {'stat sd':>9s} {'mu':>8s}  | sample sd of s")
for nm, m in variants:
    r = ols_ar1(S, m)
    print(f"{nm:44s} {r['n']:5d} {r['b']:9.5f} {r['t']:7.2f} {r['phi']:7.4f} {r['hl']:8.1f} {r['sd']:9.4f} {r['mu']:8.4f}  | {S.std():.4f}")
P1 = ols_ar1(S, pairs_all)
print(f"\nprimary: b = {P1['b']:.5f} (se {P1['se']:.5f}), t = {P1['t']:.2f}, phi = {P1['phi']:.4f}, half-life = {P1['hl']:.1f} h "
      f"({P1['hl'] / 24:.1f} days), stationary sd = {P1['sd']:.4f} ({P1['sd'] * 1e4:.0f} bps) vs sample sd of s {S.std():.4f}")
print(f"the sample spans {(TS[-1] - TS[0]) / 86400:.1f} calendar days = {(TS[-1] - TS[0]) / 86400 / (P1['hl'] / 24):.1f} half-lives "
      f"if the fitted half-life were true")

# 2-hour, 4-hour, daily horizons (AR(1) on s sampled every k bars within consecutive blocks)
def null_t(npairs, reps=3000, seed=11):
    r_ = np.random.default_rng(seed)
    pool = step_pool_main
    out = []
    for _ in range(reps):
        z_ = np.concatenate([[0.0], np.cumsum(r_.choice(pool, npairs))])
        xx = z_[:-1]; yy = np.diff(z_); xm_, ym_ = xx.mean(), yy.mean(); sxx_ = ((xx - xm_) ** 2).sum()
        bb = ((xx - xm_) * (yy - ym_)).sum() / sxx_; rv_ = ((yy - ym_ - bb * (xx - xm_)) ** 2).sum() / (len(xx) - 2)
        out.append(bb / math.sqrt(rv_ / sxx_))
    return np.array(out)


step_pool_main = ds[CONS & ~np.isnan(ds)] - np.nanmean(ds[CONS])
print("\nStability: the same AR(1) on each calendar week (Mon 00:00 to Mon 00:00 UTC) separately.  Null 5% = bootstrapped random walk with the same number of pairs.")
print(f"{'week starting':>16s} {'bars':>5s} {'pairs':>6s} {'b':>9s} {'t':>7s} {'null 5% t':>10s} {'p (null)':>9s} {'half-life h':>12s} {'stat sd bps':>12s}  sd of s (bps)")
wk = np.floor((TS - TS[0]) / (7 * 86400)).astype(int)
nwk = len(set(wk))
for w_ in sorted(set(wk)):
    m_ = wk == w_
    pm_ = np.zeros(N, bool); ii_ = np.where(m_)[0]; pm_[ii_[1:]] = CONS[ii_[1:]]
    if pm_.sum() < 15:
        continue
    r_ = ols_ar1(S, pm_)
    nt_ = null_t(int(pm_.sum()))
    print(f"{fmt(TS[ii_[0]]):>16s} {int(m_.sum()):5d} {r_['n']:6d} {r_['b']:9.4f} {r_['t']:7.2f} {np.percentile(nt_, 5):10.2f} {np.mean(nt_ <= r_['t']):9.3f} "
          f"{r_['hl']:12.1f} {r_['sd'] * 1e4:12.0f}  {S[m_].std() * 1e4:.0f}")
print(f"   ({nwk} weekly blocks: the chance that at least one is below its own 5% null is about {1 - 0.95 ** nwk:.0%} under a random walk)")

def coarse_b(s_st, k):
    x = s_st[:-k]; y = s_st[k:] - x
    xm, ym = x.mean(), y.mean()
    return ((x - xm) * (y - ym)).sum() / ((x - xm) ** 2).sum()


# Monte Carlo: finite-sample null (random walk, bootstrapped steps, same gap structure) and power
rng = np.random.default_rng(SEED)
step_pool = ds[CONS & ~np.isnan(ds)]
step_pool = step_pool - step_pool.mean()
gap_pool = np.diff(S)[~CONS[1:]]
gap_pool = gap_pool - gap_pool.mean()
pair_idx = np.where(pairs_all)[0]


def sim_rw(rng, pool=step_pool, gpool=gap_pool):
    inc = np.where(CONS[1:], rng.choice(pool, N - 1), rng.choice(gpool, N - 1))
    return np.concatenate([[S[0]], S[0] + np.cumsum(inc)])


def sim_ou(rng, phi, sd_e, mu=0.0):
    out = np.empty(N); out[0] = mu
    e = rng.normal(0, sd_e, N)
    for i in range(1, N):
        out[i] = out[i - 1] + (phi - 1) * (out[i - 1] - mu) + e[i] if CONS[i] else out[i - 1] + rng.normal(0, 3 * sd_e)
    return out


NS = 4000
tn = np.empty(NS); bn = np.empty(NS)
for j in range(NS):
    bn[j], tn[j] = fast_t(sim_rw(rng), pair_idx)
crit5, crit10 = np.percentile(tn, 5), np.percentile(tn, 10)
print(f"\nMonte Carlo null ({NS} bootstrapped random walks on this exact grid, step sd {step_pool.std() * 1e4:.0f} bps):")
print(f"   b under the null: mean {bn.mean():.5f}  (downward bias; sample b = {P1['b']:.5f})   sd {bn.std():.5f}")
print(f"   t under the null: 5th pct {crit5:.2f}, 10th pct {crit10:.2f} (asymptotic DF: -2.86 / -2.57)")
print(f"   empirical one-sided p-value of the observed t = {P1['t']:.2f}: {(tn <= P1['t']).mean():.4f}")
print(f"   share of null paths with a fitted half-life < 72 h: {(bn < -(1 - 2 ** (-1 / 72))).mean():.3f}; < 168 h: "
      f"{(bn < -(1 - 2 ** (-1 / 168))).mean():.3f}")
print("   bias-corrected b (b minus null mean): ", f"{P1['b'] - bn.mean():.5f}",
      "-> implied half-life (h):", f"{math.log(2) / -math.log(1 + P1['b'] - bn.mean()) if P1['b'] - bn.mean() < 0 else float('inf'):.0f}")
NP = 600
print(f"\nPower: share of {NP} simulated OU paths (same grid, step noise = observed residual sd) whose t is below the null 5% critical value {crit5:.2f}:")
sd_e = math.sqrt(P1["rv"])
for hl in (6, 12, 24, 48, 72, 168, P1["hl"]):
    phi = 2 ** (-1 / hl)
    rej = 0
    for _ in range(NP):
        _, t_ = fast_t(sim_ou(rng, phi, sd_e), pair_idx)
        rej += t_ <= crit5
    print(f"   true half-life {hl:7.1f} h -> power {rej / NP:.2f}")

# variance ratios
print("\nVariance ratios VR(k) = Var(s_{t+k} - s_t) / (k Var(s_{t+1} - s_t)), on the stitched open-book series (closed-period steps removed; k bars = k trading hours).\n"
      "VR < 1 = mean reversion at that horizon; VR = 1 random walk.  Null band from the same bootstrapped random walks.")
KS = (2, 4, 8, 24, 48, 72, 120)


def vr_all(s_st):
    out = {}
    v1 = np.array([s_st[i] - s_st[i - 1] for i in range(1, N) if CONS[i]]).var(ddof=1)
    for k in KS:
        d = s_st[k:] - s_st[:-k]
        out[k] = (d.var(ddof=1) / (k * v1), len(d))
    return out


vr_obs = vr_all(S_ST)
vr_null = {k: [] for k in KS}
for j in range(400):
    z_ = sim_rw(rng)
    v = vr_all(np.concatenate([[z_[0]], z_[0] + np.cumsum(np.where(CONS[1:], np.diff(z_), 0.0))]))
    for k in KS:
        vr_null[k].append(v[k][0])
print(f"{'k (h)':>6s} {'n windows':>10s} {'VR':>7s} {'null 5%':>9s} {'null 50%':>9s} {'null 95%':>9s}  stat")
for k in KS:
    q = np.percentile(vr_null[k], [5, 50, 95])
    flag = "below null band" if vr_obs[k][0] < q[0] else ("above" if vr_obs[k][0] > q[2] else "inside null band")
    print(f"{k:6d} {vr_obs[k][1]:10d} {vr_obs[k][0]:7.3f} {q[0]:9.3f} {q[1]:9.3f} {q[2]:9.3f}  {flag}")

# 30-minute view: engine bars (only ~2 days) and 2-minute tape
print("\nAR(1) at coarser sampling on the stitched series: regress s_{t+k}-s_t on s_t (k trading hours, overlapping pairs).  The plain t is invalid\n"
      "(overlap, unit-root bias), so the observed slope is compared with the same slope on bootstrapped random walks:")
print(f"{'k (h)':>6s} {'b obs':>8s} {'null mean':>10s} {'null 5%':>9s} {'null 95%':>9s} {'p (b<=obs)':>11s}")
null_b = {k: [] for k in (2, 4, 8, 24, 48)}
for j in range(400):
    z_ = sim_rw(rng)
    z_st = np.concatenate([[z_[0]], z_[0] + np.cumsum(np.where(CONS[1:], np.diff(z_), 0.0))])
    for k in null_b:
        null_b[k].append(coarse_b(z_st, k))
for k in null_b:
    bo = coarse_b(S_ST, k)
    nb = np.array(null_b[k])
    print(f"{k:6d} {bo:8.4f} {nb.mean():10.4f} {np.percentile(nb, 5):9.4f} {np.percentile(nb, 95):9.4f} {np.mean(nb <= bo):11.3f}")

print("\n30-minute and 2-minute views (engine bars and tape cover only the ledger since the 12-19 relaunch):")
bars = {k: np.array([[r[0], r[1], r[3] if r[3] is not None else np.nan, r[4]] for r in bars_raw[k]], dtype=float) for k in (HH, WTI, BRT)}
bts = bars[HH][:, 0]
assert np.array_equal(bts, bars[WTI][:, 0]), "bar grids differ"
spr_bps = {k: bars[k][:, 2] / bars[k][:, 1] * 1e4 for k in bars}
openm = (bars[HH][:, 3] == 1) & (bars[WTI][:, 3] == 1) & (spr_bps[HH] <= 50) & (spr_bps[WTI] <= 50)
print(f"   engine bars: {len(bts)} bars {fmt(bts[0])} -> {fmt(bts[-1])}; open-book clean bars (both open flags 1, both spreads <= 50 bps): {int(openm.sum())}")
sb = np.log(bars[HH][:, 1] / bars[WTI][:, 1])
cons30 = np.concatenate([[False], np.diff(bts) == 1800]) & openm & np.concatenate([[False], openm[:-1]])
if cons30.sum() > 10:
    r30 = ols_ar1(sb, cons30)
    print(f"   30-min AR(1) on clean consecutive bars: n {r30['n']}, b {r30['b']:.4f}, t {r30['t']:.2f}, half-life {r30['hl']:.1f} bars "
          f"(= {r30['hl'] / 2:.1f} h).")
    print(f"      30-min fit: stationary sd {r30['sd'] * 1e4:.0f} bps, step residual sd {math.sqrt(r30['rv']) * 1e4:.0f} bps (vs round-trip hurdle about 57 bps)")
    t_start = bts[cons30][0] - 1800 + 1800
    wmask = (TS >= bts[openm][0] + 1800)
    ii_ = np.where(wmask)[0]
    pm = np.zeros(N, bool); pm[ii_[1:]] = CONS[ii_[1:]]
    rW = ols_ar1(S, pm)
    print(f"      same two days on the HOURLY candles (n {rW['n']} pairs): b {rW['b']:.4f}, t {rW['t']:.2f}, half-life {rW['hl']:.1f} h; on all 29 days b {P1['b']:.4f}, t {P1['t']:.2f}. "
          f"So the short-horizon reversion is visible in the hourly candles of the same two days too, and not present in weeks 3-4 nor significant in weeks 1-2 (see the weekly table in section 1)")
    stp = np.diff(sb)[cons30[1:]]; stp = stp - stp.mean()
    tnb = []
    for _ in range(3000):
        z_ = np.concatenate([[0.0], np.cumsum(rng.choice(stp, len(stp)))])
        xx = z_[:-1]; yy = np.diff(z_); xm_, ym_ = xx.mean(), yy.mean(); sxx_ = ((xx - xm_) ** 2).sum()
        bb = ((xx - xm_) * (yy - ym_)).sum() / sxx_; rv_ = ((yy - ym_ - bb * (xx - xm_)) ** 2).sum() / (len(xx) - 2)
        tnb.append(bb / math.sqrt(rv_ / sxx_))
    print(f"      bootstrapped random-walk null for n = {len(stp) + 1} points: t 5th pct {np.percentile(tnb, 5):.2f}, empirical p of the observed t = {np.mean(np.array(tnb) <= r30['t']):.4f} "
          f"(a single 2-day sample; the first 12 h of the series are the closed weekend book and are excluded)")
# tape
tk = {k: np.array(tape_raw[k], dtype=float) for k in (HH, WTI)}
tt = np.arange(max(tk[HH][0, 0], tk[WTI][0, 0]) // 120 * 120 + 120, min(tk[HH][-1, 0], tk[WTI][-1, 0]), 120.0)


def tape_mid_grid(k):
    a = tk[k]
    mid = np.where((a[:, 1] > 0) & (a[:, 2] > 0), (a[:, 1] + a[:, 2]) / 2, np.nan)
    spr = np.where((a[:, 1] > 0) & (a[:, 2] > 0), (a[:, 2] - a[:, 1]) / ((a[:, 1] + a[:, 2]) / 2) * 1e4, np.nan)
    j = np.searchsorted(a[:, 0], tt, side="right") - 1          # last tick at or before grid time (no look-ahead)
    return mid[j], spr[j], a[j, 0]


mh, sph, tph = tape_mid_grid(HH); mw, spw, tpw = tape_mid_grid(WTI)
ok = (sph <= 50) & (spw <= 50) & (tt - tph < 240) & (tt - tpw < 240) & ~np.isnan(mh) & ~np.isnan(mw) & (spw > 0) & (sph > 0)
print(f"   tape: {len(tt)} 2-minute grid points {fmt(tt[0])} -> {fmt(tt[-1])}; clean (both legs spread <= 50 bps, tick age < 4 min): {int(ok.sum())}")
st_ = np.log(mh / mw)
print("   tape variance ratios (clean consecutive grid steps; ONE day, one session; mid-based so bid-ask bounce is mostly removed):")
v1 = np.array([st_[i] - st_[i - 1] for i in range(1, len(tt)) if ok[i] and ok[i - 1]])
null_vr = {k: [] for k in (5, 15, 30, 60)}
for _ in range(300):
    z_ = np.concatenate([[0.0], np.cumsum(rng.choice(v1 - v1.mean(), len(tt) - 1))])
    for k in null_vr:
        null_vr[k].append((z_[k:] - z_[:-k]).var(ddof=1) / (k * np.diff(z_).var(ddof=1)))
print(f"      2-min step sd {v1.std() * 1e4:.1f} bps; band = bootstrapped random walk with the same steps")
for k in (5, 15, 30, 60):
    d = np.array([st_[i] - st_[i - k] for i in range(k, len(tt)) if ok[i] and ok[i - k] and ok[i - k:i + 1].all()])
    if len(d) > 20:
        q = np.percentile(null_vr[k], [5, 50, 95])
        print(f"      horizon {2 * k:4d} min: n {len(d):4d}  VR {d.var(ddof=1) / (k * v1.var(ddof=1)):.3f}   null 5/50/95%: {q[0]:.3f} / {q[1]:.3f} / {q[2]:.3f}")

# ----------------------------------------------------------------------------------------------- costs
H("2. COST HURDLE AND HOW OFTEN THE RATIO IS FAR ENOUGH FROM ITS TRAILING 7-DAY MEAN")
print("Quoted spreads of each leg, bps of mid, from the engine's 30-min bars (open flag 1 and spread <= 50 bps only) and the 2-min tape:")
spr = {}
for k in (HH, WTI, BRT):
    m = (bars[k][:, 3] == 1) & (spr_bps[k] <= 50)
    v = spr_bps[k][m]
    tkk = np.array(tape_raw[k], dtype=float)
    ts_ = np.where((tkk[:, 1] > 0) & (tkk[:, 2] > 0), (tkk[:, 2] - tkk[:, 1]) / ((tkk[:, 1] + tkk[:, 2]) / 2) * 1e4, np.nan)
    ts_ = ts_[(ts_ > 0) & (ts_ <= 50)]
    spr[k] = dict(bar_med=float(np.median(v)), bar_p90=float(np.percentile(v, 90)), tape_med=float(np.median(ts_)),
                  tape_p90=float(np.percentile(ts_, 90)))
    print(f"   {k:14s} bars: n {len(v):3d} median {np.median(v):5.1f} mean {v.mean():5.1f} p90 {np.percentile(v, 90):5.1f} max {v.max():5.1f} | "
          f"tape: n {len(ts_):4d} median {np.median(ts_):5.1f} p90 {np.percentile(ts_, 90):5.1f}")
print("   closed-book bars excluded (open flag 0 or spread > 50 bps):", {k.replace('KX', '').replace('FUTURE', ''): int(((bars[k][:, 3] == 0) | (spr_bps[k] > 50)).sum()) for k in (HH, WTI, BRT)},
      "of", len(bts))
SP_HH, SP_WTI, SP_BRT = spr[HH]["bar_med"], spr[WTI]["bar_med"], spr[BRT]["bar_med"]
SP90_HH, SP90_WTI = spr[HH]["bar_p90"], spr[WTI]["bar_p90"]
HUR = FILLS * FEE + SP_HH + SP_WTI
HUR90 = FILLS * FEE + SP90_HH + SP90_WTI
print(f"\nround-trip hurdle, HH vs WTI, bps of per-leg notional = 4 fills x 12 + HH spread + WTI spread")
print(f"   at median open spreads   = 48 + {SP_HH:.1f} + {SP_WTI:.1f} = {HUR:.1f} bps")
print(f"   at p90 open spreads      = 48 + {SP90_HH:.1f} + {SP90_WTI:.1f} = {HUR90:.1f} bps")
print(f"   HH vs Brent (median)     = 48 + {SP_HH:.1f} + {SP_BRT:.1f} = {FILLS * FEE + SP_HH + SP_BRT:.1f} bps")
print(f"   for scale: sd of the 1-h change of s = {np.nanstd(ds) * 1e4:.0f} bps, sd of the 24-trading-hour change = "
      f"{np.std(S_ST[24:] - S_ST[:-24]) * 1e4:.0f} bps; the hurdle is {HUR / (np.nanstd(ds) * 1e4):.2f} of one hourly sd")


def trailing_dev(s, ts, days=7.0, minbars=72):
    dev = np.full(len(s), np.nan)
    j0 = 0
    for i in range(len(s)):
        while ts[i] - ts[j0] >= days * 86400:
            j0 += 1
        if i - j0 + 1 >= minbars:
            dev[i] = s[i] - s[j0:i + 1].mean()
    return dev


DEV = trailing_dev(S, TS)
okd = ~np.isnan(DEV)
print(f"\ndeviation of s from its trailing 7-calendar-day mean (window ending at t, including t; at least 72 bars): {int(okd.sum())} of {N} bars qualify")
print(f"   sd of deviation {np.nanstd(DEV) * 1e4:.0f} bps; median |dev| {np.nanmedian(np.abs(DEV)) * 1e4:.0f} bps; 90th pct |dev| {np.nanpercentile(np.abs(DEV), 90) * 1e4:.0f} bps")
print(f"{'threshold':>34s} {'hours':>6s} {'share':>7s} {'episodes (>24h apart)':>22s}")
for lab, thr in [("1.0 x hurdle", 1.0 * HUR), ("1.25 x hurdle", 1.25 * HUR), ("1.5 x hurdle", 1.5 * HUR), ("2 x hurdle", 2.0 * HUR),
                 ("3 x hurdle", 3.0 * HUR), ("1.0 x p90 hurdle", HUR90), ("1.5 x p90 hurdle", 1.5 * HUR90)]:
    m = okd & (np.abs(DEV) * 1e4 > thr)
    idx = np.where(m)[0]
    ep = 0; last = -1e18
    for i in idx:
        if TS[i] - last > 24 * 3600:
            ep += 1
        last = TS[i]
    print(f"{lab + f' ({thr:.0f} bps)':>34s} {int(m.sum()):6d} {m.sum() / okd.sum():7.1%} {ep:22d}")

print("\nDoes the deviation predict the forward change of s?  fwd_h = s_{t+h} - s_t on dev_t (calendar-time horizon; the bar exactly h hours later must exist, so closed-period landings are dropped).")
print("Slope -1 would mean full reversion to the 7-day mean within h hours, 0 means none.  t uses Newey-West (lag = h).")


def nw_slope(x, y, L):
    n = len(x); X = np.column_stack([np.ones(n), x])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    u = y - X @ beta
    Xu = X * u[:, None]
    Sg = Xu.T @ Xu / n
    for l in range(1, L + 1):
        w = 1 - l / (L + 1)
        G = Xu[l:].T @ Xu[:-l] / n
        Sg += w * (G + G.T)
    XtXi = np.linalg.inv(X.T @ X / n)
    V = XtXi @ Sg @ XtXi / n
    return beta[1], beta[1] / math.sqrt(V[1, 1])


TSI = {int(t_): i for i, t_ in enumerate(TS)}
for h in (1, 4, 24, 72):
    ii, jj = [], []
    for i in range(N):
        if not okd[i]:
            continue
        j = int(np.searchsorted(TS, TS[i] + h * 3600))            # first bar at or after t + h hours
        if j < N and TS[j] - (TS[i] + h * 3600) < 1:             # lands exactly on t + h (no closed-period landing)
            ii.append(i); jj.append(j)
    ii = np.array(ii); jj = np.array(jj)
    b_, t_ = nw_slope(DEV[ii], S[jj] - S[ii], h)
    big = np.abs(DEV[ii]) * 1e4 > 1.5 * HUR
    rev = -np.sign(DEV[ii][big]) * (S[jj][big] - S[ii][big]) * 1e4
    print(f"   h = {h:3d}: n {len(ii):4d}  slope {b_:7.3f}  NW t {t_:6.2f}  | when |dev| > 1.5 x hurdle: {int(big.sum()):3d} hours, "
          f"mean reversion captured {rev.mean():+7.1f} bps (median {np.median(rev):+7.1f}; positive = reverted), share positive {np.mean(rev > 0):.0%}")

# ----------------------------------------------------------------------------------------------- replay
H("3. WALK-FORWARD REPLAY (fit on the trailing window only; taker costs charged)")
print("""Rules (declared before running; 3 parameter variants only, all reported):
  fit      at each bar t: OLS ds = a + b s on exactly-consecutive-hour pairs inside the last W bars (incl. t); phi = 1+b;
           mu = -a/b; sd = sqrt(rv/(1-phi^2)); z = (s_t - mu)/sd; half-life hl = ln2/-ln(phi).
           usable fit: b < 0, 0 < phi < 1, t(b) <= -1.5, 2 <= hl <= 120 h, |mu - window mean| <= 2 sd(window)  (the P2 bot's own tests)
  entry    flat, usable fit, Z_IN <= |z| < 4, bar not the first after a closed period, not from Fri 16:00Z; 8 h cool-down after a
           non-profit exit.  Signal and fill at the same close (OPTIMISTIC: live the close is known only when the bar ends).
           z < 0 -> long HH / short WTI (dollar-neutral, equal notional); z > 0 -> the reverse.
  exit     (checked from the bar after entry) first of: take profit when the signed z is back within Z_OUT of the mean or
           through it (side*z >= -Z_OUT; current rolling fit, else the entry fit); z stop when adverse |z| >= 4; time stop
           at 3 x the entry half-life (hours of clock time); forced flat from Fri 20:00Z.  Exit at that bar's close.
  costs    48 bps (4 fills x 12) + median open spread of HH + median open spread of WTI (bps of per-leg notional)
  P&L      bps of per-leg notional: side x [(HH1/HH0 - 1) - (WTI1/WTI0 - 1)] x 1e4, no funding, no compounding""")


def fit_window(s, ts, i, W):
    j0 = max(0, i - W + 1)
    seg = np.arange(j0, i + 1)
    pi = seg[1:][np.diff(ts[seg]) == 3600]
    if len(pi) < 48:
        return None
    x = s[pi - 1]; y = s[pi] - x
    xm, ym = x.mean(), y.mean(); sxx = ((x - xm) ** 2).sum()
    if sxx <= 0:
        return None
    b = ((x - xm) * (y - ym)).sum() / sxx
    a = ym - b * xm
    res = y - a - b * x
    rv = (res ** 2).sum() / (len(x) - 2)
    t = b / math.sqrt(rv / sxx) if rv > 0 else 0.0
    phi = 1 + b
    if not (b < 0 and 0 < phi < 1 and t <= -1.5):
        return dict(ok=False)
    hl = math.log(2) / -math.log(phi)
    sd = math.sqrt(rv / (1 - phi ** 2))
    mu = -a / b
    w = s[j0:i + 1]
    if not (2 <= hl <= 120) or abs(mu - w.mean()) > 2 * w.std():
        return dict(ok=False)
    return dict(ok=True, hl=hl, sd=sd, mu=mu, z=(s[i] - mu) / sd)


def replay(s, ts, hh_, wt_, W, z_in, z_out, z_stop, cost_bps, hold_hl=3.0, cool_h=8.0, collect=None):
    n = len(s)
    trades = []
    pos = None
    cool_until = -1e18
    usable = 0; evalbars = 0
    for i in range(48, n):
        T = ts[i]
        f = fit_window(s, ts, i, W)
        if f is not None:
            evalbars += 1
            usable += bool(f["ok"])
        if pos is not None:
            z_now = f["z"] if (f and f["ok"]) else (s[i] - pos["mu"]) / pos["sd"]
            held = (T - pos["T0"]) / 3600.0
            reason = None
            if dow(T) == 4 and hr(T) >= 20:
                reason = "weekend flat"
            elif pos["side"] * z_now >= -z_out:
                reason = "take profit"
            elif pos["side"] * z_now <= -z_stop:
                reason = "z stop"
            elif held >= hold_hl * pos["hl"]:
                reason = "time stop"
            if reason:
                g = pos["side"] * ((hh_[i] / pos["hh0"] - 1) - (wt_[i] / pos["wt0"] - 1)) * 1e4
                trades.append(dict(T0=pos["T0"], T1=T, side=pos["side"], z0=pos["z0"], hl=pos["hl"], hold=held, gross=g,
                                   net=g - cost_bps, reason=reason))
                pos = None
                if reason in ("z stop", "time stop") or g - cost_bps <= 0:
                    cool_until = T + cool_h * 3600
            continue
        if f is None or not f["ok"] or REOPEN[i]:
            continue
        if not (z_in <= abs(f["z"]) < z_stop):
            continue
        if (dow(T) == 4 and hr(T) >= 16) or dow(T) >= 5 or T < cool_until:
            continue
        pos = dict(T0=T, side=-1 if f["z"] > 0 else 1, z0=f["z"], hl=f["hl"], mu=f["mu"], sd=f["sd"], hh0=hh_[i], wt0=wt_[i])
        pos["side"] = 1 if f["z"] < 0 else -1          # z<0: spread cheap -> long HH short WTI (long s)
    open_pos = pos
    if collect is not None:
        collect.update(usable=usable, evalbars=evalbars, open_pos=open_pos)
    return trades


def episodes(trades, gap_h=24.0):
    if not trades:
        return 0
    ep = 1
    for a, b in zip(trades, trades[1:]):
        if b["T0"] - a["T1"] > gap_h * 3600:
            ep += 1
    return ep


def summarize(tr, label):
    if not tr:
        print(f"   {label}: 0 trades")
        return
    g = np.array([t["gross"] for t in tr]); nn = np.array([t["net"] for t in tr])
    se = nn.std(ddof=1) / math.sqrt(len(nn)) if len(nn) > 1 else float("nan")
    print(f"   {label}: trades {len(tr):2d} | episodes {episodes(tr)} | wins(net>0) {int((nn > 0).sum())} | gross/trade {g.mean():+7.1f} bps "
          f"| net/trade {nn.mean():+7.1f} (se {se:.1f}) | total net {nn.sum():+8.1f} | mean hold {np.mean([t['hold'] for t in tr]):5.1f} h "
          f"| exits {dict(Counter(t['reason'] for t in tr))}")


VARS = [("V1 spec: W=168, in 2.0, out 0.3, stop 4", dict(W=168, z_in=2.0, z_out=0.3, z_stop=4.0)),
        ("V2 long window: W=336, in 2.0, out 0.3, stop 4", dict(W=336, z_in=2.0, z_out=0.3, z_stop=4.0)),
        ("V3 stricter entry: W=168, in 3.0, out 0.3, stop 5", dict(W=168, z_in=3.0, z_out=0.3, z_stop=5.0))]
COST_MED = HUR
COST_P90 = HUR90
res_replay = {}
for lab, pr in VARS:
    col = {}
    tr = replay(S, TS, hh, wt, pr["W"], pr["z_in"], pr["z_out"], pr["z_stop"], COST_MED, collect=col)
    res_replay[lab] = tr
    print(f"\n{lab}")
    print(f"   fit usable on {col['usable']} of {col['evalbars']} evaluable bars ({col['usable'] / max(1, col['evalbars']):.1%}); "
          f"cost charged {COST_MED:.1f} bps per trade (median spreads); at p90 spreads {COST_P90:.1f}")
    summarize(tr, "HH/WTI, median-spread costs")
    if tr:
        nn90 = np.array([t["gross"] for t in tr]) - COST_P90
        print(f"   at p90 spread costs: net/trade {nn90.mean():+.1f}, wins {int((nn90 > 0).sum())} of {len(tr)}")
    if col["open_pos"]:
        o = col["open_pos"]
        print(f"   still open at the end of data: entered {fmt(o['T0'])} side {o['side']:+d} z0 {o['z0']:+.2f} (not counted)")
    for t in tr:
        print(f"      {fmt(t['T0'])} -> {fmt(t['T1'])} side {t['side']:+d} z0 {t['z0']:+5.2f} hl {t['hl']:5.1f} h hold {t['hold']:5.1f} h "
              f"gross {t['gross']:+7.1f} net {t['net']:+7.1f}  {t['reason']}")

# Brent as the crude leg (same V1 only; Brent has one known bad print on 11-24 22:00 in the earlier study)
TSB = joint([HH, BRT])
hhb = np.array([C[HH][t][4] for t in TSB]); brb = np.array([C[BRT][t][4] for t in TSB])
SB = np.log(hhb / brb)
dsb = np.diff(SB); consb = np.diff(TSB) == 3600
print("\nSame V1 with Brent as the crude leg (HH vs Brent; Brent's known 11-24 22:00Z bad print left IN, and the MAD-filtered step count below):")
print(f"   joint bars {len(TSB)}; 6-MAD steps in ds: {int(mad_flag(np.where(consb, dsb, np.nan)).sum())}")
pairs_b = np.concatenate([[False], consb])
rB = ols_ar1(SB, pairs_b)
print(f"   AR(1): n {rB['n']} b {rB['b']:.5f} t {rB['t']:.2f} half-life {rB['hl']:.1f} h stationary sd {rB['sd']:.4f}")
# generic replay needs module-level REOPEN; temporarily swap
_REO, _CONS = REOPEN, CONS
REOPEN = np.concatenate([[True], np.diff(TSB) > 3600])
colb = {}
trb = replay(SB, TSB, hhb, brb, 168, 2.0, 0.3, 4.0, FILLS * FEE + SP_HH + SP_BRT, collect=colb)
REOPEN = _REO
print(f"   V1 on HH/Brent: fit usable {colb['usable']} of {colb['evalbars']} bars; cost {FILLS * FEE + SP_HH + SP_BRT:.1f} bps")
summarize(trb, "HH/Brent")

# Null: bootstrapped (HH, WTI) step pairs - keeps the correlation and fat tails, destroys any serial structure
H("3b. REPLAY CONTROL: the same rules on bootstrapped random-walk paths (no mean reversion by construction)")
cons_idx = np.where(CONS)[0]
gap_idx = np.where(~CONS)[0][1:] if not CONS[0] else np.where(~CONS)[0]
gap_idx = np.array([i for i in range(1, N) if not CONS[i]])
step_cons = np.column_stack([np.log(hh[cons_idx] / hh[cons_idx - 1]), np.log(wt[cons_idx] / wt[cons_idx - 1])])
step_gap = np.column_stack([np.log(hh[gap_idx] / hh[gap_idx - 1]), np.log(wt[gap_idx] / wt[gap_idx - 1])])
step_cons = step_cons - step_cons.mean(axis=0); step_gap = step_gap - step_gap.mean(axis=0)
NSIM = 250
rng2 = np.random.default_rng(SEED + 1)
print(f"{NSIM} paths per variant; per path the full replay (fit at every bar) is run; mean over paths of per-trade stats")
for lab, pr in VARS:
    ntr = []; gm = []; nm_ = []; pos_paths = 0
    allg = []
    for _ in range(NSIM):
        sc = step_cons[rng2.integers(0, len(step_cons), N)]
        sg = step_gap[rng2.integers(0, len(step_gap), N)]
        st = np.where(CONS[:, None], sc, sg)
        st[0] = 0
        lh = np.log(hh[0]) + np.cumsum(st[:, 0]); lw = np.log(wt[0]) + np.cumsum(st[:, 1])
        h_, w_ = np.exp(lh), np.exp(lw)
        tr = replay(np.log(h_ / w_), TS, h_, w_, pr["W"], pr["z_in"], pr["z_out"], pr["z_stop"], COST_MED)
        ntr.append(len(tr))
        if tr:
            g = [t["gross"] for t in tr]
            allg += g
            gm.append(np.mean(g)); nm_.append(np.mean(g) - COST_MED)
    ntr = np.array(ntr); gm = np.array(gm)
    obs = res_replay[lab]
    og = np.mean([t["gross"] for t in obs]) if obs else float("nan")
    print(f"   {lab}\n      random-walk paths: trades/path mean {ntr.mean():.1f} (5-95%: {np.percentile(ntr, 5):.0f}-{np.percentile(ntr, 95):.0f}), paths with 0 trades {int((ntr == 0).sum())}; "
          f"gross/trade across paths: mean {np.mean(allg):+.1f} bps, 5-95% of path means [{np.percentile(gm, 5):+.1f}, {np.percentile(gm, 95):+.1f}]; "
          f"share of paths with positive NET/trade {np.mean(np.array(nm_) > 0):.1%}\n      observed: {len(obs)} trades, gross/trade {og:+.1f} bps -> "
          f"{'inside' if (len(obs) and np.percentile(gm, 5) <= og <= np.percentile(gm, 95)) else 'outside or undefined vs'} the random-walk 5-95% band")

H("3c. WHY ZERO TRADES; AND AN UNGATED EVENT STUDY (diagnostics only: NOT a fourth replay variant, no trading rule is tuned on it)")


def fit_raw(s, ts, i, W):
    j0 = max(0, i - W + 1)
    seg = np.arange(j0, i + 1)
    pi = seg[1:][np.diff(ts[seg]) == 3600]
    if len(pi) < 48:
        return None
    x = s[pi - 1]; y = s[pi] - x
    xm, ym = x.mean(), y.mean(); sxx = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / sxx
    a = ym - b * xm
    rv = (((y - a - b * x) ** 2).sum()) / (len(x) - 2)
    t_ = b / math.sqrt(rv / sxx)
    phi = 1 + b
    w = s[j0:i + 1]
    d = dict(b=b, t=t_, phi=phi, wmean=w.mean(), wsd=w.std())
    if 0 < phi < 1:
        d.update(hl=math.log(2) / -math.log(phi), sd=math.sqrt(rv / (1 - phi ** 2)), mu=-a / b)
        d["z"] = (s[i] - d["mu"]) / d["sd"]
    return d


for W in (168, 336):
    fits = [(i, fit_raw(S, TS, i, W)) for i in range(48, N)]
    fits = [(i, f) for i, f in fits if f]
    tot = len(fits)
    c_b = [(i, f) for i, f in fits if f["b"] < 0]
    c_phi = [(i, f) for i, f in c_b if "z" in f]
    c_t = [(i, f) for i, f in c_phi if f["t"] <= -1.5]
    c_hl = [(i, f) for i, f in c_t if 2 <= f["hl"] <= 120]
    c_mu = [(i, f) for i, f in c_hl if abs(f["mu"] - f["wmean"]) <= 2 * f["wsd"]]
    print(f"\nW = {W}: evaluable bars {tot}")
    print(f"   funnel: b<0 {len(c_b)} -> 0<phi<1 {len(c_phi)} -> t<=-1.5 {len(c_t)} -> 2<=hl<=120 h {len(c_hl)} -> |mu-window mean|<=2sd {len(c_mu)} (= usable)")
    z2 = lambda L: sum(1 for i, f in L if abs(f["z"]) >= 2)
    print(f"   bars with |z_fit| >= 2 at each stage: {z2(c_phi)} / {z2(c_t)} / {z2(c_hl)} / {z2(c_mu)}   (max |z| among usable bars: "
          f"{max([abs(f['z']) for i, f in c_mu] or [0]):.2f}; among all phi-valid fits: {max([abs(f['z']) for i, f in c_phi] or [0]):.2f})")
    if c_mu:
        hls = [f["hl"] for i, f in c_mu]
        print(f"   usable fits: half-life median {np.median(hls):.0f} h (min {min(hls):.0f}, max {max(hls):.0f}); median |z| {np.median([abs(f['z']) for i, f in c_mu]):.2f}")
    lost = [(i, f) for i, f in c_phi if abs(f["z"]) >= 2 and (i, f) not in c_mu]
    print(f"   |z_fit| >= 2 bars that a gate removed: {len(lost)}; of them t > -1.5: {sum(1 for i, f in lost if f['t'] > -1.5)}, "
          f"hl > 120: {sum(1 for i, f in lost if f['t'] <= -1.5 and f['hl'] > 120)}")

print("\nUngated event study (trailing 168-bar static z = (s - mean) / sd of the window ending at t, no OU fit, no gate).")
print("Event = first hour of a run with |z| >= 2; runs separated by >= 24 h are separate episodes.  Forward change in the direction of reversion,\n"
      "in bps of s, to the bar exactly h calendar hours later (landings in a closed period dropped).  Cost hurdle for reference: "
      f"{HUR:.0f} bps.  n is the number of EPISODES, not hours.")
zs = np.full(N, np.nan)
for i in range(72, N):
    w = S[max(0, i - 167):i + 1]
    zs[i] = (S[i] - w.mean()) / w.std()
hours_ev = np.where(np.abs(zs) >= 2)[0]
print(f"   hours with |z| >= 2: {len(hours_ev)} of {int(np.sum(~np.isnan(zs)))}; z range {np.nanmin(zs):.2f} .. {np.nanmax(zs):.2f}")
eps, last = [], -1e18
for i in hours_ev:
    if TS[i] - last >= 24 * 3600:
        eps.append(i)
    last = TS[i]
print(f"   episodes: {len(eps)}  at " + ", ".join(f"{fmt(TS[i])} z {zs[i]:+.2f}" for i in eps))
for h in (4, 24, 72):
    vals = []
    for i in eps:
        j = int(np.searchsorted(TS, TS[i] + h * 3600))
        if j < N and TS[j] - (TS[i] + h * 3600) < 1:
            vals.append(-np.sign(zs[i]) * (S[j] - S[i]) * 1e4)
    vals = np.array(vals)
    allv = []
    for i in hours_ev:
        j = int(np.searchsorted(TS, TS[i] + h * 3600))
        if j < N and TS[j] - (TS[i] + h * 3600) < 1:
            allv.append(-np.sign(zs[i]) * (S[j] - S[i]) * 1e4)
    allv = np.array(allv)
    print(f"   h = {h:2d}: episodes with a landing bar {len(vals)}: mean reversion {vals.mean() if len(vals) else float('nan'):+7.1f} bps, "
          f"median {np.median(vals) if len(vals) else float('nan'):+7.1f}, positive {int((vals > 0).sum())} of {len(vals)} | all event hours (overlapping) n {len(allv)}: "
          f"mean {allv.mean() if len(allv) else float('nan'):+7.1f}, positive {np.mean(allv > 0) if len(allv) else float('nan'):.0%}")

H("3d. REPLAY SELF-TEST: the same replay code on SYNTHETIC mean-reverting spreads (checks that zero trades is not a bug)")
print("log HH = log WTI(bootstrapped RW) + s, s an OU on the real grid (same gaps), step noise 60 bps; 100 paths each.  V1 rules, median-spread costs.")
rng3 = np.random.default_rng(SEED + 7)
for hl_true in (12.0, 48.0):
    phi_ = 2 ** (-1 / hl_true)
    nt, gg, nn_ = [], [], []
    for _ in range(100):
        s_ = sim_ou(rng3, phi_, 0.0060, mu=-0.85)
        lw = np.log(wt[0]) + np.cumsum(np.concatenate([[0.0], step_cons[rng3.integers(0, len(step_cons), N - 1)][:, 1]]))
        w_ = np.exp(lw); h_ = w_ * np.exp(s_)
        tr = replay(s_, TS, h_, w_, 168, 2.0, 0.3, 4.0, COST_MED)
        nt.append(len(tr))
        for x in tr:
            gg.append(x["gross"]); nn_.append(x["net"])
    print(f"   true half-life {hl_true:4.0f} h (stationary sd {0.0060 / math.sqrt(1 - phi_ ** 2) * 1e4:.0f} bps): trades/path {np.mean(nt):.1f}, gross/trade {np.mean(gg):+.1f} bps, "
          f"net/trade {np.mean(nn_):+.1f} bps, share of trades net-positive {np.mean(np.array(nn_) > 0):.0%}")

# ----------------------------------------------------------------------------------------------- lead/lag
H("4. DOES HH LEAD OR LAG WTI?  cross-correlation of hourly log returns, lags -3..+3, and who drives the ratio")
print("corr(r_HH[t], r_WTI[t+k]) on exactly-consecutive-hour returns.  k > 0: HH leads WTI; k < 0: WTI leads HH.  +/-1.96/sqrt(n) is the 95% band under independence.\n")


def grid_returns(legs_ts, px):
    t0, t1 = int(legs_ts[0]), int(legs_ts[-1])
    g = np.arange(t0, t1 + 1, 3600)
    arr = np.full(len(g), np.nan)
    arr[((legs_ts - t0) // 3600).astype(int)] = px
    r = np.full(len(g), np.nan)
    r[1:] = np.log(arr[1:] / arr[:-1])
    return g, r


def xcorr_table(ra, rb, name_a, name_b, spearman=True):
    print(f"   corr({name_a}[t], {name_b}[t+k]):")
    print(f"   {'k':>3s} {'n':>5s} {'pearson':>9s} {'spearman':>9s} {'pearson, 6-MAD clipped':>24s}")
    out = {}
    for k in range(-3, 4):
        if k >= 0:
            a, b = ra[:len(ra) - k] if k else ra, rb[k:]
        else:
            a, b = ra[-k:], rb[:len(rb) + k]
        m = ~np.isnan(a) & ~np.isnan(b)
        a2, b2 = a[m], b[m]
        ca = np.clip(a2, np.median(a2) - 6 * np.median(abs(a2 - np.median(a2))) * 1.4826, np.median(a2) + 6 * np.median(abs(a2 - np.median(a2))) * 1.4826)
        cb = np.clip(b2, np.median(b2) - 6 * np.median(abs(b2 - np.median(b2))) * 1.4826, np.median(b2) + 6 * np.median(abs(b2 - np.median(b2))) * 1.4826)
        pr = np.corrcoef(a2, b2)[0, 1]; sp = sps.spearmanr(a2, b2)[0]; cl = np.corrcoef(ca, cb)[0, 1]
        out[k] = (pr, len(a2))
        star = " *" if abs(pr) > 1.96 / math.sqrt(len(a2)) else ""
        print(f"   {k:+3d} {len(a2):5d} {pr:9.3f} {sp:9.3f} {cl:24.3f}{star}")
    return out


g_hh, R_HH = grid_returns(TS, hh)
g_w, R_W = grid_returns(TS, wt)
xcorr_table(R_HH, R_W, "r_HH", "r_WTI")
print("   (* = outside the 95% band)")
TS3 = joint([HH, WTI, BRT])
hh3 = np.array([C[HH][t][4] for t in TS3]); br3 = np.array([C[BRT][t][4] for t in TS3]); wt3 = np.array([C[WTI][t][4] for t in TS3])
_, R_HH3 = grid_returns(TS3, hh3); _, R_B3 = grid_returns(TS3, br3); _, R_W3 = grid_returns(TS3, wt3)
print("\n   HH vs Brent (joint HH+WTI+Brent bars):")
xcorr_table(R_HH3, R_B3, "r_HH", "r_Brent")
print("\n   reference, WTI vs Brent (the two crude legs; should be near 1 at k=0):")
xcorr_table(R_W3, R_B3, "r_WTI", "r_Brent")

print("\nVariance decomposition of the hourly ratio return  d = r_HH - r_WTI  (Var d = Var r_HH + Var r_WTI - 2 Cov):")
m = ~np.isnan(R_HH) & ~np.isnan(R_W)
a, b = R_HH[m], R_W[m]
vh, vw, cv = a.var(ddof=1), b.var(ddof=1), np.cov(a, b)[0, 1]
vd = vh + vw - 2 * cv
beta = cv / vw
r2 = np.corrcoef(a, b)[0, 1] ** 2
print(f"   n {len(a)}: Var r_HH {vh * 1e8:.0f}, Var r_WTI {vw * 1e8:.0f}, Cov {cv * 1e8:.0f}  (bps^2); Var d {vd * 1e8:.0f}")
print(f"   share of Var d from the HH leg {vh / vd:.1%}, from the WTI leg {vw / vd:.1%}, from the covariance term {-2 * cv / vd:+.1%}")
print(f"   regression r_HH = alpha + beta r_WTI: beta {beta:.3f}, R^2 {r2:.3f} -> HH-idiosyncratic share of HH variance {1 - r2:.1%}; "
      f"idiosyncratic HH variance as a share of Var d: {vh * (1 - r2) / vd:.1%}")
# multi-hour and level versions
def stitch(x):
    return np.concatenate([[x[0]], x[0] + np.cumsum(np.where(CONS[1:], np.diff(x), 0.0))])


LH_ST, LW_ST = stitch(np.log(hh)), stitch(np.log(wt))
for k in (4, 24):
    dd = np.column_stack([LH_ST[k:] - LH_ST[:-k], LW_ST[k:] - LW_ST[:-k]])
    vh_, vw_, cv_ = dd[:, 0].var(ddof=1), dd[:, 1].var(ddof=1), np.cov(dd[:, 0], dd[:, 1])[0, 1]
    vd_ = vh_ + vw_ - 2 * cv_
    print(f"   {k:2d}-trading-hour returns (stitched, overlapping, n {len(dd)}): HH share {vh_ / vd_:.1%}, WTI share {vw_ / vd_:.1%}, covariance {-2 * cv_ / vd_:+.1%}; corr {np.corrcoef(dd.T)[0, 1]:.3f}")
lh_, lw_ = np.log(hh), np.log(wt)
# level: deviations from trailing 7-day mean
def trailing_dev_generic(x):
    return trailing_dev(x, TS)
dh, dw = trailing_dev_generic(lh_), trailing_dev_generic(lw_)
mm = ~np.isnan(dh)
vh_, vw_, cv_ = dh[mm].var(ddof=1), dw[mm].var(ddof=1), np.cov(dh[mm], dw[mm])[0, 1]
vd_ = vh_ + vw_ - 2 * cv_
print(f"   level deviations from the trailing 7-day mean (n {int(mm.sum())}): Var(dev ln HH) {vh_ * 1e8:.0f}, Var(dev ln WTI) {vw_ * 1e8:.0f}, "
      f"Cov {cv_ * 1e8:.0f}; HH share of Var(dev s) {vh_ / vd_:.1%}, WTI {vw_ / vd_:.1%}, covariance {-2 * cv_ / vd_:+.1%}")
# jump concentration
dsv = np.nan_to_num(ds, nan=0.0)
order = np.argsort(-dsv ** 2)
tot = (dsv ** 2).sum()
for kk in sorted(set((5, 10, int(0.05 * CONS.sum())))):
    print(f"   top {kk:3d} hourly |ds| steps carry {(dsv[order[:kk]] ** 2).sum() / tot:.1%} of the sum of squared steps; "
          f"of those, HH-led (|r_HH| > |r_WTI|): {int(np.sum(np.abs(np.nan_to_num(rh[order[:kk]])) > np.abs(np.nan_to_num(rw[order[:kk]]))))}")
print(f"   excess kurtosis of 1-h ds {sps.kurtosis(ds[CONS]):.2f}, of r_HH {sps.kurtosis(rh[CONS]):.2f}, of r_WTI {sps.kurtosis(rw[CONS]):.2f}")
print("   10 largest |ds| hours with the leg that moved:")
for i in order[:10]:
    print(f"      {fmt(TS[i])}  ds {ds[i] * 1e4:+6.0f}  r_HH {rh[i] * 1e4:+6.0f}  r_WTI {rw[i] * 1e4:+6.0f}  dow {dow(TS[i])}")

# ----------------------------------------------------------------------------------------------- hour of day / EIA
H("5. HH HOUR-OF-DAY VOLATILITY AND THE THURSDAY 15:30Z EIA STORAGE RELEASE")
print("Candle label = END of the hour (UTC).  The 16:00 candle covers 15:00-16:00 and so contains 15:30Z (10:30 ET in winter).")
print("The hourly return is the candle-close to candle-close return on exactly-consecutive hours; the range is (high-low)/close in bps.\n")
hours_all = np.array([hr(t_) for t_ in TS])
rng_hh = (hh_hi - hh_lo) / hh * 1e4
rng_w = (wt_hi - wt_lo) / wt * 1e4
print(f"{'end hr':>6s} {'n':>4s} {'HH mean|r|':>11s} {'HH sd r':>8s} {'HH range':>9s} {'WTI mean|r|':>12s} {'WTI range':>10s} {'HH/WTI |r|':>11s} {'HH vol(ct) med':>15s}")
for h_ in range(24):
    m = CONS & (np.array([hr(t) for t in TS]) == h_)
    if m.sum() < 3:
        print(f"{h_:6d} {int(m.sum()):4d}  (too few)")
        continue
    print(f"{h_:6d} {int(m.sum()):4d} {np.mean(np.abs(rh[m])) * 1e4:11.1f} {np.std(rh[m]) * 1e4:8.1f} {np.mean(rng_hh[m]):9.1f} "
          f"{np.mean(np.abs(rw[m])) * 1e4:12.1f} {np.mean(rng_w[m]):10.1f} {np.mean(np.abs(rh[m])) / np.mean(np.abs(rw[m])):11.2f} {np.median(hh_vol[m]):15.0f}")
vol_by_h = {h_: np.median(hh_vol[hours_all == h_]) for h_ in range(24) if np.any(hours_all == h_)}
pk = max(vol_by_h, key=vol_by_h.get)
print(f"\nlabel check: HH median candle volume peaks at the candle labelled {pk:02d}:00 ({vol_by_h[pk]:.0f} contracts vs the next highest "
      f"{sorted(vol_by_h.values())[-2]:.0f}); NYMEX NG/CL settle 14:30 ET = 19:30Z, which lies in 19:00-20:00 -> consistent with end-of-period labels")
allabs = np.nanmean(np.abs(rh)) * 1e4
print(f"\noverall HH mean |hourly return| {allabs:.1f} bps; mean range {np.mean(rng_hh[CONS]):.1f} bps")
hours = np.array([hr(t) for t in TS]); dws = np.array([dow(t) for t in TS])
thu16 = np.where(CONS & (dws == 3) & (hours == 16))[0]
oth16 = np.where(CONS & (dws != 3) & (hours == 16))[0]
print(f"\nThursday 16:00-end candle (covers 15:30Z): {len(thu16)} Thursdays in the sample; other weekdays' 16:00 candles: {len(oth16)}")
print(f"   {'date':>16s} {'|r_HH| bps':>11s} {'rank of 22 hrs that day':>24s} {'HH range':>9s} {'vol / median same hr':>21s} {'r_WTI':>7s} {'dev of s next 1h/4h/8h (bps)':>32s}")
med_vol16 = np.median(hh_vol[hours == 16])
for i in thu16:
    day = (TS[i] // 86400)
    sameday = [j for j in range(N) if TS[j] // 86400 == day and CONS[j]]
    ranks = sorted([abs(rh[j]) for j in sameday], reverse=True)
    rk = ranks.index(abs(rh[i])) + 1
    fut = []
    for h_ in (1, 4, 8):
        j = i + h_
        fut.append(f"{(S[j] - S[i]) * 1e4:+5.0f}" if j < N and TS[j] - TS[i] == 3600 * h_ else "  n/a")
    print(f"   {fmt(TS[i]):>16s} {abs(rh[i]) * 1e4:11.1f} {rk:>10d} of {len(sameday):2d}           {rng_hh[i]:9.1f} {hh_vol[i] / med_vol16:21.2f} {rw[i] * 1e4:+7.0f} {'/'.join(fut):>32s}")
a_thu = np.abs(rh[thu16]) * 1e4
a_oth = np.abs(rh[oth16]) * 1e4
print(f"\n   mean |r_HH| at Thursday 16:00: {a_thu.mean():.1f} bps (n {len(a_thu)}) vs other days' 16:00: {a_oth.mean():.1f} (n {len(a_oth)}) vs all HH hours {allabs:.1f}")
if len(a_thu) >= 2:
    u = sps.mannwhitneyu(a_thu, a_oth, alternative="greater")
    print(f"   Mann-Whitney (Thursday 16:00 |r| > other days' 16:00 |r|): U {u.statistic:.0f}, one-sided p = {u.pvalue:.3f}  (n = {len(a_thu)} vs {len(a_oth)}: underpowered)")
    allothers = np.abs(rh[CONS & ~np.isin(np.arange(N), thu16)]) * 1e4
    u2 = sps.mannwhitneyu(a_thu, allothers, alternative="greater")
    print(f"   vs ALL other hours: U {u2.statistic:.0f}, one-sided p = {u2.pvalue:.3f}")
# neighbours
for lab, h_ in (("15:00 candle", 15), ("16:00 candle", 16), ("17:00 candle", 17)):
    idx = np.where(CONS & (dws == 3) & (hours == h_))[0]
    idx_o = np.where(CONS & (dws != 3) & (hours == h_))[0]
    print(f"   Thursday {lab}: mean |r| {np.mean(np.abs(rh[idx])) * 1e4:6.1f} (n {len(idx)}) vs other days {np.mean(np.abs(rh[idx_o])) * 1e4:6.1f} (n {len(idx_o)}); "
          f"mean range {np.mean(rng_hh[idx]):6.1f} vs {np.mean(rng_hh[idx_o]):6.1f}")
wed = [i for i in range(N) if CONS[i] and TS[i] >= datetime(2026, 11, 25, 14, tzinfo=timezone.utc).timestamp() and TS[i] <= datetime(2026, 11, 25, 18, tzinfo=timezone.utc).timestamp()]
print("\nThanksgiving week: the Thursday 11-26 release was (I believe, UNVERIFIED) moved to Wednesday 11-25; HH candles around Wed 15:30Z:")
for i in wed:
    print(f"   {fmt(TS[i])}: r_HH {rh[i] * 1e4:+6.0f} bps, range {rng_hh[i]:6.1f} bps, volume {hh_vol[i]:.0f}")
print("\nThursday coverage: hours with a candle on Thursdays vs other weekdays (the 09:00 and 10:00 candles are missing on Thursdays):")
for h_ in (8, 9, 10, 11):
    print(f"   candle ending {h_:02d}:00: Thursdays {int(np.sum((dws == 3) & (hours == h_)))} of {len(set(int(t // 86400) for t, d_ in zip(TS, dws) if d_ == 3))} Thursdays; "
          f"other weekdays {int(np.sum((dws != 3) & (hours == h_)))} of {len(set(int(t // 86400) for t, d_ in zip(TS, dws) if d_ != 3))} days")
print("\nDONE")
