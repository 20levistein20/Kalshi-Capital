#!/usr/bin/env python3
"""p4-w28-hold-vs-sell-2026-12-26.py - read-only quant study: P(AAA print on 12-28 > 3.34) two ways, then hold vs sell
for the paper bot's 118 YES lots on KXAAAGASW-26DEC28-3.3400 (avg 0.56) and 14 YES lots on -3.3600 (avg 0.19).

Run:   python3 -I research/notes/p4-w28-hold-vs-sell-2026-12-26.py > research/notes/p4-w28-hold-vs-sell-2026-12-26.out.txt
Reads only: engine.panel (nothing under data/, engine/, fund/, config/, scripts/, tests/ is changed) and
engine.fees.kalshi_fee (the engine's own taker-fee function).  No network, no account tools, no orders, no credentials.
Writes nothing itself; the .out.txt is stdout.  Fixed RNG seed.

SOURCES (each number in the output says which):
  [PRINTS]  panel.prints('data'), series KXAAAGASD: settlement print per day (src 'history' = Kalshi's own history
            2026-08-22..12-19; no src = the fund's recorded settle values 12-20..12-25).
  [USER-W]  W-28 ladder at 14:38Z as stated in the task brief (not in the ledger: the ledger's last frame is older).
  [USER-D]  D-27 daily ladder as stated in the task brief.
  [USER-BOOK] YES bid depth of W-28 3.34 as stated in the task brief.
  [FRAME]   the ledger's latest recorded frame (panel.frames), read here and printed with its own timestamp.
  [LIVE]    KXAAAGASW-26DEC28-3.3400 / -3.3600 order books fetched during the session with the connector's PUBLIC
            get_market_orderbook (snapshot, no timestamp in the result, at most ten levels per side), pasted below as constants.
"""
import math
import os
import subprocess
import sys
import time
import datetime as dt

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import numpy as np
from scipy.stats import norm
from engine import panel
from engine.fees import kalshi_fee

B = 10000            # bootstrap repetitions
BLOCK = 7            # moving-block length in days for the dependent bootstrap
SEED = 20261226
rng = np.random.default_rng(SEED)

LVL_NOW = 3.3405     # D-27 ladder centre  [USER-D]
LVL_ALT = 3.3365     # alternative level   [task brief]
K34, K36 = 3.34, 3.36
EPS = 1e-9


def hr(t):
    print("\n" + "=" * 100 + "\n" + t + "\n" + "=" * 100)


# ----------------------------------------------------------------------------------------------------------
hr("0. PROVENANCE")
try:
    rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
except Exception:
    rev = "?"
print("repo HEAD", rev, "| run at", time.strftime("%F %T", time.gmtime()), "UTC | numpy", np.__version__, "| seed", SEED, "| B", B, "| block", BLOCK)

# ----------------------------------------------------------------------------------------------------------
hr("1. THE DAILY SERIES  [PRINTS]  panel.prints('data'), series KXAAAGASD")
raw = panel.prints("data")
rows = []
for k, v in raw.items():
    if v.get("series") != "KXAAAGASD":
        continue
    lab = k.split("-")[-1]                       # 26DEC25
    d = dt.datetime.strptime("20" + lab, "%Y%b%d").date()
    rows.append((d, float(v["v"]), v.get("src", "recorded")))
rows.sort()
dates = [r[0] for r in rows]
p = np.array([r[1] for r in rows])
n = len(p)
gaps = [(dates[i], dates[i + 1]) for i in range(n - 1) if (dates[i + 1] - dates[i]).days != 1]
print(f"days {n}: {dates[0]} .. {dates[-1]}   (history {sum(r[2]=='history' for r in rows)}, recorded {sum(r[2]=='recorded' for r in rows)})")
print("calendar gaps:", gaps if gaps else "none (every day present, so 'distance h days' = h rows apart)")
print("last 8 prints:", ", ".join(f"{r[0].strftime('%m-%d')} {r[1]:.4f}" for r in rows[-8:]))
assert dates[-1] == dt.date(2026, 12, 25), "last print on file is expected to be 12-25 (12-26 not posted yet)"
print("print precision: 4 decimals; YES iff print > strike strictly (task brief), so print == 3.3400 is NO.")
d1 = np.diff(p)
print(f"1-day changes n={len(d1)}: mean {d1.mean():+.5f}  sd {d1.std(ddof=1):.5f}   (full sample, includes the Sep-Nov trends)")

