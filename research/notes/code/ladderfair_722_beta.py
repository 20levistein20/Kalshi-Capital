"""LADDERFAIR-722 step 3 (POST-HOC description after step 2 was frozen; no selection on size, all pairs): how much of a perp move is in the
ladder centre by tick j?

For every pair of consecutive frames (k-1, k) of one event with a two-sided base curve and a centre, d = S(T_k) - S(T_{k-1}) (prints, underlying units),
and the centre of the same event j ticks later, c_{k+j}, against the base centre c_{k-1}:  dc_j = c_{k+j} - c_{k-1}  =  beta_j * d + gamma_j * (S(T_{k+j}) - S(T_k)) + e.
beta_j is the share of the move at k in the centre j ticks on (through the origin); gamma_j the share of the LATER perp move (it should be near beta_0).
SE: moving-block bootstrap, blocks of 15 consecutive pairs (30 minutes) inside an event, 2000 resamples; the unit of independence is a block, not a pair.

    python3 -I research/notes/code/ladderfair_722_beta.py
"""
import collections
import math
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402
import ladderfair_722_score as S  # noqa: E402

random.seed(722)


def ols2(rows):
    """no-intercept OLS dc ~ b*x1 + g*x2 -> (b, g)"""
    s11 = sum(r[1] * r[1] for r in rows); s12 = sum(r[1] * r[2] for r in rows); s22 = sum(r[2] * r[2] for r in rows)
    y1 = sum(r[1] * r[0] for r in rows); y2 = sum(r[2] * r[0] for r in rows)
    det = s11 * s22 - s12 * s12
    if s22 == 0:
        return (y1 / s11 if s11 > 0 else None), 0.0
    if det <= 1e-18 * max(1.0, s11 * s22):
        return None, None
    return (y1 * s22 - y2 * s12) / det, (y2 * s11 - y1 * s12) / det


def ols1(rows):
    s = sum(r[1] * r[1] for r in rows)
    return sum(r[1] * r[0] for r in rows) / s if s > 0 else None


if __name__ == "__main__":
    ev, perps, cs = L.load(L.SIX)
    cache = S.Cache()
    data = collections.defaultdict(lambda: collections.defaultdict(list))     # series -> j -> list of (block, dc, d, later)
    for (s, e), E in ev.items():
        P = perps.get(L.SER[s]); c = cs[L.SER[s]]
        fr = E["frames"]
        for k in range(1, len(fr)):
            t0, t1 = fr[k - 1][0], fr[k][0]
            if not S.GAP[0] <= t1 - t0 <= S.GAP[1] or t0 < S.T0_PRINTS or t1 > E["settle"] - 2400:
                continue
            cv0, cb0 = cache.curve(E, k - 1)
            if cv0 is None or cb0 is None:
                continue
            a, b = P.S(t0), P.S(t1)
            if a is None or b is None:
                continue
            d = (b - a) / c
            for j in range(0, 4):
                i = S.chain(E, k, j)
                if i is None:
                    break
                cvj, cbj = cache.curve(E, i)
                if cvj is None or cbj is None:
                    continue
                sj = P.S(fr[i][0])
                if sj is None:
                    continue
                data[s][j].append(((e, k // 15), cbj - cb0, d, (sj - b) / c))
    print("beta_j = share of the perp move d (T_{k-1}..T_k) found in the ladder centre j ticks after k; gamma_j = share of the perp move AFTER T_k found there")
    print("(centre = 0.5 crossing of PAV'd rung mids; through the origin; block-bootstrap 90% interval, 30-minute blocks)")
    for s in L.SIX + ["ALL"]:
        for j in range(0, 4):
            rows = [r for ss in (L.SIX if s == "ALL" else [s]) for r in data[ss][j]]
            if len(rows) < 12:
                continue
            xy = [(r[1], r[2], r[3]) for r in rows]
            b, g = ols2(xy)
            blocks = collections.defaultdict(list)
            for r in rows:
                blocks[r[0]].append((r[1], r[2], r[3]))
            keys = list(blocks)
            bs = []
            for _ in range(1500):
                samp = []
                for _ in keys:
                    samp += blocks[random.choice(keys)]
                bb, gg = ols2(samp)
                if bb is not None:
                    bs.append(bb)
            bs.sort()
            lo, hi = bs[int(.05 * len(bs))], bs[int(.95 * len(bs))]
            tag = f"{s:10s}" if j == 0 else " " * 10
            print(f"{tag} j={j}: n {len(rows):4d} blocks {len(keys):3d}  beta {b:+.2f} [{lo:+.2f},{hi:+.2f}]  gamma {g:+.2f}")
