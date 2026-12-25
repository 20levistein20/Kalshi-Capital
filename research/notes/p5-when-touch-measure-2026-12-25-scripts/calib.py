"""(4) Calibration of the reflection formula + the 14-day vol estimate on the perps' own 30-day hourly candle cache.
For every hourly-candle END time t0 with 14 full days of candles behind it (vol from (t0-14d, t0] only, >=100 non-stale points, calendar-time
annualised) and cache data through t0+H: predict P(max high >= S0 e^{+k s}) and P(min low <= S0 e^{-k s}), s = vol*sqrt(H/8760), k in {0.5,1,1.5},
H in {24,72,168} hours; realised = any candle with end in (t0, t0+H] touching. Bias = mean(realised - predicted); SE by a moving-block bootstrap
(blocks = H hours of calendar time, resampled jointly across the three perps, 4000 draws). Usage: calib.py [lookback_days]"""
import sys, json, math, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import numpy as np
import wlib

LB = float(sys.argv[1]) if len(sys.argv) > 1 else 14.0
TAG = sys.argv[2] if len(sys.argv) > 2 else "lb%d" % int(LB)
KS = (0.5, 1.0, 1.5)
HS = (24, 72, 168)
YEARH = 8760.0
raw = json.load(open(wlib.ROOT + "/data/cache/perp_candles.json"))["candles"]
rng = np.random.default_rng(20261225)

def pred(k, s):
    b = k * s
    up = wlib.N((-b - s * s / 2) / s) + math.exp(-b) * wlib.N((-b + s * s / 2) / s)
    dn = wlib.N((-b + s * s / 2) / s) + math.exp(-b) * wlib.N((-b - s * s / 2) / s)   # S/B = e^{+b}... see below
    # downside: B = S e^{-b} => S/B = e^{+b}; formula P = N((-a+s^2/2)/s) + (S/B) N((-a-s^2/2)/s)
    dn = wlib.N((-b + s * s / 2) / s) + math.exp(b) * wlib.N((-b - s * s / 2) / s)
    return up, dn

recs = []   # (perp, t0, H, k, dir, pred, real, complete)
for tk in ("KXWTIFUTURE", "KXGOLDPERP", "KXSILVERPERP"):
    c = raw[tk]
    end = np.array([x[0] for x in c]); hi = np.array([x[2] for x in c]); lo = np.array([x[3] for x in c]); cl = np.array([x[4] for x in c])
    # non-stale closes for vol
    keep = np.ones(len(c), bool)
    for i in range(1, len(c)):
        if c[i][1] == c[i][2] == c[i][3] == c[i][4] == c[i - 1][4]:
            keep[i] = False
    t_v = end[keep]; p_v = cl[keep]
    r2 = np.diff(np.log(p_v)) ** 2; dt = np.diff(t_v).astype(float)
    cr2 = np.concatenate([[0], np.cumsum(r2)]); cdt = np.concatenate([[0], np.cumsum(dt)])
    first, last = end[0], end[-1]
    nst = 0
    for i in range(len(c)):
        t0 = end[i]
        if t0 - LB * 86400 < first - 1 or t0 > last:
            continue
        j = np.searchsorted(t_v, t0, side="right"); i0 = np.searchsorted(t_v, t0 - LB * 86400, side="left")
        if j - i0 < 100:
            continue
        # returns between points i0..j-1
        vol = math.sqrt((cr2[j - 1] - cr2[i0]) / (cdt[j - 1] - cdt[i0]) * wlib.YEAR_S)
        S0 = cl[i]
        for H in HS:
            if t0 + H * 3600 > last:
                continue
            m = (end > t0) & (end <= t0 + H * 3600)
            if not m.any():
                continue
            ncand = int(m.sum()); complete = ncand >= 0.9 * H
            mx = hi[m].max(); mn = lo[m].min()
            s = vol * math.sqrt(H / YEARH)
            for k in KS:
                pu, pd = pred(k, s)
                b = k * s
                recs.append((tk, int(t0), H, k, "up", pu, 1.0 if mx >= S0 * math.exp(b) else 0.0, complete, vol))
                recs.append((tk, int(t0), H, k, "dn", pd, 1.0 if mn <= S0 * math.exp(-b) else 0.0, complete, vol))
