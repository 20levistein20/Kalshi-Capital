"""CRACK-205: what the taker-only perp cost does to every spread/ratio mean-reversion bot, and whether maker entry flips any.
Read-only on data/ and config/. Run from the repo root:  python3 -I research/notes/crack-205-ou-cost.py > research/notes/crack-205-ou-cost.out.txt
Deterministic (bootstrap seed 205). numpy only.

SAMPLE / DESIGN vs EVALUATION: one 30-day hourly candle sample (data/cache/perp_candles.json, 2026-11-22..12-22; products only from 12-10).
  No parameter is tuned on it: the z grid {1.5,2,2.5,3}, z_out 0.3, z_stop 4, W=96 trailing bars, screens, and the 12 bps / 5 bps / 2 bps fees are
  fixed a priori (bot defaults / fee schedule). Section 1 (full-sample OU) is the DESIGN-style description (in-sample, descriptive only).
  Section 3 is the EVALUATION: a walk-forward replay, signal at the close of bar t uses only bars <= t, entry at that bar's close (+/- the half spread),
  exit at a later bar's close. The first 96 bars of each pair are warm-up and are not traded.
COST UNITS: bps of "L", the mean of the two legs' dollar notionals at entry (dollar spreads) or of one leg (dollar-neutral log ratios).
  taker fee per fill-pair = 12 x W bps (W = wA+wB = 2 when legs are equal); spread cost = half quoted spread per leg per crossing.
"""
import json, os, math
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]["fees"]
TK = cfg["taker_bps"]
CS = {"KXWTIFUTURE": .01, "KXBRENTFUTURE": .01, "KXDIESELFUTURE": 1.0, "KXRBOBFUTURE": 1.0, "KXGOLDPERP": .001,
      "KXSILVERPERP": .1, "KXCOPPERPERP": 1.0, "KXALUMINUMPERP": .001}   # from the 12-22 snapshot 'cs'
W, ZOUT, ZSTOP, GRID = 96, 0.3, 4.0, [1.5, 2.0, 2.5, 3.0]
MAKER = [5.0, 2.0]            # fee-schedule tier-0 maker (opened PDF) and the config value
GAP = 7200                    # consecutive bars are <= 2 h apart (daily 1 h break allowed)
rng_seed = 205

# ---- half spreads from the 2-min tape (open book: 0 < spread <= 30 bps of mid), per leg
HS, HS90 = {}, {}
for t, arr in tape.items():
    if t == "_spread": continue
    sp = [(a - b) / ((a + b) / 2) * 1e4 for ts, b, a, l, r in arr if b and a and a > b and (a - b) / ((a + b) / 2) * 1e4 <= 30]
    if len(sp) > 50:
        HS[t] = float(np.median(sp)) / 2; HS90[t] = float(np.percentile(sp, 90)) / 2

def series(t):
    return {int(r[0]): (r[1], r[2], r[3], r[4]) for r in cand[t] if r[4] is not None}

# pair definitions: (name, desk, kind, legA, multA, legB, multB)  S = multA*pA/csA - multB*pB/csB ($) or ln(pA/pB)*1e4
PAIRS = [("Brent-WTI", "P2", "usd", "KXBRENTFUTURE", 1, "KXWTIFUTURE", 1),
         ("diesel crack (42*ULSD-WTI)", "P2", "usd", "KXDIESELFUTURE", 42, "KXWTIFUTURE", 1),
         ("RBOB crack (42*RBOB-WTI)", "P2", "usd", "KXRBOBFUTURE", 42, "KXWTIFUTURE", 1),
         ("gold/silver", "P6", "log", "KXGOLDPERP", 1, "KXSILVERPERP", 1),
         ("copper/gold", "P7", "log", "KXCOPPERPERP", 1, "KXGOLDPERP", 1),
         ("aluminium/copper", "P7", "log", "KXALUMINUMPERP", 1, "KXCOPPERPERP", 1)]

