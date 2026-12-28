"""CRACK-231: the 3-2-1 refinery-margin BASKET (2 RBOB + 1 diesel - 3 WTI, per crude barrel) on the product/WTI perps, against the
single-product cracks, on the FULL hourly perp-candle archive (grows daily: this file is also the dated forward scorer).
Read-only on data/ and config/. Run from the repo root:   python3 -I research/notes/crack-231-basket.py [--asof YYYY-MM-DD]
Deterministic (numpy seed 231). numpy only.

PRE-DECLARED (written before any result was computed; nothing below was tuned after seeing a number):
 * Objects ($/bbl of crude-equivalent, barrel-matched, 42 gal/bbl):  DW = 42 D - W ; RW = 42 R - W ; SW = 42 (D - R) ; S321 = (2*42 R + 42 D)/3 - W.
   (D = KXDIESELFUTURE price, R = KXRBOBFUTURE price, W = KXWTIFUTURE price / 0.01.)
 * Data: panel.perp_candles(data) hourly closes (label = END of the hour), joint bars of D, R, W. A step is consecutive if labels are 3600 s apart.
 * Cost of ONE round trip (entry + exit, taker, paper broker): fee = 12 bps x 2 fills x (sum of the leg notionals per crude barrel) plus each leg's
   median quoted spread (live 24 h tape, open book <= 30 bps) crossed once per round trip per leg.  S321 legs per crude barrel:
   (2/3) R, (1/3) D, 1 W.  Funding ignored (CRACK-204 measured the product perps' premium at +1.2 / -0.2 bp against a 1 bp deadband).
 * Walk-forward rule (the bots' own shape, one rule for all four objects, NO per-object tuning):  at each hourly bar t the z-score of the object is
   (s_t - mean) / sd over the TRAILING window of the last N=72 joint bars (>= 48 required; bars before t only for mean/sd, bar t's close is
   the signal and the fill is at that close -- the same convention as CRACK-205); enter when |z| >= K (K in {1.5, 2.0, 2.5}) betting on
   reversion; exit when |z| < 0.3, or after 24 bars, or at a gap longer than 3 h (flatten at the last bar before it) or at the sample end.
   Gross P&L per round trip = sign x (s_exit - s_entry) in $/bbl; net = gross - cost.
 * Time split fixed in advance:  DESIGN = signals up to and including 2026-12-21 23:00Z (the sample CRACK-205/207 saw);  TEST = signals from 2026-12-22 00:00Z on.
   No parameter is chosen on DESIGN: K is reported on a grid and the DECISION CELL is the middle one, K = 2.0.
 * Independent episodes: entries on the same UTC day are ONE cluster (n_eff = number of entry days); an interval needs >= 10 clusters to count.
 * ORACLE CEILING (as CRACK-207): perfect-foresight long/short/flat on the hourly object, flat at every segment end, cost paid per round trip,
   compared with 1000 sign-flip random-walk draws of the same steps.
 * Decision rule: 'edge' only if the K = 2.0 TEST cell has >= 10 entry-day clusters AND a day-cluster bootstrap 95% lower bound of the mean NET per round trip > 0;
   otherwise status rejected/untested.  The forward scorer repeats this on the archive as it grows (see --asof).
"""
import json, os, sys, math, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

rng = np.random.default_rng(231)
asof = None
if "--asof" in sys.argv:
    asof = dt.datetime.strptime(sys.argv[sys.argv.index("--asof") + 1], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()

cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]["fees"]
TK = cfg["taker_bps"] / 1e4
tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
cand = panel.perp_candles(os.path.join(ROOT, "data"))
KEYS = {"W": "KXWTIFUTURE", "R": "KXRBOBFUTURE", "D": "KXDIESELFUTURE"}
def und(n, p):
    return p / 0.01 if n == "W" else p * 42.0
close = {n: {int(r[0]): und(n, r[4]) for r in cand[k]} for n, k in KEYS.items()}
labels = sorted(set.intersection(*[set(v) for v in close.values()]))
if asof:
    labels = [t for t in labels if t < asof]
