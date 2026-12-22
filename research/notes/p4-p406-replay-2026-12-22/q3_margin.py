"""Q3: does the 0.93 override (pods/P4/overrides.json, in force from the 11:10Z shift) change the held book's edge versus the code
default margin 0.75, frame by frame since the first fill?

Run from the repo root:  python3 research/notes/p4-p406-replay-2026-12-22/q3_margin.py
Per frame: the bot's own fair for the held NO rungs under margin 0.75 and 0.93 (same anchor, same trust 0.5, fair_cap 0.15), the held-side
edge vs mid and vs bid net of the exit fee, the dollar difference on the held lots, the bot's entry gate at each margin, and the
'implied' margin that would zero the model's shift on W-28 (the margin at which model centre == ladder crossing).
Anchor: the nearest open D crossing, else the last D crossing seen (stale; the bot cannot do that today)."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent
EV = "K:KXAAAGASW-26DEC28"
RUNGS = ["K:KXAAAGASW-26DEC28-3.3400", "K:KXAAAGASW-26DEC28-3.3600"]
QTY = {RUNGS[0]: 295.0, RUNGS[1]: 149.0}
G = C.G


def implied_margin(anchor, e, curve, bot):
    cx = G.crossing(e["rows"])
    lo, hi = 0.2, 1.8
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        mu, _s = G.carry_forward(anchor["x"], anchor["day"], e["day"], curve, bot.p, mid)
        lo, hi = (mid, hi) if mu < cx["x"] else (lo, mid)
    return 0.5 * (lo + hi)


def main():
    fr = C.load_frames()
    bot = C.make_bot({})
    gates = {mg: {r["ts"]: r["gate"] for r in C.run_bot(fr, {"margin": mg}, held_after=True)} for mg in (0.75, 0.93)}
    last_d, rows = None, []
    for i, f in enumerate(fr):
        ctx = C.Ctx(fr, i, {})
        evs = bot.open_events(ctx, {})
        curve = G.wholesale_curve(ctx)
        a, _ = C.daily_anchor(ctx, evs)
        if a is not None:
            last_d = dict(a, ts=f["ts"])
        if f["ts"] < C.FIRST_FILL_TS - 1 or EV not in evs:
            continue
        anc = a or last_d
        e = evs[EV]
        mk = {m.id: m for m in e["ms"]}
        row = {"t": C.T(f["ts"]), "ts": f["ts"], "anchor_src": "D" if a else "stale-D", "live_margin": 0.75 if f["ts"] < 1797937813 else 0.93, "x": round(G.crossing(e["rows"])["x"], 4),
               "gate": {str(mg): gates[mg][f["ts"]] for mg in gates}, "implied_margin": round(implied_margin(anc, e, curve, bot), 4), "m": {}}
        for mg in (0.75, 0.93):
            ev = C.eval_event(ctx, bot, e, anc, curve, mg)
            d = {"mu": round(ev["mu"], 4), "shift": round(ev["shift"], 4), "need": round(ev["need"], 4), "r": {}}
            for r in RUNGS:
                h = C.held_side_row(mk[r], ev["fairs"][r], QTY[r])
                d["r"][r] = {"fair_n": round(h["fair_n"], 4), "edge_mid": round(h["edge_mid"], 4), "hold_adv": round(h["hold_adv"], 4), "thr": round(h["thr"], 4)}
            row["m"][str(mg)] = d
        rows.append(row)
    lines = []
    P = lambda *a: lines.append(" ".join(str(x) for x in a))      # noqa: E731
    P("Margin 0.75 (code default, in force until the 11:10Z override) vs 0.93 (override) on the held NO book; frames from the first fill. Edges in cents per contract.")
    P("Held-side edge vs mid = fair_N - mid_N. 'hold adv' = fair_N - (bid_N - exit fee/ct) (>0: holding beats selling at the bid by this much; the exit test fires when it is < 0). Anchor D until 04:57Z, then the last D crossing (stale).")
    P("tick  src     live m | W28 x   impl.margin | 0.75: shift need gate    | 0.93: shift need gate       | 3.34 edge_mid 0.75 / 0.93 (diff) hold-adv 0.75 / 0.93 | 3.36 edge_mid 0.75 / 0.93 (diff) hold-adv 0.75 / 0.93 | $ diff of edge_mid on 295+149 lots")
    tot = []
    for r in rows:
        a, b = r["m"]["0.75"], r["m"]["0.93"]
        parts, dsum = [], 0.0
        for rg in RUNGS:
            x, y = a["r"][rg], b["r"][rg]
            parts.append(f"{x['edge_mid'] * 100:+5.1f}/{y['edge_mid'] * 100:+5.1f} ({(y['edge_mid'] - x['edge_mid']) * 100:+5.1f}) {x['hold_adv'] * 100:+5.1f}/{y['hold_adv'] * 100:+5.1f}")
            dsum += QTY[rg] * (y["edge_mid"] - x["edge_mid"])
        tot.append(dsum)
        P(f"{r['t']} {r['anchor_src']:7s} {r['live_margin']:.2f} | {r['x']} {r['implied_margin']:.3f} | {a['shift'] * 100:+5.2f}c {a['need'] * 100:4.2f}c {r['gate']['0.75']:11s}| {b['shift'] * 100:+5.2f}c {b['need'] * 100:4.2f}c {r['gate']['0.93']:11s} | "
          f"{parts[0]} | {parts[1]} | {dsum:+8.2f}")
    post = [r for r in rows if r["ts"] > C.FIRST_FILL_TS + 1]
    P("")
    P(f"Summary over {len(post)} post-fill ticks: edge_mid on the held side stays positive under both margins on {sum(all(r['m'][m]['r'][rg]['edge_mid'] > 0 for m in ('0.75', '0.93') for rg in RUNGS) for r in post)} ticks.")
    for rg in RUNGS:
        e75 = [r["m"]["0.75"]["r"][rg]["edge_mid"] * 100 for r in post]
        e93 = [r["m"]["0.93"]["r"][rg]["edge_mid"] * 100 for r in post]
        P(f"  {rg.rsplit('-', 1)[1][:4]}: edge vs mid mean {sum(e75) / len(e75):+.1f}c (0.75) vs {sum(e93) / len(e93):+.1f}c (0.93); min {min(e75):+.1f}c vs {min(e93):+.1f}c; max {max(e75):+.1f}c vs {max(e93):+.1f}c")
    P(f"  entry gate under 0.75: {sorted(set(r['gate']['0.75'] for r in post))} ; under 0.93: {sorted(set(r['gate']['0.93'] for r in post))}")
    im = [r["implied_margin"] for r in post]
    P(f"  margin that would zero W-28's shift (model centre = ladder crossing): min {min(im):.3f} mean {sum(im) / len(im):.3f} max {max(im):.3f} (override 0.93, default 0.75)")
    P(f"  the fill edge was capped: both fills carry fair 0.655 / 0.455 = rung mid - 0.15 (fair_cap), logged edge +14.5c on each; the uncapped 0.75 model fair at fill was lower still (see shift {rows[0]['m']['0.75']['shift'] * 100:+.2f}c).")
    txt = "\n".join(lines)
    open(OUT / "q3_margin.txt", "w").write(txt + "\n")
    json.dump(rows, open(OUT / "q3_margin.json", "w"), indent=1)
    print(txt)


if __name__ == "__main__":
    main()
