#!/usr/bin/env python3
"""OVERREACT-839: the perp-vs-perp catch-up matrix.  After a shock in a LEADER perp, does a FOLLOWER perp (its mid, or its
reference index, which is what the daily ladders settle against) keep moving the same way for the next 10 / 30 / 60 minutes
or the next hour, by enough to pay (a) the paper broker's 12 bps per fill on two perp legs or (b) the taker wall of the
follower's own daily ladder?  Read-only; deterministic (seed 839); python3 -I from the repo root; no network, no writes.

Companion to OVERREACT-809 (gold as leader, metals as followers; null).  This script fills the rest of the matrix:
every ordered pair inside the four risk groups of config/fund.json (PRECIOUS, INDMET, CRUDE incl. products, plus HH gas
as a negative control) and the cross-group pairs that 809 did not run (silver->gold, WTI->metals is NOT run: no mechanism).

INPUTS (all in-repo, frozen by the as-of below)
  research/notes/basismr_305_tape_merged.json.gz   union of every rolling-24h meta/perp_tape.json up to 12-23 23:08Z
                                                   rows [ts, bid, ask, last, ref] per 2-minute tick, 11 perps.
  data/meta/perp_tape.json                         the live 24 h file (adds rows up to 12-24 04:24Z; rows are immutable).
  data/meta/perp_bars.json                         30-min bars [slot_start, mid, ref, spread, open]; the open flag decides
                                                   which tape rows are tradable (same rule as OVERREACT-817).
  data/cache/perp_candles.json                     hourly candles, label = hour END, [label, o, h, l, c, volume], 30 days.
  config/fund.json                                 perps.fees (12 bps taker per fill).

PRE-REGISTRATION (written before the first scoring run; nothing below was tuned after seeing a number)
  P1  Descriptive lag slope b = cov(x_t, y_{t+1}) / var(x_t): x = leader mid log-return over a block of W minutes ending at t,
      y = follower log-return over the NEXT block of the same length; blocks non-overlapping; W in {2, 10, 30} minutes; every
      one of the 2*W/2 offsets of the grid is used (overlap-free within an offset, offsets averaged).  Followers measured on
      their mid AND on their ref index.  Interval: 90% from a time-block bootstrap over 120-minute clusters (all offsets and pairs of a cluster move together).
  P2  Event study (the trade): leader block return |x| >= k * sd, k = 2 and 3, sd = sd of the 100+ EARLIER blocks of the
      same offset (expanding; no look-ahead); follower signed return (sign of x) over the next block and next three blocks,
      both legs priced at the quotes (follower entry at the ask or bid of the first row AFTER the leader block closes, exit
      at the far side of the row F minutes later), net of 2 x 12 bps.  Independent episodes: shocks of one leader chained with
      gaps <= 30 min count once (first one is the trade); day clusters printed.
  P3  Hourly candles, 30 days: follower return in hour t+1 on leader return in hour t, k = 2 shocks (expanding sd of the
      earlier 48+ hours), cost 24 bps + the follower's median open-row spread; 90% interval from a bootstrap over UTC days.
  P4  Ladder translation: for each follower that has a perp-linked daily ladder, the catch-up (in bps of the follower) that an
      ATM taker needs to cover the wall (OVERREACT-833: body wall 2.8-3.1c at more than 1 h to close) as a function of hours
      to close: dP/dbp = 100 * phi(0) / (sd_h * sqrt(h) * 1e4) cents per bp, sd_h = the follower's realised hourly sd (30 days,
      open hours).  Compare with the upper end of the P1/P2 catch-up interval.
  P1b/P1c/P2b (added in the same sitting before the final run; no rule changed): pooled within-risk-group slope and the leader move needed
      to pay each wall; one cluster per leader shock with an n_eff of 2-hour blocks and an MDE80.
  Decision (declared): the idea is alive only if some leader->follower cell has, on >= 20 independent episodes, a net mean > 0
      with one-sided t >= 1.645 after the 24 bps (or ladder) wall AND the sign is the same in the first and second half of the
      sample.  Cells are counted: the number of cells examined is printed so a lone p < 0.05 can be read against it.
"""
import bisect
import datetime
import gzip
import json
import math
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
UTC = datetime.timezone.utc
RNG = random.Random(839)
NPR = np.random.default_rng(839)
FEE = 12.0
BOOT = 3000
ASOF_NOTE = "tape union through the live file's last row"

