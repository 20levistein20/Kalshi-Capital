"""P4-06 'thesis flipped' exit vs the daily-ladder anchor roll (desk request 2 of pods/P4/desk/2026-12-25.md). PAPER, read-only, measurement only.

Run: python3 -I research/notes/p4-p406-exit-anchor-2026-12-25.py > research/notes/p4-p406-exit-anchor-2026-12-25.out.txt
Reuses the validated replay harness research/notes/p4-holiday-gap-2026-12-25/h.py (engine Context, engine PerpHistory, the REAL bot file) and adds:
  0. re-validation on every frame now on file (live memory, buys and sells);
  1. the engine's own Broker as the fill simulator, validated against the live fills (so variant books are paper-broker faithful);
  2. a catalogue of every daily-ladder anchor roll in the frames;
  3. variants of the exit, replayed with their own books (path dependent) at margin 0.75, 0.93 and the live schedule;
  4. per-roll decomposition of the shift/need change; P&L after fees; a labelled synthetic D-26 roll what-if.
Variant A = the bot as coded (the real GasLadderDrift.judge is copied verbatim; the A run is asserted equal to the real class on every frame).
Variant B = exit test only: the centre is carried from the PRE-ROLL anchor (last crossing of the previous daily ladder, one more day carried),
           compared with the SAME-FRAME W-28 crossing, so a roll cannot move shift or need; entries, sizing and everything else as coded.
Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ is written."""
import sys
sys.dont_write_bytecode = True
import copy, math, pathlib, json
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "p4-holiday-gap-2026-12-25"))
from h import *                                    # noqa: E402,F401  (harness: ROOT, load_frames, Rep, book_at, fills_of, margin_at, G, T, ...)
from engine.broker import Broker                   # noqa: E402
from engine.fees import kalshi_fee                 # noqa: E402

STRIKE = lambda tok: float(tok.split("-")[-1].split(":")[0].lstrip("T"))
frames = load_frames()
N = len(frames)
f6 = fills_of("P4-06")
I0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
print(f"frames {N} ticks 1..{frames[-1]['tick']} {T(frames[0]['ts'],'%m-%d %H:%MZ')}..{T(frames[-1]['ts'],'%m-%d %H:%M:%SZ')}; health.json tick {json.load(open(ROOT/'data/health.json'))['tick']}; bot born tick {frames[I0]['tick']} ({T(frames[I0]['ts'])}Z)")
print("margin: live schedule 0.75 / 0.93 (12-22 11:10Z..12-23 17:20Z) / 0.75 from the trader notes (as in every earlier harness); 'const' runs hold one margin for the whole life.\n")

# ------------------------------------------------------------------ 0. re-validate the reproduction on all frames
print("== 0. REPRODUCTION (real bot file, live fills as the book, live schedule), all frames on file")
rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
orders, closes = [], []
for i in range(I0, N):
    _b, ctx = rep.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
    orders += [(ctx.now, o) for o in ctx.orders if o["side"] == "buy"]
    closes += [(ctx.now, o) for o in ctx.orders if o["side"] == "sell"]
live, mem = ACC6["mem"], rep.mem
bad = 0
for k in ("fn", "efn", "why", "last", "need", "wat", "want", "prt"):
    ok = mem.get(k) == live.get(k); bad += not ok
    print(f"  mem[{k}] match={ok}")
for k in sorted(live["cnt"]):
    ok = mem["cnt"].get(k) == live["cnt"][k]; bad += (not ok) and k != "ids"
    print(f"  cnt[{k}] match={ok} replay={mem['cnt'].get(k)} live={live['cnt'][k]}")