# ----------------------------------------------------------------------------------------------------------
hr("2. (a) EMPIRICAL: change over h days, origin t -> t+h, for every origin t that also has a previous-day change")


def origins(h, since=None):
    """origin indices i with i-1 and i+h in range (so every sample below shares one set of origins)."""
    ii = np.arange(1, n - h)
    if since is not None:
        ii = ii[[dates[i] >= since for i in ii]]
    return ii


def delta(i, h):
    return p[i + h] - p[i]


def prev(i):
    return p[i] - p[i - 1]


def subset(ii, h, cond):
    if cond == "all":
        return ii
    pv = prev(ii)
    if cond == "neg":
        return ii[pv < -EPS]
    if cond == "pos":
        return ii[pv > EPS]
    if cond == "zero":
        return ii[np.abs(pv) <= EPS]
    raise ValueError(cond)


def prob(ii, h, cond, level, K, demean):
    s = subset(ii, h, cond)
    if len(s) == 0:
        return np.nan
    dl = delta(s, h)
    if demean:
        dl = dl - dl.mean()
    return float(np.mean(level + dl > K + EPS))


def resample(N, b):
    b = min(b, N)
    nb = math.ceil(N / b)
    st = rng.integers(0, N - b + 1, nb)
    return (st[:, None] + np.arange(b)).ravel()[:N]


def boot_se(ii, h, cond, level, K, demean, block):
    out = np.empty(B)
    N = len(ii)
    for r in range(B):
        j = ii[resample(N, block)]
        out[r] = prob(j, h, cond, level, K, demean)
    ok = ~np.isnan(out)
    return float(np.std(out[ok], ddof=1)), int((~ok).sum())


print("distribution of the change in the print (all origins, full sample); q = quantiles of the change, in cents")
for h in (1, 2, 3):
    ii = origins(h)
    dl = delta(ii, h)
    q = np.percentile(dl * 100, [5, 25, 50, 75, 95])
    print(f"  h={h}: n={len(ii):3d}  mean {dl.mean()*100:+.3f}c  sd {dl.std(ddof=1)*100:.3f}c  q05/25/50/75/95 = "
          + "/".join(f"{x:+.2f}" for x in q) + f"c  share(change==0) {np.mean(np.abs(dl)<EPS):.2f}")

print("\nconditional on the sign of the PREVIOUS 1-day change (p[t]-p[t-1]); mean and sd of the h-day change in cents")
print("  h  window            prev    n   mean(c)   sd(c)")
WINS = [("all (08-23..)", None), ("since 11-26 (30d)", dt.date(2026, 11, 26)), ("since 12-12 (14d)", dt.date(2026, 12, 12))]
for h in (1, 2):
    for wl, ws in WINS:
        ii = origins(h, ws)
        for cond in ("all", "neg", "pos", "zero"):
            s = subset(ii, h, cond)
            if len(s) < 2:
                print(f"  {h}  {wl:17s} {cond:5s} {len(s):4d}   (too few)")
                continue
            dl = delta(s, h)
            print(f"  {h}  {wl:17s} {cond:5s} {len(s):4d}  {dl.mean()*100:+7.3f}  {dl.std(ddof=1)*100:6.3f}")
ii1 = origins(1)
a = prev(ii1)
b_ = delta(ii1, 1)
m = (np.abs(a) > EPS) & (np.abs(b_) > EPS)
print(f"\nlag-1 autocorrelation of 1-day changes (origins {len(ii1)}): {np.corrcoef(a, b_)[0,1]:+.3f};  same-sign share among nonzero pairs: {np.mean(np.sign(a[m])==np.sign(b_[m])):.3f} (n={m.sum()})")
print("(the Sep-Nov decline is a trend, so persistence of sign is expected there and says little about the current flat regime; compare windows)")

# ---- probabilities --------------------------------------------------------------------------------------
hr("3. (a) P(print on 12-28 > K) = share of historical changes with level + change > K,  with bootstrap SE")
print("level: the starting point the change is applied to.  3.3405 = D-27 ladder centre [USER-D] (a market estimate of the 12-27 print, NOT an observed print);")
print("       3.3365 = alternative level [task brief]; 3.3492 = the last print actually on file (12-25), 3 days before 12-28 (h=3).")
print("h: days of change applied.  The brief treats 3.3405 as the 12-27 level + 1 day to 12-28 (h=1) and asks for h=2 as the 'level is itself uncertain' case.")
print("cond: sign of the previous 1-day change; for a model level the previous change is not observed - 'neg' is the applicable one (last observed 12-24->12-25 was -0.49c; 12-25 print -> 3.3405 is -0.87c).")
print("dm: 'y' = change sample re-centred to mean 0 (removes the Aug-Nov trend drift); 'n' = raw empirical distribution.")
print("SE_iid = bootstrap over origins; SE_blk7 = moving-block bootstrap, 7-day blocks (respects serial dependence); both B=%d, origins resampled BEFORE the conditioning filter is applied." % B)
print("Normal = 1-Phi((K-level-mean)/sd) with the sample mean and sd of the same subset, as a smoothness check on the step-function estimate.\n")

