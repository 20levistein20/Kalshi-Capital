"""Per frame (12-21 00:00Z -> newest): hand-set margin in force; the D-anchor implied lag-matched margin; its 50% shrinks toward 0.93
and toward 0.75; the REAL P4-06 code (empty book, margin forced) gives the W-28 model centre, ladder crossing, shift and need under each.

Implied margin I1 (lag-matched level margin): x_D - RBOB_curve(D date - lag_days), the margin at which the model's target on the D date
equals the nearest-closing daily ladder's 0.5 crossing. Uses only what the frame shows: the engine's own wholesale_curve built from the
candles and the recorded frames AT OR BEFORE the tick (common.Ctx._bars), the D crossing at that tick. It is the same observation the
bot's margin_view makes on a settled print (print - RBOB(day - lag)), with the D crossing in place of the print.
I_W (the older note's inversion; context only, it uses the W ladder itself): margin at which carry_forward(x_D -> W-28) equals the W-28 crossing."""
import json, sys, statistics as st, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

LAG = 6.0
W_EV = "K:KXAAAGASW-26DEC28"
frames = load_frames()
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= 1797811200.0)      # 2026-12-21 00:00Z
print("frames", len(frames), "from", T(frames[i0]["ts"]), "->", T(frames[-1]["ts"]))

def solve_W(a0, d0, d1, curve, p, x):
    lo, hi = -1.0, 3.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        c = G.carry_forward(a0, d0, d1, curve, p, mid)
        if c is None:
            return None
        if c[0] < x:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)

rows, gap_frames = [], []
for i in range(i0, len(frames)):
    fr = frames[i]
    mem = {}
    ctx = Ctx(frames, i, mem, {}, settled=settled_at(fr["ts"]))
    base = G.GasLadderDrift({})
    evs = base.open_events(ctx, {})
    curve = G.wholesale_curve(ctx)
    dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > ctx.now)
    cxd = G.crossing(evs[dly[0][1]]["rows"]) if dly else None
    if cxd is None or not curve[0] or W_EV not in evs:
        gap_frames.append(T(fr["ts"])); continue
    d0 = evs[dly[0][1]]["day"]; xD = cxd["x"]
    ew = evs[W_EV]
    if ew["day"] <= d0:
        gap_frames.append(T(fr["ts"])); continue
    cxw = G.crossing(ew["rows"])
    if cxw is None:
        gap_frames.append(T(fr["ts"])); continue
    r6 = G.level_at(curve, G.day_ts(d0) - LAG * 86400.0)
    if r6 is None:
        gap_frames.append(T(fr["ts"])); continue
    row = {"ts": fr["ts"], "t": T(fr["ts"]), "d0": d0, "xD": round(xD, 4), "cxW": round(cxw["x"], 4), "horizon_days": ew["day"] - d0,
           "rbob_lag6": round(r6, 4)}
    hand = margin_at(fr["ts"])
    I1 = xD - r6
    row["hand_m"] = hand; row["I1_m"] = round(I1, 4)
    row["I1_lag"] = {str(L): (None if G.level_at(curve, G.day_ts(d0) - L * 86400.0) is None else round(xD - G.level_at(curve, G.day_ts(d0) - L * 86400.0), 4)) for L in (4, 5, 6, 7)}
    p = base.p
    row["I_W"] = None
    iw = solve_W(xD, d0, ew["day"], curve, p, cxw["x"])
    row["I_W"] = None if iw is None else round(iw, 4)
    pol = {"hand": hand, "I1": I1, "S93": 0.5 * I1 + 0.5 * 0.93, "S75": 0.5 * I1 + 0.5 * 0.75,
           "m075": 0.75, "m093": 0.93}
    for name, mg in pol.items():
        mem = {}
        c2 = Ctx(frames, i, mem, {}, settled=settled_at(fr["ts"]))
        G.GasLadderDrift({"margin": mg}).on_tick(c2)
        l = mem["last"].get("SW-26DEC28")
        if l is None:
            row[name] = {"m": round(mg, 4), "gate": mem["cnt"]["gate"]}; continue
        sides = sorted({o[0][-1] for o in c2.orders})
        row[name] = {"m": round(mg, 4), "mu": l[0], "shift_c": round(100 * l[2], 3), "need_c": round(100 * l[3], 3), "gate": mem["cnt"]["gate"],
                     "sides": "".join(sides), "drift_model_c": round(100 * (l[0] - xD), 3)}
    row["drift_ladder_c"] = round(100 * (cxw["x"] - xD), 3)
    rows.append(row)

