"""RATIOMR-607 step 3: is the best cell of the 55-pair x 4-threshold family (>= 10 independent clusters AND gross >= 1.5x the taker wall)
more than the random-walk null produces by chance?  Wild (Rademacher) bootstrap of each pair's own hourly ratio steps with ONE sign per
calendar hour shared by every pair (keeps cross-pair correlation, vol clustering and the gap pattern).  Same walk() as RATIOMR-605.
Statistics per world: (i) number of cells passing the gate, (ii) max over cells with k>=10 of gross/hurdle, (iii) max gross over cells with k>=10.
Then the detail of the observed passing cell(s).  B from env (default 300).  Run: python3 -I research/notes/ratiomr_607_familywise.py"""
import os, sys, itertools, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ratiomr_605_screen as R
import ratiomr_607_scenarios as S
B = int(os.environ.get("B", "300"))
ZS = S.ZS
pairs = list(itertools.combinations(R.T, 2))
data = {}
allts = set()
for a, b in pairs:
    ts, x = R.joint(a, b)
    data[(a, b)] = (ts, x, np.diff(x), S.costs(a, b))
    allts |= set(int(t) for t in ts)
allts = sorted(allts); idx = {t: i for i, t in enumerate(allts)}
rng = np.random.default_rng(607)

def cell_stats(ts, x, cost):
    out = {}
    for z in ZS:
        tr = R.walk(ts, x, z, cost)
        g = np.array([t[2] for t in tr]) if tr else np.array([])
        out[z] = (S.clusters(ts, tr) if tr else 0, len(tr), float(g.mean()) if len(g) else float("nan"))
    return out

obs = {}
for p, (ts, x, d, c) in data.items():
    obs[p] = cell_stats(ts, x, c["taker"])
SC = ["taker", "mk_real_cons", "mk_real_opt", "maker_both_m2"]
def summarise(res):
    out = []
    for sc in SC:
        npass = 0; mr = -1e9
        for p, st in res.items():
            h = 1.5 * data[p][3][sc]
            for z, (k, n, g) in st.items():
                if k >= 10 and np.isfinite(g):
                    mr = max(mr, g / h)
                    if g >= h: npass += 1
        out.append((npass, mr))
    ncell = sum(1 for p, st in res.items() for z, (k, n, g) in st.items() if k >= 10)
    return out, ncell
o, ocell = summarise(obs)
print("observed cells with k>=10:", ocell)
for sc, (npass, mr) in zip(SC, o):
    print("observed %-14s passing cells %d, max gross/hurdle among k>=10 cells %.2f" % (sc, npass, mr))
t0 = time.time()
nulls = []
for bi in range(B):
    sg = rng.choice([-1.0, 1.0], size=len(allts))
    res = {}
    for p, (ts, x, d, c) in data.items():
        s = sg[[idx[int(t)] for t in ts[1:]]]
        xs = np.concatenate([[x[0]], x[0] + np.cumsum(d * s)])
        res[p] = cell_stats(ts, xs, c["taker"])
    nulls.append(summarise(res))
print("B=%d null worlds; null mean # cells with k>=10: %.2f ; share of worlds with none: %.3f" % (B, np.mean([n[1] for n in nulls]), np.mean([n[1] == 0 for n in nulls])))
for i, sc in enumerate(SC):
    npass = np.array([n[0][i][0] for n in nulls]); mr = np.array([n[0][i][1] for n in nulls])
    print("%-14s null: mean passing cells %.2f ; P(>=1 passing cell) = %.3f ; observed passing %d -> P(null >= observed) = %.3f ; null max gross/hurdle 95th pct %.2f (obs %.2f)" % (
        sc, npass.mean(), (npass >= 1).mean(), o[i][0], (npass >= o[i][0]).mean(), np.percentile(np.where(mr < -1e8, 0, mr), 95), o[i][1]))
# detail of the observed passing cell(s) (taker scenario)
for (a, b), st in obs.items():
    for z, (k, n, g) in st.items():
        if k >= 10 and g >= 1.5 * data[(a, b)][3]["taker"]:
            ts, x, d, c = data[(a, b)]
            tr = R.walk(ts, x, z, c["taker"])
            print("\nOBSERVED TAKER-WALL PASS: %s/%s z_in %.1f  n %d k %d mean gross %.1f hurdle %.1f" % (R.S[a], R.S[b], z, n, k, g, 1.5 * c["taker"]))
            import datetime
            for t in tr:
                print("  entry %s  exit %s  gross %8.1f  net(taker) %8.1f  %s  hold %.0fh" % (datetime.datetime.fromtimestamp(ts[t[0]], datetime.UTC).strftime("%m-%d %H:%M"),
                      datetime.datetime.fromtimestamp(ts[t[1]], datetime.UTC).strftime("%m-%d %H:%M"), t[2], t[3], t[4], t[5]))
            gg = np.array([t[2] for t in tr])
            print("  median gross %.1f; wins %d/%d; trimmed mean w/o top trade %.1f; sd %.1f; t(n) %.2f" % (np.median(gg), (gg > 0).sum(), len(gg), (gg.sum() - gg.max()) / (len(gg) - 1), gg.std(ddof=1), gg.mean() / gg.std(ddof=1) * np.sqrt(len(gg))))
