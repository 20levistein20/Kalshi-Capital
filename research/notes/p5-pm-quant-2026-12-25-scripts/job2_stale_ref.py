"""Job 2: stale perp reference guard. For KXSILVERHIT / KXGOLDHIT frames since 2026-12-24 06:00Z: age of the perp `ref` (index) vs the mark (live, = frame time
when the perp is open). ref_ts is recorded only from 12-25 01:58Z; before that the age is derived from the value: a ref that differs from the previous frame's
was stamped inside the last frame interval (<31 min); a ref identical to the previous frame's keeps its stamp (the stamp is read from the first later frame
that carries ref_ts for that identical value, else only a lower bound t - first_seen is available)."""
import json, sys, datetime, importlib, pathlib
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as c
sys.path.insert(0, c.ROOT)
P = importlib.import_module("strategies.p5_path.p5_touch_race")
M = importlib.import_module("strategies.p5_path.p5_touch_race_m1")
rows = json.load(open(sys.argv[1]))["rows"]
fr = c.frames()
T0 = datetime.datetime(2026, 12, 24, 6, 0, tzinfo=datetime.timezone.utc).timestamp()
THR = 3 * 3600
# ---- per perp frame ref age
age = {}   # (tk, ts) -> (age_s_lower_bound, how)
for tk in ("P:KXSILVERPERP", "P:KXGOLDPERP"):
    runs = []   # list of [value, first_ts, [frames], stamp]
    for d in fr:
        p = d["perps"][tk]
        if not runs or runs[-1][0] != p["ref"]:
            runs.append([p["ref"], d["ts"], [], None])
        runs[-1][2].append((d["ts"], p))
        if p.get("ref_ts") is not None and runs[-1][3] is None:
            runs[-1][3] = p["ref_ts"]
    for v, first, fl, stamp in runs:
        for ts, p in fl:
            if p.get("ref_ts") is not None:
                age[(tk, ts)] = (max(0, ts - p["ref_ts"]), "ref_ts")
            elif stamp is not None:
                age[(tk, ts)] = (max(0, ts - stamp), "run stamp")
            else:
                age[(tk, ts)] = (ts - first if ts > first else 0, "lower bound (run)")
