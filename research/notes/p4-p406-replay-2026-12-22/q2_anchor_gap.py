"""Q2 (desk request 3): the nightly anchor gap and a weekly (W) anchor.

Run from the repo root:  python3 research/notes/p4-p406-replay-2026-12-22/q2_anchor_gap.py
A  gap accounting: hours per UTC day with no usable daily anchor, by reason, and whether an open W / the M ladder exists.
B  self-reference test: anchor on W-28 and evaluate W-28 (and every rung's fair) -> shift, fair vs mid, candidates.
C  the W anchor in the gap: the bot only knows D and W ladders, so what could a W anchor trade? (events beyond it)
   and, if the monthly ladder were added to the bot's event set, M-31 under the W anchor vs the D anchor.
D  the discontinuity: D-anchored vs W-anchored centre of the same target at the same frame (when both exist), the step at
   D close (D -> W at 05:27Z) and at the next listing, and a stale-D carry through the gap for W-28 (the held book's rung).
Same no-look-ahead harness as q1 (common.py)."""
import collections
import datetime
import json
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent
G = C.G
D_CLOSE_H = 4 + 59 / 60.0       # 04:59Z, from the market close fields


def mk_ctx(fr, i):
    return C.Ctx(fr, i, {})


def gate_for(ctx, bot, e, shift, need):
    p = bot.p
    if e["close"] - ctx.now < p.min_close_h * 3600.0:
        return "close_soon", []
    if abs(shift) < need:
        return "shift_small", []
    if abs(shift) > p.max_gap:
        return "gap_too_big", []
    cand = bot.candidates(ctx, e, shift)
    return ("edge_small" if not cand else "would_trade"), cand