print("records", len(recs), "lookback days", LB)
import csv
with open("calib_%s_records.csv" % TAG, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["perp", "t0", "H", "k", "dir", "pred", "real", "complete", "vol"]); w.writerows(recs)

def boot(sel, H, nb=4000):
    """sel: list of recs. moving block bootstrap over calendar blocks of H hours, jointly across perps."""
    t = np.array([r[1] for r in sel], float); d = np.array([r[6] - r[5] for r in sel])
    if len(sel) == 0:
        return None
    blk = ((t - t.min()) // (H * 3600)).astype(int); nbk = blk.max() + 1
    s = np.bincount(blk, weights=d, minlength=nbk); n = np.bincount(blk, minlength=nbk).astype(float)
    ok = n > 0
    s, n = s[ok], n[ok]
    idx = rng.integers(0, len(s), size=(nb, len(s)))
    bm = s[idx].sum(1) / n[idx].sum(1)
    return d.mean(), bm.std(), len(s)

hdr = "%-12s %4s %4s %6s %8s %8s %8s %8s %8s %6s %6s %6s"
print(hdr % ("perp", "H", "k", "n", "pred", "real", "bias", "SE_bboot", "SE_binom", "z", "blocks", "neff"))
print("SE_bboot shown only if >=8 calendar blocks; SE_binom = sqrt(p(1-p)/neff), neff = non-overlapping H-windows summed over the perps (treats the perps as independent: optimistic); z uses max of the two")
res = []
def report(label, sel_fn, pool):
    for H in HS:
        for k in KS:
            sel = [r for r in recs if r[2] == H and r[3] == k and sel_fn(r)]
            if not sel:
                continue
            bs = boot(sel, H)
            p = np.mean([r[5] for r in sel]); q = np.mean([r[6] for r in sel])
            # effective independent samples: non-overlapping H windows per perp (x2 dirs correlated, not counted)
            span = {}
            for tk in {r[0] for r in sel}:
                tt = [r[1] for r in sel if r[0] == tk]
                span[tk] = (max(tt) - min(tt)) / 3600.0
            neff = sum(math.floor(v / H) + 1 for v in span.values())
            se_b = bs[1] if bs[2] >= 8 else float("nan")
            se_n = math.sqrt(max(p * (1 - p), 1e-9) / neff)
            se = max(se_n, se_b) if se_b == se_b else se_n
            row = (label, H, k, len(sel), p, q, q - p, se_b, se_n, (q - p) / se, bs[2], neff)
            res.append(row)
            print("%-12s %4d %4.1f %6d %8.4f %8.4f %+8.4f %8.4f %8.4f %6.2f %6d %6d" % row)
for tk in ("KXWTIFUTURE", "KXGOLDPERP", "KXSILVERPERP"):
    report(tk[2:6], lambda r, tk=tk: r[0] == tk, False)
report("POOLED", lambda r: True, True)
report("POOLED_cmpl", lambda r: r[7], True)
# grand pooled across k and H
sel = recs
for H in HS:
    s_ = [r for r in recs if r[2] == H]
    bs = boot(s_, H)
    neff = sum(math.floor((max(r[1] for r in s_ if r[0] == tk) - min(r[1] for r in s_ if r[0] == tk)) / 3600.0 / H) + 1 for tk in {r[0] for r in s_})
    p = np.mean([r[5] for r in s_]); q = np.mean([r[6] for r in s_])
    print("ALL k, H=%d: n %d neff %d pred %.4f real %.4f bias %+.4f SE_bboot %s SE_binom %.4f" % (H, len(s_), neff, p, q, q - p, ("%.4f" % bs[1]) if bs[2] >= 8 else "n/a(%d blocks)" % bs[2], math.sqrt(p * (1 - p) / neff)))
json.dump([list(map(lambda x: x if not isinstance(x, (np.floating,)) else float(x), r)) for r in res], open("calib_%s_table.json" % TAG, "w"))
