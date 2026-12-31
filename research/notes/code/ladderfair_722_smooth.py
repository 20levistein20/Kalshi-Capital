"""LADDERFAIR-722 step 5 (POST-HOC diagnostic, not part of the pre-registered cells): is the stale gap of the raw-node translation (step 2) a lag, or the noise of the
base curve's own nodes?  The base ladder is replaced by a two-parameter normal fit, P(YES above K) = 1 - Phi((K - mu)/sigma), least squares on the usable base mids
(two-sided, spread <= 6c, mid 3-97c), and the translation is analytic: mu' = mu + d, sigma' = sigma * w.  Triggers are redefined on the SMOOTH fair (max over base rungs
with base mid 5-95c of |fair' - base fitted P| >= 6c, so a noisy node cannot create one); episodes as before (10 minutes of silence).  The stale gap at j = 0, 1, 2
is the cents the frame-(k+j) rung mids are short of the smooth fair, signed with the move, over rungs with fitted base P in 15-85c and two-sided at k+j.

    python3 -I research/notes/code/ladderfair_722_smooth.py
"""
import collections
import math
import pathlib
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402
import ladderfair_722_score as S  # noqa: E402


def fit(rows):
    ks, ps = [], []
    for K in sorted(rows):
        yb, ya = rows[K][0], rows[K][1]
        if yb is None or ya is None or ya <= 0 or ya < yb or ya - yb > 0.06 + 1e-9:
            continue
        m = (yb + ya) / 2.0
        if 0.03 <= m <= 0.97:
            ks.append(K); ps.append(m)
    if len(ks) < 4:
        return None
    ks, ps = np.array(ks), np.array(ps)
    # start: centre at the 0.5 crossing by interpolation, sigma from the 25-75 spread
    order = np.argsort(ks)
    ks, ps = ks[order], ps[order]
    mu0 = float(np.interp(0.5, ps[::-1], ks[::-1])) if ps.min() < 0.5 < ps.max() else float(np.mean(ks))
    sg0 = max(1e-9, float(np.ptp(ks)) / 4.0)
    r = least_squares(lambda x: (1 - norm.cdf((ks - x[0]) / abs(x[1]))) - ps, [mu0, sg0], method="lm")
    mu, sg = float(r.x[0]), abs(float(r.x[1]))
    rmse = float(np.sqrt(np.mean(r.fun ** 2)))
    return mu, sg, rmse, len(ks)


def fair(mu, sg, d, w, K):
    return 1 - norm.cdf((K - mu - d) / (sg * w))


