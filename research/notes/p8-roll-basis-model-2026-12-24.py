"""P8 quant 2026-12-24 (bell E): is the Brent/natgas "basis convergence" a deterministic constant-1M roll term?
Read-only: data/snaps only, no network, writes nothing. Run: python3 -I research/notes/p8-roll-basis-model-2026-12-24.py
Per-frame basis b = ladder centre - perp ref/cs (fit and filters imported verbatim from p8-session-basis-log-2026-12-24.py).
H_CM (OVERREACT-812 section 6): perp ref = (1-w)F1 + w F2, w = clip((t+30d-E1)/(E2-E1)); Brent and natgas ladders on F2
=> b = -(1-w)S; WTI ladder on F1 of (Feb, Mar) => b = w S. S = near minus far contract.
Out-of-sample test, frame by frame from 12-22 00:00Z, using only frames strictly earlier (prior 24 h, >= 8 frames):
  A (trailing median)  : bhat = median(b over prior 24 h)
  B (roll model)       : bhat = g(w_t) * median(implied S over prior 24 h), g = -(1-w) or w
Error reported in price units and as centre-rung cents = 100 * phi(0) * |err| / s (s = ladder probit width that frame).
"""
import datetime as dt, importlib.util, io, math, os, statistics as st, sys, contextlib
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("bl", os.path.join(ROOT, "research/notes/p8-session-basis-log-2026-12-24.py"))
bl = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(bl)          # builds bl.rows (all frames), prints suppressed
U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
DAY = 86400.0
CFG = {  # series: (E1, E2, ladder on 'F2' (b=-(1-w)S) or 'F1' (b=wS)); dates = last trade, OVERREACT-812 section 4
    "KXBRENTD":  (U("2026-12-30"), U("2027-01-29"), "F2"),
    "KXNATGASD": (U("2026-12-29"), U("2027-01-27"), "F2"),
    "KXWTI":     (U("2027-01-20"), U("2027-02-22"), "F1"),
}
def w_of(s, t):
    E1, E2, _ = CFG[s]; return min(1.0, max(0.0, (t + 30 * DAY - E1) / (E2 - E1)))
def g(s, t):
    return -(1 - w_of(s, t)) if CFG[s][2] == "F2" else w_of(s, t)
PHI0 = 1 / math.sqrt(2 * math.pi)
T0 = U("2026-12-21")
print("p8-roll-basis-model: frames", len(bl.rows))
for s in CFG:
    R = sorted([r for r in bl.rows if r["s"] == s and r["ts"] >= T0], key=lambda r: r["ts"])
    for r in R:
        r["g"] = g(s, r["ts"]); r["S"] = r["b"] / r["g"] if abs(r["g"]) > 0.02 else None
    print(f"\n== {s}  frames {len(R)}")
    days = sorted({dt.datetime.fromtimestamp(r['ts'], dt.timezone.utc).strftime('%m-%d') for r in R})
    for dname in days:
        D_ = [r for r in R if dt.datetime.fromtimestamp(r['ts'], dt.timezone.utc).strftime('%m-%d') == dname]
        Ss = [r["S"] for r in D_ if r["S"] is not None]
        print(f"  {dname} n {len(D_):2d} med b {st.median([r['b'] for r in D_]):+.4f} med g {st.median([r['g'] for r in D_]):+.4f} "
              f"med implied S {st.median(Ss) if Ss else float('nan'):+.4f}  (n_S {len(Ss)})")
    eA, eB, cA, cB = [], [], [], []
    for r in R:
        if r["ts"] < U("2026-12-22"): continue
        P = [q for q in R if r["ts"] - DAY <= q["ts"] < r["ts"]]
        PS = [q["S"] for q in P if q["S"] is not None]
        if len(P) < 8 or len(PS) < 8: continue
        a = st.median([q["b"] for q in P]); b = r["g"] * st.median(PS)
        eA.append(r["b"] - a); eB.append(r["b"] - b)
        cA.append(100 * PHI0 * abs(r["b"] - a) / r["w"]); cB.append(100 * PHI0 * abs(r["b"] - b) / r["w"])
    if eA:
        print(f"  OOS frames {len(eA)} (12-22..): trailing-median  mean err {st.mean(eA):+.4f}  mean|err| {st.mean(map(abs, eA)):.4f}  centre-rung {st.mean(cA):.2f}c")
        print(f"                           roll-model        mean err {st.mean(eB):+.4f}  mean|err| {st.mean(map(abs, eB)):.4f}  centre-rung {st.mean(cB):.2f}c")
        wins = sum(abs(y) < abs(x) for x, y in zip(eA, eB))
        print(f"  roll-model closer on {wins}/{len(eA)} frames")
        by = {}
        for r, x, y in zip([r for r in R if r['ts'] >= U('2026-12-22')][-len(eA):], eA, eB): pass
print("\n== Registered forecast (H_CM, implied S = median of all 12-24 frames), basis at 20:00Z each day; not traded")
for s in CFG:
    S24 = [r["b"] / g(s, r["ts"]) for r in bl.rows if r["s"] == s and U("2026-12-24") <= r["ts"] < U("2026-12-25") and abs(g(s, r["ts"])) > 0.02]
    if not S24: continue
    S = st.median(S24); out = []
    for d in ("2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"):
        t = U(d) + 20 * 3600; out.append(f"{d[5:]} {g(s, t) * S:+.4f}")
    print(f"  {s:10s} S {S:+.4f}  " + "  ".join(out))
print("  NOTE natgas: from about 12-28 (t+30d >= NGG27 last trade 01-27) the pair becomes (Feb, Mar) and the Feb ladder is F1:"
      " b = w' * (F_Feb - F_Mar), w' ~ 0 on 12-28; the line above (old pair, clipped) is NOT valid after 12-27; predicted 0.000 at 12-28 per OVERREACT-812.")
print("  NOTE Brent: w = 1 at 12-30 (BRNG27 last trade); the Mar ladder then equals the index's near leg, b -> 0, then w' grows on (Mar, Apr).")