SHORT = {"KXWTIFUTURE": "WTI", "KXBRENTFUTURE": "BRENT", "KXRBOBFUTURE": "RBOB", "KXDIESELFUTURE": "DIESEL",
         "KXHHGASFUTURE": "HH", "KXGOLDPERP": "GOLD", "KXSILVERPERP": "SILVER", "KXPLATINUMPERP": "PLAT",
         "KXPALLADIUMPERP": "PALL", "KXCOPPERPERP": "COPPER", "KXALUMINUMPERP": "ALUM"}
LONG = {v: k for k, v in SHORT.items()}
# ordered (leader, follower) pairs: inside-group, plus the cross-group ones 809 did not run.  Gold -> others is 809's.
PAIRS = [
    ("WTI", "BRENT"), ("BRENT", "WTI"), ("WTI", "RBOB"), ("WTI", "DIESEL"), ("BRENT", "RBOB"), ("BRENT", "DIESEL"),
    ("RBOB", "WTI"), ("DIESEL", "WTI"), ("RBOB", "DIESEL"), ("DIESEL", "RBOB"), ("WTI", "HH"),
    ("COPPER", "ALUM"), ("ALUM", "COPPER"),
    ("SILVER", "GOLD"), ("PLAT", "PALL"), ("PALL", "PLAT"), ("SILVER", "PLAT"), ("SILVER", "PALL"),
    ("PLAT", "GOLD"), ("PALL", "GOLD"), ("COPPER", "GOLD"), ("GOLD", "COPPER"),
]
LADDER_F = {"BRENT", "WTI", "GOLD", "SILVER", "COPPER", "HH"}   # followers with a perp-linked daily ladder (HH: natgas)
WALL_C = (2.8, 3.1)   # OVERREACT-833 body-rung one-way taker wall at > 1 h to close, cents (p10 2.0)


def out(*a):
    print(*a)
    sys.stdout.flush()


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%MZ")


# ----------------------------------------------------------------------------------------------------- load
tape_m = json.load(gzip.open(ROOT / "research/notes/basismr_305_tape_merged.json.gz"))
tape_l = json.load(open(ROOT / "data/meta/perp_tape.json"))
bars = json.load(open(ROOT / "data/meta/perp_bars.json"))
cand = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
CFG = json.load(open(ROOT / "config/fund.json"))["perps"]
assert float(CFG["fees"]["taker_bps"]) == FEE

rows = {}
for k in tape_m:
    m = {r[0]: r for r in tape_m[k]}
    for r in tape_l.get(k, []):
        m.setdefault(r[0], r)
    rows[k] = [m[t] for t in sorted(m)]
ts0 = [r[0] for r in rows["KXWTIFUTURE"]]
for k in rows:
    assert [r[0] for r in rows[k]] == ts0, "tape rows are not on one common index: " + k
T = np.array(ts0, dtype=float)
N = len(T)
out(f"tape rows {N} per perp, {iso(T[0])} .. {iso(T[-1])}  ({(T[-1]-T[0])/86400:.2f} days)")