CFG = []   # (label, h, since, cond, demean, level, K)
for lvl in (LVL_NOW, LVL_ALT):
    for h in (1, 2):
        for wl, ws in WINS:
            for cond, dm in (("all", False), ("all", True), ("neg", False), ("pos", False)):
                CFG.append((wl, h, ws, cond, dm, lvl, K34))
for wl, ws in WINS:                                   # actual last print, 3 days to 12-28
    for cond, dm in (("all", False), ("all", True), ("neg", False)):
        CFG.append((wl, 3, ws, cond, dm, float(p[-1]), K34))
for h in (1, 2):                                      # the 3.36 rung
    for cond, dm in (("all", False), ("all", True), ("neg", False)):
        CFG.append(("all (08-23..)", h, None, cond, dm, LVL_NOW, K36))

print(" K     level   h  window            cond  dm   n_org n_sub   P_hat  SE_iid  SE_blk7  Normal   (empty resamples iid,blk)")
RES = {}
for (wl, h, ws, cond, dm, lvl, K) in CFG:
    ii = origins(h, ws)
    s = subset(ii, h, cond)
    if len(s) < 5:
        print(f" {K:.2f}  {lvl:.4f}  {h}  {wl:17s} {cond:5s} {'y' if dm else 'n'} {len(ii):6d} {len(s):5d}   n_sub < 5, not estimated")
        continue
    ph = prob(ii, h, cond, lvl, K, dm)
    se_i, e1 = boot_se(ii, h, cond, lvl, K, dm, 1)
    se_b, e2 = boot_se(ii, h, cond, lvl, K, dm, BLOCK)
    dl = delta(s, h)
    mu = 0.0 if dm else dl.mean()
    nrm = float(1 - norm.cdf((K - lvl - mu) / dl.std(ddof=1)))
    RES[(wl, h, cond, dm, lvl, K)] = (ph, se_i, se_b, len(s))
    print(f" {K:.2f}  {lvl:.4f}  {h}  {wl:17s} {cond:5s} {'y' if dm else 'n'} {len(ii):6d} {len(s):5d}  {ph:6.3f}  {se_i:6.3f}  {se_b:6.3f}   {nrm:6.3f}   ({e1},{e2})")

# ----------------------------------------------------------------------------------------------------------
hr("4. (b) LADDER: probit-linear fit  z = Phi^-1(P(YES)) = a + b*K,  centre c = -a/b, sd s = -1/b")


def pfit(pts, label):
    K = np.array([x[0] for x in pts])
    P = np.array([x[1] for x in pts])
    z = norm.ppf(P)
    b, a = np.polyfit(K, z, 1)
    c, s = -a / b, -1.0 / b
    res = P - norm.cdf((c - K) / s)
    print(f"  {label:60s} centre {c:.5f}  sd {s*100:.3f}c  P(>3.34) {norm.cdf((c-3.34)/s):.3f}  P(>3.36) {norm.cdf((c-3.36)/s):.5f}  resid(P) " + " ".join(f"{r:+.3f}" for r in res))
    return c, s