buys = [f for f in f6 if f["side"] == "buy"]; sells = [f for f in f6 if f["side"] == "sell"]
print(f"  buy orders {len(orders)} vs live buy fills {len(buys)}; sell orders {len(closes)} vs live sell fills {len(sells)}")
bad += (len(orders) != len(buys)) + (len(closes) != len(sells))
for (ts, o), f in zip(orders + closes, buys + sells):
    ok = o["inst"] == f["inst"] and o["qty"] == f["qty"] and abs(ts - f["ts"]) < 60 and (o["side"] == "sell" or (abs(o["limit"] - f["px"]) < 1e-9 and abs(o["fair"] - f["fair"]) < 1e-9))
    print(f"    {o['side']:4s} {T(ts)} {o['inst'][-9:]} x{o['qty']:.0f} | fill {T(f['ts'])} x{f['qty']:.0f} @{f['px']} match={ok}")
print("  P4-06 MISMATCHES ('ids' counter excluded: snaps keep fewer markets than the live view):", bad)

# ------------------------------------------------------------------ variants
class Var(G.GasLadderDrift):
    """judge() copied from strategies/p4_fuel/p4_gas_ladder_drift.py; the only edit is the exit test under VARIANT == 'B' (marked)."""
    VARIANT = "A"

    def judge(self, ctx, mem, evs, anchor, curve, margin):
        p, out = self.p, {}
        anc = mem.setdefault("_anc", {"cur": None, "prev": None})          # harness bookkeeping, not in the bot
        if anc["cur"] is None or anc["cur"][1] != anchor["day"]:
            anc["prev"] = anc["cur"]
        anc["cur"] = [anchor["x"], anchor["day"]]
        mem["_tr"] = {}
        held = {}
        for tok, q in ctx.positions.items():
            if q.q > 0:
                held.setdefault(q.subj, []).append(tok)
        for ev, e in sorted(evs.items(), key=lambda kv: kv[1]["close"]):
            if e["day"] <= anchor["day"] or e["day"] - anchor["day"] > p.max_days:
                continue
            cx = G.crossing(e["rows"])
            if cx is None:
                out[ev] = "no_cross"
                continue
            res = G.carry_forward(anchor["x"], anchor["day"], e["day"], curve, p, margin)
            if res is None:
                out[ev] = "no_bars"
                continue
            mu, sens = res
            shift = mu - cx["x"]
            fee = ctx.fee(e["rows"][cx["b"]][2].id, 0.5, 100) / 100.0
            base = (fee + cx["hs"]) / cx["dens"] + p.interp
            need = max(p.min_shift, base + p.margin_z * p.margin_sd * sens)
            cand = self.candidates(ctx, e, shift)
            mem["last"][ev[-10:]] = [round(mu, 4), round(cx["x"], 4), round(shift, 4), round(need, 4), len(cand),
                                     e["day"] - anchor["day"]]
            # ---- exit test. VARIANT A: as coded. VARIANT B: centre from the pre-roll anchor (harness edit)
            xs, xn = shift, need
            muB = shiftB = needB = None
            if anc["prev"] is not None:
                rb = G.carry_forward(anc["prev"][0], anc["prev"][1], e["day"], curve, p, margin)
                if rb is not None:
                    muB, sensB = rb
                    shiftB = muB - cx["x"]
                    needB = max(p.min_shift, base + p.margin_z * p.margin_sd * sensB)
            if self.VARIANT == "B" and shiftB is not None:
                xs, xn = shiftB, needB
            elif self.VARIANT == "N":                                       # reference only: the exit never fires
                xs, xn = 0.0, 1e9
            mem["_tr"][ev[-10:]] = dict(mu=mu, cx=cx["x"], shift=shift, need=need, muB=muB, shiftB=shiftB, needB=needB,
                                         anchor=anchor["x"], aday=anchor["day"], eday=e["day"])
            mine = held.get(ctx.subject(e["rows"][0][2]), [])
            if mine and (xs <= -xn) == any(t.endswith(":Y") for t in mine) and abs(xs) >= xn:
                for t in mine:
                    ctx.close(t, tag="thesis flipped")
            if e["close"] - ctx.now < p.min_close_h * 3600.0:
                out[ev] = "close_soon"
            elif abs(shift) < need:
                out[ev] = "shift_small"
            elif abs(shift) > p.max_gap:
                out[ev] = "gap_too_big"
            elif mine:
                out[ev] = "held"
            elif ctx.limits.blocked:
                out[ev] = "blocked"
            else:
                out[ev] = self.place(ctx, cand, shift > 0)
        return out