print("anchored frames with W-28:", len(rows), "; frames without (gap, no crossing, no W-28):", len(gap_frames))
def S(r, k): return r[k].get("shift_c") if isinstance(r.get(k), dict) else None

# ---- table
print("\nper-frame (every 3rd + newest): t | xD | cxW | hand | I1 | S93 | S75 | I_W || shift c under hand / 0.75 / 0.93 / I1 / S93 / S75 || need under hand | gate hand / I1")
for r in rows[::3] + [rows[-1]]:
    f = lambda k: "   n/a" if S(r, k) is None else f"{S(r,k):+6.2f}"
    print(r["t"], r["xD"], r["cxW"], r["hand_m"], f"{r['I1_m']:.3f}", r["S93"]["m"], r["S75"]["m"], r["I_W"], "||", f("hand"), f("m075"), f("m093"), f("I1"), f("S93"), f("S75"), "||", r["hand"].get("need_c"), r["hand"].get("gate"), r["I1"].get("gate") if isinstance(r["I1"], dict) else "")
def pct(a): return f"{100*a:.0f}%"
out = {"n_anchored": len(rows), "n_gap": len(gap_frames)}
print("\n=== how often hand-set and implied differ by more than 0.1 (anchored frames)")
for k, f in (("I1 raw", lambda r: r["I1_m"]), ("S93 (50% toward 0.93)", lambda r: r["S93"]["m"]), ("S75 (50% toward 0.75)", lambda r: r["S75"]["m"]), ("I_W (W-inverted, context)", lambda r: r["I_W"])):
    xs = [(r, f(r)) for r in rows if f(r) is not None]
    n = len(xs); d = [abs(r["hand_m"] - v) for r, v in xs]
    gt = sum(1 for x in d if x > 0.1)
    print(f"{k:28s} n={n} |hand-implied|>0.1 on {gt} ({pct(gt/n)}); median diff {st.median(d):.3f}, max {max(d):.3f}; implied min/med/max {min(v for _,v in xs):.3f}/{st.median(v for _,v in xs):.3f}/{max(v for _,v in xs):.3f}")
    out["differ_gt_0.1_" + k.split()[0]] = {"n": n, "gt": gt, "median_diff": round(st.median(d), 4), "max_diff": round(max(d), 4)}
print("\nby day (UTC date of frame): n, mean hand, mean I1, mean I_W, mean S93, mean S75, frames |hand-I1|>0.1, |hand-S93|>0.1, |hand-S75|>0.1")
byday = collections.defaultdict(list)
for r in rows: byday[r["t"][:5]].append(r)
for d, rs in sorted(byday.items()):
    m = lambda k: st.mean(r[k] if not isinstance(r[k], dict) else r[k]["m"] for r in rs if r[k] is not None)
    c = lambda k: sum(1 for r in rs if abs(r["hand_m"] - (r[k] if not isinstance(r[k], dict) else r[k]["m"])) > 0.1)
    print(d, len(rs), f"{m('hand_m'):.3f} {m('I1'):.3f} {m('I_W'):.3f} {m('S93'):.3f} {m('S75'):.3f}", c("I1"), c("S93"), c("S75"))

