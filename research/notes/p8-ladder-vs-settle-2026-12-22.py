#!/usr/bin/env python3
"""P8: how close did the 12-21 daily ladders centre on the settled bracket, and how well did they price every rung? (2026-12-22)
READ-ONLY. Run: python3 -I research/notes/p8-ladder-vs-settle-2026-12-22.py   (no network, no writes)
Inputs: data/snaps/2026-12-21/*.json.gz (recorded frames), research/notes/p8-settled-rungs-2026-12-22/settled_*.json
(every rung's `result`, copied from public get_market; 11 boundary rungs re-fetched earlier and matching).
USES OUTCOMES, after the fact: a measurement of the ladder, never a trading rule. Frame cutoffs are fixed below
BEFORE any outcome is joined (T_CUT minutes before the source time) and printed, no variants.
"""
import glob, gzip, json, math, os, datetime as dt
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SD = os.path.join(R, "research/notes/p8-settled-rungs-2026-12-22")
SER = [("brent", "settled_brent_copper.json", "KXBRENTD", "KXBRENTFUTURE", "22:00:00"),
       ("copper", "settled_brent_copper.json", "KXCOPPERD", "KXCOPPERPERP", "22:00:00"),
       ("gold", "settled_gold.json", "KXGOLDD", "KXGOLDPERP", "22:00:00"),
       ("silver", "settled_silver.json", "KXSILVERD", "KXSILVERPERP", "22:00:00"),
       ("natgas", "settled_natgas.json", "KXNATGASD", "KXHHGASFUTURE", "22:00:00"),
       ("wti", "settled_wti.json", "KXWTI", "KXWTIFUTURE", "19:30:42")]
CUTS_MIN = (180, 60, 15)          # fixed in advance: newest frame at or before source time - cut that has >= 4 qualifying rungs (the printed lead is the true lead)
MAXSP, MIDLO, MIDHI = 0.10, 0.02, 0.98
def tsd(hms): return dt.datetime.strptime("2026-12-21 " + hms, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
FR = [json.load(gzip.open(p)) for p in sorted(glob.glob(os.path.join(R, "data/snaps/2026-12-2[01]/*.json.gz")))]
FR = [f for f in FR if f.get("ok", True)]
def fit(rungs):
    K = np.array([r[0] for r in rungs]); y = np.array([r[1] for r in rungs]); span = max(K.max() - K.min(), 1e-9)
    k0 = .5 * (K.max() + K.min()); ci = None
    for a in range(len(K) - 1):
        if (y[a] - .5) * (y[a + 1] - .5) <= 0 and y[a] != y[a + 1]:
            ci = K[a] + (.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a]); break
    best = None
    for cc in ([ci] if ci is not None else []) + [k0, K.min(), K.max()]:
        for ww in (.15, .5, 1.5):
            try:
                r = least_squares(lambda p: norm.cdf((p[0] - K) / math.exp(p[1])) - y, [cc, math.log(ww * span)],
                                  bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.])
            except Exception: continue
            if best is None or r.cost < best.cost - 1e-15: best = r
    return float(best.x[0]), math.exp(best.x[1]), math.sqrt(2 * best.cost / len(K))
print("series | cut | frame | rungs fit | centre w rms(c) | bracket (L,U] | centre-vs-bracket | ladder P(settle in (L,U]) | perp ref/cs | centre-ref")
res = {}
for name, fn, pre, perp, hms in SER:
    rows = [r for r in json.load(open(os.path.join(SD, fn))) if r["ticker"].startswith(pre + "-")]
    out = {r["ticker"]: (r["result"] == "yes") for r in rows}
    y = sorted(r["strike"] for r in rows if r["result"] == "yes"); n = sorted(r["strike"] for r in rows if r["result"] == "no")
    L, U = max(y), min(n); T = tsd(hms)
    for cut in CUTS_MIN:
        cand = [f for f in FR if f["ts"] <= T - cut * 60]
        # newest frame before the cut that carries >=4 qualifying rungs of this event
        for f in reversed(cand):
            mk = [m for m in f["markets"] if m["id"][2:] in out and m.get("yb") is not None and m.get("ya") is not None
                  and m["yb"] > 0 and m["ya"] >= m["yb"] and m["ya"] - m["yb"] <= MAXSP + 1e-9 and MIDLO <= (m["yb"] + m["ya"]) / 2 <= MIDHI]
            if len(mk) >= 4: break
        else:
            print(f"{name} | {cut} | no frame"); continue
        rg = sorted((float(m["strike"]["floor"]), (m["yb"] + m["ya"]) / 2) for m in mk)
        c, w, rms = fit(rg)
        mid = {float(m["strike"]["floor"]): (m["yb"] + m["ya"]) / 2 for m in mk}
        # ladder-implied P(settle in (L,U]) = P(>L) - P(>U), from the model fit (rung mids may be absent at L or U)
        pin = norm.cdf((c - L) / w) - norm.cdf((c - U) / w)
        p = f["perps"]["P:" + perp]; ref = p["ref"] / p["cs"]
        pos = "INSIDE" if L < c <= U else ("BELOW by %.4f" % (L - c) if c <= L else "ABOVE by %.4f" % (c - U))
        print(f"{name:7s}| {cut:3d} | {dt.datetime.fromtimestamp(f['ts'], dt.timezone.utc):%m-%d %H:%MZ} (lead {(T-f['ts'])/60:.0f} min) | {len(rg)} | {c:.4f} {w:.4f} {rms*100:.1f}c | ({L:g}, {U:g}] | {pos} | {pin:.3f} | {ref:.4f} (open={p['open']}) | {c-ref:+.4f}")
        res[(name, cut)] = (f, mk, out, c, w)