VA = type("VA", (Var,), {"VARIANT": "A"})
VB = type("VB", (Var,), {"VARIANT": "B"})
VN = type("VN", (Var,), {"VARIANT": "N"})


def fresh_acct():
    return {"bot": "P4-06", "pod": "P4", "cash": 1250.0, "pos": {}, "orders": [], "n_fills": 0, "n_closed": 0, "n_wins": 0,
            "real": 0.0, "fees": 0.0, "rej": 0, "perp": {}}


def simulate(cls, margin_of, label, stop=None):
    """Own book, the engine's real Broker as the fill model (taker <=50% of displayed size, ceil fees), real bot logic (+variant exit)."""
    acct, rp = fresh_acct(), Rep(cls, "P4-06", [], 1250.0)
    log, fills, trace = [], [], []
    for i in range(I0, N if stop is None else stop):
        fr = frames[i]
        positions = {t: (p["q"], p["avg"]) for t, p in acct["pos"].items()}
        rp.mem.pop("_tr", None)                       # judge() refills it only on anchored frames
        _b, ctx = rp.step(frames, i, params={"margin": margin_of(fr["ts"])}, positions=positions, cash=acct["cash"])
        br = Broker(CFG, fr["ts"], fr["tick"], {m.id: m for m in fr["markets"]}, {}, None, perps={})
        nf = len(br.fills)
        for o in ctx.orders:
            br.execute(acct, o)
        for f in br.fills:
            fills.append(f)
        trace.append(dict(i=i, tick=fr["tick"], ts=fr["ts"], gate=rp.mem["cnt"]["gate"], anchor=rp.mem["cnt"]["anchor"],
                          tr=copy.deepcopy(rp.mem.get("_tr") or {}), orders=[(o["side"], o["inst"], o["qty"], o.get("tag")) for o in ctx.orders],
                          held=sorted(t[-8:] for t in positions)))
        eq = Broker(CFG, fr["ts"], fr["tick"], {m.id: m for m in fr["markets"]}, {}, None, perps={}).equity(acct)
        trace[-1]["eq"] = eq
    return dict(label=label, acct=acct, fills=fills, trace=trace, mem=rp.mem)


def settle_value(acct, x):
    """Cash + payouts if the 12-28 AAA print were x (a scenario, not data). YES >K pays iff x>K; NO pays iff x<=K."""
    v = acct["cash"]
    for tok, p in acct["pos"].items():
        K = STRIKE(tok)
        yes = x > K
        v += p["q"] * (1.0 if (yes if tok.endswith(":Y") else not yes) else 0.0)
    return v


# ------------------------------------------------------------------ 1. validate the simulator (variant A, live schedule) against the live fills
print("\n== 1. FILL SIMULATOR CHECK: variant A (real logic) + engine Broker, flat start at the bot's birth, live margin schedule vs LIVE FILLS")
sA = simulate(VA, margin_at, "A sched")
lv = [(f["inst"], f["side"], f["qty"], f["px"], f["fee"], T(f["ts"])) for f in f6]
sm = [(f["inst"], f["side"], f["qty"], f["px"], f["fee"], T(f["ts"])) for f in sA["fills"]]
print(f"  live fills {len(lv)}, simulated fills {len(sm)}")
okall = len(lv) == len(sm)
for a, b in zip(lv, sm):
    ok = a == b; okall &= ok
    print(f"   live {a} | sim {b} match={ok}")
