"""Per frame, per underlying, per expiry group of terminal rungs: fit (sigma, forward offset f=ln(F/S)) to rung mids with
P(S_T>K)=N((ln(F/K)-s^2/2)/s). Rungs: strike within +-8% of the perp level, two-sided quote, spread<=0.08, mid in [0.03,0.97],
expiry >2h away; group needs >=3 rungs. Also the F=S fit (sigma only). Writes ladder.csv."""
import csv, sys, math, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import numpy as np
import wlib

OUT = sys.argv[1] if len(sys.argv) > 1 else "ladder.csv"
fr = wlib.frames()
cs = {tk: fr[-1]["perps"]["P:" + tk]["cs"] for tk in wlib.PERP.values()}

def strike(mid):
    s = mid.split("-")[-1]
    try: return float(s.lstrip("T"))
    except ValueError: return None

def fit(S, rungs, T):
    K = np.array([r[0] for r in rungs]); P = np.array([r[1] for r in rungs])
    best = None
    for f in np.linspace(-0.03, 0.03, 61):
        for sg in np.exp(np.linspace(math.log(0.05), math.log(1.5), 80)):
            s = sg * math.sqrt(T)
            pred = np.array([wlib.N((math.log(S * math.exp(f) / k) - s * s / 2) / s) for k in K])
            e = float(np.sqrt(np.mean((pred - P) ** 2)))
            if best is None or e < best[0]:
                best = (e, sg, f)
    bestf0 = None
    for sg in np.exp(np.linspace(math.log(0.05), math.log(1.5), 400)):
        s = sg * math.sqrt(T)
        pred = np.array([wlib.N((math.log(S / k) - s * s / 2) / s) for k in K])
        e = float(np.sqrt(np.mean((pred - P) ** 2)))
        if bestf0 is None or e < bestf0[0]:
            bestf0 = (e, sg)
    return best, bestf0

out = []
for fi, d in enumerate(fr):
    ts = d["ts"]
    for tk in wlib.PERP.values():
        pq = d["perps"].get("P:" + tk) or {}
        if not pq.get("ref"):
            continue
        S = pq["ref"] / pq["cs"]
        groups = collections.defaultdict(list)
        for m in d["markets"]:
            if m["series"] in wlib.LADDER[tk] and m.get("close") and m["close"] > ts + 7200:
                K = strike(m["id"]); yb, ya = m.get("yb"), m.get("ya")
                if K is None or yb is None or ya is None or ya - yb > 0.08:
                    continue
                mid = 0.5 * (yb + ya)
                if 0.03 <= mid <= 0.97 and abs(math.log(K / S)) <= 0.08:
                    groups[(m["series"], m["close"])].append((K, mid))
        for (ser, cl), rg in groups.items():
            if len(rg) < 3:
                continue
            T = (cl - ts) / wlib.YEAR_S
            (e, sg, f), (e0, sg0) = fit(S, rg, T)
            out.append({"fi": fi, "ts": int(ts), "perp": tk, "series": ser, "close": int(cl), "T": T, "S": S, "n": len(rg),
                        "sigma_free": sg, "f_off": f, "rms_free": e, "sigma_f0": sg0, "rms_f0": e0, "perp_open": pq.get("open")})
with open(OUT, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
print("ladder fits", len(out))