def build(p):
    name, desk, kind, a, ma, b, mb = p
    sa, sb = series(a), series(b)
    ts = np.array(sorted(set(sa) & set(sb)), dtype=np.int64)
    ca = np.array([sa[t][3] for t in ts]); cb = np.array([sb[t][3] for t in ts])
    la = np.array([sa[t][2] for t in ts]); lb = np.array([sb[t][2] for t in ts])
    ha = np.array([sa[t][1] for t in ts]); hb = np.array([sb[t][1] for t in ts])
    if kind == "usd":
        NA = ma * ca / CS[a]; NB = mb * cb / CS[b]
        S = NA - NB; L = (NA + NB) / 2
        wA, wB = NA / L, NB / L
    else:
        S = np.log(ca / cb) * 1e4; L = np.ones(len(ts)); wA = wB = np.ones(len(ts))
    n = len(S); d = np.diff(S); jump = np.zeros(n, bool)
    for k in range(21, n):                                  # SPREADMR-203 rule: step > 6 x MAD of the trailing W steps (jump and its reversal)
        w = d[max(0, k - 1 - W):k - 1]; mad = np.median(np.abs(w - np.median(w)))
        if mad > 0 and abs(d[k - 1]) > 6 * mad: jump[k] = True
    return dict(name=name, desk=desk, kind=kind, a=a, b=b, ts=ts, S=S, L=L, wA=wA, wB=wB, ca=ca, cb=cb, la=la, lb=lb, ha=ha, hb=hb,
                jump=jump, robust=False)

def ar1(x, ok):
    """OLS dx = a + b x_prev on valid consecutive steps. returns a,b,t,resid_sd,n"""
    u = x[:-1][ok]; y = np.diff(x)[ok]; n = len(u)
    if n < 20: return None
    um, ym = u.mean(), y.mean(); suu = ((u - um) ** 2).sum()
    if suu <= 0: return None
    b = ((u - um) * (y - ym)).sum() / suu; a = ym - b * um
    r = y - a - b * u; s2 = (r ** 2).sum() / (n - 2)
    return a, b, b / math.sqrt(s2 / suu), math.sqrt(s2), n

def ou(x, ok):
    f = ar1(x, ok)
    if f is None: return None
    a, b, t, rs, n = f
    if b >= 0 or b <= -1.999: return dict(b=b, t=t, rs=rs, n=n, hl=float("nan"), mu=float("nan"), sd=float("nan"))
    phi = 1 + b
    return dict(b=b, t=t, rs=rs, n=n, hl=math.log(2) / -math.log(abs(phi)) if phi > 0 else float("nan"), mu=-a / b,
                sd=rs / math.sqrt(1 - phi * phi))

def zfit(P):
    """per-bar trailing OU fit (bots' recipe: b<0, t<=-1.0, half-life 3..240 bars, mean within 2 sd of the sample mean)."""
    S, ts = P["S"], P["ts"]; n = len(S)
    step_ok = np.diff(ts) <= GAP
    if P["robust"]: step_ok = step_ok & ~P["jump"][1:]
    mu = np.full(n, np.nan); sd = np.full(n, np.nan); hl = np.full(n, np.nan); z = np.full(n, np.nan); why = {}
    for i in range(W - 1, n):
        lo = i - W + 1
        o = ou(S[lo:i + 1], step_ok[lo:i])
        if o is None: why["short"] = why.get("short", 0) + 1; continue
        if not (o["b"] < 0 and o["t"] <= -1.0): why["no-revert"] = why.get("no-revert", 0) + 1; continue
        if not (3 <= o["hl"] <= 240): why["hl"] = why.get("hl", 0) + 1; continue
        if abs(o["mu"] - S[lo:i + 1].mean()) > 2 * o["sd"]: why["mean-off"] = why.get("mean-off", 0) + 1; continue
        mu[i], sd[i], hl[i] = o["mu"], o["sd"], o["hl"]; z[i] = (S[i] - o["mu"]) / o["sd"]
    P["mu"], P["sd"], P["hl"], P["z"], P["why"] = mu, sd, hl, z, why

def hrs(dt):
    return ((dt - 4 * 86400) % (7 * 86400)) / 3600.0    # hours since Monday 00:00Z