print(f"  FILL REPRODUCTION (inst, side, qty, px, fee, minute): {'EXACT' if okall else 'MISMATCH'}")
live_cash, live_real, live_fees = ACC6["cash"], ACC6["real"], ACC6["fees"]
print(f"  sim cash {sA['acct']['cash']:.2f} vs live {live_cash:.2f}; sim realised {sA['acct']['real']:.2f} vs live {live_real:.2f}; sim fees {sA['acct']['fees']:.2f} vs live {live_fees:.2f} (live fees include entry fees of open legs)")
# class check: Var A decisions == real class on every frame (memory keys of the bot)
rep2 = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0); rep3 = Rep(VA, "P4-06", f6, 1250.0)
diff = 0
for i in range(I0, N):
    _b, c2 = rep2.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
    _b, c3 = rep3.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
    diff += (c2.orders != c3.orders) + any(rep2.mem[k] != rep3.mem[k] for k in ("fn", "efn", "last", "cnt", "prt"))
print(f"  copied-judge check: variant A == real GasLadderDrift (orders and memory) on all {N - I0} frames, differing frames: {diff}")

# ------------------------------------------------------------------ 2. anchor roll catalogue, every frame on file
print("\n== 2. ANCHOR ROLLS (nearest open daily ladder with a crossing, as the bot reads it; every frame 1..N, no bot memory involved)")
probe = G.GasLadderDrift({})
rolls, last = [], None
rows_anchor = []
for i, fr in enumerate(frames):
    by = {m.id: m for m in fr["markets"]}
    ctx = Rep(G.GasLadderDrift, "P4-06", [], 1250.0).ctx_at(frames, i, positions={}, cash=1250.0)
    evs = probe.open_events(ctx, {})
    dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > fr["ts"])
    cx = G.crossing(evs[dly[0][1]]["rows"]) if dly else None
    wk = evs.get("K:KXAAAGASW-26DEC28")
    wcx = G.crossing(wk["rows"]) if wk else None
    a = None if cx is None else (evs[dly[0][1]]["day"], cx["x"], cx["hs"])
    rows_anchor.append((i, fr["tick"], fr["ts"], dly[0][1][-6:] if dly else None, a, None if wcx is None else wcx["x"]))
    if a is not None and (last is None or a[0] != last[0]):
        rolls.append(dict(i=i, tick=fr["tick"], ts=fr["ts"], ev=dly[0][1][-6:], x=a[1], hs=a[2], prev=last, wcx=None if wcx is None else wcx["x"]))
    if a is not None:
        last = a
print(f"  {len(rolls)} first-sight anchors in {N} frames ({T(frames[0]['ts'])}Z..{T(frames[-1]['ts'])}Z); roll = first anchored frame whose daily event differs from the previous anchor's")
print(" #  tick  time(Z)        new D event  new anchor  half-spr(c)  prev anchor(date, x)       jump(c)  W-28 cross   born?")
for k, r in enumerate(rolls):
    pv = r["prev"]
    print(f"{k+1:2d} {r['tick']:5d}  {T(r['ts'])}  {r['ev']:>10s}  {r['x']:.4f}   {100*r['hs']:6.2f}      {('%s x %.4f' % (datetime.date.fromordinal(pv[0]).isoformat()[5:], pv[1])) if pv else '-':26s} {(100*(r['x']-pv[1])) if pv else float('nan'):+6.2f}   {('%.4f' % r['wcx']) if r['wcx'] else '-':>10s}   {'before bot born' if r['i'] < I0 else ''}")
unrolled = [r for r in rolls if r["i"] >= I0 and r["prev"] is not None]
jumps = [100 * (r["x"] - r["prev"][1]) for r in rolls if r["prev"]]
print(f"  roll jumps (new anchor minus the last anchor of the previous daily ladder, c; includes the real overnight AAA level change): {', '.join('%+.2f' % j for j in jumps)}; largest fall {min(jumps):+.2f}c")
print(f"  rolls with a previous anchor and inside the bot's life (ticks >= {frames[I0]['tick']}): {len(unrolled)}  -> the sample")
print("  The 12-25 roll (D-25 closes 04:59Z, D-26 lists ~11-13Z) is NOT in the frames yet.")

