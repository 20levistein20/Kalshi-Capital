"""LADDERFAIR-722: two worked episodes (the largest trigger of GOLD and of NATGAS in the primary cell) printed rung by rung, so the numbers of the score
script can be checked by hand.   python3 -I research/notes/code/ladderfair_722_example.py"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ladderfair_722_lib as L  # noqa: E402
import ladderfair_722_score as S  # noqa: E402

ev, perps, cs = L.load(L.SIX)
cache = S.Cache()
eps = S.find_triggers(ev, perps, cs, set(L.SIX), 0.06, "prints", 2400.0, 0.0, cache)
for ser in ("KXGOLDD", "KXNATGASD"):
    e = max((x for x in eps if x["series"] == ser), key=lambda x: x["X"])
    E, k = e["E"], e["k"]
    P, c = perps[L.SER[ser]], e["c"]
    print(f"\n=== {ser} {e['event']}  trigger tick k at {L.hhmm(e['t1'])}Z (frame k-1 at {L.hhmm(e['t0'])}Z), settle {L.hhmm(E['settle'])}Z")
    s0, s1 = P.S(e["t0"]), P.S(e["t1"])
    print(f"perp print VWAP (20 s): at T_(k-1) {s0/c:.3f}   at T_k {s1/c:.3f}   move {e['d']:+.3f} ({(s1/s0-1)*1e4:+.1f} bp);  trigger X = {e['X']*100:.1f}c")
    cv, cb = cache.curve(E, k - 1)
    print(f"base centre (0.5 crossing) {cb:.3f}")
    for j in range(0, 4):
        i = S.chain(E, k, j)
        if i is None:
            print(f"j={j}: no frame"); continue
        tj = E["frames"][i][0]
        sj = P.S(tj)
        w = math.sqrt(max(S.settle_left(E, tj), 60) / max(S.settle_left(E, e["t0"]), 60))
        now = S.mids_raw(E["frames"][i][2])
        cvj, cbj = cache.curve(E, i)
        print(f"j={j} frame {L.hhmm(tj)}Z perp {sj/c:.3f} (moved {(sj-s0)/c:+.3f} since base); ladder centre now {cbj if cbj is None else round(cbj,3)}")
        rows = []
        for K, p in zip(*cv):
            if 0.15 <= p <= 0.85 and K in now:
                q = S.p_trans(cv, cb, (sj - s0) / c, w, K)
                if q is not None:
                    rows.append((K, p, q, now[K]))
        if rows:
            print("     strike   base mid  translated  mid now   short of translated (signed by the move)")
            sg = 1.0 if e["d"] > 0 else -1.0
            for K, p, q, m in rows[:8]:
                print(f"     {K:8.3f}   {p:.3f}     {q:.3f}      {m:.3f}    {sg*(q-m)*100:+.1f}c")