def sim(P, zin, zout=ZOUT):
    ts, S, z, mu, sd, hl = P["ts"], P["S"], P["z"], P["mu"], P["sd"], P["hl"]
    n = len(S); out = []; i = W - 1; cool = 0
    while i < n:
        dt = ts[i] + 3600; h = hrs(dt)
        if np.isnan(z[i]) or abs(z[i]) < zin or abs(z[i]) >= ZSTOP or (112 <= h < 167) or cool > 0 or (P["robust"] and (P["jump"][i] or P["jump"][max(0, i - 1)])):
            cool = max(0, cool - 1); i += 1; continue
        dirn = -1.0 if z[i] > 0 else 1.0          # z>0: spread rich -> short spread (sell A, buy B)
        m0, s0, hl0 = mu[i], sd[i], hl[i]; hold_max = min(3 * hl0, 168)
        j = i; reason = None
        while True:
            k = j + 1
            if k >= n or ts[k] - ts[j] > GAP: reason, j = "gap", j; break
            j = k
            zf = (S[j] - m0) / s0; dtj = ts[j] + 3600; hj = hrs(dtj)
            if -dirn * zf <= zout: reason = "tp"; break          # reverted to z_out (or beyond)
            if -dirn * zf >= ZSTOP: reason = "stop"; break
            if j - i >= hold_max: reason = "time"; break
            if 116 <= hj < 167: reason = "flat"; break
        g = dirn * (S[j] - S[i]) / P["L"][i] * 1e4 if P["kind"] == "usd" else dirn * (S[j] - S[i])
        out.append(dict(i=i, j=j, dir=dirn, reason=reason, gross=g, R=(ts[j] - ts[i]) / 3600.0, day=int(ts[i] + 3600) // 86400,
                        wA=P["wA"][i], wB=P["wB"][i]))
        if reason == "stop": cool = 8
        i = j + 1 if reason != "gap" else j + 1
    return out

def touch_time(P, tr):
    """bound: first bar in (i, j] where the hourly low/high reaches a post-only quote at the touch of the signal frame, both legs (max)."""
    i, j, d = tr["i"], tr["j"], tr["dir"]
    hsA, hsB = HS[P["a"]], HS[P["b"]]
    def first(lowhigh_buy, px, hs, buy):
        q = px * (1 - hs / 1e4) if buy else px * (1 + hs / 1e4)
        for m in range(i + 1, j + 1):
            if (buy and lowhigh_buy[0][m] <= q) or ((not buy) and lowhigh_buy[1][m] >= q): return m - i
        return None
    tA = first((P["la"], P["ha"]), P["ca"][i], hsA, d > 0)    # long spread buys A
    tB = first((P["lb"], P["hb"]), P["cb"][i], hsB, d < 0)    # long spread sells B
    return None if (tA is None or tB is None) else max(tA, tB)

def nets(P, tr):
    hs = (HS[P["a"]] * tr["wA"] + HS[P["b"]] * tr["wB"])    # bps of L per half-crossing of both legs
    Wt = tr["wA"] + tr["wB"]; g = tr["gross"]; tp = tr["reason"] == "tp"
    r = {"a": g - 2 * TK * Wt - 2 * hs}
    for m in MAKER:
        r[f"b{m:g}"] = g - m * Wt - TK * Wt - hs + hs
        r[f"c{m:g}"] = (g - 2 * m * Wt + 2 * hs) if tp else (g - m * Wt - TK * Wt + hs - hs)
    return r

def boot(vals, days, B=4000):
    vals = np.asarray(vals, float); days = np.asarray(days)
    u = np.unique(days)
    if len(vals) == 0: return float("nan"), float("nan"), float("nan"), 0
    sums = np.array([vals[days == d].sum() for d in u]); cnt = np.array([(days == d).sum() for d in u])
    r = np.random.default_rng(rng_seed); k = len(u)
    idx = r.integers(0, k, size=(B, k))
    est = sums[idx].sum(1) / cnt[idx].sum(1)
    return float(vals.mean()), float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5)), k

