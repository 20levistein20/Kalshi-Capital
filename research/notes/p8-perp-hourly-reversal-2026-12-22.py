"""P8 quant 2026-12-22 (bell B): do OUTRIGHT perp hourly moves revert (or continue) by more than the paper fee?

Read-only on data/cache/perp_candles.json (Kalshi hourly candles, ~30 days, 11 perps).  Run from the repo root:
    python3 -I research/notes/p8-perp-hourly-reversal-2026-12-22.py

PRE-REGISTERED DESIGN (written before any number below was looked at):
  * Candle row = [ts, open, high, low, close, volume]; return r_t = ln(close_t / close_{t-1}) only when the two
    bars are exactly 3600 s apart (no return across a weekend, break or holiday gap).
  * Signal at the close of bar t: z_t = r_t / sd(r over the previous 24 consecutive-valid returns, excluding t).
    Need >= 12 prior valid returns inside the window.  |z_t| >= K triggers a FADE (position = -sign(r_t)).
  * Entry at close_t (taker, mid proxy), exit at close_{t+H} (bar exactly H hours later, all bars between
    present).  No look-ahead: sd uses returns up to t-1 only; the outcome uses bars after t only.
  * Cost: paper taker fee 12 bps per fill x 2 fills = 24 bps, plus a spread allowance of 2 bps round trip
    (candles have no quotes; the 2-min tape's median spreads are 0.5-3.7 bps).  NET = gross - 26 bps.
  * Cells fixed in advance (3, not a grid search): (K=2,H=1) PRIMARY, (K=3,H=1), (K=2,H=4).
  * Pass bar: net mean > 0, 90% day-cluster bootstrap lower bound > 0, >= 30 trades on >= 10 UTC days, and the
    same sign of net mean in both halves of the sample (first/second half by timestamp).  Anything else = NULL.
  * Also reported (no decision weight): lag-1 autocorrelation of r and variance ratios VR(2), VR(4) per perp.
Seeded bootstrap (seed 8) so the output is reproducible.
"""
import json, math, random, os, sys
from collections import defaultdict
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if "__file__" in globals() else "."
FEE_RT_BPS, SPREAD_RT_BPS = 24.0, 2.0
COST = FEE_RT_BPS + SPREAD_RT_BPS
CELLS = [(2.0, 1), (3.0, 1), (2.0, 4)]
LOOK, MINPRIOR = 24, 12

C = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]


def series(rows):
    rows = sorted((r for r in rows if r[4] and r[4] > 0), key=lambda r: r[0])
    out = {}
    for r in rows:
        out[int(r[0])] = float(r[4])
    return out


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def mean(x):
    return sum(x) / len(x) if x else float("nan")


def sd(x):
    if len(x) < 2:
        return float("nan")
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def trades_for(tk, K, H):
    cl = series(C[tk])
    ts = sorted(cl)
    rets = {}  # ts -> r (only when previous bar is exactly 3600 earlier)
    for t in ts:
        p = cl.get(t - 3600)
        if p:
            rets[t] = math.log(cl[t] / p)
    res = []
    for t in ts:
        if t not in rets:
            continue
        prior = []
        k = t - 3600
        while k in rets and len(prior) < LOOK:
            prior.append(rets[k]); k -= 3600
        if len(prior) < MINPRIOR:
            continue
        s = sd(prior)
        if not s or s <= 0:
            continue
        z = rets[t] / s
        if abs(z) < K:
            continue
        if not all((t + h * 3600) in cl for h in range(1, H + 1)):
            continue
        fwd = math.log(cl[t + H * 3600] / cl[t]) * 1e4
        pos = -1.0 if rets[t] > 0 else 1.0
        res.append((t, tk, pos * fwd, z))
    return res


def boot_lb(vals_by_day, n=4000, seed=8):
    rnd = random.Random(seed)
    days = list(vals_by_day)
    if len(days) < 2:
        return float("nan"), float("nan")
    ms = []
    for _ in range(n):
        tot = 0.0; cnt = 0
        for _ in days:
            v = vals_by_day[rnd.choice(days)]
            tot += sum(v); cnt += len(v)
        ms.append(tot / cnt if cnt else 0.0)
    ms.sort()
    return ms[int(0.05 * n)], ms[int(0.95 * n)]