sel = [d for d in fr if d["ts"] >= T0]
print("frames since 12-24 06:00Z: %d (%s .. %s)" % (len(sel), c.iso(sel[0]["ts"]), c.iso(sel[-1]["ts"])))
for tk, ser in (("P:KXSILVERPERP", "KXSILVERHIT"), ("P:KXGOLDPERP", "KXGOLDHIT")):
    ag = [(d["ts"], age[(tk, d["ts"])]) for d in sel]
    op = [d["ts"] for d in sel if d["perps"][tk]["open"]]
    stale = [t for t, a in ag if a[0] > THR and t in op]
    rs = [r for r in rows if r["series"] == ser and r["ts"] >= T0]
    rst = [r for r in rs if age[(tk, r["ts"])][0] > THR]
    print("\n%s (%s): perp open in %d of %d frames; max ref age %.1f h; frames with ref older than mark by > 3h: %d (first %s); priced %s rows since 06:00Z: %d (in %d frames); of those with stale ref: %d rows" % (
        tk, ser, len(op), len(sel), max(a[0] for _, a in ag) / 3600, len(stale), c.iso(min(stale)) if stale else "-", ser, len(rs), len(set(r["ts"] for r in rs)), len(rst)))
    if not rst: continue
    # race fair at the stale ref vs at the mark, both models
    deltas = {"par": [], "mut": []}; flips = []
    for r in rst:
        out = {}
        for w, cls in (("par", P.TouchRace), ("mut", M.TouchRaceM1)):
            o = cls.__new__(cls)
            a, b = P.TouchRace.parse_race(r["id"]); Bb = b
            vol = r["vol"]
            def fair(S):
                vals = [cls.race(o, S, a, b, r["T"], vol * k) for k in (0.75, 1.0, 1.25)]
                return min(vals), max(vals)
            Sref, Smark = r["S"], r["mark"] / r["cs"]
            # check we reproduce the bot's fair at the stale ref
            lo, hi = fair(Sref)
            assert abs(0.5 * (lo + hi) - 0.5 * (r[w][0] + r[w][1])) < 1e-6, (w, r["id"], lo, hi, r[w])
            lo2, hi2 = fair(Smark)
            out[w] = (lo, hi, lo2, hi2)
            deltas[w].append(0.5 * (lo + hi) - 0.5 * (lo2 + hi2))   # stale minus live: + = stale-ref P(YES = lower first) is higher
        r["_out"] = out
    ds = {w: deltas[w] for w in deltas}
    print("  stale-ref rows %d, S_ref %.3f..%.3f vs mark %.3f..%.3f (mark - ref: mean %+.3f, min %+.3f, max %+.3f)" % (
        len(rst), min(r["S"] for r in rst), max(r["S"] for r in rst), min(r["mark"] / r["cs"] for r in rst), max(r["mark"] / r["cs"] for r in rst),
        sum(r["mark"] / r["cs"] - r["S"] for r in rst) / len(rst), min(r["mark"] / r["cs"] - r["S"] for r in rst), max(r["mark"] / r["cs"] - r["S"] for r in rst)))
    for w, lab in (("par", "bot driftless-log"), ("mut", "M1 martingale")):
        x = ds[w]
        print("  %s: P(YES=lower barrier first) at stale ref minus at live mark: mean %+.2fc min %+.2fc max %+.2fc  (negative = stale ref UNDERSTATES P(YES) and OVERSTATES the NO fair)" % (lab, 100 * sum(x) / len(x), 100 * min(x), 100 * max(x)))
    # edges and hurdle counts: stale ref vs mark
    def edge(r, lo, hi, side):
        if side == "Y": return lo - r["cy"] if r["ya"] and 0.03 <= r["ya"] <= 0.97 else None
        return (1 - hi) - r["cn"] if r["na"] and 0.03 <= r["na"] <= 0.97 and r["yb"] is not None and r["yb"] <= r["yes_cap"] else None
    for w, lab in (("par", "bot"), ("mut", "M1")):
        for side in "YN":
            es = [edge(r, r["_out"][w][0], r["_out"][w][1], side) for r in rst if r["quoted_ok"]]
            em = [edge(r, r["_out"][w][2], r["_out"][w][3], side) for r in rst if r["quoted_ok"]]
            es = [e for e in es if e is not None]; em = [e for e in em if e is not None]
            if not es: continue
            print("  %s %s: best net edge stale-ref %+.4f vs live-mark %+.4f; rows >=6c: %d vs %d; >=7.5c: %d vs %d; mean edge diff (stale - mark) %+.2fc" % (
                lab, "YES" if side == "Y" else "NO ", max(es), max(em), sum(e >= .06 for e in es), sum(e >= .06 for e in em), sum(e >= .075 for e in es), sum(e >= .075 for e in em),
                100 * sum(a - b for a, b in zip(es, em)) / len(es)))
    # ref moves: how far did mark drift off ref
    print("  hours of stale ref at the first and last stale priced frames: %.1f h .. %.1f h" % (min(age[(tk, r["ts"])][0] for r in rst) / 3600, max(age[(tk, r["ts"])][0] for r in rst) / 3600))
    print("  guard 'refuse when ref older than mark by > 3h' would block %d priced rows (%d frames) of %d since 06:00Z (%.0f%%)" % (
        len(rst), len(set(r["ts"] for r in rst)), len(rs), 100 * len(rst) / len(rs)))
    print("  frames carrying the market since 06:00Z: %d (KXSILVERHIT first appears %s in the snaps; the recorder keeps a market only while vol24>0 or held)" % (len(set(r["ts"] for r in rs)), c.iso(min(r["ts"] for r in rs))))
    # also 1h and 6h thresholds
    for h in (1, 3, 6, 12):
        print("   threshold %2d h: priced rows blocked %d" % (h, sum(1 for r in rs if age[(tk, r["ts"])][0] > h * 3600)))