# =========================================================================================
Ps = [build(p) for p in PAIRS]
_r = dict(Ps[0]); _r["name"] = "Brent-WTI + jump rule"; _r["robust"] = True; Ps.insert(1, _r)   # SPREADMR-203 bad-print rule as a variant
CRACKS = ("diesel crack (42*ULSD-WTI)", "RBOB crack (42*RBOB-WTI)")
print("CRACK-205 OU + cost study.  fees from config/fund.json perps.fees: taker %.1f bps, maker (config) %.1f bps; fee schedule PDF tier-0: taker 12.0, maker 5.0" % (TK, cfg["maker_bps"]))
print("half spread per leg from the 2-min tape (24 h, open book <=30 bps), bps of mid: median / p90")
for t in sorted(HS): print(f"  {t:16} {HS[t]:5.2f} / {HS90[t]:5.2f}")
print("\n== 0. data coverage (hourly candles, common grid per pair) ==")
for P in Ps:
    ts = P["ts"]; import datetime as dt
    f = lambda x: dt.datetime.fromtimestamp(int(x), dt.timezone.utc).strftime("%m-%d %H:%M")
    gaps = int((np.diff(ts) > GAP).sum())
    print(f"  {P['name']:28} bars {len(ts):4}  {f(ts[0])} .. {f(ts[-1])}  gaps>2h {gaps}  mean leg notional L ${P['L'].mean():.2f}" if P["kind"] == "usd" else
          f"  {P['name']:28} bars {len(ts):4}  {f(ts[0])} .. {f(ts[-1])}  gaps>2h {gaps}  (dollar-neutral log ratio)")

bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
print("  30-min engine bars: " + ", ".join(f"{t.replace('KX','').replace('PERP','').replace('FUTURE','')} {len(bars[t])} ({sum(1 for r in bars[t] if len(r) > 4 and r[4] == 1)} open)" for t in sorted(bars)))
print("  2-min tape: %d rows per perp (24 h). Too short for an OU fit (half-lives are 7-51 h): used only for half spreads. The OU fit and replay use the hourly candles." % len(tape["KXWTIFUTURE"]))
print("\n== 1. full-sample OU on hourly closes (DESIGN-style, in-sample, descriptive). spread units: $/bbl or bps of ratio; sd in bps of leg notional ==")
print(f"{'pair':28}{'steps':>6}{'b':>8}{'t':>7}{'hl_h':>7}{'step_sd_bps':>12}{'stat_sd_bps':>12}{'stat_sd_$':>10}")
for P in Ps:
    ok = np.diff(P["ts"]) <= GAP
    if P["robust"]: ok = ok & ~P["jump"][1:]
    o = ou(P["S"], ok); Lm = P["L"].mean()
    conv = 1e4 / Lm if P["kind"] == "usd" else 1.0
    P["full"] = o; P["sd_bps"] = o["sd"] * conv; P["rs_bps"] = o["rs"] * conv
    print(f"{P['name']:28}{o['n']:6}{o['b']:8.3f}{o['t']:7.2f}{o['hl']:7.1f}{o['rs']*conv:12.1f}{o['sd']*conv:12.1f}{(o['sd'] if P['kind']=='usd' else float('nan')):10.3f}")
print("hl_h = ln2/-ln(1+b) in bars (a bar is one hour; weekend and holiday gaps are dropped from the regression, not bridged).")

print("\n== 2. round-trip cost per pair and regime, bps of L (median half spreads; maker legs credited the half spread at the touch = generous) ==")
print(f"{'pair':28}{'hsA':>6}{'hsB':>6}{'W':>6}{'a:taker/taker':>14}{'b5:mk-in':>10}{'b2:mk-in':>10}{'c5:both':>9}{'c2:both':>9}  OU-gross@z2 (z-0.3)*sd")
for P in Ps:
    hsA, hsB = HS[P["a"]], HS[P["b"]]
    wA, wB = float(P["wA"].mean()), float(P["wB"].mean()); Wt = wA + wB; hs = hsA * wA + hsB * wB
    c = {"a": 2 * TK * Wt + 2 * hs}
    for m in MAKER: c[f"b{m:g}"] = m * Wt + TK * Wt + hs - hs; c[f"c{m:g}"] = 2 * m * Wt - 2 * hs
    P["cost"] = c
    print(f"{P['name']:28}{hsA:6.2f}{hsB:6.2f}{Wt:6.2f}{c['a']:14.1f}{c['b5']:10.1f}{c['b2']:10.1f}{c['c5']:9.1f}{c['c2']:9.1f}  {(2-ZOUT)*P['sd_bps']:.1f}")
print("a = 2 x 12 x W + 2 x half-spread (cross both ways); b = maker fee in + taker 12 out, entry credited +half spread, exit pays it (nets to 0);")
print("c = maker both ways, credited +half spread twice (upper bound: assumes every take-profit exit fills at the touch). Stops/time/flat exits stay taker in the replay.")

