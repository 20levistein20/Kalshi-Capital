"""(2) Real bot on every 12-24 frame at margin 0.75 (live) and 0.93 (memory forked at 00:00Z), live book and empty book.
Rung numbers use the same expressions as GasLadderDrift.candidates: fair = survival(K - trust*shift), capped at mid +/- fair_cap;
entry edge = fair - (ask + taker fee); hold adv = fair - (bid - fee on a 100-lot)."""
import copy, json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

frames, fills = frames_fills()
i0 = live_start(frames)
mem = {}
for i in range(i0, len(frames)):
    if frames[i]["ts"] >= DAY:
        break
    step(frames, i, mem, fills, H.margin_at(frames[i]["ts"]))
i24 = i
runs = {(m, b): copy.deepcopy(mem) for m in (0.75, 0.93) for b in (True, False)}
out = []
for i in range(i24, len(frames)):
    fr = frames[i]
    row = {"ts": fr["ts"], "t": T(fr["ts"])}
    for (m, book), mm in runs.items():
        bot, ctx = step(frames, i, mm, fills, m, book)
        r = {"gate": mm["cnt"]["gate"], "anchor": mm["cnt"]["anchor"], "margin_used": mm["cnt"]["margin"],
             "orders": ctx.orders, "closes": ctx.closes}
        e = bot.open_events(ctx, {})[W28]
        cx = G.crossing(e["rows"])
        r["x"] = cx["x"]
        last = mm["last"].get("SW-26DEC28")
        if last:
            curve = G.wholesale_curve(ctx)
            d = {k: v for k, v in bot.open_events(ctx, {}).items() if v["ser"] == G.DAILY and v["close"] > ctx.now}
            a = d[min(d, key=lambda k: d[k]["close"])]
            mu, sens = G.carry_forward(G.crossing(a["rows"])["x"], a["day"], e["day"], curve, bot.p, mm["cnt"]["margin"])
            # margin_used above is rounded to 4 dp; check against the bot's own 4 dp record
            assert abs(mu - last[0]) < 2e-4, (mu, last)
            r.update(mu=mu, shift=mu - cx["x"], need=last[3])
            f = G.survival(e["rows"])
            for k, v, mk in e["rows"]:
                if mk.id in (R34, R36) and v is not None and mk.yb is not None and mk.ya is not None:
                    fair = min(v + bot.p.fair_cap, max(v - bot.p.fair_cap, f(k - bot.p.trust * r["shift"])))
                    r["r34" if mk.id == R34 else "r36"] = {"bid": mk.yb, "ask": mk.ya, "mid": v, "fair": fair, "vs_mid": fair - v,
                        "entry": fair - ctx.cost_per(mk.id, mk.ya), "hold": fair - (2 * mk.yb - ctx.cost_per(mk.id, mk.yb))}
        for mk in e["ms"]:
            if mk.id in (R34, R36):
                r["q34" if mk.id == R34 else "q36"] = (mk.yb, mk.ya)
        row[f"{'live' if book else 'empty'}_{m}"] = r
        row["marg_%s" % m] = r["margin_used"]
    out.append(row)
json.dump(out, open(HERE / "03_replay_1224.json", "w"), indent=1, default=str)

c = lambda v: "   -  " if v is None else f"{100*v:+6.2f}"
for m in (0.75, 0.93):
    print(f"\n=== margin {m} (live book: YES 118 of >3.34, 14 of >3.36) ===")
    print("frame       gate          D-anchor W28-cross centre  shift_c need_c | >3.34 bid/ask  fair  vsMid_c entry_c hold_c | >3.36 bid/ask  fair  vsMid_c entry_c hold_c | orders closes")
    for row in out:
        r = row[f"live_{m}"]
        s = f"{row['t']} {r['gate']:13s} {('%.4f' % r['anchor']) if r['anchor'] else '   -  '}   {r['x']:.4f}  "
        s += f"{r['mu']:.4f} {c(r['shift'])} {c(r['need'])} |" if "mu" in r else "   -      -      -    |"
        for k in ("r34", "r36"):
            q = r.get("q34" if k == "r34" else "q36", (None, None))
            s += f" {q[0] if q[0] is not None else '-'}/{q[1] if q[1] is not None else '-'}"
            if k in r:
                z = r[k]
                s += f" {z['fair']:.3f} {c(z['vs_mid'])} {c(z['entry'])} {c(z['hold'])}"
            s += " |"
        print(s + f" {r['orders'] or '-'} {r['closes'] or '-'}")
    g = {}
    for row in out:
        g[row[f'live_{m}']['gate']] = g.get(row[f'live_{m}']['gate'], 0) + 1
    print("margin used (override shrunk with 3 prints):", sorted({row["marg_%s" % m] for row in out}))
    print("gate counts 12-24:", g, "| orders:", sum(len(r[f'live_{m}']['orders']) for r in out), "closes:", sum(len(r[f'live_{m}']['closes']) for r in out))

print("\n=== same frames with an EMPTY book (what it would buy if flat) ===")
for m in (0.75, 0.93):
    g = {}
    for row in out:
        r = row[f"empty_{m}"]
        g[r["gate"]] = g.get(r["gate"], 0) + 1
        for o in r["orders"]:
            print(f"margin {m} {row['t']} order {o}")
    print(f"margin {m} empty-book gate counts:", g)
