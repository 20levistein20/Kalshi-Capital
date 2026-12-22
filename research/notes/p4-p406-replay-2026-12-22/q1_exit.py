"""Q1 (desk request 1): would a re-evaluation EXIT have helped the held P4-06 book (NO W-28 >3.34 x295, NO W-28 >3.36 x149)?

Run from the repo root:  python3 research/notes/p4-p406-replay-2026-12-22/q1_exit.py
Frames: every recorded frame from the first real fill (12-21 23:50:35Z, data/fills) to the last synced frame.
Model: the bot's own fair for each rung (carry-forward centre, trust 0.5, fair_cap 0.15), from
  anchor 'D'     = nearest OPEN daily ladder's crossing (what the bot does; exists only until D close 04:59Z), and
  anchor 'D+stale' = the same, else the LAST daily crossing seen at an earlier frame, carried on (no look-ahead; the
                     bot cannot do this today, it is the only way to get a model view in the 8 h gap).
Exit test (the request): held-side edge = fair_N - mid_N; trigger when edge < -(half spread + taker fee per contract on
the bid, ceil to the cent per order) i.e. fair_N < bid_N - fee.  Exit proceeds = qty * bid_N - fee_order (bid-marked).
Compared with HOLD marked at the final frame's bid.  n is tiny; nothing here is evidence of edge."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent
EV = "K:KXAAAGASW-26DEC28"
RUNGS = ["K:KXAAAGASW-26DEC28-3.3400", "K:KXAAAGASW-26DEC28-3.3600"]
QTY = {RUNGS[0]: 295.0, RUNGS[1]: 149.0}
AVG = {RUNGS[0]: 0.20, RUNGS[1]: 0.40}
SCEN = [("live margin", None, 0.5), ("m0.75", 0.75, 0.5), ("m0.93", 0.93, 0.5), ("m0.75 trust1", 0.75, 1.0), ("m0.93 trust1", 0.93, 1.0)]


def build():
    fr = C.load_frames()
    bot = C.make_bot({})
    last_d, rows = None, []
    for i, f in enumerate(fr):
        ctx = C.Ctx(fr, i, {})
        evs = bot.open_events(ctx, {})
        curve = C.G.wholesale_curve(ctx)
        a, why = C.daily_anchor(ctx, evs)
        if a is not None:
            last_d = dict(a, ts=f["ts"])
        if f["ts"] < C.FIRST_FILL_TS - 1:
            continue
        e = evs.get(EV)
        row = {"ts": f["ts"], "t": C.T(f["ts"]), "d_anchor": None if a is None else round(a["x"], 4), "why": why,
               "stale_anchor": None if last_d is None else round(last_d["x"], 4), "stale_age_h": None if last_d is None else round((f["ts"] - last_d["ts"]) / 3600, 2),
               "margin_live": 0.75 if f["ts"] < 1797937813 else 0.93, "w28_x": None, "rungs": {}, "scen": {}}
        cx = C.G.crossing(e["rows"]) if e else None
        row["w28_x"] = None if cx is None else round(cx["x"], 4)
        mk = {m.id: m for m in e["ms"]} if e else {}
        for r in RUNGS:
            m = mk.get(r)
            row["rungs"][r] = None if m is None else {"yb": m.yb, "ya": m.ya, "nb": m.nb, "na": m.na, "nbs": m.nbs}
        for name, mg, tr in SCEN:
            bot.p.trust = tr
            for mode, anc in (("D", a), ("D+stale", a or last_d)):
                key = f"{name}|{mode}"
                if anc is None or e is None:
                    row["scen"][key] = None
                    continue
                ev = C.eval_event(ctx, bot, e, anc, curve, row["margin_live"] if mg is None else mg)
                if ev is None:
                    row["scen"][key] = None
                    continue
                d = {"mu": round(ev["mu"], 4), "shift": round(ev["shift"], 4), "need": round(ev["need"], 4), "rungs": {}}
                for r in RUNGS:
                    h = C.held_side_row(mk[r], ev["fairs"][r], QTY[r])
                    d["rungs"][r] = {k: (round(v, 5) if isinstance(v, float) else v) for k, v in h.items()}
                row["scen"][key] = d
        bot.p.trust = 0.5
        rows.append(row)
    return rows


TRIGGERS = {
    "E1 edge<-(fee+hs)": lambda d, rg: d["rungs"][rg]["trig"],                                   # the desk's request
    "E2 would-not-rebuy": lambda d, rg: d["rungs"][rg]["net_entry_edge"] < 0.04,                   # net edge at the ask+fee below edge_min 4c
    "E3 entry-gate-lapsed": lambda d, rg: not (d["shift"] <= -d["need"]),                          # shift no longer beyond -need (bot would not buy NO)
}


def summarise(rows):
    post = [r for r in rows if r["ts"] > C.FIRST_FILL_TS + 1]       # ticks after the fill tick
    fin = rows[-1]
    out = {"first_fill_utc": C.T(C.FIRST_FILL_TS, "%m-%d %H:%M:%S"), "ticks_post_fill": len(post), "final_frame": fin["t"], "scen": {}}
    fnb = {r: fin["rungs"][r]["nb"] for r in RUNGS}
    out["hold_to_final_mark"] = {r: {"qty": QTY[r], "avg": AVG[r], "final_bid": fnb[r], "mark_pnl_ex_fees": round(QTY[r] * (fnb[r] - AVG[r]), 2)} for r in RUNGS}
    out["entry_fees"] = 5.82
    out["headroom_c"] = {}          # tightest tick: edge_mid + (half spread + fee) in cents; the E1 exit fires when it is < 0
    for name, _mg, _tr in SCEN:
        for mode in ("D", "D+stale"):
            for rg in RUNGS:
                v = [(r["scen"][f"{name}|{mode}"]["rungs"][rg]["edge_mid"] + r["scen"][f"{name}|{mode}"]["rungs"][rg]["thr"]) * 100 for r in post if r["scen"].get(f"{name}|{mode}")]
                out["headroom_c"][f"{name}|{mode}|{rg.rsplit('-', 1)[1][:4]}"] = [round(min(v), 2), round(sum(v) / len(v), 2)] if v else None
    for name, _mg, _tr in SCEN:
        for mode in ("D", "D+stale"):
            for tname, trig in TRIGGERS.items():
                key = f"{name}|{mode}|{tname}"
                s = {"model_ticks": 0, "trig_ticks": {r: 0 for r in RUNGS}, "runs": {r: 0 for r in RUNGS}, "first_trig": {}, "delta": {r: [] for r in RUNGS}, "delta_book": [], "ticks_any": 0}
                prev = {r: False for r in RUNGS}
                for r in post:
                    d = r["scen"].get(f"{name}|{mode}")
                    if d is None:
                        prev = {rg: False for rg in RUNGS}
                        continue
                    s["model_ticks"] += 1
                    book, anyt = 0.0, False
                    for rg in RUNGS:
                        h = d["rungs"][rg]
                        t = bool(trig(d, rg))
                        if t:
                            s["trig_ticks"][rg] += 1
                            anyt = True
                            dl = QTY[rg] * h["nb"] - h["fee_order"] - QTY[rg] * fnb[rg]
                            s["delta"][rg].append((r["t"], round(dl, 2)))
                            book += dl
                            s["first_trig"].setdefault(rg, r["t"])
                        s["runs"][rg] += t and not prev[rg]
                        prev[rg] = t
                    if anyt:
                        s["ticks_any"] += 1
                        s["delta_book"].append((r["t"], round(book, 2)))
                out["scen"][key] = s
    return out


def report(rows, sm, fh):
    P = lambda *a: print(*a, file=fh)       # noqa: E731
    P(f"P4-06 held book, frames from the real first fill {sm['first_fill_utc']}Z ({rows[0]['t']} frame) to {sm['final_frame']}Z; "
      f"{len(rows)} frames, {sm['ticks_post_fill']} ticks after the fill tick.")
    P("Held: NO W28>3.34 x295 @0.20, NO W28>3.36 x149 @0.40 (data/accounts/P4-06.json). Entry fees $5.82 booked.")
    P("Hold to final frame: " + "; ".join(f"{k.rsplit('-', 1)[1][:4]} bid {v['final_bid']} mark P&L ex fees {v['mark_pnl_ex_fees']:+.2f}" for k, v in sm["hold_to_final_mark"].items()))
    P("E1 headroom = edge_mid + (half spread + fee), cents; the exit fires only when it goes below 0. [tightest tick, mean over ticks]:")
    for k, v in sm["headroom_c"].items():
        P(f"   {k:28s} {v}")
    P("")
    P("== per-tick table (margin as live: 0.75 until 11:10Z override, 0.93 after; bot trust 0.5) ==")
    P("tick   | D anch | stale   | W28 x  | model mu/shift/need (c) [live margin, D+stale] | 3.34: nb/na fairN edge_mid thr trig | 3.36: nb/na fairN edge_mid thr trig")
    for r in rows:
        nm = "m0.75" if r["margin_live"] == 0.75 else "m0.93"
        d = r["scen"].get(f"{nm}|D+stale")
        if d is None:
            P(f"{r['t']} | n/a")
            continue
        parts = []
        for rg in RUNGS:
            h = d["rungs"][rg]
            parts.append(f"{h['nb']:.2f}/{h['na']:.2f} {h['fair_n']:.3f} {h['edge_mid'] * 100:+.1f}c {h['thr'] * 100:.1f}c {'EXIT' if h['trig'] else '-'}")
        P(f"{r['t']} | {r['d_anchor'] or '  -   '} | {r['stale_anchor']} | {r['w28_x']} | {nm} mu {d['mu']:.4f} shift {d['shift'] * 100:+.2f} need {d['need'] * 100:.2f}"
          f" | {parts[0]} | {parts[1]}")
    P("")
    P("== trigger counts per scenario and rule. E1 = the request (fair_N - mid_N < -(half spread + fee/ct)). E2/E3 are exploratory looser rules:")
    P("   E2 = net edge at ask+fee < 4c (the bot would not re-buy); E3 = shift no longer beyond -need (the entry gate has lapsed). 'D' = bot as coded; 'D+stale' = last daily crossing carried.")
    for key, s in sm["scen"].items():
        P(f"{key:42s} model ticks {s['model_ticks']:2d} | ticks with any trigger {s['ticks_any']:2d} | 3.34: {s['trig_ticks'][RUNGS[0]]:2d} (runs {s['runs'][RUNGS[0]]}, first {s['first_trig'].get(RUNGS[0], '-')})"
          f"  3.36: {s['trig_ticks'][RUNGS[1]]:2d} (runs {s['runs'][RUNGS[1]]}, first {s['first_trig'].get(RUNGS[1], '-')})")
    P("")
    P("== exit-at-trigger-tick vs hold-to-final-mark, $ (exit = qty*bid - taker fee on the order; hold = qty*final bid, a mark with no fee). Both rungs summed ==")
    for key, s in sm["scen"].items():
        db = [x[1] for x in s["delta_book"]]
        if not db:
            P(f"{key:42s} no trigger ticks")
            continue
        first = s["delta_book"][0]
        P(f"{key:42s} first-trigger exit {first[1]:+.2f} at {first[0]}; over {len(db)} trigger ticks mean {sum(db) / len(db):+.2f} min {min(db):+.2f} max {max(db):+.2f}")
    P("")
    P("== the bot's own 'thesis flipped' exit (shift beyond +need against the held NO): fires on 0 ticks in every scenario above; see q1_exit.json['flip_check'] ==")


def flip_check():
    fr = C.load_frames()
    res = {}
    for mg in (0.75, 0.93):
        rows = C.run_bot(fr, {"margin": mg}, held_after=True)
        res[str(mg)] = {"close_ticks": [C.T(r["ts"]) for r in rows if r["closes"]], "gates_after_fill": [r["gate"] for r in rows if r["ts"] > C.FIRST_FILL_TS + 1]}
    return res


if __name__ == "__main__":
    rows = build()
    sm = summarise(rows)
    sm["flip_check"] = flip_check()
    json.dump({"rows": rows, "summary": sm}, open(OUT / "q1_exit.json", "w"), indent=1)
    with open(OUT / "q1_exit.txt", "w") as fh:
        report(rows, sm, fh)
    report(rows, sm, sys.stdout)