print("\n== 2b. break-even |z| if the reversion were complete: z* = z_out + cost / stationary_sd_bps (OU-implied; the bots' hurdle is the same arithmetic x1.1) ==")
print(f"{'pair':28}{'sd_bps':>8}" + "".join(f"{k:>10}" for k in ["a", "b5", "b2", "c5", "c2"]) + "   (z* above 4 = the stop: no trade possible)")
for P in Ps:
    print(f"{P['name']:28}{P['sd_bps']:8.1f}" + "".join(f"{ZOUT + P['cost'][k] / P['sd_bps']:10.2f}" for k in ["a", "b5", "b2", "c5", "c2"]))

print("\n== 3. EVALUATION: walk-forward replay (trailing 96-bar OU fit as the bots; entry at signal-bar close; exit tp z<=0.3 (frozen entry fit), stop 4, time 3 hl, Friday flat, gap flat) ==")
for P in Ps:
    zfit(P)
    nz = int(np.isfinite(P["z"]).sum()); ev = len(P["ts"]) - (W - 1)
    print(f"  {P['name']:28} evaluable bars {ev:4}  fit accepted {nz:4}  rejected: {P['why']}   max|z| {np.nanmax(np.abs(P['z'])) if nz else float('nan'):.2f}")
HDR = f"{'pair':28}{'z_in':>5}{'n':>4}{'cl':>4}{'/30d':>6}{'med_R_h':>8}{'gross':>8} |" + "".join(f"{k + ' net [lo,hi]':>26}" for k in ["a", "b5", "b2", "c5", "c2"]) + "  touch%"
print("\nunits: bps of L per round trip, mean over trades with 95% day-cluster bootstrap [lo,hi] (4000 resamples of entry days, seed 205). b/c use fill = 1 (upper bound).")
print(HDR)
allrows = []
for P in Ps:
    days_span = (P["ts"][-1] - P["ts"][W - 1]) / 86400.0
    for zin in GRID:
        T = sim(P, zin)
        if not T:
            print(f"{P['name']:28}{zin:5.1f}{0:4}{0:4}{0:6.1f}   no trades"); allrows.append((P["name"], zin, 0, None)); continue
        nn = [nets(P, t) for t in T]; days = [t["day"] for t in T]
        g = boot([t["gross"] for t in T], days)
        cols = {k: boot([x[k] for x in nn], days) for k in ["a", "b5", "b2", "c5", "c2"]}
        tt = [touch_time(P, t) for t in T]
        tp = sum(1 for x in tt if x is not None) / len(tt)
        row = f"{P['name']:28}{zin:5.1f}{len(T):4}{g[3]:4}{len(T) * 30 / days_span:6.1f}{np.median([t['R'] for t in T]):8.1f}{g[0]:8.1f} |"
        for k in ["a", "b5", "b2", "c5", "c2"]:
            m, lo, hi, kk = cols[k]
            row += (f"{m:9.1f} [{lo:6.1f},{hi:6.1f}]{'*' if (lo > 0 and kk >= 10) else ' '}" if kk >= 5 else f"{m:9.1f} [   n/a (k<5) ]")
        print(row + f"  {100 * tp:5.0f}")
        reasons = {}
        for t in T: reasons[t["reason"]] = reasons.get(t["reason"], 0) + 1
        allrows.append((P["name"], zin, len(T), dict(g=g, cols=cols, tp=tp, T=T, tt=tt, reasons=reasons, span=days_span, P=P)))
print("'*' = lower bound above zero. touch% = share of signals where BOTH post-only legs at the touch of the signal frame were reached by an hourly candle low/high before the exit signal (upper bound on fills: no queue, candle H/L assumed to be trade prints, UNVERIFIED).")
print("exit reasons per cell:")
for nm, zin, n, d in allrows:
    if d: print(f"  {nm:28}{zin:5.1f} {d['reasons']}")

