"""SPREADMR-227: leader-conditioned maker markout on real energy-perp prints.
Prereg: research/notes/p2-leader-conditioned-maker-2026-12-30.prereg.txt
Run from the repo root: python3 -I research/notes/code/p2_leader_conditioned_maker_2026_12_30.py"""
import sys, bisect, math, collections
sys.path.insert(0, ".")
from pathlib import Path
from engine import panel, perptape

DATA = Path("data")
TICK = ["KXBRENTFUTURE", "KXWTIFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE"]
PAIRS = [("KXWTIFUTURE", "KXBRENTFUTURE"), ("KXBRENTFUTURE", "KXWTIFUTURE"),
         ("KXRBOBFUTURE", "KXWTIFUTURE"), ("KXDIESELFUTURE", "KXWTIFUTURE")]   # (follower, leader)
HS = [5, 15, 60]; FEE = 5.0; THR = 5.0; LB = 300; STALE = 300

tape = perptape.load_archive(DATA, tickers=set(TICK))
R, M = {}, {}
for t in TICK:
    rows = [r for r in tape.get(t, []) if r[1] and r[2] and r[1] > 0 and r[2] > 0 and r[2] >= r[1]]
    rows.sort(key=lambda r: r[0])
    R[t] = [r[0] for r in rows]; M[t] = [(r[1] + r[2]) / 2 for r in rows]

def row_before(t, ts, strict):
    """index of the last row strictly before ts (strict) or at/before ts; None if older than STALE"""
    i = (bisect.bisect_left(R[t], ts) if strict else bisect.bisect_right(R[t], ts)) - 1
    if i < 0 or ts - R[t][i] > STALE: return None
    return i

prints = collections.defaultdict(list)
for p in panel.perp_prints(DATA, tickers=TICK): prints[p["t"]].append(p)
drop = collections.Counter(); obs = []   # (pair, ts, h, markout, cls, notional); cls: A aligned, X misaligned, N neutral
for F, L in PAIRS:
    for p in prints[F]:
        if p["side"] not in ("buy", "sell"): drop["side null"] += 1; continue
        ts, px, n = p["ts"], p["px"], p["n"]
        i = row_before(F, ts, True)
        if i is None: drop["no fresh pre-quote"] += 1; continue
        iF0 = row_before(F, ts - LB, False); iL1 = row_before(L, ts, True); iL0 = row_before(L, ts - LB, False)
        if iF0 is None or iL1 is None or iL0 is None: drop["no signal rows"] += 1; continue
        retF = (M[F][i] / M[F][iF0] - 1) * 1e4; retL = (M[L][iL1] / M[L][iL0] - 1) * 1e4
        gap = retL - retF
        d = 1 if p["side"] == "sell" else -1          # maker bought (taker sold) = +1
        if abs(gap) < THR: cls = "N"
        else: cls = "A" if (d == 1 and gap > 0) or (d == -1 and gap < 0) else "X"
        for h in HS:
            j = bisect.bisect_left(R[F], ts + h * 60)
            if j >= len(R[F]) or R[F][j] - (ts + h * 60) > STALE: drop[f"no exit row h{h}"] += 1; continue
            obs.append((F + "<-" + L, ts, h, d * (M[F][j] - px) / px * 1e4, cls, px * n))
print("prints per follower", {F: len(prints[F]) for F, _ in PAIRS}); print("dropped", dict(drop))

def stats(sel, rt):
    cl = collections.defaultdict(list)
    for o in sel: cl[int(o[1] // 3600)].append(o[3] - rt)
    G = len(cl); allv = [o[3] - rt for o in sel]
    if not allv: return (0, 0, float("nan"), float("nan"), float("nan"), float("nan"))
    mean = sum(allv) / len(allv)
    se = math.sqrt(sum(sum(x - mean for x in v) ** 2 for v in cl.values()) * G / (G - 1)) / len(allv) if G > 1 else float("nan")
    w = sum(o[5] for o in sel)
    return len(allv), G, mean, se, mean - 1.28 * se, sum((o[3] - rt) * o[5] for o in sel) / w

names = [f"{F[2:-6]}<-{L[2:-6]}" for F, L in PAIRS]
print("\n== context cells: pair x h x class: n, clusters, GROSS markout, RT (markout-10), lo80, notional-wtd RT")
for h in HS:
    for nm, sel0 in [("POOLED", [o for o in obs if o[2] == h])] + [(f"{F}<-{L}", [o for o in obs if o[2] == h and o[0] == f"{F}<-{L}"]) for F, L in PAIRS]:
        for cls in "AXN":
            sel = [o for o in sel0 if o[4] == cls]
            if not sel: continue
            g = stats(sel, 0.0); r = stats(sel, 2 * FEE)
            print(f"h={h:>2} {nm[:26]:26s} {cls} n={g[0]:6d} G={g[1]:3d} gross {g[2]:7.2f} RT {r[2]:7.2f} se {r[3]:5.2f} lo80 {r[4]:7.2f} wmean {r[5]:7.2f}")

A = [o for o in obs if o[2] == 15 and o[4] == "A"]; X = [o for o in obs if o[2] == 15 and o[4] == "X"]
n, G, mean, se, lo, wm = stats(A, 2 * FEE); nx, Gx, mx, sex, lox, _ = stats(X, 2 * FEE)
tmed = sorted(o[1] for o in A)[len(A) // 2]
m1 = sum(o[3] - 2 * FEE for o in A if o[1] < tmed) / max(1, sum(1 for o in A if o[1] < tmed))
m2 = sum(o[3] - 2 * FEE for o in A if o[1] >= tmed) / max(1, sum(1 for o in A if o[1] >= tmed))
pos = 0
for F, L in PAIRS:
    s = [o for o in A if o[0] == f"{F}<-{L}"]
    if s and sum(o[3] - 2 * FEE for o in s) / len(s) > 0: pos += 1
sed = math.sqrt(se ** 2 + sex ** 2); diff = mean - mx
days = sorted({int(o[1] // 86400) for o in A})
print(f"\nPRIMARY aligned h=15 RT: n={n} clusters={G} mean={mean:.2f} se={se:.2f} lo80={lo:.2f} halves {m1:.2f} / {m2:.2f} pairs positive {pos}/4 utc days {len(days)}")
print(f"MISALIGNED h=15 RT: n={nx} mean={mx:.2f} se={sex:.2f};  aligned - misaligned = {diff:.2f} (se of diff {sed:.2f}, z {diff / sed if sed else float('nan'):.2f})")
ok = lo > 0 and G >= 8 and m1 > 0 and m2 > 0 and pos >= 3 and diff > 2 * sed
print("VERDICT:", "PASS (lead only, < 8 day clusters)" if ok else "FAIL: measured null, no bot")