# ------------------------------------------------------------------ 3. variants, own books
RUNS = {}
SCEN = (3.33, 3.35, 3.37)          # 12-28 print scenarios (NOT data): <=3.34 / (3.34,3.36] / >3.36, the desk's three brackets
for mname, mf in (("0.75 const", lambda ts: 0.75), ("0.93 const", lambda ts: 0.93), ("live sched", margin_at)):
    for v, cls in (("A", VA), ("B", VB), ("N", VN)):
        RUNS[(mname, v)] = simulate(cls, mf, f"{v} {mname}")


def summ(r):
    a, tr = r["acct"], r["trace"]
    buys = [o for t in tr for o in t["orders"] if o[0] == "buy"]
    sells = [o for t in tr for o in t["orders"] if o[0] == "sell"]
    exits = [t for t in tr if any(o[0] == "sell" for o in t["orders"])]
    fl = r["fills"]
    return dict(buys=len(buys), exits=len(sells), exit_frames=[(t["tick"], T(t["ts"])) for t in exits], fills=len(fl),
                fees=sum(f["fee"] for f in fl), real=a["real"], eq=tr[-1]["eq"], cash=a["cash"],
                open=sorted((t[-14:], p["q"], round(p["avg"], 4)) for t, p in a["pos"].items()),
                settle={x: settle_value(a, x) - 1250.0 for x in SCEN})


print("\n== 3. VARIANT REPLAYS (each variant keeps its OWN book: a different exit changes later entries; fills by the engine Broker, fees ceil(0.07*C*p*(1-p)) per order)")
print(f"{'run':14s} {'buy ord':>7s} {'exit ord':>8s} {'fills':>5s} {'fees$':>7s} {'realised$':>10s} {'equity@bid$':>11s} {'P&L@bid$':>9s}   settle P&L if 12-28 print = " + " / ".join(f"{x}" for x in SCEN))
S = {}
for (mname, v), r in RUNS.items():
    s = S[(mname, v)] = summ(r)
    print(f"{v+' '+mname:14s} {s['buys']:7d} {s['exits']:8d} {s['fills']:5d} {s['fees']:7.2f} {s['real']:10.2f} {s['eq']:11.2f} {s['eq']-1250:9.2f}   " + " / ".join(f"{s['settle'][x]:+9.2f}" for x in SCEN))
    print(f"{'':14s} exit frames {s['exit_frames']}; open at end {s['open']}")
print("\n  fills per run (time, inst, side, qty, px, fee):")
for key, r in RUNS.items():
    print(f"   {key[1]} {key[0]}: " + "; ".join(f"{T(f['ts'])} {f['inst'][-9:]} {f['side']} {f['qty']:.0f}@{f['px']} fee {f['fee']}" for f in r['fills']))
print("\n  B minus A (dollars after fees; same frames, same fill model):")
for mname in ("0.75 const", "0.93 const", "live sched"):
    a, b = S[(mname, "A")], S[(mname, "B")]
    print(f"   {mname:11s} realised {b['real']-a['real']:+8.2f} | equity@bid {b['eq']-a['eq']:+8.2f} | fees {b['fees']-a['fees']:+7.2f} | settle scenarios " + " / ".join(f"{b['settle'][x]-a['settle'][x]:+8.2f}" for x in SCEN) + f" | exits {b['exits']-a['exits']:+d} buys {b['buys']-a['buys']:+d}")

print("\n  Orders per anchor life (roll frame = first anchored frame of a new daily event; life ends at the next roll). cells = buy orders/exit orders; * = an exit on the roll frame itself")
life = []
for k, r_ in enumerate(unrolled):
    end = unrolled[k + 1]["i"] if k + 1 < len(unrolled) else N
    life.append((r_, end))
