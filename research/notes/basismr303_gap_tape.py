"""BASISMR-303 measurement 1: the perp's own mid-minus-ref gap, per perp (read-only; python3 -I).
Input: research/notes/basismr303_tape_merged.json.gz (built by basismr303_merge_tape.py from the data branch history)
       data/meta/perp_bars.json (open flag per 30-min bar).  Tape row = [ts, bid, ask, last, ref].
gap = (mid-ref)/ref in bps, mid=(bid+ask)/2.  Valid row: bar open flag 1 AND spread <= max(4*median spread, 15 bps).
No look-ahead: 'dev' = gap minus the mean of the previous 3 h of valid rows (rows strictly before t)."""
import json, gzip, math, datetime as dt, random, statistics as st
import numpy as np
random.seed(303); np.random.seed(303)
T = json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz"))
B = json.load(open("data/meta/perp_bars.json"))
FEE = 12.0  # bps per fill, paper broker taker
def iso(ts): return dt.datetime.fromtimestamp(ts, dt.UTC).strftime("%m-%d %H:%M")
res = {}
print("window", iso(T["KXGOLDPERP"][0][0]), "->", iso(T["KXGOLDPERP"][-1][0]))
for k in sorted(T):
    rows = np.array(T[k], float)
    ts, bid, ask, last, ref = rows.T
    mid = (bid + ask) / 2
    spr = (ask - bid) / ref * 1e4
    bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
    idx = np.searchsorted(bts, ts, side="right") - 1
    opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
    ok0 = opn & (spr < 60)
    med = np.median(spr[ok0]) if ok0.any() else 10
    ok = opn & (spr <= max(4 * med, 15))
    gap = (mid - ref) / ref * 1e4
    n_all, n_ok = len(ts), int(ok.sum())
    # trailing 3h mean of valid rows strictly before t
    dev = np.full(len(ts), np.nan)
    vi = np.where(ok)[0]
    j0 = 0
    for jj, i in enumerate(vi):
        while ts[vi[j0]] < ts[i] - 3 * 3600: j0 += 1
        if jj - j0 >= 30: dev[i] = gap[i] - gap[vi[j0:jj]].mean()
    g = gap[ok]
    # contiguous 2-min steps (<=3.5 min apart, both valid)
    pairs = [(i, i + 1) for i in range(len(ts) - 1) if ok[i] and ok[i + 1] and ts[i + 1] - ts[i] <= 210]
    a = np.array([gap[i] for i, _ in pairs]); b = np.array([gap[j] for _, j in pairs])
    def ar1(x, y):
        x = x - x.mean(); y = y - y.mean(); return float((x * y).sum() / (x * x).sum())
    phi = ar1(a, b)
    # block bootstrap (2h blocks) of the AR1 phi on the within-sample demeaned gap
    blocks = {}
    for (i, j) in pairs: blocks.setdefault(int(ts[i] // 7200), []).append((i, j))
    keys = list(blocks)
    bs = []
    for _ in range(400):
        sel = [p for kk in random.choices(keys, k=len(keys)) for p in blocks[kk]]
        x = np.array([gap[i] for i, _ in sel]); y = np.array([gap[j] for _, j in sel]); bs.append(ar1(x, y))
    def hl(p): return (math.log(2) / -math.log(p) * 2.0) if 0 < p < 1 else float("inf")
    lo, hi = np.percentile(bs, [2.5, 97.5])
    # dev-based AR1 (demeaned by trailing mean => removes the slow level)
    dv = [(i, j) for i, j in pairs if not (np.isnan(dev[i]) or np.isnan(dev[j]))]
    x = np.array([dev[i] for i, _ in dv]); y = np.array([dev[j] for _, j in dv])
    phid = float((x * y).sum() / (x * x).sum()) if len(x) > 10 else float("nan")
    # lead-lag: forward h-minute change of mid and of ref on dev (non-overlapping sampling every h)
    out_h = {}
    for h in (10, 30, 60):
        xs, ym, yr = [], [], []
        last_t = -1e18
        for i in vi:
            if np.isnan(dev[i]) or ts[i] - last_t < h * 60: continue
            j = np.searchsorted(ts, ts[i] + h * 60)
            if j >= len(ts) or not ok[j] or abs(ts[j] - ts[i] - h * 60) > 150: continue
            xs.append(dev[i]); ym.append((mid[j] - mid[i]) / ref[i] * 1e4); yr.append((ref[j] - ref[i]) / ref[i] * 1e4); last_t = ts[i]
        xs, ym, yr = map(np.array, (xs, ym, yr))
        if len(xs) > 8:
            bm = float(np.polyfit(xs, ym, 1)[0]); br = float(np.polyfit(xs, yr, 1)[0])
            out_h[h] = (len(xs), round(bm, 3), round(br, 3), round(float(np.std(ym)), 1))
    # size vs cost: share of valid rows with |dev| >= thresholds; episodes (first crossings, 60 min apart)
    ad = np.abs(dev[~np.isnan(dev)])
    thr = {}
    for th in (12, 24, 36, 48):
        m = np.abs(dev) >= th
        eps = 0; last_e = -1e18
        for i in np.where(m & ok)[0]:
            if ts[i] - last_e > 3600: eps += 1
            last_e = ts[i]
        thr[th] = (round(float((ad >= th).mean()) * 100, 2), eps)
    hrs = (ts[ok][-1] - ts[ok][0]) / 3600
    res[k] = dict(n_all=n_all, n_ok=n_ok)
    print(f"\n{k}: rows {n_all}, valid {n_ok} ({n_ok*2/60:.1f} h at 2 min), median spread {np.median(spr[ok]):.1f} bps")
    print(f"  gap bps: mean {g.mean():.1f} sd {g.std():.1f} p5 {np.percentile(g,5):.1f} p95 {np.percentile(g,95):.1f}; mean|gap| {np.abs(g).mean():.1f}")
    print(f"  dev (gap - trailing 3h mean) sd {np.nanstd(dev):.1f} bps, p99|dev| {np.percentile(ad,99):.1f}, max|dev| {ad.max():.1f}")
    print(f"  AR1 per 2 min on gap: {phi:.4f} -> half-life {hl(phi):.0f} min (block-bootstrap 95% phi [{lo:.4f},{hi:.4f}] -> HL [{hl(lo):.0f},{hl(hi):.0f}] min); on dev: phi {phid:.4f} -> HL {hl(phid):.0f} min")
    print("  fwd regression (n, beta_mid, beta_ref, sd of fwd mid chg bps) on dev; beta_mid<0 = mid reverts, beta_ref>0 = ref moves to mid:", out_h)
    print("  share of rows with |dev|>=th % , episodes(60-min separated):", thr, " cost round trip = 2x12 + full spread =", round(2*FEE + np.median(spr[ok]), 1), "bps")
