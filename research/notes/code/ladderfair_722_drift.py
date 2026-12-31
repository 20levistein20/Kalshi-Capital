"""LADDERFAIR-722 step 6 (POST-HOC, model-free): after the first quote that follows the perp move, do the ladder's own mids keep moving the same way?

For each primary episode (step 2 triggers, prints clock) and each tick j = 1..5 after the trigger tick k, the average over the rungs that are two-sided at both frames
and have base mid in 15-85% of  sign(move) * (mid_{k+j} - mid_k), in cents.  No fair value, no fitted curve: only the ladder against itself.  A ladder that lags the perp
keeps drifting in the direction of the move after frame k; the placebo (the same ladder pairs with the perp signal taken 30 minutes earlier or later) shows what drift an
unrelated 'move' leaves (selection and mean reversion of quote noise).  Also, the same drift when the trigger is the smooth-fit trigger of step 5.

    python3 -I research/notes/code/ladderfair_722_drift.py
"""
import collections
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402
import ladderfair_722_score as S  # noqa: E402


def drift(eps, cache, j):
    out = []
    for e in eps:
        E, k = e["E"], e["k"]
        i = S.chain(E, k, j)
        if i is None:
            continue
        cv, cb = cache.curve(E, k - 1)
        m0 = S.mids_raw(E["frames"][k][2])
        m1 = S.mids_raw(E["frames"][i][2])
        sg = 1.0 if e["d"] > 0 else -1.0
        v = [m1[K] - m0[K] for K, p in zip(*cv) if 0.15 <= p <= 0.85 and K in m0 and K in m1]
        if v:
            out.append((e["series"], L.day_of(e["E"]["settle"]), sg * sum(v) / len(v)))
    return out


def line(tag, rows):
    if not rows:
        return f"{tag}: none"
    xs = [r[2] for r in rows]
    m = sum(xs) / len(xs)
    se = statistics.stdev(xs) / len(xs) ** 0.5 if len(xs) > 1 else float("nan")
    by = collections.defaultdict(list)
    for r in rows:
        by[r[1]].append(r[2])
    return f"{tag}: {m*100:+5.2f}c (se {se*100:.2f}, n {len(xs)})  per day " + " ".join(f"{d[5:]}:{sum(v)/len(v)*100:+.1f}" for d, v in sorted(by.items()))


if __name__ == "__main__":
    ev, perps, cs = L.load(L.SIX)
    cache = S.Cache()
    six = set(L.SIX)
    cells = {"PRIMARY (X>=6c, prints)": S.find_triggers(ev, perps, cs, six, 0.06, "prints", 2400.0, 0.0, cache),
             "placebo signal -1800 s": S.find_triggers(ev, perps, cs, six, 0.06, "prints", 2400.0, -1800.0, cache),
             "placebo signal +1800 s": S.find_triggers(ev, perps, cs, six, 0.06, "prints", 2400.0, 1800.0, cache)}
    for name, eps in cells.items():
        print(f"\n== {name}: {len(eps)} episodes")
        for j in range(1, 6):
            print("  " + line(f"j={j} all", drift(eps, cache, j)))
        for ser in L.SIX:
            sub = [e for e in eps if e["series"] == ser]
            print("   " + line(f"{ser:10s} j=1", drift(sub, cache, 1)) + " | " + line("j=2", drift(sub, cache, 2)).split("per day")[0])