# open flag per row: the row's 30-minute bar says open AND quoted spread <= 60 bps AND bid/ask/ref present
MID, REF, SPR, OPEN = {}, {}, {}, {}
for k, short in SHORT.items():
    bo = {int(b[0]): int(b[4]) for b in bars[k]}
    rr = rows[k]
    bid = np.array([r[1] if r[1] else np.nan for r in rr], float)
    ask = np.array([r[2] if r[2] else np.nan for r in rr], float)
    ref = np.array([r[4] if r[4] else np.nan for r in rr], float)
    mid = (bid + ask) / 2
    spr = (ask - bid) / mid * 1e4
    op = np.array([bo.get(int(t // 1800 * 1800), 0) == 1 for t in T]) & (spr <= 60) & np.isfinite(mid) & np.isfinite(ref)
    MID[short], REF[short], SPR[short], OPEN[short] = mid, ref, spr, op
    out(f"  {short:7s} open rows {int(op.sum()):5d}  median open spread {np.nanmedian(spr[op]):5.1f} bps")


def block_returns(x, W, off):
    """log-returns over non-overlapping W-row blocks starting at row `off`; returns (end_row_idx, ret)."""
    idx = np.arange(off, N - W, W)
    a, b = x[idx], x[idx + W]
    return idx + W, np.log(b / a)


def boot_slope(x, y, lab, nb=BOOT):
    """slope sum(xy)/sum(xx) with a bootstrap over TIME blocks: `lab` is the 120-minute block label (of the row at which the
    leader block closes); every (offset, block) pair with that label moves together, so the W offsets (which re-use the same
    data) cannot inflate the effective sample."""
    if len(x) < 40:
        return float("nan"), (float("nan"), float("nan")), 0
    u, inv = np.unique(lab, return_inverse=True)
    sxy = np.bincount(inv, weights=x * y); sxx = np.bincount(inv, weights=x * x)
    b0 = sxy.sum() / sxx.sum()
    k = len(u)
    bs = np.empty(nb)
    for i in range(nb):
        pick = NPR.integers(0, k, k)
        bs[i] = sxy[pick].sum() / max(sxx[pick].sum(), 1e-30)
    return b0, (float(np.percentile(bs, 5)), float(np.percentile(bs, 95))), k


# ----------------------------------------------------------------------------------------------------- P1
out("\n=== P1. lag slope b (follower next-block return on leader block return), 90% moving-block bootstrap (120 min blocks) ===")
out("W = block minutes; blocks = number of distinct 120-minute clusters resampled; contemporaneous beta = same-block slope (no intercept).")
P1 = {}
n_cells = 0
for (L, F) in PAIRS:
    for W in (1, 5, 15):          # rows of 2 minutes -> 2, 10, 30 min
        for fkind, FX in (("mid", MID[F]), ("ref", REF[F])):
            xs, ys, bs_, labs = [], [], [], []
            for off in range(W):
                e, xl = block_returns(MID[L], W, off)
                ef, yf = block_returns(FX, W, off)
                ok = np.zeros(len(e), bool)
                # block j covers rows e_j-W..e_j ; next block rows e_j..e_j+W: need rows e_j-W .. e_j+W open for both
                ee = e[:-1]
                good = np.ones(len(ee), bool)
                for sh in (-W, 0, W):
                    good &= OPEN[L][ee + sh] & OPEN[F][ee + sh]
                xs.append(xl[:-1][good])
                ys.append(yf[1:][good] if len(yf) > 1 else np.array([]))
                bs_.append(yf[:-1][good])
                labs.append((ee[good] // 60).astype(int))
            x = np.concatenate(xs); y = np.concatenate(ys); yc = np.concatenate(bs_); lab = np.concatenate(labs)
            if len(x) < 40:
                continue
            b, ci, nclu = boot_slope(x, y, lab)
            bc = (x * yc).sum() / (x * x).sum()
            P1[(L, F, W, fkind)] = (b, ci, nclu, bc)
            n_cells += 1
for (L, F) in PAIRS:
    out(f"{L:6s}->{F:6s}")
    for W in (1, 5, 15):
        s = []
        for fkind in ("mid", "ref"):
            v = P1.get((L, F, W, fkind))
            if v:
                b, ci, n, bc = v
                flag = "*" if (ci[0] > 0 or ci[1] < 0) else " "
                s.append(f"{fkind}: b {b:+.3f} [{ci[0]:+.3f},{ci[1]:+.3f}]{flag} (beta0 {bc:+.2f}, 2h blocks {n})")
        out(f"   W={2*W:2d}m  " + "   |   ".join(s))
nex = sum(1 for v in P1.values() if v[1][0] > 0 or v[1][1] < 0)
out(f"cells {len(P1)}; 90% interval excludes zero in {nex} (expected by chance about {0.1*len(P1):.1f}); "
    f"POSITIVE lead (leader leads follower) in {sum(1 for v in P1.values() if v[1][0] > 0)}, negative (bounce) in {sum(1 for v in P1.values() if v[1][1] < 0)}")
posl = [(k, v) for k, v in P1.items() if v[1][0] > 0]
for k, v in sorted(posl, key=lambda z: -z[1][0]):
    out(f"   lead cell {k}: b {v[0]:+.3f} [{v[1][0]:+.3f},{v[1][1]:+.3f}] 2h blocks {v[2]}")


# ----------------------------------------------------------------------------------------------------- hourly candles + P4 table
CL = {}
for k, short in SHORT.items():
    CL[short] = {int(r[0]): float(r[4]) for r in cand[k]}


def hourly(short):
    d = CL[short]
    ts = sorted(d)
    return {t: math.log(d[t] / d[t - 3600]) for t in ts if (t - 3600) in d}


HR = {s: hourly(s) for s in SHORT.values()}

out("\n=== P4. ladder translation: the catch-up (bps of the follower) an ATM taker needs to cover the wall, by hours to close ===")
out("sd_h = follower realised hourly sd on open hours, 30 days (candles); cents per bp = 100 * 0.3989 / (sd_h * sqrt(h) * 1e4); break-even bps = wall / cents-per-bp")
out("follower | sd_h bps | break-even catch-up in bps for wall 2.8c / 3.1c at h = 0.5 | 1 | 2 | 4 hours to close")
BE1H = {}
for F in ("BRENT", "WTI", "GOLD", "SILVER", "COPPER", "HH"):
    r = np.array(list(HR[F].values()))
    r = r[np.abs(r) > 0]
    sdh = r.std(ddof=1) * 1e4
    cells = []
    for h in (0.5, 1, 2, 4):
        cpb = 100 * 0.3989 / (sdh * math.sqrt(h))
        cells.append(f"{WALL_C[0]/cpb:4.1f}/{WALL_C[1]/cpb:4.1f}")
        if h == 1:
            BE1H[F] = WALL_C[0] / cpb
    out(f"  {F:7s} sd_h {sdh:6.1f}   " + "   ".join(cells))
out("(a perp round trip is 24 bps + spread = 25-32 bps; the ladder wall in follower bps is 1.5 to 10 bps depending on the hour)")

# P1b: pooled within-sector lead slope (all ordered pairs inside one risk group, WTI->HH excluded as the cross-group control)
SECTOR = {"WTI": "CRUDE", "BRENT": "CRUDE", "RBOB": "CRUDE", "DIESEL": "CRUDE", "HH": "NATGAS", "GOLD": "PRECIOUS",
          "SILVER": "PRECIOUS", "PLAT": "PRECIOUS", "PALL": "PRECIOUS", "COPPER": "INDMET", "ALUM": "INDMET"}
out("\n=== P1b. pooled lead slope over every ordered pair inside one risk group (mid follower), 90% time-block bootstrap, and the two halves of the tape ===")
out("pooling = sum of x*y over sum of x*x across pairs (each pair's x is its own leader block, so the pooled b is a variance-weighted mean of the pair slopes).")
inside = [(L, F) for (L, F) in PAIRS if SECTOR[L] == SECTOR[F]]
out(f"pairs pooled: {len(inside)}: " + ", ".join(f"{a}>{b}" for a, b in inside))
Tmid = T[0] + (T[-1] - T[0]) / 2
POOLED = {}
for W in (1, 5, 15):
    X, Y, LAB, TT = [], [], [], []
    for (L, F) in inside:
        for off in range(W):
            e, xl = block_returns(MID[L], W, off)
            ef, yf = block_returns(MID[F], W, off)
            ee = e[:-1]
            good = np.ones(len(ee), bool)
            for sh in (-W, 0, W):
                good &= OPEN[L][ee + sh] & OPEN[F][ee + sh]
            X.append(xl[:-1][good]); Y.append(yf[1:][good]); LAB.append((ee[good] // 60).astype(int)); TT.append(T[ee[good]])
    X = np.concatenate(X); Y = np.concatenate(Y); LAB = np.concatenate(LAB); TT = np.concatenate(TT)
    b, ci, k = boot_slope(X, Y, LAB)
    h1 = TT <= Tmid
    b1 = (X[h1] * Y[h1]).sum() / (X[h1] ** 2).sum(); b2 = (X[~h1] * Y[~h1]).sum() / (X[~h1] ** 2).sum()
    POOLED[W] = (b, ci)
    out(f"  W={2*W:2d} min: pooled b {b:+.4f} [{ci[0]:+.4f}, {ci[1]:+.4f}]  (120-min clusters {k})  first half {b1:+.4f}  second half {b2:+.4f}")
bpool = max(v[0] for v in POOLED.values())
bhi = max(v[1][1] for v in POOLED.values())

# Needed leader shock
out("\n=== P1c. what leader shock would pay the wall, at the pooled lead slope and at its 95th-percentile upper end ===")
out("needed leader move (bps over the W-minute block) = wall / b.  Perp round trip wall about 27 bps; ladder wall = the P4 break-even at 1 h to close.")
b, ci = POOLED[5]
out(f"  W = 10 min: pooled b = {b:+.4f}, upper end {ci[1]:+.4f}")
out(f"     two perp legs (27 bps) need a leader 10-min move of {27/b:,.0f} bps (at the upper end {27/ci[1]:,.0f} bps)")
for F in ("BRENT", "WTI", "GOLD", "SILVER", "COPPER"):
    out(f"     {F:6s} ladder at 1 h to close (break-even {BE1H[F]:.1f} bps) needs a leader 10-min move of {BE1H[F]/b:5.0f} bps (upper end {BE1H[F]/ci[1]:5.0f} bps)")
out("  how often does a leader move that large happen?  10-min blocks of the 4.2-day tape (offset 0) and hourly candles of the 30-day cache:")
for L in ("WTI", "BRENT", "GOLD", "SILVER", "COPPER"):
    e, x = block_returns(MID[L], 5, 0)
    good = OPEN[L][e] & OPEN[L][e - 5]
    xb = np.abs(x[good]) * 1e4
    hr = np.abs(np.array(list(HR[L].values()))) * 1e4
    out(f"     {L:6s} 10-min blocks {int(good.sum()):4d}: max |move| {xb.max():5.1f} bps, >= 30 bps {int((xb>=30).sum()):2d}, >= 60 bps {int((xb>=60).sum()):2d}, >= 100 bps {int((xb>=100).sum()):2d};"
        f"  hourly candles {len(hr)}: >= 100 bps {int((hr>=100).sum()):2d}, >= 200 bps {int((hr>=200).sum()):2d}, max {hr.max():6.1f}")

# ----------------------------------------------------------------------------------------------------- P2
out("\n=== P2. event study on the 2-minute tape (the trade a bot would make), net of 2 x 12 bps and the quoted spreads ===")
out("trigger: leader block |x| >= k * expanding sd (>=100 earlier blocks, offset 0 only); entry = first follower row after the leader block; exit = F minutes later.")


def tradable(i, F):
    return OPEN[F][i]


def sd_expanding(x, i, minn=100):
    return np.std(x[:i], ddof=1) if i >= minn else float("nan")


BID = {s: np.array([r[1] if r[1] else np.nan for r in rows[LONG[s]]], float) for s in SHORT.values()}
ASK = {s: np.array([r[2] if r[2] else np.nan for r in rows[LONG[s]]], float) for s in SHORT.values()}
ev_all = []
for (L, F) in PAIRS:
    for W in (1, 5):
        e, x = block_returns(MID[L], W, 0)
        for k in (2.0, 3.0):
            last_trig = -10**9
            for j in range(len(e)):
                sd = sd_expanding(x, j)
                if not (sd > 0) or abs(x[j]) < k * sd:
                    continue
                i = e[j]
                if not (OPEN[L][i] and OPEN[L][i - W] and OPEN[F][i] and OPEN[F][i - W]):
                    continue
                if T[i] - last_trig <= 1800:      # chained shocks count once (first is the trade)
                    last_trig = T[i]
                    continue
                last_trig = T[i]
                sg = 1.0 if x[j] > 0 else -1.0
                for Fm in (W, 3 * W, 30):          # forward horizon in rows
                    i2 = i + 1 + Fm
                    i1 = i + 1                      # first row after the leader block closes (latency of one row)
                    if i2 >= N or not (OPEN[F][i1] and OPEN[F][i2]):
                        continue
                    if sg > 0:
                        g = (BID[F][i2] / ASK[F][i1] - 1) * 1e4
                    else:
                        g = (BID[F][i1] / ASK[F][i2] - 1) * 1e4
                    # g is the P&L of buying at the ask / selling at the bid and closing at the far quote, before fees
                    ev_all.append((L, F, 2 * W, k, 2 * Fm, T[i], g, g - 2 * FEE))
tab = {}
for r in ev_all:
    tab.setdefault((r[0], r[1], r[2], r[3], r[4]), []).append(r)
out("pair | W min | k | F min | n episodes | days | mean gross-after-spread bps | mean net bps (t) | net sd")
n_p2 = 0
best = []
for key in sorted(tab):
    v = tab[key]
    if len(v) < 5:
        continue
    g = np.array([r[6] for r in v]); n_ = np.array([r[7] for r in v])
    days = len({int(r[5] // 86400) for r in v})
    t = n_.mean() / (n_.std(ddof=1) / math.sqrt(len(n_))) if n_.std(ddof=1) > 0 else float("nan")
    n_p2 += 1
    best.append((t, key, len(v), days, g.mean(), n_.mean(), n_.std(ddof=1)))
for t, key, n_, days, g, nm, sd in sorted(best, key=lambda z: -z[0])[:14]:
    out(f"  {key[0]:6s}->{key[1]:6s} W{key[2]:2d} k{key[3]:.0f} F{key[4]:3d}  n {n_:3d} days {days}  gross {g:+7.2f}  net {nm:+7.2f} (t {t:+.2f})  sd {sd:.1f}")
out(f"  (top 14 of {n_p2} cells with >= 5 episodes by t; the bottom of the list is not shown; mean over ALL such cells of mean gross: "
    f"{np.mean([b[4] for b in best]):+.2f} bps, of net: {np.mean([b[5] for b in best]):+.2f} bps)")
pos_net = [b for b in best if b[5] > 0]
out(f"  cells with net mean > 0: {len(pos_net)} of {n_p2}; with t >= 1.645: {sum(1 for b in best if b[0] >= 1.645)}; "
    f"with t >= 1.645 and >= 20 episodes: {sum(1 for b in best if b[0] >= 1.645 and b[2] >= 20)}")


out("\n=== P2b. pooled event study: one cluster per leader shock (the mean over its followers inside the same risk group), then by UTC day ===")
grp = {}
for r in ev_all:
    L, F, Wm, k, Fm, t, g, n_ = r
    if SECTOR[L] != SECTOR[F]:
        continue
    grp.setdefault((Wm, k, Fm), {}).setdefault((L, t), []).append((g, n_))
out("W min | k | F min | leader shocks | 2-hour blocks holding a shock (the n_eff) | days | mean gross bps | mean net bps | range of the day means of net (5 days: a t-statistic over days is not meaningful)")
for key in sorted(grp):
    cl = grp[key]
    gs = np.array([np.mean([a for a, b in v]) for v in cl.values()]); ns = np.array([np.mean([b for a, b in v]) for v in cl.values()])
    day = {}
    for (L, t), v in cl.items():
        day.setdefault(int(t // 86400), []).append(np.mean([b for a, b in v]))
    dn = np.array([np.mean(v) for v in day.values()])
    blk = {}
    for (L, t), v in cl.items():
        blk.setdefault(int(t // 7200), []).append(np.mean([b for a, b in v]))
    bm = np.array([np.mean(v) for v in blk.values()])
    mde = 2.8 * bm.std(ddof=1) / math.sqrt(len(bm)) if len(bm) > 2 else float("nan")
    out(f"  W {key[0]:2d} k {key[1]:.0f} F {key[2]:3d}   shocks {len(cl):3d} 2h-blocks {len(blk):3d} days {len(day)}   gross {gs.mean():+6.2f}  net {ns.mean():+7.2f}  "
        f"sd of 2h-block means {bm.std(ddof=1):5.1f}  MDE80 {mde:4.1f} bps  day means [{dn.min():+.1f}, {dn.max():+.1f}]")

# ----------------------------------------------------------------------------------------------------- P3
out("\n=== P3. hourly candles, 30 days: follower next-hour return after a leader shock hour (k = 2 x expanding sd), net of 24 bps + the follower's median open spread ===")
med_spr = {s: float(np.nanmedian(SPR[s][OPEN[s]])) for s in SHORT.values()}
out("pair | shocks | day clusters | follower same-hour bps | follower NEXT-hour signed bps [90% day-bootstrap] | net after wall | first half / second half signed mean")
P3 = []
for (L, F) in PAIRS:
    ts = sorted(set(HR[L]) & set(HR[F]))
    ts = [t for t in ts if (t + 3600) in HR[L] and (t + 3600) in HR[F]]
    rl = np.array([HR[L][t] for t in ts]); same = np.array([HR[F][t] for t in ts]); nxt = np.array([HR[F][t + 3600] for t in ts])
    ev = []
    for i in range(len(ts)):
        if i < 48:
            continue
        sd = np.std(rl[:i], ddof=1)
        if sd > 0 and abs(rl[i]) >= 2.0 * sd and abs(rl[i]) > 0:
            ev.append((ts[i], np.sign(rl[i]) * nxt[i] * 1e4, np.sign(rl[i]) * same[i] * 1e4))
    if len(ev) < 6:
        out(f"  {L:6s}->{F:6s}  shocks {len(ev)} (<6, skipped)")
        continue
    sg = np.array([e[1] for e in ev]); sm = np.array([e[2] for e in ev]); dts = [int(e[0] // 86400) for e in ev]
    days = sorted(set(dts))
    bsm = []
    for _ in range(BOOT):
        pick = [days[RNG.randrange(len(days))] for _ in days]
        vals = [sg[j] for d in pick for j, dd in enumerate(dts) if dd == d]
        bsm.append(np.mean(vals))
    lo, hi = np.percentile(bsm, [5, 95])
    half = np.median([e[0] for e in ev])
    h1 = sg[[e[0] <= half for e in ev]].mean(); h2 = sg[[e[0] > half for e in ev]].mean()
    wall = 2 * FEE + med_spr[F]
    P3.append((L, F, len(ev), len(days), sg.mean(), lo, hi, wall))
    out(f"  {L:6s}->{F:6s}  n {len(ev):3d} days {len(days):2d}  same-hour {sm.mean():+7.1f}  next-hour {sg.mean():+6.1f} [{lo:+6.1f},{hi:+6.1f}]  net {sg.mean()-wall:+6.1f}  halves {h1:+6.1f}/{h2:+6.1f}  (wall {wall:.1f})")
out(f"  cells {len(P3)}; the largest UPPER end of any 90% interval = {max(p[6] for p in P3):+.1f} bps against walls of {min(p[7] for p in P3):.1f}-{max(p[7] for p in P3):.1f}; "
    f"cells whose mean next-hour signed move exceeds its own wall: {sum(1 for p in P3 if p[4] > p[7])}")

