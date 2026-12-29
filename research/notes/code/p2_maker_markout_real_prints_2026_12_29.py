"""P2 maker markout on real recorded perp prints (prereg: research/notes/p2-maker-markout-real-prints-2026-12-29.prereg.txt).
Run from the repo root: python3 -I research/notes/code/p2_maker_markout_real_prints_2026_12_29.py"""
import sys, bisect, math, collections
sys.path.insert(0, ".")
from pathlib import Path
from engine import panel, perptape

DATA = Path("data")
TICK = ["KXBRENTFUTURE", "KXWTIFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE", "KXHHGASFUTURE"]
HS = [5, 15, 60]
FEE = 5.0

tape = perptape.load_archive(DATA, tickers=set(TICK))
mids, rts = {}, {}
for t in TICK:
    rows = [r for r in tape.get(t, []) if r[1] and r[2] and r[1] > 0 and r[2] > 0 and r[2] >= r[1]]
    rows.sort(key=lambda r: r[0])
    rts[t] = [r[0] for r in rows]
    mids[t] = [(r[1] + r[2]) / 2 for r in rows]
    print(t, "tape rows", len(rows), "span", (rts[t][0], rts[t][-1]) if rows else None)

prints = [p for p in panel.perp_prints(DATA, tickers=TICK)]
print("prints", len(prints))
drop = collections.Counter()
obs = []   # (ticker, ts, h, markout, capture, drift, notional)
for p in prints:
    if p["side"] not in ("buy", "sell"):
        drop["side null"] += 1; continue
    t, ts, px, n = p["t"], p["ts"], p["px"], p["n"]
    R, M = rts[t], mids[t]
    i = bisect.bisect_left(R, ts) - 1          # last row strictly before the print
    if i < 0 or ts - R[i] > 300:
        drop["no fresh pre-quote"] += 1; continue
    m0 = M[i]
    d = 1 if p["side"] == "sell" else -1
    for h in HS:
        j = bisect.bisect_left(R, ts + h * 60)
        if j >= len(R) or R[j] - (ts + h * 60) > 300:
            drop[f"no exit row h{h}"] += 1; continue
        mh = M[j]
        obs.append((t, ts, h, d * (mh - px) / px * 1e4, d * (m0 - px) / px * 1e4, d * (mh - m0) / px * 1e4, px * n))
print("dropped", dict(drop))

def stats(sel, rt):
    # cluster = UTC hour block pooled across tickers
    cl = collections.defaultdict(list)
    for o in sel:
        cl[int(o[1] // 3600)].append(o[3] - rt)
    G = len(cl)
    cm = [sum(v) / len(v) for v in cl.values()]
    allv = [o[3] - rt for o in sel]
    mean = sum(allv) / len(allv) if allv else float("nan")
    # cluster-robust SE of the per-print mean: sum over clusters of (sum dev)^2
    if G > 1:
        s = sum((sum(x - mean for x in v)) ** 2 for v in cl.values())
        se = math.sqrt(s * G / (G - 1)) / len(allv)
    else:
        se = float("nan")
    w = sum(o[6] for o in sel)
    wmean = sum((o[3] - rt) * o[6] for o in sel) / w if w else float("nan")
    return len(allv), G, mean, se, mean - 1.28 * se, wmean

print("\n== cells: n, hour-clusters, mean net bp, SE, lo80, notional-weighted mean   (round trip: markout-10 | entry-fee only: markout-5 | gross: markout)")
for h in HS:
    for name, sel in [("POOLED", [o for o in obs if o[2] == h])] + [(t, [o for o in obs if o[2] == h and o[0] == t]) for t in TICK]:
        if not sel: continue
        g = stats(sel, 0.0); e = stats(sel, FEE); r = stats(sel, 2 * FEE)
        cap = sum(o[4] for o in sel) / len(sel); dr = sum(o[5] for o in sel) / len(sel)
        print(f"h={h:>2} {name:15s} n={g[0]:6d} G={g[1]:3d}  gross {g[2]:7.2f}  (capture {cap:6.2f} drift {dr:6.2f})  entry-fee-only {e[2]:7.2f}  RT {r[2]:7.2f} se {r[3]:5.2f} lo80 {r[4]:7.2f} wmean {r[5]:7.2f}")

# primary cell
prim = [o for o in obs if o[2] == 15]
n, G, mean, se, lo, wm = stats(prim, 2 * FEE)
tmed = sorted(o[1] for o in prim)[len(prim) // 2]
h1 = [o for o in prim if o[1] < tmed]; h2 = [o for o in prim if o[1] >= tmed]
m1 = sum(o[3] - 2 * FEE for o in h1) / len(h1); m2 = sum(o[3] - 2 * FEE for o in h2) / len(h2)
pos = sum(1 for t in TICK if (lambda s: s and sum(o[3] - 2 * FEE for o in s) / len(s) > 0)([o for o in prim if o[0] == t]))
days = sorted({int(o[1] // 86400) for o in prim})
print(f"\nPRIMARY (pooled, h=15, round trip net): n={n} clusters={G} mean={mean:.2f} bp se={se:.2f} lo80={lo:.2f} halves {m1:.2f} / {m2:.2f} tickers positive {pos}/5 utc days {len(days)}")
ok = lo > 0 and G >= 8 and m1 > 0 and m2 > 0 and pos >= 3
print("VERDICT:", "PASS (lead only, <8 day clusters)" if ok else "FAIL: measured null, no bot")