print("\n== 3b. any cell with a positive lower bound? (fill = 1 upper-bound regimes included) ==")
pos = [(nm, zin, k, d["cols"][k]) for nm, zin, n, d in allrows if d for k in d["cols"] if d["cols"][k][1] > 0 and d["cols"][k][3] >= 10]
print("  pre-declared rule: a cell passes only with lower bound > 0 AND >= 10 entry-day clusters.  passing cells:", pos if pos else "NONE")
mk = max((d["g"][3] for nm, zin, n, d in allrows if d), default=0)
print(f"  largest number of entry-day clusters in any cell: {mk} (so no cell can pass the >=10 cluster rule in this 30-day sample)")
low = [(nm, zin, k, d["cols"][k][3]) for nm, zin, n, d in allrows if d for k in d["cols"] if d["cols"][k][1] > 0 and d["cols"][k][3] < 10]
print("  positive 'lower bounds' with fewer than 10 clusters (degenerate, k=1 intervals have zero width; NOT evidence):", len(low), "cells")
pm = [(nm, zin, k, round(d["cols"][k][0], 1), d["cols"][k][3]) for nm, zin, n, d in allrows if d for k in d["cols"] if d["cols"][k][0] > 0]
print("  cells with positive point mean (not significant):", pm if pm else "none")

print("\n== 4. fill sensitivity: P(post-only entry on both legs fills before the spread has reverted) ==")
print("  Fill model A (bound, measured from candles): the 'touch%' column above (hourly low/high reached the quote; queue ignored).")
print("  Fill model B (assumed, NOT measurable: the perp tape has no trade prints): each leg's order fills after an exponential wait with rate lam per hour,")
print("  independent legs, so P(both filled before the exit signal after R hours) = (1-exp(-lam R))^2; unfilled orders are cancelled at no cost.")
print("  Expected net per signal = P x net-if-filled (b5, entry credited, no adverse selection) = upper bound. 'trades/30d' = signals/30d x P.")
lams = [0.05, 0.1, 0.25, 0.5, 1.0, 4.0]
print(f"{'pair':28}{'z_in':>5}{'sig/30d':>8}" + "".join(f"  P(lam={l:g})" for l in lams) + "   median R h; share R<=1h")
for nm, zin, n, d in allrows:
    if not d: continue
    R = np.array([t["R"] for t in d["T"]]); sig = n * 30 / d["span"]
    ps = [float(np.mean((1 - np.exp(-l * R)) ** 2)) for l in lams]
    print(f"{nm:28}{zin:5.1f}{sig:8.1f}" + "".join(f"{p:12.2f}" for p in ps) + f"   {np.median(R):5.1f}; {np.mean(R <= 1):.2f}")
print("never-filled share = 1 - P. Adverse selection of a maker fill is not in P: P8's tape markout (research/notes/p8-perp-maker-economics-2026-12-22.out.txt) mid-minus-our-price at +6 min is between +0.3 (aluminium) and -5.5 (HH gas) bps per perp; pooled by quoted-spread bucket -1.4 to -3.7 bps (its section D); that is conditional on a through-fill.")

print("\n== 4b. adverse-selection sensitivity for the most favourable regime (c2: maker both ways at 2 bps, fill = 1): net bps if each maker fill loses A bps per leg of notional ==")
for nm, zin, n, d in allrows:
    if not d: continue
    P = d["P"]; T = d["T"]; days = [t["day"] for t in T]; row = f"  {nm:28}{zin:5.1f} n{n:3}"
    for A in [0, 2, 4, 6]:
        vals = []
        for t in T:
            Wt = t["wA"] + t["wB"]; x = nets(P, t)["c2"] - A * Wt * (2 if t["reason"] == "tp" else 1)
            vals.append(x)
        m, lo, hi, _ = boot(vals, days); row += f"  A={A}: {m:6.1f} [{lo:6.1f},{hi:6.1f}]"
    print(row)

