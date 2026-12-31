"""LADDERFAIR-722 step 1 (run BEFORE any response of the ladder is scored): how often does the PERP-IMPLIED translation of the
base ladder move some rung's fair by >= X cents between two consecutive ~2-minute frames?  Uses only the base frame (k-1) and the
perp prints up to T_k, never the quotes of frame k or later.  Prints counts by underlying and by close day.

    python3 -I research/notes/code/ladderfair_722_triggers.py
"""
import collections
import statistics
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402

GAP = (90.0, 150.0)
MIN_LEFT = 900.0


def translate_gap(base, dS):
    """max_r |P_base(K_r - dS) - mid_r| over base rungs with mid in [0.05, 0.95]; also the rung (K, signed gap)."""
    ks, ps = base
    best = (0.0, None, 0.0)
    for K, p in zip(ks, ps):
        if not 0.05 <= p <= 0.95:
            continue
        q = L.interp(ks, ps, K - dS)
        if q is None:
            continue
        if abs(q - p) > best[0]:
            best = (abs(q - p), K, q - p)
    return best


def trigger_rows(ev, perps, cs, sigclock="prints"):
    out = []
    for (s, e), E in ev.items():
        if s not in L.SIX:
            continue
        tkr = L.SER[s]
        P = perps.get(tkr)
        if P is None:
            continue
        c = cs[tkr]
        fr = E["frames"]
        for i in range(1, len(fr)):
            t0, t1 = fr[i - 1][0], fr[i][0]
            if not GAP[0] <= t1 - t0 <= GAP[1] or t1 > E["settle"] - MIN_LEFT:
                continue
            if t0 < 1798362824 + 60:
                continue
            sig = P.S if sigclock == "prints" else P.S_ref
            a, b = sig(t0), sig(t1)
            if a is None or b is None:
                continue
            dS = (b - a) / c
            base = L.curve(fr[i - 1][2])
            if base is None:
                continue
            g, K, sg = translate_gap(base, dS)
            out.append({"series": s, "event": e, "k": i, "t0": t0, "t1": t1, "dS": dS, "bps": (b / a - 1) * 1e4, "X": g, "K": K, "sg": sg})
    return out


if __name__ == "__main__":
    ev, perps, cs = L.load(L.SIX)
    for clock in ("prints", "ref"):
        rows = trigger_rows(ev, perps, cs, clock)
        print(f"== signal clock: {clock}   pairs of consecutive ~2-min frames scored: {len(rows)}")
        by = collections.defaultdict(list)
        for r in rows:
            by[r["series"]].append(r)
        for s in L.SIX:
            v = by.get(s, [])
            if not v:
                print(s, "none")
                continue
            ab = sorted(abs(r["bps"]) for r in v)
            q = lambda p: ab[int(p * (len(ab) - 1))]
            line = f"{s:10s} pairs {len(v):4d}  |2-min move| bp p50 {q(.5):5.1f} p90 {q(.9):5.1f} p99 {q(.99):5.1f}  max {ab[-1]:5.1f}"
            for X in (0.04, 0.06, 0.08, 0.10):
                n = sum(1 for r in v if r["X"] >= X)
                days = len({L.day_of(r["t1"]) for r in v if r["X"] >= X})
                # episodes: first trigger, then 10 minutes of silence
                eps, last = 0, -1e9
                for r in sorted((r for r in v if r["X"] >= X), key=lambda r: r["t1"]):
                    if r["t1"] - last > 600:
                        eps += 1
                    last = r["t1"] if r["t1"] - last > 600 else last
                line += f" | X>={X:.2f}: {n:3d} trig {eps:3d} ep {days}d"
            print(line)
        for X in (0.04, 0.06, 0.08, 0.10):
            sel = [r for r in rows if r["X"] >= X]
            days = collections.Counter(L.day_of(r["t1"]) for r in sel)
            print(f"  X>={X:.2f} all six: {len(sel)} triggers; by day {dict(days)}")
