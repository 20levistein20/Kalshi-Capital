"""SPREADMR-206 step 3: (i) fixed-horizon reversion of the Brent-WTI spread vs the OU promise, (ii) cost wall of the two-rung ladder wrapper
from the recorded daily-ladder quotes, (iii) power / sample size / entry rate.  Read-only on data/.
python3 -I research/notes/spreadmr_206_wrapper.py
"""
import glob, gzip, json, math, os, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
rng = np.random.default_rng(2062)
C = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
H = lambda t: dt.datetime.fromtimestamp(t, dt.UTC)
B = {int(r[0]) + 3600: r[4] / 0.01 for r in C["KXBRENTFUTURE"] if r[5] > 0}
W = {int(r[0]) + 3600: r[4] / 0.01 for r in C["KXWTIFUTURE"] if r[5] > 0}
ts = sorted(set(B) & set(W)); S = {t: B[t] - W[t] for t in ts}
ts = [t for t in ts if not (H(t).month == 11 and H(t).day == 24 and H(t).hour == 23)]     # the one Hampel-dropped bar (step 2)
print("== (i) fixed-horizon reversion, trailing-120 z, entries 04-16Z Mon-Thu, horizon h hours later (same session only)")
print(" h | OU-promise $ (hl 11.9h, dev=mean|S-m| at entry) | n signals, days | mean gross $ [day-cluster 95%] z>=1.5   | mean gross $ [95%] all z>=1.0")
idx = {t: i for i, t in enumerate(ts)}
def collect(zin, h):
    out = []
    for i, T in enumerate(ts):
        d = H(T)
        if d.weekday() > 3 or not (4 <= d.hour <= 16) or i < 120: continue
        tr = [S[u] for u in ts[i - 120:i]]; m, s = np.mean(tr), np.std(tr, ddof=1); z = (S[T] - m) / s
        if abs(z) < zin: continue
        if (T + h * 3600) not in S: continue
        out.append((d.date().isoformat(), -np.sign(z) * (S[T + h * 3600] - S[T]), abs(S[T] - m)))
    return out
for h in (1, 2, 4, 6, 8, 10, 12):
    row = []
    for zin in (1.5, 1.0):
        tr = collect(zin, h); days = sorted({r[0] for r in tr})
        if len(days) < 3: row.append("n/a"); continue
        g = np.array([r[1] for r in tr]); byd = {d: [r[1] for r in tr if r[0] == d] for d in days}
        bm = [np.mean(np.concatenate([byd[d] for d in rng.choice(days, len(days))])) for _ in range(3000)]
        row.append("%3d,%2d | %+.3f [%+.3f, %+.3f]" % (len(g), len(days), g.mean(), np.percentile(bm, 2.5), np.percentile(bm, 97.5)))
        if zin == 1.5: dev = np.mean([r[2] for r in tr])
    prom = dev * (1 - 2 ** (-h / 11.9))
    print("%2d | %.3f | %s | %s" % (h, prom, row[0], row[1]))

print("\n== (ii) wrapper wall from the recorded quotes (nearest-to-close KXBRENTD and KXWTI events, frames before the settle)")
def implied(rungs):
    rungs = sorted(rungs)
    for (k1, p1, *_), (k2, p2, *_) in zip(rungs[:-1], rungs[1:]):
        if p1 >= 0.5 >= p2 and p1 > p2: return k1 + (k2 - k1) * (p1 - 0.5) / (p1 - p2), (p1 - p2) / (k2 - k1)
    return None