if __name__ == "__main__":
    ev, perps, cs = L.load(L.SIX)
    eps = []
    fits = {}
    for (s, e), E in sorted(ev.items(), key=lambda kv: kv[1]["frames"][0][0]):
        P = perps.get(L.SER[s]); c = cs[L.SER[s]]
        fr = E["frames"]
        quiet = -1e18
        for k in range(1, len(fr)):
            t0, t1 = fr[k - 1][0], fr[k][0]
            if not S.GAP[0] <= t1 - t0 <= S.GAP[1] or t0 < S.T0_PRINTS or t1 > E["settle"] - 2400 or t1 < quiet:
                continue
            a, b = P.S(t0), P.S(t1)
            if a is None or b is None:
                continue
            key = (s, e, k - 1)
            if key not in fits:
                fits[key] = fit(fr[k - 1][2])
            ft = fits[key]
            if ft is None:
                continue
            mu, sg, rmse, n = ft
            d = (b - a) / c
            w = math.sqrt(max(S.settle_left(E, t1), 60) / max(S.settle_left(E, t0), 60))
            best = 0.0
            for K in fr[k - 1][2]:
                p0 = 1 - norm.cdf((K - mu) / sg)
                if 0.05 <= p0 <= 0.95:
                    best = max(best, abs(fair(mu, sg, d, w, K) - p0))
            if best >= 0.06:
                eps.append(dict(series=s, event=e, E=E, k=k, d=d, t0=t0, t1=t1, ft=ft, c=c, P=P, X=best))
                quiet = t1 + 600.0
    print(f"smooth-fit episodes: {len(eps)}; by series {dict(collections.Counter(x['series'] for x in eps))}; by day {dict(collections.Counter(L.day_of(x['E']['settle']) for x in eps))}")
    rm = sorted(x["ft"][2] for x in eps)
    print(f"base-fit rmse of the normal curve to the rung mids at the trigger: median {rm[len(rm)//2]*100:.2f}c, p90 {rm[int(.9*(len(rm)-1))]*100:.2f}c")
    for j in range(0, 4):
        row = collections.defaultdict(lambda: [0.0, 0.0, 0])
        for x in eps:
            E, k = x["E"], x["k"]
            i = S.chain(E, k, j)
            if i is None:
                continue
            tj = E["frames"][i][0]
            P, c = x["P"], x["c"]
            s0, sj = P.S(x["t0"]), P.S(tj)
            if s0 is None or sj is None:
                continue
            mu, sg, _, _ = x["ft"]
            wj = math.sqrt(max(S.settle_left(E, tj), 60) / max(S.settle_left(E, x["t0"]), 60))
            wk = math.sqrt(max(S.settle_left(E, x["t1"]), 60) / max(S.settle_left(E, x["t0"]), 60))
            sk = P.S(x["t1"])
            now = S.mids_raw(E["frames"][i][2])
            sgn = 1.0 if x["d"] > 0 else -1.0
            st, pre, n = 0.0, 0.0, 0
            for K in now:
                p0 = 1 - norm.cdf((K - mu) / sg)
                if not 0.15 <= p0 <= 0.85:
                    continue
                st += fair(mu, sg, (sj - s0) / c, wj, K) - now[K]
                pre += fair(mu, sg, (sk - s0) / c, wk, K) - p0
                n += 1
            if n:
                for key in (x["series"], "ALL"):
                    r = row[key]
                    r[0] += sgn * st / n; r[1] += sgn * pre / n; r[2] += 1
        print(f"j={j}: " + " | ".join(f"{k} {v[0]/v[2]*100:+5.1f}/{v[1]/v[2]*100:+5.1f}c (n {v[2]})" for k, v in sorted(row.items(), key=lambda kv: (kv[0] != 'ALL', kv[0]))))


    # ------------------------------------------------------------------ trade: one rung-side at k+1 on the SMOOTH fair, books a/b/c as in step 2
    outcomes = S.panel.outcomes(L.DATA)
    for jent in (1, 2):
        trs, why = [], collections.Counter()
        for x in eps:
            E, k = x["E"], x["k"]
            i = S.chain(E, k, jent)
            if i is None:
                why["noframe"] += 1; continue
            ti = E["frames"][i][0]
            P, c = x["P"], x["c"]
            s0, si = P.S(x["t0"]), P.S(ti)
            if s0 is None or si is None:
                why["nosig"] += 1; continue
            mu, sg, _, _ = x["ft"]
            w = math.sqrt(max(S.settle_left(E, ti), 60) / max(S.settle_left(E, x["t0"]), 60))
            best = None
            for K, v in E["frames"][i][2].items():
                yb, ya, ybs, yas = v[0], v[1], v[2], v[3]
                p0 = 1 - norm.cdf((K - mu) / sg)
                if not 0.10 <= p0 <= 0.90 or yb is None or ya is None or ya >= 1 or yb <= 0 or ya < yb:
                    continue
                q = fair(mu, sg, (si - s0) / c, w, K)
                for side in ("Y", "N"):
                    px, sz, pf = (ya, yas, q) if side == "Y" else (1 - yb, ybs, 1 - q)
                    if sz is None or sz < 1:
                        continue
                    qty = min(int(sz), S.QCAP)
                    fee = L.fee_pc(px, qty)
                    edge = pf - px - fee
                    if best is None or edge > best["edge"]:
                        best = dict(edge=edge, K=K, side=side, px=px, sz=sz, qty=qty, fee=fee, id=v[4], spread=ya - yb)
            if best is None or best["edge"] < S.MIN_EDGE:
                why["noedge"] += 1; continue
            res = outcomes.get(best["id"])
            a = None
            if res is not None and res[0] in (0.0, 1.0):
                a = (res[0] if best["side"] == "Y" else 1 - res[0]) - best["px"] - best["fee"]
            b = c_ = None
            ix = S.chain(E, i, S.EXIT_TICKS)
            if ix is not None:
                v = E["frames"][ix][2].get(best["K"])
                if v and v[0] is not None and v[1] is not None and v[1] >= v[0]:
                    yb, ya = v[0], v[1]
                    bid, mid = (yb, (yb + ya) / 2) if best["side"] == "Y" else (1 - ya, 1 - (yb + ya) / 2)
                    c_ = mid - best["px"] - best["fee"]
                    if bid > 0:
                        b = bid - best["px"] - best["fee"] - L.fee_pc(bid, best["qty"])
            trs.append((x, best, a, b, c_))
        print(f"\nSMOOTH-FAIR TRADE at k+{jent}: {len(trs)} trades of {len(eps)} episodes, skipped {dict(why)}")
        if trs:
            szs = sorted(t[1]["sz"] for t in trs)
            walls = sorted(t[1]["fee"] + t[1]["spread"] / 2 for t in trs)
            print(f"  displayed size median {szs[len(szs)//2]:.0f} p10 {szs[int(.1*(len(szs)-1))]:.0f}; cost wall to mid median {walls[len(walls)//2]*100:.2f}c; model edge mean {sum(t[1]['edge'] for t in trs)/len(trs)*100:+.2f}c")
        for name, idx in (("(a) held to result", 2), ("(b) bid +5 ticks, both fees", 3), ("(c) mid mark +5 ticks", 4)):
            v = [(L.day_of(t[0]["E"]["settle"]), t[idx]) for t in trs if t[idx] is not None]
            m, se, n = S.mean_se([y for _, y in v])
            byday = collections.defaultdict(list)
            for d, y in v:
                byday[d].append(y)
            dm, dt, nd, pos, dmap = S.day_stats(byday)
            print(f"  {name:30s} episodes {S.fmt(m, se, n)} | per day " + " ".join(f"{d[5:]}:{y*100:+.1f}" for d, y in sorted(dmap.items())))
        for ser in L.SIX:
            v = [t for t in trs if t[0]["series"] == ser]
            if v:
                print(f"    {ser:10s} n {len(v):2d}  a " + S.fmt(*S.mean_se([t[2] for t in v])) + "  c " + S.fmt(*S.mean_se([t[4] for t in v])))