mid = lambda b_, a_: (b_ + a_) / 2
print("W-28 rungs [USER-W]: 3.31 bid 0.98 only; 3.33 0.90/0.91; 3.34 bid 0.18 / ask 0.27 (mid 0.225; the brief rounds it to 0.22); 3.35 ask 0.02 only")
print("one-sided rungs (3.31 bid, 3.35 ask) are bounds, not mids; they enter only the 4-point variant B, flagged.\n")
pfit([(3.33, mid(0.90, 0.91)), (3.34, mid(0.18, 0.27))], "A  two-sided mids only (3.33, 3.34): exact line through 2 pts")
pfit([(3.31, 0.98), (3.33, mid(0.90, 0.91)), (3.34, mid(0.18, 0.27)), (3.35, 0.02)], "B  4 pts incl. 3.31 bid and 3.35 ask as if mids (OLS)")
pfit([(3.33, 0.905), (3.34, 0.18)], "C1 3.34 at its bid 0.18")
pfit([(3.33, 0.905), (3.34, 0.27)], "C2 3.34 at its ask 0.27")
pfit([(3.33, 0.90), (3.34, 0.27)], "C3 flattest corner (3.33 bid, 3.34 ask)")
pfit([(3.33, 0.91), (3.34, 0.18)], "C4 steepest corner (3.33 ask, 3.34 bid)")
print("\nD-27 daily ladder [USER-D] (3.335 0.86/0.89, 3.34 0.44/0.52, 3.345 0.12/0.13, 3.35 0.01/0.02):")
dD = [(3.335, mid(.86, .89)), (3.34, mid(.44, .52)), (3.345, mid(.12, .13)), (3.35, mid(.01, .02))]
pfit(dD, "D  four two-sided mids (OLS)")
pfit(dD[1:3], "D2 two mids bracketing the 0.5 crossing (3.34, 3.345)")
print("\nledger cross-check, latest recorded frame [FRAME]:")
last = None
for f in panel.frames("data", start=time.time() - 3 * 3600):
    last = f
print("  frame ts", time.strftime("%F %T", time.gmtime(last["ts"])), "UTC (the brief's ladder is stamped 14:38Z, i.e. newer)")
fr = {m["id"]: m for m in last["markets"]}
for k in ("3.3100", "3.3300", "3.3400", "3.3500", "3.3600"):
    m = fr.get("K:KXAAAGASW-26DEC28-" + k)
    print("   W-28", k, {x: m.get(x) for x in ("yb", "ybs", "ya", "yas", "last")} if m else None)
for k in ("3.3350", "3.3400", "3.3450", "3.3500"):
    m = fr.get("K:KXAAAGASD-26DEC27-" + k)
    print("   D-27", k, {x: m.get(x) for x in ("yb", "ybs", "ya", "yas", "last")} if m else None)
pfit([(3.33, mid(0.90, 0.91)), (3.34, mid(0.23, 0.26))], "F  two mids from the 14:13Z frame (3.33, 3.34)")
print("\nThe ladder sd is the market's implied sd of the 12-28 print around its centre; compare with the sd of the empirical 1- and 2-day changes in section 2.")
print("There is no sampling SE for a fit through two quoted mids; the sensitivity to the quotes (C1-C4) is the honest band, and it is a quote-width band, not a confidence interval.")
print("The 3.31 bid 0.98 and 3.35 ask 0.02 imply tails fatter than a normal (residuals in B), so a normal fit through the middle rungs is not a model of the tails.")

# ----------------------------------------------------------------------------------------------------------
hr("5. SELLING NOW: walk the YES bids for the 118 lots on 3.34")
Q34, Q36 = 118, 14
BOOKS = {
    "USER-BOOK 14:38Z (task brief)": [(0.18, 1), (0.17, 10), (0.12, 48), (0.11, 90), (0.09, 333), (0.07, 626), (0.06, 224), (0.05, 2342), (0.04, 571), (0.03, 2850)],
    "LIVE connector book (fetched during the session, untimed)": [(0.17, 10), (0.12, 7.06), (0.11, 78.05), (0.10, 1001), (0.09, 333), (0.07, 626), (0.06, 50), (0.05, 2402), (0.04, 799.46), (0.03, 2714)],
    "FRAME 14:13Z top of book only (older; depth below the top not recorded)": [(0.23, 1037)],
}


def walk(book, q):
    left, gross, fee, fills = q, 0.0, 0.0, []
    for px, sz in sorted(book, key=lambda x: -x[0]):
        take = min(left, math.floor(sz + 1e-9))
        if take < 1:
            continue
        f = kalshi_fee(px, take)                 # engine's per-fill taker fee, ceil to the cent
        fills.append((px, take, f))
        gross += px * take
        fee += f
        left -= take
        if left < 1:
            break
    return gross, fee, fills, left