print(f"  {'run':14s} " + " ".join(f"{T(r_['ts'])+'Z '+r_['ev']:>21s}" for r_, _e in life) + "   before 1st roll")
for key, r in RUNS.items():
    cells = []
    for r_, end in life:
        sub = [t for t in r["trace"] if r_["i"] <= t["i"] < end]
        nb = sum(o[0] == "buy" for t in sub for o in t["orders"]); ne = sum(o[0] == "sell" for t in sub for o in t["orders"])
        star = "*" if any(o[0] == "sell" for o in sub[0]["orders"]) else ""
        cells.append(f"{nb}/{ne}{star}")
    sub = [t for t in r["trace"] if t["i"] < unrolled[0]["i"]]
    pre = f"{sum(o[0]=='buy' for t in sub for o in t['orders'])}/{sum(o[0]=='sell' for t in sub for o in t['orders'])}"
    print(f"  {key[1]+' '+key[0]:14s} " + " ".join(f"{c:>21s}" for c in cells) + f"   {pre:>9s}")

# ------------------------------------------------------------------ 4. roll decomposition on the A path (live schedule), W-28 event
print("\n== 4. WHAT A ROLL MOVES (variant A; W-28; pre = last anchored frame before the roll, post = first anchored frame of the new daily ladder; shift = centre - W-28 crossing, c)")
for mname in ("0.75 const", "0.93 const", "live sched"):
    tA = {t["i"]: t for t in RUNS[(mname, "A")]["trace"]}
    print(f" margin {mname}:" + ("  (0.75 -> 0.93 on 12-22 11:10Z falls inside the first roll's gap: its 'carry/margin' column includes that change)" if mname == "live sched" else ""))
    print("  roll(Z)      days | pre: anchor  cross   shift  need | post: anchor  cross   shift  need | d(shift) = -d(W-28 cross) + roll effect on centre + carry/time | roll effect on need | post exit test A shift/need  vs  B shift/need")
    for r_, end in life:
        pre_i = max(i for i in tA if i < r_["i"] and tA[i]["tr"])
        post = tA[r_["i"]]["tr"]["SW-26DEC28"]; pre = tA[pre_i]["tr"]["SW-26DEC28"]
        print(f"  {T(tA[r_['i']]['ts'])} {pre['eday']-pre['aday']}->{post['eday']-post['aday']}  | {pre['anchor']:.4f} {pre['cx']:.4f} {100*pre['shift']:+6.2f} {100*pre['need']:5.2f} | {post['anchor']:.4f} {post['cx']:.4f} {100*post['shift']:+6.2f} {100*post['need']:5.2f} | {100*(post['shift']-pre['shift']):+6.2f} = {-100*(post['cx']-pre['cx']):+6.2f} + {100*(post['mu']-post['muB']):+6.2f} + {100*(post['muB']-pre['mu']):+6.2f} | {100*(post['need']-post['needB']):+6.2f} | {100*post['shift']:+.2f}/{100*post['need']:.2f}  vs  {100*post['shiftB']:+.2f}/{100*post['needB']:.2f}")
print("  (roll effect on centre = centre carried from the NEW anchor minus centre carried from the PREVIOUS anchor one day longer, same frame, same wholesale curve; carry/time = pre-roll centre -> that previous-anchor centre; shift = centre - cross, so a cross move enters with a minus sign)")
tA = {t["i"]: t for t in RUNS[("live sched", "A")]["trace"]}

