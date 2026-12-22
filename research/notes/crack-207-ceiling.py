"""CRACK-207: Brent-anchored cracks and the diesel-RBOB switch spread -- hedge-leg choice, mean reversion and an ORACLE CEILING.
Read-only on data/ and config/ (and on the existing merged-tape file in research/notes). Run from the repo root:
    python3 -I research/notes/crack-207-ceiling.py > research/notes/crack-207-ceiling.out.txt
Deterministic (numpy seed 207). numpy only.

PRE-DECLARED (written before any result was computed):
 * Spreads, all barrel-matched, $/bbl:  DW = 42*diesel - WTI, DB = 42*diesel - Brent, RW = 42*RBOB - WTI, RB = 42*RBOB - Brent,
   SW = 42*(diesel - RBOB) (the gasoline/distillate switch spread; no crude leg), BW = Brent - WTI (control; = DW - DB).
   Note DB = DW - BW and RB = RW - BW: a 'Brent-anchored crack' is a re-weighting of the WTI crack and the crude spread, not a new object.
 * Sample: hourly candles (data/cache/perp_candles.json, label = END of the hour), joint bars of all four legs; a step counts only if the
   two labels are exactly 3600 s apart; a SEGMENT is a run of consecutive steps (broken by the daily crude break, weekends, holidays).
 * Cost per round trip of a two-leg spread (taker only, config/fund.json perps.fees.taker_bps = 12 per fill, 4 fills) =
   12 bps x 2 fills x (notional A + notional B) + the quoted spread of each leg crossed once (median open-book spread of the live 2-min tape).
 * ORACLE CEILING: perfect-foresight long/short/flat on the hourly spread, inside each segment, forced flat at segment ends, paying
   cost/2 to enter and cost/2 to exit (cost to flip = cost). An UPPER BOUND for any causal rule on this sample. Compared with a
   sign-flip random-walk null (same step magnitudes, 1000 draws): the real ceiling is informative only to the extent it exceeds the null.
 * Verdict rule: a spread is 'worth a bot' only if its oracle ceiling per trading day is above the null's 95th percentile AND the
   ceiling net of cost, divided by 10, still exceeds $0.10/bbl per trading day (an arbitrary 10% capture ratio), else REJECT.
"""
import json, os, gzip, math
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
rng = np.random.default_rng(207)
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]["fees"]
TK = cfg["taker_bps"] / 1e4
print("fees: taker_bps", cfg["taker_bps"])

CSZ = {"KXWTIFUTURE": 0.01, "KXBRENTFUTURE": 0.01, "KXDIESELFUTURE": 1 / 42.0, "KXRBOBFUTURE": 1 / 42.0}  # price / cs -> $/bbl (products: x42)
def und(k, p):
    return p / CSZ[k] if k in ("KXWTIFUTURE", "KXBRENTFUTURE") else p * 42.0
KEYS = {"W": "KXWTIFUTURE", "B": "KXBRENTFUTURE", "R": "KXRBOBFUTURE", "D": "KXDIESELFUTURE"}

# ---------------- hourly joint table
close = {n: {int(r[0]): und(k, r[4]) for r in cand[k]} for n, k in KEYS.items()}
labels = sorted(set.intersection(*[set(v) for v in close.values()]))
X = {n: np.array([close[n][t] for t in labels]) for n in KEYS}
T = np.array(labels)
print("joint hourly bars W,B,R,D:", len(T), "first", T[0], "last", T[-1])
SP = {"DW": X["D"] - X["W"], "DB": X["D"] - X["B"], "RW": X["R"] - X["W"], "RB": X["R"] - X["B"], "SW": X["D"] - X["R"], "BW": X["B"] - X["W"]}
LEGS = {"DW": ("D", "W"), "DB": ("D", "B"), "RW": ("R", "W"), "RB": ("R", "B"), "SW": ("D", "R"), "BW": ("B", "W")}
ok = np.diff(T) == 3600                     # step i is T[i] -> T[i+1]
seg_id = np.zeros(len(T), int)
for i in range(1, len(T)):
    seg_id[i] = seg_id[i - 1] + (0 if ok[i - 1] else 1)