SELL = {}
for name, bk in BOOKS.items():
    g, f, fl, left = walk(bk, Q34)
    filled = Q34 - left
    vw = g / filled if filled else float("nan")
    one = kalshi_fee(vw, filled) if filled else 0.0
    SELL[name] = (g - f, left)
    print(f"\n{name}")
    print("  fills (price x lots, fee):", "; ".join(f"{px:.2f}x{t} f={fe:.2f}" for px, t, fe in fl), "| unfilled:", left)
    print(f"  gross {g:.2f}  fee {f:.2f} (per-fill, engine convention)  NET {g - f:.2f}  avg gross px {vw:.4f}  avg net/lot {(g - f)/filled:.4f}")
    print(f"  (if one fee were charged at the VWAP instead: {one:.2f} -> net {g - one:.2f}; the per-fill figure is the one used)")
    print("  marginal net proceeds per lot by level (price*lots - fee)/lots: " + ", ".join(f"{px:.2f}:{(px*t-fe)/t:.3f}" for px, t, fe in fl))
print("\nThe 14 lots on 3.36: the brief gives no YES bid for 3.36; the 14:13Z frame has yb=None; the LIVE book has yes_dollars=[] (no YES bids at all).")
print("-> they cannot be sold to a bid; the hold-vs-sell choice exists only for the 118 lots; the 14 lots are held either way.")

hr("6. HOLD EV vs SELL NET, with estimation error (hold pays $1/lot if print > strike else 0; no settlement fee; entry price and entry fee are sunk and cancel)")
base = SELL["USER-BOOK 14:38Z (task brief)"][0]
print(f"sell net (USER-BOOK, all {Q34} lots) = {base:.2f}  ->  breakeven P* = {base/Q34:.4f}: hold has the higher expected payoff iff P(print > 3.34) > P*.")
for nm, (net, left) in SELL.items():
    print(f"   {nm}: net {net:.2f}, unfilled {left}, breakeven P* {net/Q34:.4f}")
print("\nEstimator rows: P, SE (blk7 bootstrap; ladder rows have no sampling SE), 118*P - sell net, and that over 118*SE")
print(f"{'estimator':84s}  P_hat    SE   hold-sell($)  /(118*SE)  hold payoff sd($)")
out = []


def line(lab, P, se):
    d = Q34 * P - base
    sd = Q34 * math.sqrt(P * (1 - P))
    z = d / (Q34 * se) if se else float("nan")
    print(f"{lab:84s}  {P:5.3f}  {se:5.3f}  {d:+9.2f}   {z:+8.1f}   {sd:7.1f}")
    out.append((lab, P, se, d))


line("ladder: W-28 3.34 mid 0.225 (fit A, no SE)", 0.225, 0.0)
line("ladder: W-28 3.34 at its BID 0.18 (fit C1, no SE)", 0.18, 0.0)
line("ladder: W-28 3.34 at its ASK 0.27 (fit C2, no SE)", 0.27, 0.0)
for key in sorted(RES, key=lambda k: (k[4], k[1], k[0], k[2], k[3])):
    wl, h, cond, dm, lvl, K = key
    if K != K34:
        continue
    P, se_i, se_b, ns = RES[key]
    line(f"emp h={h} lvl {lvl:.4f} cond={cond} dm={'y' if dm else 'n'} n={ns} ({wl})", P, se_b)

print("\n14 lots on 3.36 (held either way):")
for key in sorted(RES):
    wl, h, cond, dm, lvl, K = key
    if K == K36:
        P, se_i, se_b, ns = RES[key]
        print(f"   empirical h={h} level {lvl:.4f} cond={cond} dm={'y' if dm else 'n'} n={ns}: P(print > 3.36) = {P:.3f} (SE blk7 {se_b:.3f}) -> 14-lot EV ${Q36*P:.2f}")
print("   ladder: W-28 3.36 YES ask 0.01 (the tick floor), no bids -> 14-lot market value at most about $0.14; fit A normal tail ~ 0.")

print("\nRANGE OF THE ESTIMATES (model error, not sampling error):")
Ps = [o[1] for o in out]
print(f"   P(print > 3.34) across all rows above: min {min(Ps):.3f}  max {max(Ps):.3f}; hold-minus-sell ranges ${min(o[3] for o in out):+.2f} .. ${max(o[3] for o in out):+.2f} against breakeven P* = {base/Q34:.3f}")
print("   the table's SEs are the sampling error of the empirical step function only; they do NOT include (i) the uncertainty of the 12-27 level (3.3405 is a quote-based centre,")
print("   not a print), (ii) the choice of level 3.3405 / 3.3365 / 3.3492, (iii) the choice of window or regime, (iv) the book moving before an actual sale.")
print("   NOT done: the error of the D-ladder centre against the realised print (the way to put (i) in a number) was not measured here.")
