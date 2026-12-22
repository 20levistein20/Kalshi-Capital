"""RATIOMR-604 step 4: day-by-day replay of the ladder wrapper on the 30 days of hourly candles (ratio markout, NOT ladder P&L:
the ledger holds ladder quotes only from 2026-12-19, so the P&L of the rungs is modelled with measured costs, never claimed as realised).

Rule (fixed before looking at section A of the walk-forward output, lag 1 h added after seeing lag 0, both are printed there):
  signal  z = (x_t - mean)/sd of the trailing 240 open hours of the log ratio, x = ln(A/B); candle ts is the END of the hour (checked below)
  entry   the FIRST open weekday hour with |z| >= THR and 04:00 <= hour-of-day UTC <= 16:00 (so 6-18 h to the 22:00Z close of that day's ladders),
          one entry per day, filled 1 hour after the signal candle (a bot sees the candle at its close and trades on the next tick)
  exit    hold to the 22:00Z close (rung settlement); markout = ratio reversion toward the trailing mean from fill hour to the 22:00Z candle
  cost    ladder wall(h) = sum over the two legs of c_i / delta_i  (see ratiomr_604_wrapper_cost.py), c_i = median half-spread + rounded taker fee of the
          ATM rung over the snapshots with 3-24 h to close, delta_i = 0.3989 / (hourly sd_i * sqrt(h)) per bp.   perp wall = 4 fills x 12 bps + 2 spreads.
Pairs: PRIMARY gold/silver (RATIOMR-602's ratio).  Secondary, exploratory and NOT used for status: copper/gold (RATIOMR-702's ratio).
Read-only on data/, numpy only.   Run from the repo root:  python3 -I research/notes/ratiomr_604_replay.py
"""
import glob, gzip, json, math, os, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
TAKER = float(cfg["perps"]["fees"]["taker_bps"])
rng = np.random.default_rng(60401)