print("\n== 4c. fixed-horizon event study (more observations than the stateful replay; overlapping, so by-day clusters): gross = -sign(z) x (S_{t+h} - S_t) in bps of L ==")
print("   every bar with fit accepted, z_in <= |z| < 4, outside the Fri-16Z..Sun-23Z no-entry window, horizon inside one session (no gap, before Fri 20Z). Net = gross - the regime's round-trip cost (section 2; maker exit at the horizon assumed to fill).")
print(f"{'pair':28}{'z_in':>5}{'h':>4}{'n':>5}{'cl':>4}{'gross [lo,hi]':>24}{'a net [lo,hi]':>24}{'b5 net':>22}{'c2 net':>22}")
EV = []
for P in Ps:
    ts, S, z = P["ts"], P["S"], P["z"]; n = len(S); conv = (1e4 / P["L"]) if P["kind"] == "usd" else np.ones(n)
    for zin in [1.5, 2.0, 2.5]:
        for hh in [6, 12, 24]:
            g = []; dy = []
            for i in range(W - 1, n - hh):
                if np.isnan(z[i]) or abs(z[i]) < zin or abs(z[i]) >= ZSTOP: continue
                if P["robust"] and (P["jump"][i] or P["jump"][max(0, i - 1)]): continue
                h0 = hrs(ts[i] + 3600); j = i + hh; h1 = hrs(ts[j] + 3600)
                if 112 <= h0 < 167 or h1 < h0 or h1 >= 116 or ts[j] - ts[i] > (hh + 3) * 3600: continue
                g.append(-np.sign(z[i]) * (S[j] - S[i]) * conv[i]); dy.append(int(ts[i] + 3600) // 86400)
            if len(g) < 10: continue
            gm = boot(g, dy); c = P["cost"]
            na = boot(np.array(g) - c["a"], dy); nb = boot(np.array(g) - c["b5"], dy); nc = boot(np.array(g) - c["c2"], dy)
            EV.append((P["name"], zin, hh, len(g), gm, na, nb, nc))
            f = lambda b: (f"{b[0]:7.1f} [{b[1]:6.1f},{b[2]:6.1f}]{'*' if (b[1] > 0 and b[3] >= 10) else ' '}")
            print(f"{P['name']:28}{zin:5.1f}{hh:4}{len(g):5}{gm[3]:4}{f(gm):>24}{f(na):>24}{f(nb):>22}{f(nc):>22}")
print("  '*' = lower bound > 0 with >= 10 clusters.  Cells passing in net regimes:", [(e[0], e[1], e[2], k) for e in EV for k, b in zip("a b5 c2".split(), e[5:]) if b[1] > 0 and b[3] >= 10] or "NONE")
print("  Cells with positive gross lower bound (before any cost):", [(e[0], e[1], e[2], round(e[4][0], 1)) for e in EV if e[4][1] > 0 and e[4][3] >= 10] or "NONE")

print("\n== 5. what gross would be needed: required mean gross per round trip (bps of L) for zero net, by regime, vs the measured gross per cell ==")
for P in Ps:
    print(f"  {P['name']:28} " + "  ".join(f"{k}:{v:6.1f}" for k, v in P["cost"].items()))

# ---- roll / index step checks
print("\n== 6. month-end roll check (hourly candles 11-23..12-22: reaches the 11-30 roll, NOT the 10-31 roll; products only from 12-10) ==")
import datetime as dtm
def fmt(x): return dtm.datetime.fromtimestamp(int(x), dtm.timezone.utc).strftime("%m-%d %H:%M")
for P in [x for x in Ps if x["name"] in ("Brent-WTI",) + CRACKS]:
    ts, S = P["ts"], P["S"]; d = np.diff(S); ok = (np.diff(ts) <= GAP) & ~P["jump"][1:]     # jump steps (bad prints, SPREADMR-203 rule) excluded from the sd
    dd = d[ok]; sdh = dd.std(); tsd = ts[1:][ok]
    big = np.argsort(-np.abs(dd))[:3]
    print(f"  {P['name']:28} hourly dS sd ex-jump ${sdh:.3f}  top |dS|: " + "; ".join(f"{fmt(tsd[k])} {dd[k]:+.2f} ({dd[k]/sdh:+.1f} sd)" for k in big))
    # window around 11-30 close -> 12-01 open, using bar stamps
    lo_, hi_ = int(dtm.datetime(2026, 11, 30, 12, tzinfo=dtm.timezone.utc).timestamp()), int(dtm.datetime(2026, 12, 1, 12, tzinfo=dtm.timezone.utc).timestamp())
    sel = [(ts[k + 1], S[k + 1] - S[k]) for k in range(len(S) - 1) if lo_ <= ts[k + 1] <= hi_ and ts[k + 1] - ts[k] <= 3 * 86400]
    if sel:
        mx = max(sel, key=lambda x: abs(x[1]));
        print(f"     11-30 12:00Z..12-01 12:00Z: {len(sel)} steps, max |dS| ${abs(mx[1]):.2f} at {fmt(mx[0])} = {abs(mx[1])/sdh:.1f} hourly sd; net change over window ${sum(x[1] for x in sel):+.2f}")
    else:
        print("     no candles in the 11-30/12-01 window for this pair (products start 12-10)")
for P in [x for x in Ps if x["name"] in CRACKS]:
    sdst = P["full"]["sd"]; print(f"  {P['name']:28} stationary sd ${sdst:.2f}/bbl -> a roll step of 1 / 2 / 3 stationary sd = ${sdst:.2f} / ${2*sdst:.2f} / ${3*sdst:.2f} per bbl = {sdst/42*100:.1f} / {2*sdst/42*100:.1f} / {3*sdst/42*100:.1f} c/gal on the product leg")
    ok = np.diff(P["ts"]) <= GAP
    print(f"     largest hourly crack step in the 12-10..12-22 sample ${np.abs(np.diff(P['S'])[ok]).max():.2f}; residual (hourly) sd ${P['full']['rs']:.3f}")
print("A persistent index step of size X moves the trailing-fit z by about X / stationary_sd on the next bar (the mean is lagged by the fit window); z = 2 needs X = 2 sd.")

print("\n== 7. UNVERIFIED dollar value of a perp maker model (cost saving only: it creates no gross edge) ==")
print("  Assumptions, all stated: each of the six bots trades the z_in=1.5 signal count measured above (signals per 30 d), $2,500 notional per leg (RATIOMR-602 and CRACK-202 sizing; P7 RATIOMR-702 uses $2,000),")
print("  every signal would be taken at taker cost today. Saving per round trip = cost(a) - cost(regime) (section 2, spread credit included, no adverse selection). Fill = 1 (upper bound) and lam=0.25/h.")
LEG = 2500.0
tot = {"b5": 0.0, "c5": 0.0, "c2": 0.0, "b5_l": 0.0, "c5_l": 0.0, "c2_l": 0.0}
for nm, zin, n, d in allrows:
    if d is None or zin != 1.5 or nm == "Brent-WTI": continue          # the jump-rule variant stands for the Brent-WTI bot (the raw one is dominated by one bad print)
    P = d["P"]; sig = n * 30 / d["span"]; R = np.array([t["R"] for t in d["T"]]); pf = float(np.mean((1 - np.exp(-0.25 * R)) ** 2))
    for k in ["b5", "c5", "c2"]:
        sav = (P["cost"]["a"] - P["cost"][k]) / 1e4 * LEG        # dollars per round trip on $2,500 per leg (L = leg notional)
        tot[k] += sig * sav; tot[k + "_l"] += sig * pf * sav
    print(f"  {nm:28} signals/30d {sig:5.1f}  P(fill, lam .25) {pf:4.2f}  saving per RT: b5 ${(P['cost']['a']-P['cost']['b5'])/1e4*LEG:5.2f}  c5 ${(P['cost']['a']-P['cost']['c5'])/1e4*LEG:5.2f}  c2 ${(P['cost']['a']-P['cost']['c2'])/1e4*LEG:5.2f}")
print(f"  TOTAL $/30d, fill=1:       maker-in/taker-out @5bps ${tot['b5']:.0f}   maker both @5bps ${tot['c5']:.0f}   maker both @2bps ${tot['c2']:.0f}")
print(f"  TOTAL $/30d, lam=0.25/h:   maker-in/taker-out @5bps ${tot['b5_l']:.0f}   maker both @5bps ${tot['c5_l']:.0f}   maker both @2bps ${tot['c2_l']:.0f}")
print("  Adverse selection (P8 tape, about -3 bps per leg per fill) removes about 2 x 3 = 6 bps per round trip with maker entry (about $1.50 on $2,500 per leg) and 4 x 3 = 12 bps with maker both ways (about $3).")
print("  signals/30d for diesel and RBOB are single-trade extrapolations over about 5 calendar days of evaluable bars (products start 12-10); treat their share of the total as unmeasured.")
print("  The hourly-candle replay and event study say gross reversion at z>=1.5 is not distinguishable from zero in 30 days; a cost saving on a zero-gross strategy is a smaller loss, not a profit.")
