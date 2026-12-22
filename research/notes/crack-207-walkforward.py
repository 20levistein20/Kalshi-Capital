"""CRACK-207 part 2: causal (leak-free) event study of the five new/re-weighted refined-product spreads on the hourly candles, plus the
30-minute hedge-leg check on the merged 2-minute tape.
Read-only. Run from the repo root:  python3 -I research/notes/crack-207-walkforward.py > research/notes/crack-207-walkforward.out.txt
Deterministic (seed 2071). numpy only.

PRE-DECLARED before any number was computed (all cells are printed; nothing is selected):
 * Spreads DW, DB, RW, RB, SW as in crack-207-ceiling.py (barrel-matched, $/bbl). Joint hourly bars of WTI, Brent, RBOB, diesel; a step is a pair of
   labels exactly 3600 s apart; entries and exits stay inside one segment (flat at every closure).
 * Signal at the close of bar t uses ONLY bars <= t: z_t = (s_t - mean(s_u, u<=t)) / sd(s_u, u<=t) over ALL earlier joint bars (expanding window,
   minimum 36 bars; closure gaps are simply skipped in the window). No fit parameter, no screen: this is deliberately the plainest causal rule.
 * Event = a bar with |z_t| >= z_in, z_in in {1.5, 2.0}. Outcome at horizon h in {2, 4, 8} bars (hours) = -sign(z_t) * (s_{t+h} - s_t) in $/bbl,
   only if t+h is in the same segment. Net = gross - round-trip cost (12 bps x 2 fills x both legs + each leg's quoted spread once, from the live tape).
 * Events overlap, so the interval resamples calendar DAYS of the signal bar (95% percentile bootstrap, 4000 draws, seed 2071); a cell can
   'pass' only with a net lower bound > 0 AND at least 10 day clusters (same rule as CRACK-205, written there before this note).
 * 5 spreads x 2 z x 3 h = 30 cells, all printed.
"""
import json, os, gzip, sys, datetime
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
rng = np.random.default_rng(2071)
# optional argv[1] = YYYY-MM-DD: only signal bars labelled on or after that date count as events (the expanding window still uses all history).
# Default = whole sample (the 2026-12-22 run). The re-test on fresh data is:  python3 -I research/notes/crack-207-walkforward.py 2026-12-23
START = 0
if len(sys.argv) > 1:
    START = int(datetime.datetime.strptime(sys.argv[1], "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc).timestamp())
print("event start filter (unix ts):", START)
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
TK = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]["fees"]["taker_bps"] / 1e4
KEYS = {"W": "KXWTIFUTURE", "B": "KXBRENTFUTURE", "R": "KXRBOBFUTURE", "D": "KXDIESELFUTURE"}
def und(k, p):
    return p / 0.01 if k in ("KXWTIFUTURE", "KXBRENTFUTURE") else p * 42.0
close = {n: {int(r[0]): und(k, r[4]) for r in cand[k]} for n, k in KEYS.items()}
labels = sorted(set.intersection(*[set(v) for v in close.values()]))
X = {n: np.array([close[n][t] for t in labels]) for n in KEYS}
T = np.array(labels)
ok = np.diff(T) == 3600
seg = np.zeros(len(T), int)
for i in range(1, len(T)):
    seg[i] = seg[i - 1] + (0 if ok[i - 1] else 1)
SP = {"DW": X["D"] - X["W"], "DB": X["D"] - X["B"], "RW": X["R"] - X["W"], "RB": X["R"] - X["B"], "SW": X["D"] - X["R"]}
LEGS = {"DW": ("D", "W"), "DB": ("D", "B"), "RW": ("R", "W"), "RB": ("R", "B"), "SW": ("D", "R")}
SPR = {}
for n, k in KEYS.items():
    rows = np.array(tape[k], float); mid = (rows[:, 1] + rows[:, 2]) / 2; sp = (rows[:, 2] - rows[:, 1]) / mid * 1e4
    SPR[n] = float(np.median(sp[(sp > 0) & (sp <= 30)]))
MED = {n: float(np.median(X[n])) for n in KEYS}
def cost(nme):
    a, b = LEGS[nme]
    return TK * 2 * (MED[a] + MED[b]) + SPR[a] / 1e4 * MED[a] + SPR[b] / 1e4 * MED[b]
print("joint bars", len(T), "consecutive steps", int(ok.sum()), "segments", seg.max() + 1)
print("round-trip cost $/bbl:", {k: round(cost(k), 3) for k in SP})

def boot(vals, days, B=4000):
    ud = np.unique(days)
    if len(ud) < 5:
        return None
    byday = {d: vals[days == d] for d in ud}
    out = []
    for _ in range(B):
        pick = rng.choice(ud, size=len(ud), replace=True)
        v = np.concatenate([byday[d] for d in pick])
        out.append(v.mean())
    return np.percentile(out, [2.5, 97.5])

MIN = 36
print("\n== causal event study, expanding-window z (min %d bars), $/bbl per round trip; net = gross - cost ==" % MIN)
print("%-3s %-4s %-2s %4s %4s %9s  %-22s %9s  %-22s %s" % ("sp", "z_in", "h", "n", "cl", "gross", "gross 95% day-CI", "net", "net 95% day-CI", "pass"))
npass = 0
cells = 0
for nme, s in SP.items():
    c = cost(nme)
    z = np.full(len(s), np.nan)
    for t in range(MIN, len(s)):
        h = s[:t + 1]
        sd = h.std(ddof=1)
        z[t] = (s[t] - h.mean()) / sd if sd > 0 else np.nan
    for zin in (1.5, 2.0):
        for H in (2, 4, 8):
            g, dd = [], []
            for t in range(MIN, len(s) - H):
                if np.isfinite(z[t]) and abs(z[t]) >= zin and seg[t + H] == seg[t] and T[t] >= START:
                    g.append(-np.sign(z[t]) * (s[t + H] - s[t])); dd.append(int(T[t] // 86400))
            cells += 1
            g = np.array(g); dd = np.array(dd)
            if len(g) == 0:
                print("%-3s %-4.1f %-2d %4d %4d   no events" % (nme, zin, H, 0, 0)); continue
            cl = len(np.unique(dd))
            ci = boot(g, dd)
            net = g.mean() - c
            nci = None if ci is None else (ci[0] - c, ci[1] - c)
            passed = (nci is not None and nci[0] > 0 and cl >= 10)
            npass += passed
            print("%-3s %-4.1f %-2d %4d %4d %+9.3f  %-22s %+9.3f  %-22s %s" % (
                nme, zin, H, len(g), cl, g.mean(), "n/a (<5 days)" if ci is None else "[%+.3f, %+.3f]" % tuple(ci), net,
                "n/a" if nci is None else "[%+.3f, %+.3f]" % nci, "PASS" if passed else ""))
print("cells", cells, "cells passing (net lower bound > 0 with >= 10 day clusters):", npass)

# ---- 30-minute hedge-leg check on the merged tape (independent of the candles)
print("\n== 30-minute hedge-leg check on the merged 2-minute tape (mid, open book, steps of exactly 30 min) ==")
mg = json.load(gzip.open(os.path.join(ROOT, "research/notes/basismr304_tape_merged.json.gz"), "rt"))
G = {}
for n, k in KEYS.items():
    r = np.array(mg[k], float); G[n] = (r[:, 0], (r[:, 1] + r[:, 2]) / 2, (r[:, 2] - r[:, 1]) / ((r[:, 1] + r[:, 2]) / 2) * 1e4)
grid = np.arange(int(max(g[0][0] for g in G.values()) // 1800 + 1) * 1800, int(min(g[0][-1] for g in G.values())), 1800)
LV, OPEN = {}, np.ones(len(grid), bool)
for n, (t, m, sp) in G.items():
    idx = np.searchsorted(t, grid, side="right") - 1
    good = (idx >= 0) & (grid - t[idx] <= 300) & (sp[idx] > 0) & (sp[idx] <= 30)
    OPEN &= good; LV[n] = und(KEYS[n], m[idx])
st = np.where(OPEN[:-1] & OPEN[1:])[0]
dD = LV["D"][st + 1] - LV["D"][st]; dR = LV["R"][st + 1] - LV["R"][st]; dW = LV["W"][st + 1] - LV["W"][st]; dB = LV["B"][st + 1] - LV["B"][st]
dday = (grid[st + 1] // 86400).astype(int)
print("30-min steps", len(st), "calendar days", len(np.unique(dday)))
for nm, dP in (("diesel", dD), ("RBOB", dR)):
    rW, rB = (dP - dW).std(), (dP - dB).std()
    print("%-6s step sd %.3f | sd(P-WTI) %.3f  sd(P-Brent) %.3f  ratio %.3f  (only %d calendar days: no day-cluster interval) | corr(P,W) %.2f corr(P,B) %.2f" % (
        nm, dP.std(), rW, rB, rW / rB, len(np.unique(dday)), np.corrcoef(dP, dW)[0, 1], np.corrcoef(dP, dB)[0, 1]))

# ---- family-wise null: sign-flip all four legs' steps with ONE common random sign per hour (keeps the cross-leg correlation and every step
# magnitude, removes serial dependence), 1000 draws; statistic per cell = mean gross / round-trip cost, over cells with >= 10 events.
print("\n== family-wise null for the best cell (common-sign flip of the 4 legs' hourly steps, 1000 draws) ==")
def cellstats(Xd):
    out = {}
    for nme, (a, b) in LEGS.items():
        s_ = Xd[a] - Xd[b]
        n_ = len(s_)
        cs = np.cumsum(s_); cs2 = np.cumsum(s_ ** 2)
        z_ = np.full(n_, np.nan)
        for t in range(MIN, n_):
            k = t + 1; m = cs[t] / k; v = (cs2[t] - k * m * m) / (k - 1)
            z_[t] = (s_[t] - m) / np.sqrt(v) if v > 0 else np.nan
        for zin in (1.5, 2.0):
            for H in (2, 4, 8):
                g = [-np.sign(z_[t]) * (s_[t + H] - s_[t]) for t in range(MIN, n_ - H) if np.isfinite(z_[t]) and abs(z_[t]) >= zin and seg[t + H] == seg[t] and T[t] >= START]
                out[(nme, zin, H)] = (len(g), float(np.mean(g)) / cost(nme) if len(g) >= 10 else -9.0)
    return out
real = cellstats(X)
best = max(real, key=lambda k: real[k][1])
if real[best][1] <= -9.0:
    print("NOT YET: no cell has 10 events at or after the start date; nothing to test")
    sys.exit(0)
print("real best cell (>=10 events):", best, "n", real[best][0], "gross/cost %.3f" % real[best][1])
cnt_best, cnt_cell = 0, 0
for _ in range(1000):
    Xn = {n: np.empty_like(v) for n, v in X.items()}
    sgn = rng.choice([-1.0, 1.0], size=len(T) - 1)
    for n in X:
        d = np.diff(X[n]); d = np.where(ok, d, 0.0) * sgn
        Xn[n] = X[n][0] + np.concatenate([[0.0], np.cumsum(d)])
    # gaps keep zero change (levels carry across closures, as a flat-bar would); events are still restricted to same-segment horizons
    nul = cellstats(Xn)
    cnt_best += max(v[1] for v in nul.values()) >= real[best][1]
    cnt_cell += nul[best][1] >= real[best][1]
print("P(null max over all 30 cells >= real best) = %.3f ; P(null same cell >= real) = %.3f" % (cnt_best / 1000, cnt_cell / 1000))