print("\n  Held-leg distance to the exit test, live-schedule path, first 3 anchored frames of each anchor life (c). dist = shift + need for a YES leg (exit fires at <= 0), need - shift for a NO leg; A as coded, B pre-roll basis")
for r_, end in life:
    for j in range(r_["i"], min(r_["i"] + 3, end)):
        t = tA[j]
        if not t["tr"]:
            continue
        x = t["tr"]["SW-26DEC28"]
        side = "Y" if any(h.endswith(":Y") for h in t["held"]) else ("N" if t["held"] else "-")
        d = lambda sh, nd: (100 * (sh + nd) if side == "Y" else 100 * (nd - sh)) if side != "-" else float("nan")
        print(f"   {T(t['ts'])}Z held={side} A dist {d(x['shift'], x['need']):+6.2f}  B dist {d(x['shiftB'], x['needB']):+6.2f}   (A shift {100*x['shift']:+.2f}/{100*x['need']:.2f}, B shift {100*x['shiftB']:+.2f}/{100*x['needB']:.2f})")

# ------------------------------------------------------------------ 5. synthetic D-26 roll
print("\n== 5. SYNTHETIC (what-if, not data): the 12-25 roll to D-26 on the book held now (118 YES >3.34 + 14 YES >3.36), W-28 ladder as of the last frame")
i = N - 1
fr = frames[i]
pos_now, cash_now = book_at(f6, fr["ts"], 1250.0)
for mname, m in (("0.75", 0.75), ("0.93", 0.93)):
    ctx = Rep(VA, "P4-06", f6, 1250.0).ctx_at(frames, i, positions=pos_now, cash=cash_now)
    p = G.GasLadderDrift({"margin": m}).p
    evs = probe.open_events(ctx, {})
    curve = G.wholesale_curve(ctx)
    d25 = [e for ev, e in evs.items() if e["ser"] == G.DAILY][0]
    w = evs["K:KXAAAGASW-26DEC28"]
    cxw = G.crossing(w["rows"]); x25 = G.crossing(d25["rows"])["x"]
    margin_used, _med, _n = G.margin_view(rep.mem["prt"], curve, p)
    fee = ctx.fee(w["rows"][cxw["b"]][2].id, 0.5, 100) / 100.0
    base = (fee + cxw["hs"]) / cxw["dens"] + p.interp
    def ev(x, day):
        mu, sens = G.carry_forward(x, day, w["day"], curve, p, margin_used)
        return mu - cxw["x"], max(p.min_shift, base + p.margin_z * p.margin_sd * sens)
    shA0, nA0 = ev(x25, d25["day"])
    print(f" margin {m} (used {margin_used:.4f}): last frame {T(fr['ts'])}Z D-25 anchor {x25:.4f}, W-28 cross {cxw['x']:.4f}; before any roll (3 days carried): shift {100*shA0:+.2f}c need {100*nA0:.2f}c")
    print("   D-26 anchor = D-25 anchor + delta, W-28 crossing fixed; A (D-26 anchor, 2 days carried) vs B (D-25 anchor carried 3 days: delta has no effect):")
    for dl in (-0.020, -0.015, -0.010, -0.005, 0.0, 0.0027, 0.005, 0.010):
        shA, nA = ev(x25 + dl, d25["day"] + 1)
        print(f"     delta {100*dl:+6.2f}c  A shift {100*shA:+6.2f} need {100*nA:5.2f} fires={shA <= -nA} | B shift {100*shA0:+6.2f} need {100*nA0:5.2f} fires={shA0 <= -nA0}")
    lo = None
    for k in range(0, 8000):
        sh, nd = ev(x25 - k * 0.00001, d25["day"] + 1)
        if sh <= -nd:
            lo = (-k * 0.00001, sh, nd); break
    print((f"   A fires on the YES book once the D-26 anchor is {-100*lo[0]:.2f}c below the D-25 anchor (shift {100*lo[1]:+.2f} <= -need {100*lo[2]:.2f}); B needs the W-28 crossing to rise {100*(shA0+nA0):.2f}c" if lo else "   A: no fire for a fall up to 80c"))
    r0 = ev(x25, d25["day"] + 1)
    print(f"   same level carried 2 days instead of 3 (delta 0): shift {100*r0[0]:+.2f} vs {100*shA0:+.2f} ({100*(r0[0]-shA0):+.2f}c), need {100*r0[1]:.2f} vs {100*nA0:.2f}")
