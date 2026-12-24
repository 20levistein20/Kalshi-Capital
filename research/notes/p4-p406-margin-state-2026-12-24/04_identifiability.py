"""Identifiability checks on the D-anchor margin. All from frames at or before each tick; forward ladder moves are used ONLY to score, never to decide.
A. Does the sign of the W-28 shift predict the W-28 ladder's later move? (per policy; cents; clustered, so n_eff is tiny)
B. Lag-consistent version: margin = x_D - RBOB(d0 - L) AND the bot's lag_days = L, L = 4..7: does the surviving shift change sign with the lag?
C. Why not invert the one-day carry: a(d) = a(d-1) + k (T - a(d-1)) amplifies a 0.5c anchor error by 1/k.
D. D closing crossing vs the settled print: margin each gives.
E. Decomposition of the hand-margin shift into margin-level part and the part that survives under the D-anchor margin."""
import json, sys, collections, statistics as st
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames()
j = json.load(open("02_implied_margin_per_frame.json")); rows = j["rows"]
W = "K:KXAAAGASW-26DEC28"
ts_all = [f["ts"] for f in frames]
def cx_at(i):
    c = Ctx(frames, i, {}, {}, settled=settled_at(frames[i]["ts"]))
    e = G.GasLadderDrift({}).open_events(c, {}).get(W); cx = G.crossing(e["rows"]) if e else None
    return None if cx is None else cx["x"]
CX = [cx_at(i) for i in range(len(frames))]
idx_of = {f["ts"]: i for i, f in enumerate(frames)}
def fwd(i, h):
    """W-28 crossing at the first frame >= ts+h hours (None if beyond the newest frame)."""
    t = frames[i]["ts"] + h * 3600.0
    for k in range(i, len(frames)):
        if frames[k]["ts"] >= t:
            return CX[k]
    return None

print("=== A. forward W-28 ladder move vs the sign of the shift (score = sign(shift) x change in W-28 crossing, cents; positive = the ladder moved toward the model)")
out = {}
for pol in ("m075", "m093", "hand", "I1", "S93", "S75"):
    res = {}
    for h in (6, 24, "newest"):
        allv, sigv = [], []
        for r in rows:
            p = r[pol]
            if "shift_c" not in p: continue
            i = idx_of[r["ts"]]; a = CX[i]
            b = CX[-1] if h == "newest" else fwd(i, h)
            if a is None or b is None: continue
            s = 1 if p["shift_c"] > 0 else -1
            allv.append(100 * s * (b - a))
            if abs(p["shift_c"]) >= p["need_c"]: sigv.append((r["t"], 100 * s * (b - a)))
        res[str(h)] = {"all_n": len(allv), "all_mean_c": round(st.mean(allv), 3) if allv else None, "sig_n": len(sigv), "sig_mean_c": round(st.mean(v for _, v in sigv), 3) if sigv else None,
                       "sig_frames_range": [sigv[0][0], sigv[-1][0]] if sigv else None}
    out[pol] = res
    print(f"{pol:5s}", {h: (v['all_n'], v['all_mean_c'], v['sig_n'], v['sig_mean_c']) for h, v in res.items()}, " (all_n, all_mean, signal_n, signal_mean)")
print("note: 'newest' score of a frame = sign x (W-28 crossing at the newest frame - crossing then); 12-21 frames therefore carry a 3-day move; frames are 30 minutes apart, so n counts overlapping windows, not independent trials.")
print("signal runs (consecutive anchored frames with |shift|>=need, same sign) per policy:")
for pol in ("hand", "I1", "S93", "S75"):
    runs, cur = [], None
    for r in rows:
        p = r[pol]; s = 0 if ("shift_c" not in p or abs(p["shift_c"]) < p["need_c"]) else (1 if p["shift_c"] > 0 else -1)
        if s and cur and cur[0] == s: cur[2] = r["t"]; cur[3] += 1
        elif s: cur = [s, r["t"], r["t"], 1]; runs.append(cur)
        else: cur = None
    print(" ", pol, [(("Y" if a > 0 else "N"), b, c, n) for a, b, c, n in runs])
    out[pol]["runs"] = runs

print("\n=== B. lag-consistent: margin = x_D - RBOB(d0 - L) with the bot's lag_days = L (empty book, real code, W-28)")
lagres = {}
for L in (4, 5, 6, 7):
    sh, sg, nm = [], collections.Counter(), []
    mm = []
    for r in rows:
        i = idx_of[r["ts"]]; fr = frames[i]
        c0 = Ctx(frames, i, {}, {}, settled=settled_at(fr["ts"]))
        base = G.GasLadderDrift({"lag_days": float(L)}); evs = base.open_events(c0, {}); curve = G.wholesale_curve(c0)
        dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > c0.now)
        cx = G.crossing(evs[dly[0][1]]["rows"]); d0 = evs[dly[0][1]]["day"]
        rl = G.level_at(curve, G.day_ts(d0) - L * 86400.0)
        if rl is None: continue
        mg = cx["x"] - rl; mm.append(mg)
        mem = {}; c = Ctx(frames, i, mem, {}, settled=settled_at(fr["ts"]))
        G.GasLadderDrift({"lag_days": float(L), "margin": mg}).on_tick(c)
        l = mem["last"].get("SW-26DEC28")
        if l is None: continue
        sh.append((100 * l[2], 100 * l[3])); sg[mem["cnt"]["gate"]] += 1
    lagres[L] = {"n": len(sh), "I1_median": round(st.median(mm), 3), "mean_shift_c": round(st.mean(s for s, _ in sh), 2), "median_abs_shift_c": round(st.median(abs(s) for s, _ in sh), 2),
                 "n_ge_need": sum(1 for s, n in sh if abs(s) >= n), "pos_shift_frames": sum(1 for s, _ in sh if s > 0), "gates": dict(sg)}
    print(f"lag {L}: n={len(sh)} median I1 {st.median(mm):.3f}; mean shift {lagres[L]['mean_shift_c']:+.2f}c; median |shift| {lagres[L]['median_abs_shift_c']:.2f}c; |shift|>=need on {lagres[L]['n_ge_need']}; shift>0 on {lagres[L]['pos_shift_frames']}; gates {dict(sg)}")
