#!/usr/bin/env python3
"""OVERREACT-841 step 3: is the positive mean settle z (settle above the ladder centre 2h before close) the perp's own late move, or a ladder lag?
READ-ONLY. python3 -I research/notes/overreact_841_drift.py > research/notes/overreact_841_drift.out.txt
perp move = ref/cs at the last frame with ts<=T minus ref/cs at the lead-120 ladder frame, in ladder widths w; settle - c1 in widths = z*w (bracket midpoint).
"""
import glob, gzip, json, os, numpy as np, collections
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E = json.load(open(os.path.join(R, "research/notes/overreact_841_events.json")))
FR = [json.load(gzip.open(p)) for p in sorted(glob.glob(os.path.join(R, "data/snaps/*/*.json.gz")))]
FR = [f for f in FR if f.get("ok", True)]
PERP = {"KXBRENTD": "KXBRENTFUTURE", "KXCOPPERD": "KXCOPPERPERP", "KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXNATGASD": "KXHHGASFUTURE", "KXWTI": "KXWTIFUTURE"}
def ref(f, s):
    p = f["perps"].get("P:" + PERP[s]); return p["ref"] / p["cs"] if p else None
rows = []
print("event | frame1 lead | last frame lead | perp ref move (frame1 -> last frame<=T) in w | settle - c1 in w (bracket mid) | ladder c1 - perp ref at frame1 in w")
for k, e in E.items():
    f1 = e["fits"]["120"]; T = e["T"]; s = e["series"]
    fa = [f for f in FR if abs(f["ts"] - f1["ts"]) < 1][0]
    fl = [f for f in FR if f["ts"] <= T][-1]
    r1, r2 = ref(fa, s), ref(fl, s)
    z = ((e["lo"] + e["hi"]) / 2 - f1["c"]) / f1["w"]
    pm = (r2 - r1) / f1["w"]; basis = (f1["c"] - r1) / f1["w"]
    rows.append((e["day"], s, pm, z, basis))
    print(f"{k:14s} | {(T-f1['ts'])/60:4.0f} | {(T-fl['ts'])/60:4.0f} | {pm:+.2f} | {z:+.2f} | {basis:+.2f}")
A = np.array([[r[2], r[3], r[4]] for r in rows])
print("\nmean perp move %.2f w, mean settle-c1 %.2f w, mean (c1 - ref) %.2f w" % tuple(A.mean(0)))
print("corr(perp move, settle - c1) = %.2f ; corr(c1-ref, settle-c1) = %.2f" % (np.corrcoef(A[:, 0], A[:, 1])[0, 1], np.corrcoef(A[:, 2], A[:, 1])[0, 1]))
by = collections.defaultdict(list)
for r in rows: by[r[0]].append(r)
for d, v in sorted(by.items()):
    print("day", d, "mean perp move %.2f  mean z %.2f  n %d  positive-z events %d" % (np.mean([x[2] for x in v]), np.mean([x[3] for x in v]), len(v), sum(x[3] > 0 for x in v)))
# z minus perp move: residual drift not explained by the perp's own late move
res = A[:, 1] - A[:, 0]
print("settle-c1 minus perp move (what the perp did NOT deliver): mean %.2f w, sd %.2f, n %d, se %.2f" % (res.mean(), res.std(ddof=1), len(res), res.std(ddof=1) / len(res) ** .5))
# day-cluster t on z (3 clusters)
dm = np.array([np.mean([x[3] for x in v]) for v in by.values()])
print("day-cluster means of z:", np.round(dm, 2), " t (df=2) = %.2f" % (dm.mean() / (dm.std(ddof=1) / len(dm) ** .5)))
zs = A[:, 1]
print("event-level t on z (ignores day clustering): %.2f ; 14/18? positive z events: %d of %d" % (zs.mean() / (zs.std(ddof=1) / len(zs) ** .5), (zs > 0).sum(), len(zs)))