# --- check that the candle timestamp is the END of the hour: crude's daily break 22:00-23:00Z leaves the label 23:00 empty
ts_w = [int(r[0]) for r in cand["KXWTIFUTURE"]]
hrs = np.array([(t % 86400) // 3600 for t in ts_w])
print("WTI candle labels by hour-of-day: label 23 count %d, label 22 count %d, label 0 count %d -> the label is the period END (break 22-23Z = missing label 23)" % ((hrs == 23).sum(), (hrs == 22).sum(), (hrs == 0).sum()))

def fee_c(p, C=100):
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C      # order fee in dollars rounded UP to the cent, per contract

SER = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP"}
costs = {k: [] for k in SER}
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    if not d.get("ok"):
        continue
    ts = d["ts"]; ev = {}
    for m in d["markets"]:
        if m["series"] in SER and m.get("status") == "active" and m.get("strike") and m["close"] > ts and m.get("yb") is not None and m.get("ya") is not None:
            ev.setdefault((m["series"], m["close"]), []).append(m)
    best = {}
    for (s, c), rg in ev.items():
        if s not in best or c < best[s][0]:
            best[s] = (c, rg)
    for s, (c, rg) in best.items():
        h = (c - ts) / 3600
        if not (3 <= h < 24):
            continue
        m = min(rg, key=lambda r: abs((r["yb"] + r["ya"]) / 2 - 0.5))
        if abs((m["yb"] + m["ya"]) / 2 - 0.5) > 0.15:
            continue
        costs[s].append((m["ya"] - m["yb"]) / 2 + fee_c(m["ya"]))
C = {s: float(np.median(v)) for s, v in costs.items()}
print("ATM rung cost per contract (half-spread + rounded taker fee, median over frames 3-24 h to close): " + ", ".join("%s %.3f (n=%d)" % (s, C[s], len(costs[s])) for s in SER))

def hc(t):
    return {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}
def hsd(t):
    c = hc(t); k = sorted(c)
    r = [math.log(c[b] / c[a]) for a, b in zip(k[:-1], k[1:]) if b - a == 3600 and c[b] != c[a]]
    return float(np.std(r) * 1e4)
SD = {s: hsd(t) for s, t in SER.items()}
SP = {t: float(np.median([r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]])) for t in SER.values()}

def wall(sa, sb, h):
    w = 0.0
    for s in (sa, sb):
        delta = 0.3989 / (SD[s] * math.sqrt(h))
        w += C[s] / delta
    return w

def run(sa, sb, scale_a, scale_b, THR, label):
    ta, tb = SER[sa], SER[sb]
    A, B = hc(ta), hc(tb)
    ks = np.array(sorted(set(A) & set(B)))
    x = np.log((np.array([A[k] for k in ks]) * scale_a) / (np.array([B[k] for k in ks]) * scale_b))
    N = len(ks)
    dow = ((ks // 86400) + 3) % 7; hr = (ks % 86400) // 3600
    closed = ((dow == 4) & (hr >= 22)) | (dow == 5) | ((dow == 6) & (hr < 23))
    # copper/aluminium/others are shut at weekends and in the 22-23Z break: closed = missing rows are simply absent; flat rows handled by the step grid
    W = 240
    rows = []
    byday = {}
    for t in range(N):
        if closed[t] or dow[t] > 4 or hr[t] < 4 or hr[t] > 16:
            continue
        idx = np.where(~closed[: t + 1])[0][-W:]
        if len(idx) < 120:
            continue
        w = x[idx]; z = (x[t] - w.mean()) / w.std()
        if abs(z) < THR:
            continue
        day = int(ks[t] // 86400)
        if day in byday:
            continue
        # fill one hour later; settle at 22:00Z the same day = candle label 22:00
        t0 = t + 1
        tgt = day * 86400 + 22 * 3600
        if t0 >= N or ks[t0] != ks[t] + 3600:
            continue
        j = np.where(ks == tgt)[0]
        if len(j) == 0 or closed[t0:j[0] + 1].any():
            continue
        j = j[0]
        if j - t0 < 1 or (ks[j] - ks[t0]) != 3600 * (j - t0):
            continue
        h = j - t0
        mark = -np.sign(z) * (x[j] - x[t0]) * 1e4
        pw = 4 * TAKER + SP[ta] + SP[tb]
        lw = wall(sa, sb, h)
        byday[day] = (dt.datetime.fromtimestamp(ks[t], dt.UTC).strftime("%a %m-%d %H:%M"), z, h, mark, lw, pw)
    print("\n--- %s  THR %.1f: %d entry-days (one per day, first qualifying hour 04-16Z, lag 1 h, hold to the 22:00Z close)" % (label, THR, len(byday)))
    if not byday:
        return None
    print("%-16s %6s %4s | %9s | %9s %9s | %10s %10s" % ("signal candle", "z", "h", "markout", "ladderwall", "perpwall", "net(ladder)", "net(perp,*)"))
    arr = []
    for d in sorted(byday):
        s, z, h, mark, lw, pw = byday[d]
        print("%-16s %+6.2f %4d | %+9.1f | %9.1f %9.1f | %+10.1f %+10.1f" % (s, z, h, mark, lw, pw, mark - lw, mark - pw))
        arr.append((mark, lw, pw))
    a = np.array(arr)
    net_l = a[:, 0] - a[:, 1]; net_p = a[:, 0] - a[:, 2]
    bs = [net_l[rng.integers(0, len(net_l), len(net_l))].mean() for _ in range(5000)]
    print("mean markout %+.1f bps | mean ladder wall %.1f | mean net(ladder) %+.1f bps, bootstrap-over-days 95%% CI [%.1f, %.1f], wins %d/%d | mean net(perp, hold to the same time, one fee in and out) %+.1f" % (
        a[:, 0].mean(), a[:, 1].mean(), net_l.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), (net_l > 0).sum(), len(net_l), net_p.mean()))
    return a

print("\nsd per hour (bps, open non-flat candles): " + ", ".join("%s %.1f" % (s, v) for s, v in SD.items()) + " | perp spreads (bps): " + ", ".join("%s %.2f" % (t, v) for t, v in SP.items()))
PRIM = {}
for THR in (1.5, 2.0):
    PRIM[THR] = run("KXGOLDD", "KXSILVERD", 1e3, 10, THR, "PRIMARY gold/silver")

print("\n=== POWER: how many entry-days would a bot need to tell a true net edge from zero? (sigma = sd of the per-entry markout above; one-sided 5%% test, 80%% power)")
a = PRIM[1.5]
sig = float(a[:, 0].std(ddof=1))
rate = 8 / 22.0          # qualifying entry-days per weekday at THR 1.5 over the 30-day sample (ratiomr_604_now.out.txt)
print("sigma of the per-entry markout at THR 1.5: %.0f bps (n=%d entries); entry-days per weekday %.2f -> %.1f per 21-weekday month" % (sig, len(a), rate, rate * 21))
for delta in (10, 25, 46, 60):
    n = ((1.645 + 0.842) * sig / delta) ** 2
    print("  true net edge %3d bps/entry: n = %5.0f entries = %5.1f months of weekdays; at n = 20 the 95%% lower bound of the mean is above 0 only if the observed net mean exceeds %.0f bps" % (
        delta, n, n / (rate * 21), 1.645 * sig / math.sqrt(20)))
n8 = 8
print("kill at n = 8 (about %.1f months): with no edge the mean net is >0 half the time (coin flip); with a true +25 bps net it is >0 with prob %.2f" % (n8 / (rate * 21), 0.5 * (1 + math.erf((25 / (sig / math.sqrt(n8))) / math.sqrt(2)))))
print("\n######## exploratory, not used for status (Bonferroni x2 on the primary if used) ########")
for THR in (1.5, 2.0):
    run("KXCOPPERD", "KXGOLDD", 1.0, 1e3, THR, "exploratory copper/gold")
