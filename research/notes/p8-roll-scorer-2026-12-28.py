"""P8 quant 2026-12-24 (bell D): the PRE-REGISTERED scorer for the 12-28..12-30 roll tests (MAKER-817/818, OVERREACT-812).
Written and fixed BEFORE any 12-28 frame exists; read-only (data/snaps via p8-session-basis-log-2026-12-24.py), no network, writes nothing.
Usage: python3 -I research/notes/p8-roll-scorer-2026-12-28.py 2026-12-28 2026-12-29 [2026-12-30 ...]   (UTC target days)
Rehearsal on past days (e.g. 2026-12-23 2026-12-24) only proves the plumbing: the registered forecast there reuses 12-24 frames.
Definitions: perp ref = (1-w)F1 + wF2, w = clip((t+30d-E1)/(E2-E1)); ladder on F2 => b = -(1-w)S, on F1 => b = wS (OVERREACT-812 s6).
Per target frame r (series s): P = same-series frames in [r.ts-24h, r.ts) (strictly earlier), PS = implied S of P where |g|>0.02;
abstain unless len(P)>=8 and len(PS)>=8. zero = 0 | A trailing median(b of P) | B roll model g(s,r.ts)*median(PS). e_X = r.b - pred_X.
Verdicts (fixed now, not tuned): (1) WTI KILL if pooled median|e_B| >= median|e_A| (MAKER-818); (2) WTI KILL if |median b| < 0.05 on EVERY
target day with frames; (3) natgas KILL if the 12-28 median b <= -0.04; (4) Brent KILL if the 12-30 median b <= -0.25 (OVERREACT-812 s7).
"""
import contextlib, datetime as dt, importlib.util, io, os, statistics as st, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("bl", os.path.join(ROOT, "research/notes/p8-session-basis-log-2026-12-24.py"))
bl = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(bl)
U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
DAY = 86400.0
CFG = {"KXBRENTD": (U("2026-12-30"), U("2027-01-29"), "F2"), "KXNATGASD": (U("2026-12-29"), U("2027-01-27"), "F2"),
       "KXWTI": (U("2027-01-20"), U("2027-02-22"), "F1")}
def g(s, t):
    E1, E2, k = CFG[s]; w = min(1.0, max(0.0, (t + 30 * DAY - E1) / (E2 - E1))); return -(1 - w) if k == "F2" else w
day = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")
days = sys.argv[1:]
if not days: sys.exit("usage: p8-roll-scorer-2026-12-28.py YYYY-MM-DD [...]")
print(f"p8-roll-scorer targets {', '.join(days)} | frames in log {len(bl.rows)}")
med_b, pool = {}, {}
for s in CFG:
    R = sorted((r for r in bl.rows if r["s"] == s), key=lambda r: r["ts"])
    for r in R:
        gg = g(s, r["ts"]); r["S"] = r["b"] / gg if abs(gg) > 0.02 else None
    T = [r for r in R if day(r["ts"]) in days]
    E = {"zero": [], "A": [], "B": []}
    for r in T:
        P = [q for q in R if r["ts"] - DAY <= q["ts"] < r["ts"]]; PS = [q["S"] for q in P if q["S"] is not None]
        if len(P) < 8 or len(PS) < 8: continue
        E["zero"].append(r["b"]); E["A"].append(r["b"] - st.median(q["b"] for q in P)); E["B"].append(r["b"] - g(s, r["ts"]) * st.median(PS))
    n = len(E["A"]); print(f"\n== {s}: target frames {len(T)}, scored {n}, abstained {len(T) - n}")
    pool[s] = E
    if n:
        for k, lab in (("zero", "zero"), ("A", "A trailing-median"), ("B", "B roll model")):
            e = E[k]; print(f"  {lab:18s} bias {st.mean(e):+.4f}  mean|e| {st.mean(map(abs, e)):.4f}  median|e| {st.median(map(abs, e)):.4f}")
        print(f"  frames with |e_B| < |e_A|: {sum(abs(b) < abs(a) for a, b in zip(E['A'], E['B']))} of {n}")
    S24 = [r["S"] for r in R if day(r["ts"]) == "2026-12-24" and r["S"] is not None]
    for d in days:
        D_ = [r["b"] for r in T if day(r["ts"]) == d]; med_b[(s, d)] = st.median(D_) if D_ else None
        print(f"  {d}: median observed b {med_b[(s, d)]:+.4f} (n {len(D_)})" if D_ else f"  {d}: no frames")
        if S24: print(f"  registered forecast {d} (20:00Z): {g(s, U(d) + 20 * 3600) * st.median(S24):+.4f}  (median S {st.median(S24):+.4f}, {len(S24)} 12-24 frames)")
print("\n== Verdicts")
eA, eB = pool["KXWTI"]["A"], pool["KXWTI"]["B"]
print(f"(1) WTI rule A (n={len(eA)}): " + (f"median|e_B| {st.median(map(abs, eB)):.8f} vs median|e_A| {st.median(map(abs, eA)):.8f} -> "
      + ("KILL" if st.median(map(abs, eB)) >= st.median(map(abs, eA)) else "SURVIVES") if eA else "NOT YET (no frames)"))
mb = [(d, med_b[("KXWTI", d)]) for d in days if med_b[("KXWTI", d)] is not None]
print("(2) WTI rule B: " + (", ".join(f"{d} {v:+.4f}" for d, v in mb) + " -> " + ("KILL" if all(abs(v) < 0.05 for _, v in mb) else "SURVIVES") if mb else "NOT YET (no frames)"))
for n_, s, d, thr in ((3, "KXNATGASD", "2026-12-28", -0.04), (4, "KXBRENTD", "2026-12-30", -0.25)):
    v = med_b.get((s, d)) if d in days else "skip"
    print(f"({n_}) {s} {d} (kill if <= {thr}): " + ("n/a (day not a target)" if v == "skip" else "NOT YET (no frames)" if v is None else f"median b {v:+.4f} -> " + ("KILL" if v <= thr else "SURVIVES")))
