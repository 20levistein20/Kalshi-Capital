"""What the REAL P4-06 code would have held under each margin policy, on every recorded frame since seating (12-21 23:50Z), free book:
orders are filled as takers at the limit the bot passes (the displayed ask), closes at the displayed bid, no depth cap (indicative, as in
03_margin_sweep.py of the 12-23 audit). Margin per frame: hand = pods/P4 schedule in force; I1 = x_D - RBOB(D date - 6d); S93/S75 = 50% shrink
of I1 toward 0.93 / 0.75 (from 02_implied_margin_per_frame.json, computed only from that frame). Frames with no D anchor: the bot is no_anchor
whatever the margin. Marked at the bid (the fund's rule). NOT an edge measure: nothing settles before the 12-28 print."""
import json, sys, collections, statistics as st
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames()
j = json.load(open("02_implied_margin_per_frame.json"))
mtab = {r["ts"]: {"hand": r["hand_m"], "I1": r["I1_m"], "S93": r["S93"]["m"], "S75": r["S75"]["m"], "m075": 0.75, "m093": 0.93} for r in j["rows"]}
start = next(i for i, f in enumerate(frames) if f["ts"] >= 1797895440.76 - 1)
W = "K:KXAAAGASW-26DEC28"

def cxw_series():
    out = {}
    bot = G.GasLadderDrift({})
    for i, f in enumerate(frames):
        c = Ctx(frames, i, {}, {}, settled=settled_at(f["ts"]))
        e = bot.open_events(c, {}).get(W)
        cx = G.crossing(e["rows"]) if e else None
        out[f["ts"]] = None if cx is None else cx["x"]
    return out
CXW = cxw_series()

def simulate(policy):
    mem, pos, cash, trades, rows = {}, {}, 1250.0, [], []
    for i in range(start, len(frames)):
        fr = frames[i]; by = {m.id: m for m in fr["markets"]}
        mg = mtab.get(fr["ts"], {}).get(policy, margin_at(fr["ts"]))
        ctx = Ctx(frames, i, mem, dict(pos), equity=equity_of(pos, cash, by), cash=cash, settled=settled_at(fr["ts"]))
        G.GasLadderDrift({"margin": mg}).on_tick(ctx)
        for tok, tag in ctx.closes:
            if tok in pos:
                q, a = pos.pop(tok); m = by.get(tok[:-2])
                bid = (m.yb if tok.endswith(":Y") else m.nb) or 0.0
                fee = ctx.fee(tok[:-2], bid, q); cash += q * bid - fee
                trades.append({"t": T(fr["ts"]), "ts": fr["ts"], "act": "close", "tok": tok[-12:], "qty": q, "px": bid, "fee": round(fee, 2), "tag": tag, "margin": round(mg, 4)})
        for tok, qty, fair, limit, tag in ctx.orders:
            m = by.get(tok[:-2]); ask = limit if limit is not None else ((m.ya if tok.endswith(":Y") else m.na) or 0.0)
            if tok in pos: continue
            fee = ctx.fee(tok[:-2], ask, qty); pos[tok] = (qty, ask); cash -= qty * ask + fee
            trades.append({"t": T(fr["ts"]), "ts": fr["ts"], "act": "buy", "tok": tok[-12:], "qty": qty, "px": ask, "fee": round(fee, 2), "fair": fair, "margin": round(mg, 4), "cxW": CXW.get(fr["ts"])})
        rows.append({"t": T(fr["ts"]), "ts": fr["ts"], "eq": round(equity_of(pos, cash, by), 2), "n_pos": len(pos), "margin": round(mg, 4)})
    return trades, rows, pos, cash

res, ser = {}, {}
print("frames", T(frames[start]["ts"]), "->", T(frames[-1]["ts"]), "newest cxW", round(CXW[frames[-1]["ts"]], 4))
for pol in ("hand", "m075", "m093", "I1", "S93", "S75"):
    tr, rows, pos, cash = simulate(pol)
    ser[pol] = rows
    nb = [t for t in tr if t["act"] == "buy"]; nc = [t for t in tr if t["act"] == "close"]
    fees = sum(t["fee"] for t in tr)
    eq = rows[-1]["eq"]
    print(f"\n=== {pol}: {len(nb)} entries, {len(nc)} closes, fees ${fees:.2f}, newest mark equity ${eq:.2f} (P&L vs 1250 start {eq-1250:+.2f}; marked at bid, net of fees), open now: {[(k[-12:], v[0], v[1]) for k, v in pos.items()]}")
    for t in tr:
        extra = ""
        if t["act"] == "buy":
            side = 1 if t["tok"].endswith(":Y") else -1
            lat = [(h, CXW.get(min((f["ts"] for f in frames if f["ts"] >= t["ts"] + h * 3600), default=None))) for h in (6, 12, 24)]
            mv = {f"+{h}h": (None if v is None else round(100 * side * (v - t["cxW"]), 2)) for h, v in lat}
            mv["newest"] = round(100 * side * (CXW[frames[-1]["ts"]] - t["cxW"]), 2)
            extra = f" | side-signed W-28 crossing move since entry (c): {mv}"
            t["ladder_move_c"] = mv
        print("  ", t["t"], t["act"], t["tok"], t["qty"], t["px"], "fee", t["fee"], t.get("tag", ""), f"m={t['margin']}", extra)
    # time in each side
    sides = collections.Counter()
    res[pol] = {"entries": len(nb), "closes": len(nc), "fees": round(fees, 2), "equity_newest": eq, "pnl_mark_vs_start": round(eq - 1250.0, 2), "trades": tr,
                "open": {k: list(v) for k, v in pos.items()}}
real = json.load(open(ROOT / "data/accounts/P4-06.json"))
print("\nREAL P4-06 (ledger): cash", round(real["cash"], 2), "open", {k[-12:]: (v["q"], v["avg"], v["mk"]) for k, v in real["pos"].items()},
      "-> equity at its own marks", round(real["cash"] + sum(v["q"] * v["mk"] for v in real["pos"].values()), 2), "(its own 'mk' may be stale; see audit for scenarios)")
# per-frame positions table (side held under each policy)
print("\nside held per frame (L = long W-28 YES, S = short (NO), - flat), policies hand|m075|m093|I1|S93|S75, every 4th frame")
def side(pol, i):
    return None
import csv
with open("03_positions_equity_per_frame.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["t"] + [f"{p}_eq" for p in ser] + [f"{p}_margin" for p in ser])
    for k in range(len(ser["hand"])):
        w.writerow([ser["hand"][k]["t"]] + [ser[p][k]["eq"] for p in ser] + [ser[p][k]["margin"] for p in ser])
for k in range(0, len(ser["hand"]), 4):
    print(ser["hand"][k]["t"], " ".join(f"{p}:{ser[p][k]['eq']-1250:+7.2f}/{ser[p][k]['n_pos']}" for p in ser), "newest cxW", None if CXW[ser['hand'][k]['ts']] is None else round(CXW[ser['hand'][k]['ts']], 4))
json.dump(res, open("03_simulate_positions.json", "w"), indent=1, default=str)