def main():
    fr = C.load_frames()
    bot = C.make_bot({})
    res = {"A": {}, "B": {}, "C": [], "D": {}}
    log = []
    P = lambda *a: log.append(" ".join(str(x) for x in a))   # noqa: E731

    # ------------------------------------------------------------------ A: gap accounting
    states = []        # (ts, state)  state in anchored | daily_no_crossing | no_open_daily
    open_info = []     # D/W/M listing windows from the market fields
    windows = {}
    for i, f in enumerate(fr):
        ctx = mk_ctx(fr, i)
        evs = C.all_events(ctx)
        for ev, e in evs.items():
            w = windows.setdefault(ev, [e["ser"], min(m.open for m in e["ms"]), e["close"], f["ts"], f["ts"]])
            w[3], w[4] = min(w[3], f["ts"]), max(w[4], f["ts"])
        a, why = C.daily_anchor(ctx, evs)
        wa, wwhy = C.weekly_anchor(ctx, evs)
        ma = [e for e in evs.values() if e["ser"] == "KXAAAGASM" and e["close"] > ctx.now]
        states.append({"ts": f["ts"], "t": C.T(f["ts"]), "day": C.T(f["ts"], "%m-%d"), "d": "anchored" if a else why, "w": "anchored" if wa else wwhy,
                       "w_x": None if wa is None else round(wa["x"], 4), "w_day": None if wa is None else wa["day"], "m_open": bool(ma)})
    P("== A. gap accounting ==")
    P("D/W/M listing windows seen in the frames (series, open, close, first frame, last frame; UTC):")
    for ev, (ser, o, c, a0, a1) in sorted(windows.items(), key=lambda kv: kv[1][1]):
        P(f"  {ev[2:]:22s} open {C.T(o)}  close {C.T(c)}  frames {C.T(a0)} .. {C.T(a1)}")
    dopen = sorted(w[1] for w in windows.values() if w[0] == "KXAAAGASD")
    dclose = sorted(w[2] for w in windows.values() if w[0] == "KXAAAGASD")
    gaps = [(c, o) for c in dclose for o in dopen if o > c and not any(c < o2 < o for o2 in dopen)]
    for c, o in gaps:
        P(f"  D close {C.T(c)} -> next D listing {C.T(o)}: {(o - c) / 3600:.2f} h with no open daily ladder (clock)")
    res["A"]["clock_gap_h"] = [round((o - c) / 3600, 2) for c, o in gaps]
    per = collections.OrderedDict()
    med_dt = statistics.median((b["ts"] - a["ts"]) / 3600.0 for a, b in zip(states, states[1:]))
    for s0, s1 in zip(states, states[1:] + [None]):
        dt = med_dt if s1 is None else (s1["ts"] - s0["ts"]) / 3600.0      # the last frame stands for one median interval
        d = per.setdefault(s0["day"], collections.Counter())
        d["frames"] += 1
        d["h"] += dt
        d["d_" + s0["d"]] += 1
        d["h_" + s0["d"]] += dt
        d["w_" + s0["w"]] += 1
        if s0["d"] != "anchored":
            d["gapw_" + s0["w"]] += 1
    P("\nper UTC day (frames ~30.6 min apart; hours = the interval each frame stands for, the last frame one median interval; 12-19 and 12-22 are partial days):")
    P("day    frames  hours | D anchored fr/h | D no_open_daily fr/h | D open but no crossing fr/h | in the non-anchored frames: W anchored / W no crossing / no open W")
    for day, d in per.items():
        P(f"{day}  {d['frames']:5d} {d['h']:6.2f} | {d['d_anchored']:3d} {d['h_anchored']:5.2f} | {d['d_no_open_daily']:3d} {d['h_no_open_daily']:5.2f} | "
          f"{d['d_daily_no_crossing']:3d} {d['h_daily_no_crossing']:5.2f} | {d['gapw_anchored']:3d} / {d['gapw_weekly_no_crossing']:3d} / {d['gapw_no_open_weekly']:3d}")
    res["A"]["per_day"] = {k: dict(v) for k, v in per.items()}

    # ------------------------------------------------------------------ B/C/D: model on frames where a W (and M) exists
    P("\n== B. self-reference test: anchor = W-28 crossing, target = W-28 ==")
    rows = []
    for i, f in enumerate(fr):
        ctx = mk_ctx(fr, i)
        evs = C.all_events(ctx)
        curve = G.wholesale_curve(ctx)
        d_anc, _ = C.daily_anchor(ctx, evs)
        w_anc, _ = C.weekly_anchor(ctx, evs)
        rows.append((i, ctx, evs, curve, d_anc, w_anc))
    mx = 0.0
    nfr = 0
    maxabs_fair = 0.0
    cands = 0
    for i, ctx, evs, curve, d_anc, w_anc in rows:
        if w_anc is None or w_anc["ev"] not in evs or not w_anc["ev"].endswith("26DEC28"):
            continue
        e = evs[w_anc["ev"]]
        for mg in (0.75, 0.93):
            ev = C.eval_event(ctx, bot, e, w_anc, curve, mg)
            if ev is None:
                continue
            nfr += 1
            mx = max(mx, abs(ev["shift"]))
            for k, v, m in e["rows"]:
                if v is not None and 0.02 < v < 0.98:          # probit() clips at 0.01/0.99 so a 0.995 mid maps to 0.99; interior rungs are exact
                    maxabs_fair = max(maxabs_fair, abs(ev["fairs"][m.id] - v))
            cands += len(bot.candidates(ctx, e, ev["shift"]))
    P(f"  frames x margins evaluated {nfr}: max |shift| = {mx:.12f}, max |fair - rung mid| over rungs with 0.02<mid<0.98 = {maxabs_fair:.12f}, rungs passing the entry test = {cands}")
    P("  => with the W anchor on the W ladder itself the model centre IS the ladder's own crossing (carry_forward over 0 days returns the anchor), every fair equals the market's mid: zero edge by construction.")
    res["B"] = {"frames_x_margins": nfr, "max_abs_shift": mx, "max_abs_fair_minus_mid": maxabs_fair, "candidates": cands}
    # and what that means for the held book: held-side edge vs mid = 0 so the exit test (-(hs+fee)) never fires and nothing is bought: a no-op, not a view.

    P("\n== C. what a W anchor can trade in the gap ==")
    gapf = [(i, ctx, evs, curve, d, w) for i, ctx, evs, curve, d, w in rows if d is None and ctx.now >= 1797724800]
    # events beyond a W anchor, D/W set only (what the bot knows) and with M added
    cnt = collections.Counter()
    for i, ctx, evs, curve, d, w in gapf:
        if w is None:
            cnt["no W anchor"] += 1
            continue
        beyond_dw = [ev for ev, e in evs.items() if e["ser"] in ("KXAAAGASD", "KXAAAGASW") and e["close"] > ctx.now and 0 < e["day"] - w["day"] <= bot.p.max_days]
        beyond_m = [ev for ev, e in evs.items() if e["ser"] == "KXAAAGASM" and e["close"] > ctx.now and 0 < e["day"] - w["day"] <= bot.p.max_days]
        cnt["W anchor, D/W events beyond: %d" % len(beyond_dw)] += 1
        cnt["W anchor, M events beyond: %d" % len(beyond_m)] += 1
    for k, v in sorted(cnt.items()):
        P(f"  {k}: {v} frames")
    res["C_counts"] = dict(cnt)
    P("  (gap frames = frames with no open daily ladder or no daily crossing, from 12-20 01:00Z on; the bot's own `open_events` only keeps series KXAAAGASD/KXAAAGASW.)")

    P("\n== C2/D. M-31 as the tradable target (NOT in the bot today): W-anchored vs D-anchored centre, both margins ==")
    P("(printed: the 12-22 and 12-20 gaps and the frames around them, both margins per line; every frame is in q2_anchor_gap.json['C2'])")
    P("tick        | D anch | W anch (event date) | M31 x  || margin 0.75: D-anch mu shift gate ; W-anch mu shift gate || margin 0.93: D-anch mu shift gate ; W-anch mu shift gate")
    dd = []
    for i, ctx, evs, curve, d, w in rows:
        m_ev = [ev for ev, e in evs.items() if e["ser"] == "KXAAAGASM" and e["close"] > ctx.now]
        if not m_ev or ctx.now < 1797724800:
            continue
        e = evs[sorted(m_ev, key=lambda ev: evs[ev]["close"])[0]]
        if G.crossing(e["rows"]) is None:
            continue
        line = {}
        for mg in (0.75, 0.93):
            rec = {"t": C.T(ctx.now), "margin": mg, "m_x": round(G.crossing(e["rows"])["x"], 4)}
            for tag, anc in (("D", d), ("W", w)):
                if anc is None or anc["day"] >= e["day"]:
                    rec[tag] = None
                    continue
                ev = C.eval_event(ctx, bot, e, anc, curve, mg)
                if ev is None:
                    rec[tag] = None
                    continue
                g, cand = gate_for(ctx, bot, e, ev["shift"], ev["need"])
                rec[tag] = {"x": round(anc["x"], 4), "day": anc["day"], "mu": round(ev["mu"], 4), "shift": round(ev["shift"], 4), "need": round(ev["need"], 4), "gate": g,
                            "cand": [(m.id[-6:], round(ed, 3)) for ed, m, ask, fair, dep in cand]}
            dd.append(rec)
            line[mg] = rec
        t = line[0.93]["t"]
        show = ("12-22 04:00" <= t <= "12-22 23:59") or ("12-20 04:00" <= t <= "12-20 14:00") or ("12-21 04:00" <= t <= "12-21 16:00")
        if show:
            f = lambda r: "   n/a          " if r is None else f"{r['mu']:.4f} {r['shift'] * 100:+5.2f}c {r['gate']:11s}"   # noqa: E731
            wd = line[0.93]["W"]
            wtxt = "  -  " if not wd else f"{wd['x']} ({datetime.date.fromordinal(wd['day']).strftime('%m-%d')})"
            P(f"{t} | {line[0.93]['D']['x'] if line[0.93]['D'] else '  -  '} | {wtxt} | {line[0.93]['m_x']} || {f(line[0.75]['D'])} ; {f(line[0.75]['W'])} || {f(line[0.93]['D'])} ; {f(line[0.93]['W'])}")
    res["C2"] = dd

    # ------------------------------------------------------------------ discontinuity statistics
    P("\n== D. discontinuity statistics ==")
    both = [r for r in dd if r["D"] and r["W"]]
    for mg in (0.75, 0.93):
        diffs = [(r["D"]["mu"] - r["W"]["mu"]) * 100 for r in both if r["margin"] == mg]
        if diffs:
            P(f"  margin {mg}: M-31 centre D-anchor minus W-anchor over {len(diffs)} frames where both anchors exist: mean {statistics.mean(diffs):+.2f}c sd {statistics.pstdev(diffs):.2f}c min {min(diffs):+.2f}c max {max(diffs):+.2f}c")
            sd_ = [(r["D"]["shift"] - r["W"]["shift"]) * 100 for r in both if r["margin"] == mg]
            P(f"     M-31 shift (centre - M crossing) under D {statistics.mean(r['D']['shift'] * 100 for r in both if r['margin'] == mg):+.2f}c vs under W {statistics.mean(r['W']['shift'] * 100 for r in both if r['margin'] == mg):+.2f}c on average; gates D: "
              f"{dict(collections.Counter(r['D']['gate'] for r in both if r['margin'] == mg))} W: {dict(collections.Counter(r['W']['gate'] for r in both if r['margin'] == mg))}")
    res["D"]["both_n"] = len(both) // 2
    # the step at D close, from the previous frame to the first gap frame
    P("\n  steps across transitions (centre of M-31 at margin 0.93; last frame of one regime -> first frame of the next):")
    by = {(r["t"], r["margin"]): r for r in dd}
    ts_list = [C.T(f["ts"]) for f in fr]
    for a_t, b_t, what in (("12-22 04:57", "12-22 05:27", "12-22 D close -> gap, anchor D-22 -> W-28"),
                           ("12-20 12:49", "12-20 13:19", "12-20 gap -> D-21 listing, anchor W-21 -> D-21")):
        ra, rb = by.get((a_t, 0.93)), by.get((b_t, 0.93))
        if not ra or not rb:
            P(f"  {what}: M ladder had no crossing/event on one side")
            continue
        sa = ra["D"] or ra["W"]
        sb = rb["D"] or rb["W"]
        P(f"  {what}: {a_t} anchor x {sa['x']} mu(M31) {sa['mu']} | {b_t} anchor x {sb['x']} mu(M31) {sb['mu']} | step {(sb['mu'] - sa['mu']) * 100:+.2f}c, M crossing moved {(rb['m_x'] - ra['m_x']) * 100:+.2f}c")
    P("  12-21 gap -> 12-21 13:05 D-22 listing: no W ladder exists in that gap (W-21 closed 04:59Z, W-28 listed 15:15Z), so there is no W anchor to compare.")
    P("  12-22 gap -> D-23 listing (13:00Z): not yet recorded (last synced frame 12:07Z).")

    # same-date identity: W-21 and D-21 settle on the same print and close together, so their crossings should agree
    ident = []
    for i, ctx, evs, curve, d, w in rows:
        if d is not None and w is not None and d["day"] == w["day"]:
            ident.append((ctx.now, w["x"] - d["x"]))
    if ident:
        v = [x * 100 for _t, x in ident]
        P(f"\n  same-date identity, W-21 vs D-21 (same AAA print, same close): {len(v)} frames, W crossing minus D crossing mean {statistics.mean(v):+.2f}c sd {statistics.pstdev(v):.2f}c min {min(v):+.2f}c max {max(v):+.2f}c")
        res["D"]["same_date_W_minus_D_c"] = {"n": len(v), "mean": statistics.mean(v), "sd": statistics.pstdev(v), "min": min(v), "max": max(v)}
    # the model centre OF W-28 at the D -> W switch (what the held book's rung would be judged against)
    byi = {C.T(ctx.now): (ctx, evs, curve, d, w) for i, ctx, evs, curve, d, w in rows}
    for mg in (0.75, 0.93):
        c0, e0, cu0, d0, _w0 = byi["12-22 04:57"]
        c1, e1, cu1, _d1, w1 = byi["12-22 05:27"]
        ev0 = C.eval_event(c0, bot, e0["K:KXAAAGASW-26DEC28"], d0, cu0, mg)
        P(f"  margin {mg}: centre of W-28 at 04:57 under the D-22 anchor {ev0['mu']:.4f} (ladder {ev0['x']:.4f}, shift {ev0['shift'] * 100:+.2f}c); "
          f"at 05:27 under the W-28 anchor the centre is the ladder itself {w1['x']:.4f} (shift 0): step {(w1['x'] - ev0['mu']) * 100:+.2f}c")
        res["D"][f"w28_centre_step_m{mg}"] = round((w1["x"] - ev0["mu"]) * 100, 3)

    # ------------------------------------------------------------------ the held rung through the gap: stale-D carry
    P("\n== D2. W-28 through the gap with a stale-D anchor (the last D crossing seen, 04:57Z), pure signal (empty book) ==")
    last_d = None
    stale_rows = []
    for i, ctx, evs, curve, d, w in rows:
        if d is not None:
            last_d = dict(d, ts=ctx.now)
        if ctx.now < C.FIRST_FILL_TS - 1 or d is not None:
            continue
        e = evs.get("K:KXAAAGASW-26DEC28")
        if e is None or last_d is None:
            continue
        for mg in (0.75, 0.93):
            ev = C.eval_event(ctx, bot, e, last_d, curve, mg)
            g, cand = gate_for(ctx, bot, e, ev["shift"], ev["need"])
            stale_rows.append({"t": C.T(ctx.now), "margin": mg, "age_h": round((ctx.now - last_d["ts"]) / 3600, 2), "mu": round(ev["mu"], 4), "x": round(ev["x"], 4), "shift": round(ev["shift"], 4),
                               "need": round(ev["need"], 4), "gate": g, "cand": [(m.id[-6:], round(ed, 3)) for ed, m, ask, fair, dep in cand]})
    for mg in (0.75, 0.93):
        sr = [r for r in stale_rows if r["margin"] == mg]
        P(f"  margin {mg}: {len(sr)} gap frames; gate counts {dict(collections.Counter(r['gate'] for r in sr))}; mu constant {sorted(set(r['mu'] for r in sr))}; "
          f"shift range {min(r['shift'] for r in sr) * 100:+.2f}c .. {max(r['shift'] for r in sr) * 100:+.2f}c; need {min(r['need'] for r in sr) * 100:.2f}c .. {max(r['need'] for r in sr) * 100:.2f}c")
        for r in sr:
            P(f"    {r['t']} age {r['age_h']:4.1f}h mu {r['mu']} W28 x {r['x']} shift {r['shift'] * 100:+.2f}c need {r['need'] * 100:.2f}c -> {r['gate']} {r['cand']}")
    res["D2"] = stale_rows
    json.dump(res, open(OUT / "q2_anchor_gap.json", "w"), indent=1, default=str)
    txt = "\n".join(log)
    open(OUT / "q2_anchor_gap.txt", "w").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