print("\nRung-level calibration: every rung with a two-sided book (spread <= %.2f, mid in [%.2f,%.2f]) in the frame at each cut; outcome joined after" % (MAXSP, MIDLO, MIDHI))
print("series | cut | rungs | mean(mid) | YES rate | Brier(ladder) | Brier(0.5) | rungs with 0.05<=mid<=0.95: n, Brier")
tot = {c: [0, 0., 0., 0, 0.] for c in CUTS_MIN}
for (name, cut), (f, mk, out, c, w) in res.items():
    ms = np.array([(m["yb"] + m["ya"]) / 2 for m in mk]); ys = np.array([float(out[m["id"][2:]]) for m in mk])
    br = float(np.mean((ms - ys) ** 2)); band = (ms >= .05) & (ms <= .95)
    bb = float(np.mean((ms[band] - ys[band]) ** 2)) if band.any() else float("nan")
    print(f"{name:7s}| {cut:3d} | {len(ms):3d} | {ms.mean():.3f} | {ys.mean():.3f} | {br:.4f} | {np.mean((.5 - ys) ** 2):.4f} | {int(band.sum())}, {bb:.4f}")
    t = tot[cut]; t[0] += len(ms); t[1] += float(((ms - ys) ** 2).sum()); t[2] += float(((.5 - ys) ** 2).sum()); t[3] += int(band.sum()); t[4] += float(((ms[band] - ys[band]) ** 2).sum())
for cut, t in tot.items():
    print(f"ALL    | {cut:3d} | {t[0]:3d} | Brier ladder {t[1]/t[0]:.4f} vs 0.5 {t[2]/t[0]:.4f}; in-band n={t[3]} Brier {t[4]/max(t[3],1):.4f}")
print("\nIn-band rungs (0.05<=mid<=0.95) at the 60-min cut, with outcome (one line per rung):")
for (name, cut), (f, mk, out, c, w) in res.items():
    if cut != 60: continue
    for m in sorted(mk, key=lambda m: m["strike"]["floor"]):
        mid = (m["yb"] + m["ya"]) / 2
        if .05 <= mid <= .95: print(f"  {name:7s} K={float(m['strike']['floor']):<8g} bid {m['yb']:.2f} ask {m['ya']:.2f} mid {mid:.3f} -> {'YES' if out[m['id'][2:]] else 'NO '}  (fit {norm.cdf((c-float(m['strike']['floor']))/w):.3f})")

print("\nIn-band rungs pooled (60-min cut): n, mean mid, YES rate, and by event cluster (one subject-day per series, 6 clusters):")
allm = []; allo = []
for (name, cut), (f, mk, out, c, w) in res.items():
    if cut != 60: continue
    ms = [(m["yb"] + m["ya"]) / 2 for m in mk if .05 <= (m["yb"] + m["ya"]) / 2 <= .95]; ys = [float(out[m["id"][2:]]) for m in mk if .05 <= (m["yb"] + m["ya"]) / 2 <= .95]
    allm += ms; allo += ys
    print(f"  {name:7s} n={len(ms)} mean mid {np.mean(ms):.3f} YES rate {np.mean(ys):.3f} diff {np.mean(ys)-np.mean(ms):+.3f}")
print(f"  pooled n={len(allm)} mean mid {np.mean(allm):.3f} YES rate {np.mean(allo):.3f}; with 6 clusters this is a sign, not a test")
print("\nTickers used (union over cuts):")
used = sorted({m["id"][2:] for (nm, cut), (f, mk, out, c, w) in res.items() for m in mk})
print(len(used)); print(json.dumps(used))
