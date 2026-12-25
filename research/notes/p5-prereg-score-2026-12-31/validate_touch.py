#!/usr/bin/env python3
"""Validation of score_touch.py (PROTOCOL_touch.md): (a) the pipeline on the one settled race KXWTIHIT 73V81,
(b) the reflection formula (and the race formula) against a Monte Carlo with one-minute monitoring,
(c) the venue-print vs perp feed gap per underlying and its worst case against the touch-vs-terminal package.
Paper only; read-only on data/. Writes validation_touch.json next to itself and prints everything.
Run: python3 validate_touch.py [a] [b] [c]   (default all)"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_touch as st  # noqa: E402
from engine import panel  # noqa: E402

OUT = {}
RACE_ID = "K:KXWTIHIT-30DEC272359-73V81-YES"


def part_a():
    print("=" * 100 + "\n(a) pipeline on the settled race %s\n" % RACE_ID + "=" * 100)
    w = st.World()
    oc = panel.outcomes(st.DATA)
    o = oc[RACE_ID]
    print("outcome: yes_payout %s, engine settle ts %s (%s). Scheduled close %s. Contract open %s." % (o[0], o[1], st.iso(o[1]), st.iso(w.info[RACE_ID]["close"]), st.iso(w.info[RACE_ID]["open"])))
    print("anchor class by protocol: %s (settled %.1f days before the scheduled close)" % (st.anchors(w, RACE_ID, oc)[1], (w.info[RACE_ID]["close"] - o[1]) / 86400))
    cr = json.load(open(st.ROOT / "research/notes/p5-race-settlement-2026-12-25-scripts/connector_reads.json"))
    ct = cr["KXWTIHIT-30DEC272359-73V81-YES"]["close_time"]
    ct_ts = time.mktime(time.strptime(ct, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    # time.mktime is local; make it UTC-safe
    import calendar
    ct_ts = calendar.timegm(time.strptime(ct, "%Y-%m-%dT%H:%M:%SZ"))
    res = {}
    for label, anchor in (("protocol anchor = engine settle ts %s" % st.iso(o[1]), o[1]), ("sensitivity: anchor = connector close_time %s (note p5-race-settlement)" % ct, float(ct_ts))):
        print("\n--- %s ---" % label)
        print("%-6s %-17s %-6s %-7s %-7s %-6s %-22s %-14s %-6s %-9s %-4s %-9s" % ("h", "frame", "stale", "S", "sigma", "n_pts", "P lo/c/hi (YES=73 first)", "price(sided)", "seen", "src", "y", "stratum"))
        rows = []
        for h in st.HORIZONS:
            r = st.make_row(w, RACE_ID, h, anchor, "early")
            rows.append(r)
            if "frame_ts" not in r or "S" not in r:
                print("T-%-4d no row: %s (target %s)" % (h, r.get("skip"), st.iso(r["target"])))
                continue
            pl = "undefined (%s)" % r["no_model"] if r["P_c"] is None else "%.4f / %.4f / %.4f" % (r["P_lo"], r["P_c"], r["P_hi"])
            print("T-%-4d %-17s %-6.0f %-7.2f %-7.3f %-6s %-22s %-14s %-6s %-9s %-4s %-9s" % (h, st.iso(r["frame_ts"]), r["stale_min"], r["S"], r["sigma"] or float("nan"), r["n_pts"], pl,
                  "%.3f (%s)" % (r["price"], r["sided"]) if r["price"] is not None else "-", "SEEN" if r["seen"] else "no", r["seen_src"], int(o[0]), r["stratum"]))
            if r["P_c"] is not None:
                print("        Brier model %.5f vs market %.5f; bias model %+.4f market %+.4f; YES edge %s NO edge %s; vs 6c hurdle: %s" % (
                    (r["P_c"] - o[0]) ** 2, (r["price"] - o[0]) ** 2, r["P_c"] - o[0], r["price"] - o[0], "%.4f" % r["edge_y"] if r["edge_y"] is not None else "-", "%.4f" % r["edge_n"] if r["edge_n"] is not None else "-",
                    "clears" if any(e is not None and e >= 0.06 for e in (r["edge_y"], r["edge_n"])) else "no row clears"))
        res[label] = rows
    # every recorded frame: flag and model state
    idx = w.index[RACE_ID]
    info = w.info[RACE_ID]
    n_seen = n_def = n_beyond = 0
    best = None
    first_seen_cand = None
    for i in idx:
        fr = w.frames[i]
        rw = st.make_row(w, RACE_ID, 0, fr["ts"], "early")
        n_seen += bool(rw["seen"])
        if rw["P_c"] is not None:
            n_def += 1
            if rw["edge_y"] is not None and (best is None or rw["edge_y"] > best[0]):
                best = (rw["edge_y"], st.iso(fr["ts"]), rw["S"], rw["P_lo"], rw["ya"])
        elif rw["no_model"] == "beyond":
            n_beyond += 1
    print("\nAll %d recorded frames of the race (12-19 23:36Z .. 12-21 15:07Z): already-seen flag fires on %d; model defined on %d (S inside both barriers), undefined 'beyond' on %d; best YES edge among defined frames (worst of bracket, after fee) = %s" % (len(idx), n_seen, n_def, n_beyond, ("%.4f at %s S %.2f P_lo %.4f ya %.2f" % best) if best else "none"))
    perp = w.perps["WTI"]
    hi, lo, src = perp.extremes(info["open"], o[1], ())
    print("Perp WTI hourly candles since the contract open up to the settle: max high %.2f, min low %.2f (source %s); barrier 81 / 73. First candle with high >= 81:" % (hi, lo, src), end=" ")
    for k, (t, hv) in enumerate(zip(perp.cand_t, perp.cand_hi)):
        if t > info["open"] and hv >= 81:
            print(st.iso(t), "high", hv)
            break
    OUT["a"] = {"frames": len(idx), "seen_frames": n_seen, "defined": n_def, "beyond": n_beyond, "best_yes_edge": best}
    return w


def mc_when(S, B, T_days, sigma, n, seed, up=True):
    """Exact one-minute-monitored martingale GBM (log drift -sigma^2/2): P(any minute close >= B before T)."""
    rng = np.random.default_rng(seed)
    steps = int(round(T_days * 1440))
    dt = 1.0 / (365 * 1440)
    lb = math.log(B / S)
    hit = np.zeros(n, bool)
    x = np.zeros(n)
    mu, sg = -0.5 * sigma ** 2 * dt, sigma * math.sqrt(dt)
    chunk = max(10, min(120, int(3e7 / n)))
    done = 0
    while done < steps:
        k = min(chunk, steps - done)
        inc = mu + sg * rng.standard_normal((n, k))
        path = x[:, None] + np.cumsum(inc, axis=1)
        hit |= (path.max(axis=1) >= lb) if up else (path.min(axis=1) <= lb)
        x = path[:, -1]
        done += k
    p = hit.mean()
    return p, math.sqrt(p * (1 - p) / n)


def mc_race(S, A, B, T_days, sigma, n, seed):
    """Exact one-minute-monitored martingale GBM: P(A first, before T) with A the first barrier; no hit by T counts as neither."""
    rng = np.random.default_rng(seed)
    steps = int(round(T_days * 1440))
    dt = 1.0 / (365 * 1440)
    la, lb_ = math.log(A / S), math.log(B / S)
    x = np.zeros(n)
    res = np.zeros(n, int)  # 0 undecided, 1 A first, 2 B first
    mu, sg = -0.5 * sigma ** 2 * dt, sigma * math.sqrt(dt)
    chunk = max(10, min(120, int(3e7 / n)))
    done = 0
    while done < steps:
        k = min(chunk, steps - done)
        inc = mu + sg * rng.standard_normal((n, k))
        path = x[:, None] + np.cumsum(inc, axis=1)
        ha = (path >= la) if la > 0 else (path <= la)
        hb = (path >= lb_) if lb_ > 0 else (path <= lb_)
        und = res == 0
        ia = np.where(ha.any(axis=1), ha.argmax(axis=1), k + 1)
        ib = np.where(hb.any(axis=1), hb.argmax(axis=1), k + 1)
        res[und & (ia < ib) & (ia <= k)] = 1
        res[und & (ib < ia) & (ib <= k)] = 2
        res[und & (ia == ib) & (ia <= k)] = 1
        x = path[:, -1]
        done += k
    # note: after a decision the path keeps going, but res is only written while undecided
    decided = res > 0
    return float((res == 1).mean()), math.sqrt(0.25 / n), float(decided.mean())


def part_b():
    print("\n" + "=" * 100 + "\n(b) formula vs Monte Carlo, exact one-minute monitoring, martingale GBM (driftless price)\n" + "=" * 100)
    cases = [  # S, B, T days, sigma, n, label
        (80.5, 85.0, 1.0, 0.31, 1000000, "WTI-like, 5.6% away, 1 d"),
        (80.5, 90.0, 6.34, 0.27, 300000, "WTI Jan 90 rung, 6.34 d (the live rung)"),
        (3640.9, 3800.0, 3.0, 0.19, 400000, "gold 4.4% away, 3 d"),
        (42.6, 45.0, 2.0, 0.35, 400000, "silver 5.6% away, 2 d"),
        (80.5, 80.9, 0.25, 0.31, 400000, "WTI 0.5% away, 6 h (shift matters most)"),
        (80.5, 75.0, 2.0, 0.31, 400000, "WTI down-touch 75, 2 d"),
        (3640.9, 3700.0, 1.0, 0.19, 400000, "gold 1.6% away, 1 d (p about 0.2)"),
    ]
    out = []
    print("%-44s %-9s %-9s %-9s %-7s %-8s %-9s" % ("case", "formula", "no-shift", "MC", "SE", "z(form)", "z(noshift)"))
    for k, (S, B, T, sg, n, lbl) in enumerate(cases):
        up = B > S
        m, se = mc_when(S, B, T, sg, n, 100 + k, up)
        f = st.p_touch_when(S, B, T / 365.0, sg, up)
        # continuous (no shift) formula: same formula with the one-minute shift removed
        c0 = st.SHIFT
        st.SHIFT = 0.0
        f0 = st.p_touch_when(S, B, T / 365.0, sg, up)
        st.SHIFT = c0
        z, z0 = (f - m) / se, (f0 - m) / se
        out.append({"case": lbl, "formula": f, "no_shift": f0, "mc": m, "se": se, "z": z, "z_noshift": z0, "n": n})
        print("%-44s %-9.5f %-9.5f %-9.5f %-7.5f %-+8.2f %-+9.2f %s" % (lbl, f, f0, m, se, z, z0, "OK (<=1.5)" if abs(z) <= 1.5 else "OUTSIDE 1.5 SE"))
    OUT["b_when"] = out
    # race
    rc = [(3640.9, 3500.0, 3850.0, 2.0, 0.19, 60000, "gold race 3500V3850, 2 d"), (81.0 - 0.6, 73.0, 81.0, 3.0, 0.31, 60000, "WTI race 73V81 at 80.4, 3 d"),
          (42.6, 40.0, 45.0, 3.0, 0.35, 60000, "silver race 40V45, 3 d"),
          (42.6, 40.0, 45.0, 10.0, 0.35, 60000, "silver race 40V45, 10 d (more decided)"),
          (3640.9, 3500.0, 3850.0, 8.0, 0.30, 60000, "gold race 3500V3850, 8 d, vol 0.30")]
    print("\nRace (A first before T; the formula returns P(A first, before the deadline)):")
    print("%-34s %-9s %-9s %-7s %-8s %-9s" % ("case", "formula", "MC", "SE", "z", "decided by T"))
    ro = []
    for k, (S, A, B, T, sg, n, lbl) in enumerate(rc):
        m, se, dec = mc_race(S, A, B, T, sg, n, 500 + k)
        f = st.p_race(S, A, B, T / 365.0, sg)
        z = (f - m) / se
        ro.append({"case": lbl, "formula": f, "mc": m, "se": se, "z": z, "decided": dec})
        print("%-34s %-9.5f %-9.5f %-7.5f %-+8.2f %-9.3f %s" % (lbl, f, m, se, z, dec, "OK (<=1.5)" if abs(z) <= 1.5 else "OUTSIDE 1.5 SE"))
    OUT["b_race"] = ro
    # identity with the strategy code
    try:
        from strategies.p5_path.p5_when_touch import WhenTouch
        from strategies.p5_path.p5_touch_race_m1 import TouchRaceM1
        d1 = max(abs(st.p_touch_when(S, B, T / 365.0, sg) - WhenTouch.p_touch(S, B, T / 365.0, sg, 60.0)) for S, B, T, sg in
                 [(80.5, 90, 6.3, 0.27), (80.5, 85, 1, 0.31), (3640.9, 3800, 3, 0.19), (42.6, 45, 2, 0.35), (80.5, 80.9, 0.25, 0.31)])
        m1 = TouchRaceM1.__new__(TouchRaceM1)
        d2 = 0.0
        for S, A, B, T, sg in [(3640.9, 3500, 3850, 370 / 365.0, 0.19), (80.4, 73, 81, 1.0, 0.31)]:
            c = st.shift_c(sg)
            # strategy race has no minute shift: compare with the shift switched off
            c0 = st.SHIFT
            st.SHIFT = 0.0
            mine = st.p_race(S, A, B, T, sg)
            st.SHIFT = c0
            theirs = TouchRaceM1.race(m1, S, A, B, T, sg)
            d2 = max(d2, abs(mine - theirs))
        print("\nIdentity with the strategies' own code: max |p_touch_when - WhenTouch.p_touch| = %.2e; max |p_race (shift off) - TouchRaceM1.race| = %.2e" % (d1, d2))
        OUT["b_identity"] = {"when": d1, "race_noshift": d2}
    except Exception as e:  # pragma: no cover
        print("identity check skipped:", repr(e))


def part_c(w=None):
    print("\n" + "=" * 100 + "\n(c) venue settlement print vs the perp's hourly candle close nearest the print time\n" + "=" * 100)
    w = w or st.World()
    gaps = st.feed_gaps(w)
    print("pairs kept: %d (print minus perp, dollars; bp of the perp). Observation time = the event's close; candle END stamp nearest it, within 35 min, not frozen.\n" % len(gaps))
    cj = json.load(open(st.DATA / "cache" / "perp_candles.json"))["candles"]
    res = {}
    print("%-8s %-12s %-4s %-9s %-8s %-9s %-9s | %-9s %-9s %-9s %-9s | %s" % ("und", "series", "n", "mean $", "sd $", "min $", "max $", "mean bp", "sd bp", "min bp", "max bp", "interp mean/sd/min/max $ (n)"))
    for und in ("WTI", "GOLD", "SILVER", "BRENT"):
        for series in [None] + sorted({g["series"] for g in gaps if g["und"] == und}):
            gg = [g for g in gaps if g["und"] == und and (series is None or g["series"] == series)]
            if not gg:
                continue
            s, b, ip = st.gap_stats(gg), st.gap_stats(gg, "gap_bp"), st.gap_stats(gg, "gap_interp")
            print("%-8s %-12s %-4d %-+9.3f %-8.3f %-+9.3f %-+9.3f | %-+9.1f %-9.1f %-+9.1f %-+9.1f | %s" % (und, series or "ALL", s["n"], s["mean"], s["sd"] or float("nan"), s["min"], s["max"], b["mean"], b["sd"] or float("nan"), b["min"], b["max"],
                  ("%+.3f / %.3f / %+.3f / %+.3f (%d)" % (ip["mean"], ip["sd"] or float("nan"), ip["min"], ip["max"], ip["n"])) if ip["n"] else "-"))
            res["%s/%s" % (und, series or "ALL")] = {"dollars": s, "bp": b, "interp": ip}
    # timing-noise reference: hourly perp move sd (dollars) x sqrt(mean |dt|/1h)
    print("\nTiming-noise reference (the nearest-candle method misses the print time by |dt|; a perp that moves sd_h dollars an hour adds noise sd = sd_h*sqrt(mean|dt|/1h)):")
    noise = {}
    for und in ("WTI", "GOLD", "SILVER", "BRENT"):
        gg = [g for g in gaps if g["und"] == und]
        if not gg or und not in w.perps:
            continue
        pr = w.perps[und]
        c = cj[st.PERP[und]]
        px = [(t, cl / pr.cs) for t, o, h, l, cl, v in c]
        d = [px[i + 1][1] - px[i][1] for i in range(len(px) - 1) if px[i + 1][0] - px[i][0] == 3600]
        sdh = float(np.std(d, ddof=1))
        mdt = float(np.mean([abs(g["dt_s"]) for g in gg])) / 3600.0
        nz = sdh * math.sqrt(mdt)
        obs = st.gap_stats(gg)["sd"]
        resid = math.sqrt(max(0.0, obs ** 2 - nz ** 2))
        gi = [g for g in gg if g.get("gap_interp") is not None]
        nzi = sdh * math.sqrt(float(np.mean([(lambda w_: w_ * (1 - w_))((g["close"] % 3600) / 3600.0) for g in gi]))) if gi else None
        obsi = st.gap_stats(gi, "gap_interp")["sd"] if gi else None
        resid_i = math.sqrt(max(0.0, obsi ** 2 - nzi ** 2)) if gi and obsi else None
        noise[und] = {"sd_hourly_move": sdh, "mean_abs_dt_h": mdt, "timing_noise_sd": nz, "observed_sd": obs, "residual_sd": resid,
                      "interp_timing_noise_sd": nzi, "interp_observed_sd": obsi, "interp_residual_sd": resid_i}
        print("  %-7s hourly sd $%.3f, mean |dt| %.2f h -> timing-noise sd $%.3f; observed sd $%.3f -> residual (feed basis spread) sd ~$%.3f; interpolated: noise %s observed %s residual %s" % (
            und, sdh, mdt, nz, obs, resid, "-" if nzi is None else "$%.3f" % nzi, "-" if obsi is None else "$%.3f" % obsi, "-" if resid_i is None else "$%.3f" % resid_i))
    res["timing_noise"] = noise
    # worst case against the package payoff
    print("\nWorst case against the package YES(touch) + NO(terminal) at the same barrier (pays 0 only if print > B while the touch source never printed B):")
    pk = {}
    last = w.frames[-1]
    for und, B, wid, tid in (("WTI", 90.0, "K:KXWHENWTIHIT-90-14DEC261700-01JAN270000", "K:KXWTIDIRY-26DEC31H1430-T90"), ("GOLD", 4000.0, "K:KXWHENGOLDHIT-4000-14DEC261700-01JAN270000", "K:KXGOLDDIRY-26DEC31H1700-T4000")):
        gg = [g for g in gaps if g["und"] == und and g["series"] in ("KXWTIDIRY", "KXWTI", "KXWTIW", "KXGOLDD", "KXGOLDW", "KXGOLDDIRY", "KXGOLDMON")]
        s = st.gap_stats(gg)
        gplus = s["max"]
        S = last["p"][st.PERP[und]]["ref"] / w.perps[und].cs
        sig = w.perps[und].vol(last["ts"])[0]
        tt = (w.info[tid]["close"] - last["ts"]) / st.YEAR_S
        tw = (w.info[wid]["close"] - last["ts"]) / st.YEAR_S
        hi, lo, _ = w.perps[und].extremes(w.info[wid]["open"], last["ts"], w.fref.get(und, ()))
        print("\n  %s: B %.0f, perp S %.2f, 14d sigma %.3f, perp max high since open %.2f; measured print-perp over n=%d: mean %+.3f, sd %.3f, MAX %+.3f $ (%+.1f bp), MIN %+.3f." % (
            und, B, S, sig, hi, s["n"], s["mean"], s["sd"], gplus, gplus / S * 1e4, s["min"]))
        print("  Flip band: a package pays 0 only if the touch source's running max stays below %.0f while the venue print is above %.0f; with the measured +%.2f $ worst gap the perp's running max can end anywhere in [%.2f, %.0f) and the package still loses, i.e. a band of %.2f $ (%.2f%% of B) under the barrier." % (B, B, gplus, B - max(gplus, 0), B, max(gplus, 0), 100 * max(gplus, 0) / B))
        mcs = {}
        for off in ([0.0, 0.87] if und == "WTI" else [0.0]):
            r0 = st.package_mc(S, B, tt, tw, sig, hi, [g["gap"] for g in gg], offset=off, n=60000, seed=11)
            mcs[off] = r0
            print("  MC from the last frame (%s): touch source = perp - %.2f; print = perp(C_t) + gap bootstrapped from the %d measured gaps; P(package pays 0) = %.5f%%, mean payoff %.4f" % (st.iso(last["ts"]), off, s["n"], r0["P_zero"] * 100, r0["mean_payoff"]))
        # stress: constant worst gap
        r1 = st.package_mc(S, B, tt, tw, sig, hi, [gplus], offset=0.0, n=60000, seed=12)
        print("  MC, every print at the worst gap (+%.2f $) and touch source = perp: P(pays 0) = %.5f%%" % (gplus, r1["P_zero"] * 100))
        pk[und] = {"gap_max": gplus, "S": S, "sigma": sig, "mc": {str(k): v for k, v in mcs.items()}, "mc_worst_gap_const": r1}
    print("\n  Caveat (stated, not measured): the touch source is Pyth (PYTHOIL / 1OZGOLD / SILVER), not the perp. The one settled WTI race had the venue feed at least $0.87 BELOW the perp (race note), which would widen the WTI flip band by up to that amount; no Pyth series is stored, so print-minus-Pyth is unmeasured and the registered lock rule is therefore not satisfiable from the repo.")
    res["package"] = pk
    OUT["c"] = res


if __name__ == "__main__":
    which = set(sys.argv[1:]) or {"a", "b", "c"}
    w = None
    if "a" in which:
        w = part_a()
    if "b" in which:
        part_b()
    if "c" in which:
        part_c(w)
    (HERE / "validation_touch.json").write_text(json.dumps(st.jsonable(OUT), indent=1))