print("\n=== W-28 shift (model centre - W crossing) and gate, anchored frames; trade = |shift| >= need and not gap_too_big")
for pol in ("hand", "m075", "m093", "I1", "S93", "S75"):
    xs = [r[pol] for r in rows if "shift_c" in r[pol]]
    n = len(xs); ab = [abs(x["shift_c"]) for x in xs]; nd = [x["need_c"] for x in xs]
    gates = collections.Counter(x["gate"] for x in xs)
    sig = sum(1 for x in xs if abs(x["shift_c"]) >= x["need_c"])
    print(f"{pol:5s} n={n} mean shift {st.mean(x['shift_c'] for x in xs):+.2f}c, median |shift| {st.median(ab):.2f}c, max |shift| {max(ab):.2f}c; median need {st.median(nd):.2f}c; |shift|>=need on {sig} ({pct(sig/n)}); gates {dict(gates)}; frames w/ order Y/N: {sum(1 for x in xs if x.get('sides')=='Y')}/{sum(1 for x in xs if x.get('sides')=='N')}")
    out["shift_" + pol] = {"n": n, "mean_shift_c": round(st.mean(x['shift_c'] for x in xs), 3), "median_abs_shift_c": round(st.median(ab), 3), "max_abs_shift_c": round(max(ab), 3),
                           "median_need_c": round(st.median(nd), 3), "n_ge_need": sig, "gates": dict(gates)}

print("\n=== identifiability: model drift (centre - xD) vs the W-28 ladder's own drift (cxW - xD), cents, anchored frames")
for pol in ("m075", "m093", "I1"):
    dm = [r[pol]["drift_model_c"] for r in rows if "drift_model_c" in r[pol]]
    print(f"{pol:5s} model drift mean {st.mean(dm):+.2f}c sd {st.pstdev(dm):.2f}")
dl = [r["drift_ladder_c"] for r in rows]
print(f"ladder drift (cxW - xD) mean {st.mean(dl):+.2f}c sd {st.pstdev(dl):.2f}")
sh = [r["I1"]["shift_c"] for r in rows if "shift_c" in r["I1"]]; sh75 = [r["m075"]["shift_c"] for r in rows if "shift_c" in r["m075"]]; sh93 = [r["m093"]["shift_c"] for r in rows if "shift_c" in r["m093"]]
print(f"share of |shift| surviving: median |shift(I1)| / median |shift(0.75)| = {st.median(abs(x) for x in sh)/st.median(abs(x) for x in sh75):.2f}; / median |shift(0.93)| = {st.median(abs(x) for x in sh)/st.median(abs(x) for x in sh93):.2f}")
print("sensitivity: d(shift)/d(margin) per frame (cents per 1.00 margin), from m093 vs m075:", st.median((r['m093']['shift_c'] - r['m075']['shift_c']) / 0.18 for r in rows if 'shift_c' in r['m093']))
# identity check: with margin = I1 the margin level cancels; shift(I1) = (RBOB drift part) - ladder drift
print("\nshift(I1) = drift_model(I1) - drift_ladder, identity check max abs error (c):", max(abs(r['I1']['shift_c'] - (r['I1']['drift_model_c'] - r['drift_ladder_c'])) for r in rows if 'shift_c' in r['I1']))
print("\nlag sensitivity of I1 (median over anchored frames): ", {L: round(st.median(r["I1_lag"][L] for r in rows if r["I1_lag"][L] is not None), 3) for L in ("4", "5", "6", "7")})
print("I1 noise: sd of I1 within frames of one D date, mean over dates:", round(st.mean(st.pstdev([r['I1_m'] for r in rows if r['d0'] == d]) for d in set(r['d0'] for r in rows if sum(1 for q in rows if q['d0'] == r['d0']) > 2)), 4))
json.dump({"summary": out, "rows": rows, "gap_frames": gap_frames}, open("02_implied_margin_per_frame.json", "w"), indent=1)