rec = []
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f, "rt")); t0 = d["ts"]
    if not d.get("ok"): continue
    ev = {}
    for m in d["markets"]:
        if m["series"] in ("KXBRENTD", "KXWTI") and m.get("status") == "active" and m.get("strike") and m["strike"].get("type") == "greater" and m.get("yb") is not None and m.get("ya") is not None and m["close"] > t0:
            ev.setdefault((m["series"], m["close"]), []).append((m["strike"]["floor"], (m["yb"] + m["ya"]) / 2, m["yb"], m["ya"], m["ybs"], m["yas"]))
    best = {}
    for (s, c), rg in ev.items():
        if s not in best or c < best[s][0]: best[s] = (c, rg)
    if len(best) < 2: continue
    row = {}
    for s, (c, rg) in best.items():
        settle = c - (4 * 3600 if s == "KXWTI" else 0)
        if t0 >= settle or len(rg) < 4: continue
        im = implied([(k, p) for k, p, *_ in rg])
        if im is None: continue
        # ATM rung = closest mid to 0.5
        k, p, yb, ya, *_ = min(rg, key=lambda r: abs(r[1] - 0.5))
        fee = math.ceil(0.07 * 100 * p * (1 - p) - 1e-9) / 100.0      # per contract at 100 lots, taker, fee multiplier 1.0
        row[s] = dict(dens=im[1], fee=fee, hs=(ya - yb) / 2, p=p, h=(settle - t0) / 3600)
    if len(row) == 2: rec.append(row)
print("frames with both ladders usable: %d" % len(rec))
dB = np.array([r["KXBRENTD"]["dens"] for r in rec]); dW = np.array([r["KXWTI"]["dens"] for r in rec])
cB = np.array([r["KXBRENTD"]["fee"] + r["KXBRENTD"]["hs"] for r in rec]); cW = np.array([r["KXWTI"]["fee"] + r["KXWTI"]["hs"] for r in rec])
hB = np.array([r["KXBRENTD"]["h"] for r in rec])
print("density dP/dK per $ (median [p10,p90]): Brent %.3f [%.3f,%.3f]  WTI %.3f [%.3f,%.3f]" % (np.median(dB), *np.percentile(dB, [10, 90]), np.median(dW), *np.percentile(dW, [10, 90])))
print("per-leg cost (taker fee at 100 lots + half spread) in $/contract: Brent median %.4f, WTI median %.4f" % (np.median(cB), np.median(cW)))
d = np.minimum(dB, dW) * 0 + (dB + dW) / 2
wall = (cB + cW) / d
print("wrapper wall in $/bbl of spread move = (cB+cW)/density: median %.3f [p10 %.3f, p90 %.3f]   (perp two-leg wall $0.471/bbl from step 2)" % (np.median(wall), *np.percentile(wall, [10, 90])))
print("  restricted to frames with >=6 h to the Brent close: median %.3f (n %d)" % (np.median(wall[hB >= 6]), (hB >= 6).sum()))

print("\n== (iii) power: bivariate-normal digital pair, rho from the measured spread sd")
sdS = 0.70      # sd of the entry->settle spread change measured in step 2 (first-signal-per-day, z>=1.5)
sdL = 1.6       # one-session sd of a leg in $ (1.8% of $88)
rho = 1 - sdS ** 2 / (2 * sdL ** 2)
# sim pair payoff: long NO on Brent rung, long YES on WTI rung, both ATM; payoff - prices, per contract pair, before cost
n = 400000; z1 = rng.standard_normal(n); z2 = rho * z1 + math.sqrt(1 - rho ** 2) * rng.standard_normal(n)
pay = (z1 < 0).astype(float) + (z2 >= 0).astype(float)
sd_pair = pay.std()
dens = float(np.median(d)); cpair = float(np.median(cB + cW))      # measured in (ii), not assumed
print("rho %.3f ; sd of one pair's payoff $%.3f ; measured density %.3f /$ ; measured cost per pair $%.4f" % (rho, sd_pair, dens, cpair))
for gross in (0.05, 0.10, 0.20, 0.30):
    edge = dens * gross; net = edge - cpair
    nreq = (2.8 * sd_pair / net) ** 2 if net > 0 else float("inf")
    print("  gross reversion $%.2f/bbl -> edge %.1fc, net %.1fc per pair; trades to resolve it at 80%% power 5%% one-sided: %s" % (gross, edge * 100, net * 100, "never (net<=0)" if net <= 0 else "%.0f" % nreq))