segs = [np.where(seg_id == s)[0] for s in range(seg_id.max() + 1)]
segs = [s for s in segs if len(s) >= 3]
nsteps = int(ok.sum())
print("consecutive 1h steps:", nsteps, "segments with >=3 bars:", len(segs), "median length", int(np.median([len(s) - 1 for s in segs])))
days = len({int(t // 86400) for t, o in zip(T[:-1], ok) if o})
print("calendar days with a step:", days)

# ---------------- half spreads from the live 24 h tape (open book: spread <= 30 bps of mid)
SPR = {}
for n, k in KEYS.items():
    rows = np.array(tape[k], float)
    mid = (rows[:, 1] + rows[:, 2]) / 2
    sp = (rows[:, 2] - rows[:, 1]) / mid * 1e4
    m = (sp > 0) & (sp <= 30)
    SPR[n] = float(np.median(sp[m]))
print("median full quoted spread, bps of mid (live tape, open book):", {k: round(v, 2) for k, v in SPR.items()})
MED = {n: float(np.median(X[n])) for n in KEYS}
print("median leg notional $/bbl:", {k: round(v, 2) for k, v in MED.items()})

def cost_rt(name):
    a, b = LEGS[name]
    na, nb = MED[a], MED[b]
    fee = TK * 2 * (na + nb)
    spr = SPR[a] / 1e4 * na + SPR[b] / 1e4 * nb
    return fee + spr, fee, spr, (na + nb) / 2
COST = {}
print("\n== round-trip cost per barrel-matched pair, $/bbl (fee = 12 bps x 2 fills x both legs; spread = each leg's quoted spread once) ==")
for nme in SP:
    c, f, s, L = cost_rt(nme)
    COST[nme] = c
    print("%-3s cost %.3f  (fee %.3f + spread %.3f)  = %.1f bps of mean leg notional %.1f" % (nme, c, f, s, c / L * 1e4, L))

# ---------------- oracle DP
def oracle(dS_segments, c):
    """max net P&L ($/bbl) with perfect foresight; per segment: flat start, forced flat end; returns total, trades"""
    tot, ntr = 0.0, 0
    for d in dS_segments:
        # states: 0 flat, 1 long, 2 short ; value and trade count
        v = np.array([0.0, -c / 2, -c / 2]); n = np.array([0, 1, 1])
        for x in d:
            nv = np.empty(3); nn = np.empty(3, int)
            gain = np.array([0.0, x, -x])
            # new flat
            cand_ = [(v[0], n[0]), (v[1] - c / 2, n[1]), (v[2] - c / 2, n[2])]
            b = max(cand_, key=lambda z: z[0]); nv[0], nn[0] = b
            # new long
            cand_ = [(v[1], n[1]), (v[0] - c / 2, n[0] + 1), (v[2] - c, n[2] + 1)]
            b = max(cand_, key=lambda z: z[0]); nv[1], nn[1] = b[0] + gain[1], b[1]
            cand_ = [(v[2], n[2]), (v[0] - c / 2, n[0] + 1), (v[1] - c, n[1] + 1)]
            b = max(cand_, key=lambda z: z[0]); nv[2], nn[2] = b[0] + gain[2], b[1]
            v, n = nv, nn
        # force flat at the end (pay exit half)
        fin = [(v[0], n[0]), (v[1] - c / 2, n[1]), (v[2] - c / 2, n[2])]
        b = max(fin, key=lambda z: z[0])
        tot += b[0]; ntr += b[1]
    return tot, ntr
# the DP above charges c/2 at the START of a segment for being long/short (entry) -- fix: initial v[1],v[2] = -c/2 is the entry cost; OK.
# 'entering from flat' inside the loop also charges c/2; exits to flat charge c/2 (v[1]-c/2 -> flat). Flip = c/2 + c/2 = c. Consistent.

def seg_steps(series):
    out = []
    for s in segs:
        out.append(np.diff(series[s]))
    return out

print("\n== 1. ORACLE CEILING on hourly bars (perfect foresight, flat at every segment end) vs sign-flip random-walk null ==")
print("   $/bbl over the whole sample; per trading day = / %d calendar days with a step; null = 1000 sign-flip draws, same step magnitudes" % days)
RES = {}
for nme, s in SP.items():
    steps = seg_steps(s)
    sd_step = float(np.std(np.concatenate(steps)))
    gross0, ntr0 = oracle(steps, 1e-9)
    real, ntr = oracle(steps, COST[nme])
    nulls = []
    for _ in range(1000):
        nulls.append(oracle([d * rng.choice([-1, 1], size=len(d)) for d in steps], COST[nme])[0])
    nulls = np.array(nulls)
    p = float((nulls >= real).mean())
    RES[nme] = dict(real=real, null_mean=float(nulls.mean()), null95=float(np.percentile(nulls, 95)), ntr=ntr, p=p, sd=sd_step)
    print("%-3s step sd %.3f $/bbl | cost %.3f | oracle net %.2f (%d trades) | null mean %.2f p95 %.2f | p(null>=real) %.3f | per day %.3f | 10%% capture per day %.3f" % (
        nme, sd_step, COST[nme], real, ntr, nulls.mean(), np.percentile(nulls, 95), p, real / days, real / days / 10))
print("   (zero-cost oracle sums |each swing|: not printed; cost is what makes the ceiling small)")

print("\n== 1b. the same ceiling when cost is cut to the maker regimes of CRACK-205 (5 bps in/12 out ~ 0.6x; both-ways maker 2 bps ~ 0.2x of taker cost) ==")
for nme in ("DW", "RW", "SW", "DB", "RB"):
    steps = seg_steps(SP[nme])
    row = []
    for f in (1.0, 0.6, 0.2):
        row.append("x%.1f: %.2f" % (f, oracle(steps, COST[nme] * f)[0]))
    print("%-3s oracle net %s" % (nme, " | ".join(row)))

# ---------------- hedge-leg choice
def day_cluster_boot(fn, idx_days, B=2000):
    ud = np.unique(idx_days)
    vals = []
    for _ in range(B):
        pick = rng.choice(ud, size=len(ud), replace=True)
        sel = np.concatenate([np.where(idx_days == d)[0] for d in pick])
        vals.append(fn(sel))
    return np.percentile(vals, [2.5, 97.5])

print("\n== 2. hedge-leg choice: which crude leg removes more of the product's hourly variance? (steps in $/bbl, consecutive hours only) ==")
ii = np.where(ok)[0]
dD = (X["D"][ii + 1] - X["D"][ii]); dR = X["R"][ii + 1] - X["R"][ii]; dW = X["W"][ii + 1] - X["W"][ii]; dB = X["B"][ii + 1] - X["B"][ii]
dday = (T[ii + 1] // 86400).astype(int)
print("n steps", len(ii), "calendar-day clusters", len(np.unique(dday)))
for nm, dP in (("diesel", dD), ("RBOB", dR)):
    sdp = dP.std()
    vW = (dP - dW).var(); vB = (dP - dB).var()
    # optimal blend weight a on Brent (1-a on WTI) minimizing var(dP - (a dB + (1-a) dW))
    z = dB - dW; y = dP - dW
    a = float((y * z).sum() / (z * z).sum())
    ci = day_cluster_boot(lambda s: (y[s] * z[s]).sum() / (z[s] * z[s]).sum(), dday)
    vA = (y - a * z).var()
    # free betas
    Xm = np.c_[dW, dB]; beta, *_ = np.linalg.lstsq(Xm, dP, rcond=None)
    r2 = 1 - ((dP - Xm @ beta) ** 2).sum() / ((dP - dP.mean()) ** 2).sum()
    print("%-6s step sd %.3f | sd of (P-WTI) %.3f, (P-Brent) %.3f, blend a=%.2f [%.2f, %.2f] sd %.3f | OLS betas WTI %.2f Brent %.2f R2 %.2f | corr(P,W) %.2f corr(P,B) %.2f corr(W,B) %.2f" % (
        nm, sdp, vW ** .5, vB ** .5, a, ci[0], ci[1], vA ** .5, beta[0], beta[1], r2, np.corrcoef(dP, dW)[0, 1], np.corrcoef(dP, dB)[0, 1], np.corrcoef(dW, dB)[0, 1]))
    r = (vW ** .5) / (vB ** .5)
    ci2 = day_cluster_boot(lambda s: ((dP[s] - dW[s]).var() / (dP[s] - dB[s]).var()) ** .5, dday)
    print("       ratio sd(P-WTI)/sd(P-Brent) = %.3f  95%% day-cluster CI [%.3f, %.3f]  (>1 means the Brent hedge leaves less noise)" % (r, ci2[0], ci2[1]))
dS = dD - dR
print("switch spread SW step sd %.3f $/bbl (diesel-RBOB, no crude leg); corr(dSW, dW) %.2f corr(dSW, dB) %.2f" % (dS.std(), np.corrcoef(dS, dW)[0, 1], np.corrcoef(dS, dB)[0, 1]))

# ---------------- AR(1) / OU on levels, consecutive pairs, bootstrap random-walk null for t
print("\n== 3. OU on hourly levels (consecutive pairs; bots' regression ds = a + b s) with the finite-sample null from 2000 sign-flip random walks ==")
def ar1(levels_by_seg):
    xs, ys = [], []
    for s in levels_by_seg:
        xs.append(s[:-1]); ys.append(np.diff(s))
    x = np.concatenate(xs); y = np.concatenate(ys)
    A = np.c_[np.ones(len(x)), x]
    coef, res, *_ = np.linalg.lstsq(A, y, rcond=None)
    e = y - A @ coef
    s2 = (e ** 2).sum() / (len(x) - 2)
    se = math.sqrt(s2 * np.linalg.inv(A.T @ A)[1, 1])
    return coef[1], coef[1] / se, len(x), coef[0], math.sqrt(s2)
for nme, s in SP.items():
    lv = [s[ix] for ix in segs]
    b, t, n, a, sdres = ar1(lv)
    hl = math.log(2) / -math.log(1 + b) if -1 < b < 0 else float("inf")
    stat = sdres / math.sqrt(max(1e-9, 1 - (1 + b) ** 2)) if -2 < b < 0 else float("nan")
    tn = []
    for _ in range(600):
        lvn = []
        for ix in segs:
            d = np.diff(s[ix]) * rng.choice([-1, 1], size=len(ix) - 1)
            lvn.append(np.concatenate([[s[ix][0]], s[ix][0] + np.cumsum(d)]))
        tn.append(ar1(lvn)[1])
    crit = np.percentile(tn, 5)
    p = float((np.array(tn) <= t).mean())
    print("%-3s n %d  b %+.3f  t %+.2f  half-life %.1f h  stationary sd %.2f $/bbl (cost %.2f)  null 5%% t %.2f  p %.2f" % (nme, n, b, t, hl, stat, COST[nme], crit, p))

# ---------------- two-minute tape (merged) -> 30-min sampling, 3.4 days
print("\n== 4. Same oracle ceiling on the merged 2-minute tape (mid), sampled every 30 min, open book only, flat at gaps (3.4 days, independent of the candles) ==")
mg = json.load(gzip.open(os.path.join(ROOT, "research/notes/basismr304_tape_merged.json.gz"), "rt"))
def tape_series(k):
    rows = np.array(mg[k], float)
    return rows[:, 0], (rows[:, 1] + rows[:, 2]) / 2, (rows[:, 2] - rows[:, 1]) / ((rows[:, 1] + rows[:, 2]) / 2) * 1e4
G = {}
for n, k in KEYS.items():
    t, m, sp = tape_series(k)
    G[n] = (t, m, sp)
grid = np.arange(int(max(g[0][0] for g in G.values()) // 1800 + 1) * 1800, int(min(g[0][-1] for g in G.values())), 1800)
LV = {}
OPEN = np.ones(len(grid), bool)
for n, (t, m, sp) in G.items():
    idx = np.searchsorted(t, grid, side="right") - 1
    lag = grid - t[idx]
    good = (idx >= 0) & (lag <= 300) & (sp[idx] <= 30) & (sp[idx] > 0)
    OPEN &= good
    LV[n] = und(KEYS[n], m[idx])
print("30-min grid points", len(grid), "open for all four legs", int(OPEN.sum()))
segs30 = []
cur = []
for i in range(len(grid)):
    if OPEN[i] and (not cur or grid[i] - grid[cur[-1]] == 1800):
        cur.append(i)
    else:
        if len(cur) >= 3: segs30.append(np.array(cur))
        cur = [i] if OPEN[i] else []
if len(cur) >= 3: segs30.append(np.array(cur))
print("30-min segments", len(segs30), "steps", sum(len(s) - 1 for s in segs30))
days30 = len({int(grid[i] // 86400) for s in segs30 for i in s})
for nme in ("DW", "DB", "RW", "RB", "SW", "BW"):
    a, b = LEGS[nme]
    s = LV[a] - LV[b] if nme in ("DW", "DB", "RW", "RB", "BW") else LV["D"] - LV["R"]
    steps = [np.diff(s[ix]) for ix in segs30]
    real, ntr = oracle(steps, COST[nme])
    nulls = np.array([oracle([d * rng.choice([-1, 1], size=len(d)) for d in steps], COST[nme])[0] for _ in range(300)])
    print("%-3s oracle net %.2f $/bbl (%d trades) over %d days | null mean %.2f p95 %.2f | p %.3f | sd of 30-min step %.3f" % (
        nme, real, ntr, days30, nulls.mean(), np.percentile(nulls, 95), float((nulls >= real).mean()), np.concatenate(steps).std()))