out["lag_consistent"] = lagres

print("\n=== C. one-day carry inversion (why it is not used): amplification 1/k of a 0.5c anchor error")
last_by_day = {}
for r in rows: last_by_day[r["d0"]] = r        # last anchored frame of each D date (the closing read; D-24 is still open: partial)
days = sorted(last_by_day)
import datetime
c_amp = []
for a, b in zip(days, days[1:]):
    if b - a != 1: continue
    xa, xb = last_by_day[a]["xD"], last_by_day[b]["xD"]
    f = next(i for i, fr in enumerate(frames) if fr["ts"] == last_by_day[b]["ts"])
    c0 = Ctx(frames, f, {}, {}, settled=settled_at(frames[f]["ts"])); curve = G.wholesale_curve(c0)
    rl = G.level_at(curve, G.day_ts(b) - 6 * 86400.0)
    k = 0.05 if xb > xa else 0.022
    T_ = xa + (xb - xa) / k
    m1 = T_ - rl
    lo_err = 0.005 / k
    c_amp.append(m1)
    print(f"D{datetime.date.fromordinal(a).isoformat()}->D{datetime.date.fromordinal(b).isoformat()}: x {xa:.4f} -> {xb:.4f} ({100*(xb-xa):+.2f}c), k {k}, one-day-inverted margin {m1:.3f} (level margin {xb-rl:.3f}); a 0.5c anchor error moves it by {lo_err:.2f}")
out["one_day_inverted_margins"] = [round(x, 3) for x in c_amp]

print("\n=== D. D closing crossing vs the settled print (bracket mid from data/meta/settled.json), margin each implies (lag 6)")
prt = {}
for mid, (pay, ts0) in SETTLED.items():
    r = G.parse_id(mid)
    if r and r[0] == "KXAAAGASD":
        lo, hi = prt.get(r[1], (None, None))
        if pay is not None and float(pay) >= 0.5: lo = r[2] if lo is None else max(lo, r[2])
        else: hi = r[2] if hi is None else min(hi, r[2])
        prt[r[1]] = (lo, hi)
for d in sorted(prt):
    lo, hi = prt[d]
    if lo is None or hi is None: continue
    r = last_by_day.get(d)
    f = frames[-1]; c0 = Ctx(frames, len(frames) - 1, {}, {}, settled=settled_at(f["ts"])); curve = G.wholesale_curve(c0)
    rl = G.level_at(curve, G.day_ts(d) - 6 * 86400.0)
    mid = 0.5 * (lo + hi)
    print(datetime.date.fromordinal(d).isoformat(), f"print ({lo},{hi}] mid {mid:.4f}; last D crossing {None if r is None else r['xD']} at {None if r is None else r['t']}; diff {None if r is None else round(100*(r['xD']-mid),2)}c; print margin {mid-rl:.3f}; D margin {None if r is None else round(r['xD']-rl,3)}")

print("\n=== E. decomposition on anchored frames: shift(hand) = [shift(hand) - shift(I1)] (margin-level part, removed by the D anchor) + shift(I1) (survivor), cents")
mp = [(r["hand"]["shift_c"] - r["I1"]["shift_c"]) for r in rows if "shift_c" in r["hand"] and "shift_c" in r["I1"]]
sv = [r["I1"]["shift_c"] for r in rows if "shift_c" in r["hand"] and "shift_c" in r["I1"]]
hd = [r["hand"]["shift_c"] for r in rows if "shift_c" in r["hand"] and "shift_c" in r["I1"]]
print(f"n={len(mp)}: mean |shift(hand)| {st.mean(abs(x) for x in hd):.2f}c = margin part mean |.| {st.mean(abs(x) for x in mp):.2f}c, survivor mean |.| {st.mean(abs(x) for x in sv):.2f}c; mean(need hand) {st.mean(r['hand']['need_c'] for r in rows if 'need_c' in r['hand']):.2f}c; corr(hand shift, survivor) {st.correlation(hd, sv):.2f}")
print("W anchor (self-referential): shift = 0 by construction, i.e. 0% survives; D anchor with margin = I1: survivor =", f"{st.mean(abs(x) for x in sv):.2f}c mean |shift| vs need median {st.median(r['I1']['need_c'] for r in rows if 'need_c' in r['I1']):.2f}c")
out["decomp"] = {"n": len(mp), "mean_abs_hand": round(st.mean(abs(x) for x in hd), 3), "mean_abs_margin_part": round(st.mean(abs(x) for x in mp), 3), "mean_abs_survivor": round(st.mean(abs(x) for x in sv), 3)}
json.dump(out, open("04_identifiability.json", "w"), indent=1, default=str)
