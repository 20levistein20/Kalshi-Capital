"""RATIOMR-605 step 5: family-wise p of the AR(1) unit-root t over all 55 perp pairs on the CURRENT candles (30 d to 2026-12-24 00:00Z).
Null: wild bootstrap, one Rademacher sign per calendar hour shared by every pair (keeps leg cross-correlation), B draws; max-T = most negative t.
Also: fresh-data reading of the RATIOMR-603 falsifier (Al/Cu steps after 2026-12-22 00:00Z) and Pt/Pd split by the same date.
Run: B=2000 python3 -I research/notes/ratiomr_605_maxt.py"""
import os, itertools, importlib.util, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("scr", os.path.join(ROOT, "research/notes/ratiomr_605_screen.py"))
scr = importlib.util.module_from_spec(spec); spec.loader.exec_module(scr)
B = int(os.environ.get("B", "2000"))
rng = np.random.default_rng(6051)
pairs = list(itertools.combinations(scr.T, 2))
D = {}
for a, b in pairs:
    ts, x = scr.joint(a, b); D[(a, b)] = (ts, x)
base = min(v[0][0] for v in D.values()) // 3600; top = max(v[0][-1] for v in D.values()) // 3600
signs = rng.choice([-1.0, 1.0], size=(B, top - base + 2))
obs = {}; nul = {}
for k, (ts, x) in D.items():
    obs[k] = scr.ar1(x, ts)[1]
    m = np.diff(ts) == 3600; col = (ts[1:] // 3600 - base).astype(int); d = np.diff(x)
    v = np.empty(B)
    for i in range(B):
        xs = np.concatenate([[x[0]], x[0] + np.cumsum(d * signs[i, col])])
        v[i] = scr.ar1(xs, ts)[1]
    nul[k] = v
M = np.vstack([nul[k] for k in D]); mx = M.min(0)
print(f"B={B}; 55 pairs; 5% single-pair crit t about {np.percentile(M[:, :].ravel(), 5):.2f}; family 5% crit (max-T) {np.percentile(mx, 5):.2f}")
print("%-20s %6s %7s %9s %9s" % ("pair", "steps", "t", "p_single", "p_maxT"))
for k in sorted(D, key=lambda k: obs[k])[:10]:
    ts, x = D[k]
    print("%-20s %6d %7.2f %9.4f %9.4f" % (f"{scr.S[k[0]]}/{scr.S[k[1]]}", scr.ar1(x, ts)[4], obs[k], np.mean(nul[k] <= obs[k]), np.mean(mx <= obs[k])))
cut = int(dt.datetime(2026, 12, 22, 0, 0, tzinfo=dt.UTC).timestamp())
print("\nfresh-data split at 2026-12-22 00:00Z (steps = consecutive 1 h steps):")
for a, b in [("KXALUMINUMPERP", "KXCOPPERPERP"), ("KXPALLADIUMPERP", "KXPLATINUMPERP")]:
    ts, x = D[(a, b)] if (a, b) in D else D[(b, a)]
    for lab, m in [("<= 12-22 00:00", ts <= cut), ("> 12-22 00:00", ts > cut), ("all", ts > 0)]:
        r = scr.ar1(x[m], ts[m])
        print(f"  {scr.S[a]}/{scr.S[b]} {lab:15s} steps {r[4]:3d} b {r[0]:7.4f} t {r[1]:6.2f} hl {r[2]:6.1f} h sd_eq {r[3]:5.0f} bps")