print("== candle coverage")
t0 = min(min(r[0] for r in C[k]) for k in C); t1 = max(max(r[0] for r in C[k]) for k in C)
print(f"window {day(t0)} .. {day(t1)} UTC; midpoint ts {int((t0 + t1) / 2)}")
mid_ts = (t0 + t1) / 2

print("\n== per-perp lag-1 autocorrelation of valid hourly returns, and variance ratios (no decision weight)")
print(f"{'perp':<17}{'n_ret':>7}{'sd_bps':>8}{'ac1':>8}{'VR2':>7}{'VR4':>7}")
for tk in C:
    cl = series(C[tk]); ts = sorted(cl)
    r1 = [(t, math.log(cl[t] / cl[t - 3600])) for t in ts if (t - 3600) in cl]
    rr = [x[1] for x in r1]
    pairs = [(math.log(cl[t] / cl[t - 3600]), math.log(cl[t - 3600] / cl[t - 7200])) for t in ts
             if (t - 3600) in cl and (t - 7200) in cl]
    ac = float("nan")
    if len(pairs) > 5:
        a = [p[0] for p in pairs]; b = [p[1] for p in pairs]
        ma, mb = mean(a), mean(b)
        ac = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    def vr(h):
        rh = [math.log(cl[t] / cl[t - 3600 * h]) for t in ts if all((t - 3600 * j) in cl for j in range(1, h + 1))]
        return (sd(rh) ** 2) / (h * sd(rr) ** 2) if len(rh) > 10 and sd(rr) > 0 else float("nan")
    print(f"{tk:<17}{len(rr):>7}{sd(rr) * 1e4:>8.1f}{ac:>8.3f}{vr(2):>7.2f}{vr(4):>7.2f}")

print(f"\n== fade cells (cost {COST:.0f} bps round trip = {FEE_RT_BPS:.0f} fee + {SPREAD_RT_BPS:.0f} spread); NET = gross - cost")
verdicts = {}
for (K, H) in CELLS:
    allt = []
    for tk in C:
        allt += trades_for(tk, K, H)
    gross = [x[2] for x in allt]
    byday = defaultdict(list)
    for t, tk, g, z in allt:
        byday[day(t)].append(g - COST)
    net = [g - COST for g in gross]
    lo, hi = boot_lb(byday)
    h1 = [x[2] - COST for x in allt if x[0] < mid_ts]; h2 = [x[2] - COST for x in allt if x[0] >= mid_ts]
    ok = (len(allt) >= 30 and len(byday) >= 10 and mean(net) > 0 and lo > 0
          and len(h1) > 0 and len(h2) > 0 and mean(h1) > 0 and mean(h2) > 0)
    verdicts[(K, H)] = ok
    wins = sum(1 for v in net if v > 0)
    print(f"\ncell K={K} H={H}h {'(PRIMARY)' if (K, H) == (2.0, 1) else ''}")
    print(f"  trades {len(allt)} on {len(byday)} UTC days; gross mean {mean(gross):+.2f} bps (sd {sd(gross):.1f}); "
          f"NET mean {mean(net):+.2f} bps; net win rate {wins / max(1, len(net)):.1%}")
    print(f"  90% day-cluster bootstrap of NET mean: [{lo:+.2f}, {hi:+.2f}]; half1 net {mean(h1):+.2f} (n={len(h1)}), "
          f"half2 net {mean(h2):+.2f} (n={len(h2)})")
    # which perps carry it (descriptive only)
    per = defaultdict(list)
    for t, tk, g, z in allt:
        per[tk].append(g)
    print("  gross by perp (n, mean bps): " + ", ".join(f"{k.replace('KX','').replace('PERP','').replace('FUTURE','')} {len(v)}/{mean(v):+.1f}" for k, v in sorted(per.items())))
    # the CONTINUATION reading of the same trades is exactly -gross; report its net for completeness
    cont = [-g - COST for g in gross]
    print(f"  (continuation = opposite sign: gross {-mean(gross):+.2f}, net {mean(cont):+.2f} bps)")
    print(f"  PASS BAR MET: {ok}")

print("\n== verdict")
print("PRIMARY cell passes" if verdicts[(2.0, 1)] else "PRIMARY cell does NOT pass the pre-registered bar")
print("any cell passes: %s" % any(verdicts.values()))
