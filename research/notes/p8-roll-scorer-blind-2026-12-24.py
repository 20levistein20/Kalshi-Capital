"""P8 quant 2026-12-24: blind-implemented roll-model scorer (written from the spec alone). Read-only, no network.
Run: python3 -I research/notes/p8-roll-scorer-blind-2026-12-24.py 2026-12-23 2026-12-24   (args = UTC target days)
Predictors of b on each target frame, using only strictly earlier frames of the same series in the prior 24 h (>= 8 frames
and >= 8 implied spreads, else abstain): zero; A = median(b of prior); B = g(s,t) * median(implied S of prior).
Implied S = b / g when |g| > 0.02. g = -(1-w) for ladders on F2 (Brent, natgas), +w for F1 (WTI)."""
import datetime as dt, importlib.util, io, os, statistics as st, sys, contextlib
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("bl", os.path.join(ROOT, "research/notes/p8-session-basis-log-2026-12-24.py"))
bl = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(bl)  # builds bl.rows
U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
DAY = 86400.0
CFG = {"KXBRENTD": (U("2026-12-30"), U("2027-01-29"), "F2"),
       "KXNATGASD": (U("2026-12-29"), U("2027-01-27"), "F2"),
       "KXWTI": (U("2027-01-20"), U("2027-02-22"), "F1")}
def w_of(s, t):
    E1, E2, _ = CFG[s]
    return min(1.0, max(0.0, (t + 30 * DAY - E1) / (E2 - E1)))
def g(s, t):
    return -(1 - w_of(s, t)) if CFG[s][2] == "F2" else w_of(s, t)
def S_of(r):
    gg = g(r["s"], r["ts"])
    return r["b"] / gg if abs(gg) > 0.02 else None
def day_of(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")
days = sys.argv[1:]
if not days:
    sys.exit("usage: script YYYY-MM-DD [YYYY-MM-DD ...]")
for d in days: U(d)  # validate format
med = lambda x: st.median(x) if x else float("nan")
pooled = {s: ([], []) for s in CFG}  # scored |e_A|, |e_B| per series
dayb = {s: {} for s in CFG}          # median observed b per target day
print("p8-roll-scorer-blind targets:", ", ".join(days), "| total frames in log:", len(bl.rows))
for s in CFG:
    allr = sorted([r for r in bl.rows if r["s"] == s], key=lambda r: r["ts"])
    T = [r for r in allr if day_of(r["ts"]) in days]
    eZ, eA, eB = [], [], []
    for r in T:
        P = [q for q in allr if r["ts"] - DAY <= q["ts"] < r["ts"]]
        PS = [x for x in (S_of(q) for q in P) if x is not None]
        if len(P) < 8 or len(PS) < 8: continue
        eZ.append(r["b"] - 0.0)
        eA.append(r["b"] - med([q["b"] for q in P]))
        eB.append(r["b"] - g(s, r["ts"]) * med(PS))
    pooled[s] = ([abs(x) for x in eA], [abs(x) for x in eB])
    print(f"\n== {s}: target frames {len(T)}, scored {len(eZ)}, unscored (abstained) {len(T) - len(eZ)}")
    for name, e in (("zero", eZ), ("A trailing-median", eA), ("B roll model", eB)):
        if e: print(f"  {name:18s} bias {st.mean(e):+.4f}  mean|e| {st.mean(map(abs, e)):.4f}  median|e| {med([abs(x) for x in e]):.4f}")
        else: print(f"  {name:18s} no scored frames")
    print(f"  frames with |e_B| < |e_A|: {sum(abs(y) < abs(x) for x, y in zip(eA, eB))} of {len(eZ)}")
    for d in days:
        bs = [r["b"] for r in T if day_of(r["ts"]) == d]
        if bs: dayb[s][d] = (med(bs), len(bs))
        print(f"  {d}: median observed b {med(bs):+.4f} (n {len(bs)})" if bs else f"  {d}: median observed b n/a (n 0)")
    ref = [S_of(r) for r in allr if day_of(r["ts"]) == "2026-12-24"]
    ref = [x for x in ref if x is not None]
    for d in days:
        if ref: print(f"  registered forecast {d} (20:00Z): {g(s, U(d) + 20 * 3600) * med(ref):+.4f}  (median S {med(ref):+.4f} from {len(ref)} 2026-12-24 frames)")
        else: print(f"  registered forecast {d}: n/a (no 2026-12-24 frames with |g|>0.02)")
print("\n== Verdicts")
a, b = pooled["KXWTI"]
if a:
    print(f"(1) WTI kill rule A (pooled scored frames n={len(a)}): median|e_B| {med(b):.4f} vs median|e_A| {med(a):.4f} -> "
          + ("KILL" if med(b) >= med(a) else "SURVIVES"))
else:
    print("(1) WTI kill rule A: NOT YET (no frames)")
wd = dayb["KXWTI"]
if wd:
    print("(2) WTI kill rule B: median b per day " + ", ".join(f"{d} {m:+.4f}" for d, (m, n) in wd.items()) + " -> "
          + ("KILL" if all(abs(m) < 0.05 for m, n in wd.values()) else "SURVIVES"))
else:
    print("(2) WTI kill rule B: NOT YET (no frames)")
for k, (day, ser, thr) in enumerate((("2026-12-28", "KXNATGASD", -0.04), ("2026-12-30", "KXBRENTD", -0.25)), 3):
    lbl = "natgas" if ser == "KXNATGASD" else "Brent"
    if day not in days:
        print(f"({k}) {lbl} line: n/a ({day} not among target days)")
    elif day in dayb[ser]:
        m, n = dayb[ser][day]
        print(f"({k}) {lbl} line: {ser} median b {m:+.4f} (n {n}) on {day}, threshold <= {thr} -> " + ("KILL" if m <= thr else "SURVIVES"))
    else:
        print(f"({k}) {lbl} line: NOT YET (no frames)")