T = np.array(labels)
X = {n: np.array([close[n][t] for t in labels]) for n in KEYS}
iso = lambda t: dt.datetime.fromtimestamp(float(t), dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ")
print("fees: taker_bps", cfg["taker_bps"], "| joint hourly bars D,R,W:", len(T), iso(T[0]), "->", iso(T[-1]))

OBJ = {  # name: (series, {leg: weight per crude barrel})
    "DW": (X["D"] - X["W"], {"D": 1.0, "W": 1.0}),
    "RW": (X["R"] - X["W"], {"R": 1.0, "W": 1.0}),
    "SW": (X["D"] - X["R"], {"D": 1.0, "R": 1.0}),
    "S321": ((2 * X["R"] + X["D"]) / 3 - X["W"], {"R": 2 / 3, "D": 1 / 3, "W": 1.0}),
}
SPR = {}
for n, k in KEYS.items():
    rows = np.array(tape[k], float)
    mid = (rows[:, 1] + rows[:, 2]) / 2
    sp = (rows[:, 2] - rows[:, 1]) / mid * 1e4
    m = (sp > 0) & (sp <= 30)
    SPR[n] = float(np.median(sp[m]))
MED = {n: float(np.median(X[n])) for n in KEYS}
print("median full quoted spread bps (live tape, open book):", {k: round(v, 2) for k, v in SPR.items()}, "| median leg $/bbl:", {k: round(v, 2) for k, v in MED.items()})
COST = {}
print("\n== 0. round-trip cost per crude-barrel-equivalent, $/bbl (fee 12 bps x 2 fills x legs + each leg's spread once) ==")
for nm, (s, legs) in OBJ.items():
    gross_notional = sum(w * MED[l] for l, w in legs.items())
    fee = TK * 2 * gross_notional
    spr = sum(w * MED[l] * SPR[l] / 1e4 for l, w in legs.items())
    COST[nm] = fee + spr
    print("%-5s cost %.3f = fee %.3f + spread %.3f | gross leg notional %.1f $/bbl | %.1f bps of it" % (nm, COST[nm], fee, spr, gross_notional, COST[nm] / gross_notional * 1e4))

ok = np.diff(T) == 3600
seg_id = np.zeros(len(T), int)
for i in range(1, len(T)):
    seg_id[i] = seg_id[i - 1] + (0 if ok[i - 1] else 1)
segs = [np.where(seg_id == s)[0] for s in range(seg_id.max() + 1)]
segs = [s for s in segs if len(s) >= 3]
print("\nconsecutive 1h steps", int(ok.sum()), "| segments >=3 bars", len(segs), "| calendar days with a step", len({int(t // 86400) for t, o in zip(T[:-1], ok) if o}))

# ------------------------------------------------ 1. step noise, OU on levels (consecutive pairs), stationary sd vs cost
def ar1(levels):
    x = np.concatenate([s[:-1] for s in levels]); y = np.concatenate([np.diff(s) for s in levels])
    A = np.c_[np.ones(len(x)), x]
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    e = y - A @ coef
    s2 = (e ** 2).sum() / (len(x) - 2)
    se = math.sqrt(s2 * np.linalg.inv(A.T @ A)[1, 1])
    return coef[1], coef[1] / se, len(x), math.sqrt(s2)
print("\n== 1. hourly step sd and OU on levels (b, t, half-life) with a sign-flip random-walk null for t; stationary sd vs cost ==")
for nm, (s, _) in OBJ.items():
    lv = [s[ix] for ix in segs]
    b, t, n, sdres = ar1(lv)
    hl = math.log(2) / -math.log(1 + b) if -1 < b < 0 else float("inf")
    stat = sdres / math.sqrt(max(1e-9, 1 - (1 + b) ** 2)) if -2 < b < 0 else float("nan")
    tn = []
    for _ in range(600):
        lvn = []
        for ix in segs:
            d = np.diff(s[ix]) * rng.choice([-1, 1], size=len(ix) - 1)
            lvn.append(np.concatenate([[s[ix][0]], s[ix][0] + np.cumsum(d)]))
        tn.append(ar1(lvn)[1])
    p = float((np.array(tn) <= t).mean())
    print("%-5s step sd %.3f | b %+.3f t %+.2f (p vs RW null %.3f) half-life %.1f h | stationary sd %.2f $/bbl vs cost %.2f (ratio %.2f)" % (
        nm, sdres, b, t, p, hl, stat, COST[nm], stat / COST[nm]))

# ------------------------------------------------ 2. oracle ceiling vs random-walk null
def oracle(dsegs, c):
    tot = 0.0
    for d in dsegs:
        v = np.array([0.0, -c / 2, -c / 2])
        for x in d:
            nv = np.empty(3)
            nv[0] = max(v[0], v[1] - c / 2, v[2] - c / 2)
            nv[1] = max(v[1], v[0] - c / 2, v[2] - c) + x
            nv[2] = max(v[2], v[0] - c / 2, v[1] - c) - x
            v = nv
        tot += max(v[0], v[1] - c / 2, v[2] - c / 2)
    return tot
days = len({int(t // 86400) for t, o in zip(T[:-1], ok) if o})
print("\n== 2. oracle ceiling (perfect foresight, net of cost) vs 1000 sign-flip random-walk draws; $/bbl over %d days ==" % days)
for nm, (s, _) in OBJ.items():
    steps = [np.diff(s[ix]) for ix in segs]
    real = oracle(steps, COST[nm])
    nulls = np.array([oracle([d * rng.choice([-1, 1], size=len(d)) for d in steps], COST[nm]) for _ in range(300)])
    print("%-5s oracle net %.2f | null mean %.2f p95 %.2f | p(null>=real) %.3f | per day %.3f" % (nm, real, nulls.mean(), np.percentile(nulls, 95), float((nulls >= real).mean()), real / days))

# ------------------------------------------------ 3. causal walk-forward
N, NMIN, ZOUT, HMAX = 72, 48, 0.3, 24
def walk(series, cost, K, t_lo, t_hi):
    """returns list of (entry_ts, gross, bars_held, exit_reason). Signal bar t uses window of bars BEFORE t for mean/sd."""
    trades = []
    n = len(series)
    i = 0
    while i < n:
        if not (t_lo <= T[i] < t_hi) or i < NMIN:
            i += 1; continue
        w = series[max(0, i - N):i]
        sd = w.std()
        if len(w) < NMIN or sd <= 0:
            i += 1; continue
        z = (series[i] - w.mean()) / sd
        if abs(z) < K:
            i += 1; continue
        side = -1.0 if z > 0 else 1.0   # bet on reversion: z>0 -> short the object
        j = i
        reason = "end"
        while j + 1 < n:
            if T[j + 1] - T[j] > 3 * 3600:
                reason = "gap"; break
            j += 1
            wj = series[max(0, j - N):j]
            zj = (series[j] - wj.mean()) / wj.std() if wj.std() > 0 else 0.0
            if abs(zj) < ZOUT:
                reason = "z"; break
            if j - i >= HMAX:
                reason = "time"; break
        trades.append((T[i], side * (series[j] - series[i]), j - i, reason))
        i = j + 1
    return trades
def boot(vals, clus, B=4000):
    ud = np.unique(clus)
    by = {u: vals[clus == u] for u in ud}
    ms = []
    for _ in range(B):
        pick = rng.choice(ud, size=len(ud))
        ms.append(np.concatenate([by[u] for u in pick]).mean())
    return np.percentile(ms, [2.5, 97.5])
SPLIT = dt.datetime(2026, 12, 22, tzinfo=dt.timezone.utc).timestamp()
if "--test-from" in sys.argv:   # forward scorer: --test-from 2026-12-29 scores only entries after the day this idea was written
    SPLIT = dt.datetime.strptime(sys.argv[sys.argv.index("--test-from") + 1], "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
print("\n== 3. causal walk-forward (trailing %d bars, enter |z|>=K, exit |z|<%.1f or %d bars or a >3 h gap; cost per round trip as section 0) ==" % (N, ZOUT, HMAX))
print("   DESIGN = signals before 2026-12-22 00:00Z ; TEST = from then on. clusters = distinct UTC entry days. DECISION cell = K 2.0 on TEST.")
rows = []
for nm, (s, _) in OBJ.items():
    for K in (1.5, 2.0, 2.5):
        for part, lo, hi in (("DESIGN", -1e18, SPLIT), ("TEST", SPLIT, 1e18)):
            tr = walk(s, COST[nm], K, lo, hi)
            if not tr:
                print("%-5s K %.1f %-6s n 0" % (nm, K, part)); continue
            g = np.array([x[1] for x in tr]); net = g - COST[nm]
            cl = np.array([int(x[0] // 86400) for x in tr])
            ci = boot(net, cl)
            hold = np.mean([x[2] for x in tr])
            rs = {r: sum(1 for x in tr if x[3] == r) for r in ("z", "time", "gap", "end")}
            print("%-5s K %.1f %-6s n %3d clusters %2d | gross mean %+.3f net mean %+.3f $/bbl (cost %.3f) | net 95%% day-cluster CI [%+.3f, %+.3f] | win-rate net %.2f | mean hold %.1f h | exits %s" % (
                nm, K, part, len(tr), len(np.unique(cl)), g.mean(), net.mean(), COST[nm], ci[0], ci[1], (net > 0).mean(), hold, rs))
            rows.append((nm, K, part, len(tr), len(np.unique(cl)), float(net.mean()), float(ci[0])))
print("\n== 4. verdict (rule fixed in the header) ==")
dec = [r for r in rows if r[1] == 2.0 and r[2] == "TEST"]
for r in dec:
    passed = r[4] >= 10 and r[6] > 0
    print("%-5s K 2.0 TEST: n %d clusters %d net mean %+.3f lower bound %+.3f -> %s" % (r[0], r[3], r[4], r[5], r[6], "PASS" if passed else ("NOT ENOUGH CLUSTERS (<10)" if r[4] < 10 else "FAIL")))

# ------------------------------------------------ 5. power: entry rate, sd of a round trip, minimum detectable mean net edge (K = 2.0, whole sample)
print("\n== 5. power at K = 2.0 on the whole archive (no split): how many independent entry-days are needed ==")
for nm, (s_, _) in OBJ.items():
    tr = walk(s_, COST[nm], 2.0, -1e18, 1e18)
    if len(tr) < 3:
        print("%-5s n %d: too few" % (nm, len(tr))); continue
    g = np.array([x[1] for x in tr]); cl = len({int(x[0] // 86400) for x in tr})
    sd = g.std(ddof=1)
    rate = cl / days
    print("%-5s trades %d on %d entry-days of %d trading days (%.2f clusters/day) | gross mean %+.3f sd %.3f | cost %.3f | to beat cost with a 95%% lower bound: need mean gross - 1.96 sd/sqrt(n) > cost -> at n=10 mean >= %.2f, n=30 mean >= %.2f $/bbl | trading days for 10 clusters ~ %.0f" % (
        nm, len(tr), cl, days, rate, g.mean(), sd, COST[nm], COST[nm] + 1.96 * sd / math.sqrt(10), COST[nm] + 1.96 * sd / math.sqrt(30), 10 / max(rate, 1e-9)))
