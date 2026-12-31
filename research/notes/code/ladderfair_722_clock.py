"""LADDERFAIR-722 step 4 (POST-HOC, descriptive; uses perp prints AFTER the frame time on purpose, so it is NOT a signal): at which perp
time does the ladder of frame k sit?

For the PRIMARY episodes of step 2 (X >= 6c, prints clock), the stale gap of frame k (j = 0) is recomputed with the perp read at T_k + delta instead of T_k
(delta in -30..+60 s).  stale(delta) is the cents the frame-k rung mids are short of the base curve moved by the perp as of T_k + delta.  Where it crosses zero is
the perp time the quotes of frame k already contain: if it is at delta ~ +5..+12 s the ladder is simply the same tick's later fetch (the scan finishes 12 s after
the tick starts), if it is much later the ladder is ahead of the public perp prints.  Also the beta of the ladder centre on the perp move for LARGE moves only
(|move| >= 5 bp) against all moves, to show how much of the partial beta of ladderfair_722_beta.py is a noisy small-move signal.

    python3 -I research/notes/code/ladderfair_722_clock.py
"""
import collections
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402
import ladderfair_722_score as S  # noqa: E402


def stale_at(ep, delta, cache):
    E, k = ep["E"], ep["k"]
    cv, cb = cache.curve(E, k - 1)
    t_ref, tk = E["frames"][k - 1][0], E["frames"][k][0]
    sig, c = ep["sig"], ep["c"]
    s0, sd = sig(t_ref), sig(tk + delta)
    if s0 is None or sd is None:
        return None
    sgn = 1.0 if ep["d"] > 0 else -1.0
    w = math.sqrt(max(S.settle_left(E, tk), 60) / max(S.settle_left(E, t_ref), 60))
    now = S.mids_raw(E["frames"][k][2])
    ks, ps = cv
    st, n = 0.0, 0
    for K, p in zip(ks, ps):
        if not 0.15 <= p <= 0.85 or K not in now:
            continue
        q = S.p_trans(cv, cb, (sd - s0) / c, w, K)
        if q is None:
            continue
        st += q - now[K]
        n += 1
    return sgn * st / n if n else None


if __name__ == "__main__":
    ev, perps, cs = L.load(L.SIX)
    cache = S.Cache()
    eps = S.find_triggers(ev, perps, cs, set(L.SIX), 0.06, "prints", 2400.0, 0.0, cache)
    print(f"primary episodes {len(eps)}; stale (cents) of the frame-k mids against the base curve moved by the perp read at T_k + delta")
    deltas = (-30, -12, 0, 6, 12, 20, 30, 60)
    print("            " + " ".join(f"{d:>+6d}s" for d in deltas))
    for s in ["ALL"] + L.SIX:
        row = []
        for d in deltas:
            v = [stale_at(e, d, cache) for e in eps if s == "ALL" or e["series"] == s]
            v = [x for x in v if x is not None]
            row.append(f"{sum(v)/len(v)*100:+6.2f}c" if v else "    n/a")
        n = len([e for e in eps if s == "ALL" or e["series"] == s])
        print(f"{s:10s}  " + " ".join(row) + f"   (episodes {n})")
    # beta for large moves only
    print("\nbeta of the ladder centre (j=0) on the perp move, all pairs vs |move| >= 5 bp (through the origin, no bootstrap: description)")
    for s in L.SIX:
        P = perps[L.SER[s]]
        c = cs[L.SER[s]]
        allp, big = [], []
        for (ss, e), E in ev.items():
            if ss != s:
                continue
            fr = E["frames"]
            for k in range(1, len(fr)):
                t0, t1 = fr[k - 1][0], fr[k][0]
                if not S.GAP[0] <= t1 - t0 <= S.GAP[1] or t0 < S.T0_PRINTS or t1 > E["settle"] - 2400:
                    continue
                c0, b0 = cache.curve(E, k - 1)
                c1, b1 = cache.curve(E, k)
                if c0 is None or b0 is None or c1 is None or b1 is None:
                    continue
                a, b = P.S(t0), P.S(t1)
                if a is None or b is None:
                    continue
                d = (b - a) / c
                rec = (b1 - b0, d)
                allp.append(rec)
                if abs(b / a - 1) * 1e4 >= 5.0:
                    big.append(rec)
        def beta(rows):
            sx = sum(r[1] * r[1] for r in rows)
            return sum(r[0] * r[1] for r in rows) / sx if sx else float("nan")
        print(f"{s:10s} all pairs {len(allp):4d} beta {beta(allp):+.2f} | |move|>=5bp {len(big):3d} beta {beta(big):+.2f}")
