#!/usr/bin/env python3
"""P8-01 vol-input audit (read-only). Re-run:  python3 -B research/notes/p8-01-vol-input-audit-2026-12-21.py [--live-S 3684.5]

Reads only data/snaps, data/meta/perp_bars.json, data/meta/perp_tape.json, data/cache/perp_candles.json,
data/fills and data/accounts/<bot>.json (ledger, read-only). Never touches the network or any account tool.
Imports math helpers from engine.sdk (read-only; run with -B so no bytecode is written).
Prints markdown tables to stdout. No dated ticker is hard-coded: the ladder is found from the fills file.
"""
import sys, json, gzip, glob, math, datetime, argparse, re
sys.dont_write_bytecode = True
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.sdk import realized_vol, prob_above, norm_ppf, YEAR_S   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--bot", default="P8-01")
ap.add_argument("--live-S", type=float, default=None, help="gold index $/oz observed after the last snap (optional)")
ap.add_argument("--live-ts", type=float, default=None, help="unix ts of the live observation (default: last tape row)")
ap.add_argument("--live-quotes", default=None, help="live YES bid/ask per held strike, e.g. '3648=0.78/0.79,3678=0.58/0.59'")
args = ap.parse_args()

# ---- parameters copied from the bot (PARAMS) --------------------------------------------------------------
P = dict(prior={"KXGOLDD": 0.16, "KXWTI": 0.34}, perp={"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE"},
         vol_n=96, vol_w=0.5, inside=0.03, adv_base=0.005, model_margin=0.005, stale_k=0.8, p_lo=0.12, p_hi=0.88,
         max_gap=0.12, rungs=4)

bars = json.load(open(ROOT / "data/meta/perp_bars.json"))
tape = json.load(open(ROOT / "data/meta/perp_tape.json"))
candles = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
snaps = []
for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
    snaps.append(json.load(gzip.open(f)))
snaps.sort(key=lambda d: d["ts"])


def F(t, fmt="%d %H:%M"):
    return datetime.datetime.fromtimestamp(t, datetime.UTC).strftime(fmt)


# ---- the bot's vol input, replicated -------------------------------------------------------------------------
def bot_vol(perp, prior, ts, q):
    """(realised vol of last <=96 ref bars | None, blended+clamped vol, n bars). The current 30-min slot holds this tick's quote."""
    slot = int(ts // 1800) * 1800
    rows = [(r[0], r[2]) for r in bars[perp] if r[0] < slot and r[2] is not None]
    if q and q.get("ref") is not None:
        rows.append((slot, q["ref"]))
    rows = rows[-P["vol_n"]:]
    cs = (q or {}).get("cs") or 1.0
    v = realized_vol([(t, r / cs) for t, r in rows])
    vol = prior if v is None else (1 - P["vol_w"]) * prior + P["vol_w"] * v
    return v, max(0.5 * prior, min(2 * prior, vol)), len(rows)


def rv_candles(perp, t_end, hours, maxgap=3700.0):
    """Annualised vol of hourly candle closes in (t_end-hours, t_end], pairs with gap > maxgap skipped. Candle ts = period END."""
    rows = [(r[0], r[4]) for r in candles.get(perp, []) if r[4] and t_end - hours * 3600 <= r[0] <= t_end]
    acc = span = 0.0
    n = 0
    for (t0, a), (t1, b) in zip(rows, rows[1:]):
        dt = t1 - t0
        if 0 < dt <= maxgap:
            acc += math.log(b / a) ** 2
            span += dt
            n += 1
    return (math.sqrt(acc / span * YEAR_S) if n >= 3 and span > 0 else None), n


def pa(S, K, t, vol):
    return prob_above(S, K, t, vol)


def ladder_rungs(tick, ser, close=None):
    ms = [m for m in tick["markets"] if m.get("series") == ser and m.get("yb") is not None and m.get("ya") is not None
          and (m.get("strike") or {}).get("floor") is not None]
    if not ms:
        return []
    cands = [m["close"] for m in ms if m["close"] - tick["ts"] > 45 * 60]
    if not cands:
        return []
    c0 = close or min(cands)
    return sorted([m for m in ms if m["close"] == c0], key=lambda m: m["strike"]["floor"])


def mid_of(m):
    return (m["yb"] + m["ya"]) / 2.0


def fit_ladder(rungs, S, t, exclude=None, joint=True):
    """Least-squares vol (and optional index offset, fraction of S) against rung mids with 0.08<=mid<=0.92 and spread<=3c."""
    pts = [(m["strike"]["floor"], mid_of(m)) for m in rungs
           if 0.08 <= mid_of(m) <= 0.92 and (m["ya"] - m["yb"]) <= 0.03 + 1e-9 and m["id"] != exclude]
    if len(pts) < 4:
        return None
    best = None
    offs = [i * 0.00025 for i in range(-30, 31)] if joint else [0.0]
    for off in offs:
        for i in range(8, 400):
            v = i * 0.002
            e = sum((pa(S * (1 + off), K, t, v) - p) ** 2 for K, p in pts)
            if best is None or e < best[0]:
                best = (e, v, off)
    return best[1], best[2], math.sqrt(best[0] / len(pts)), len(pts)


def nbr_value(rungs, m):
    """YES value at m's strike by linear interpolation between the nearest lower and upper rung mids (own mid excluded)."""
    K = m["strike"]["floor"]
    lo = [r for r in rungs if r["strike"]["floor"] < K]
    hi = [r for r in rungs if r["strike"]["floor"] > K]
    if not lo or not hi:
        return None
    a, b = lo[-1], hi[0]
    w = (K - a["strike"]["floor"]) / (b["strike"]["floor"] - a["strike"]["floor"])
    return mid_of(a) * (1 - w) + mid_of(b) * w


def tick_idx(ts):
    i = -1
    for k, s in enumerate(snaps):
        if s["ts"] <= ts + 1e-6:
            i = k
    return i


def md(rows, head):
    print("| " + " | ".join(head) + " |")
    print("|" + "|".join("---" for _ in head) + "|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


# =============================================================================================================
fills = []
for f in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
    for l in open(f):
        r = json.loads(l)
        if r["bot"] == args.bot:
            fills.append(r)
fills.sort(key=lambda r: r["ts"])
print(f"# raw output: {args.bot}: {len(fills)} fills, {sum(r['qty'] for r in fills)} contracts; {len(snaps)} snaps {F(snaps[0]['ts'])}..{F(snaps[-1]['ts'])}Z\n")


def parse_inst(inst):
    m = re.match(r"K:([A-Z]+)-(\w+?)-T([\d.]+):([YN])$", inst)
    return m.group(1), float(m.group(3)), m.group(4), inst[2:-2]


# ---- 1. replication per slow tick, gold ladder --------------------------------------------------------------
ser_g = "KXGOLDD"
perp_g = P["perp"][ser_g]
K_fill = sorted({parse_inst(r["inst"])[1] for r in fills if parse_inst(r["inst"])[0] == ser_g})
print("## 1. Bot vol input and fair, every slow tick (gold)\n")
rows = []
tick_info = {}
for k, s in enumerate(snaps):
    q = s["perps"].get("P:" + perp_g)
    if not q:
        continue
    v, vol, n = bot_vol(perp_g, P["prior"][ser_g], s["ts"], q)
    rg = ladder_rungs(s, ser_g)
    if not rg:
        continue
    S = q["ref"] / q["cs"]
    t = (rg[0]["close"] - s["ts"]) / YEAR_S
    fit_fix = fit_ladder(rg, S, t, joint=False)
    fit_j = fit_ladder(rg, S, t, joint=True)
    c7, _ = rv_candles(perp_g, s["ts"], 168)
    c48, _ = rv_candles(perp_g, s["ts"], 48)
    c30, _ = rv_candles(perp_g, s["ts"], 720)
    tick_info[k] = dict(S=S, vol=vol, v=v, n=n, t=t, rg=rg, fit_fix=fit_fix, fit_j=fit_j, c7=c7, c48=c48, c30=c30, q=q)
    fl = {x: next((m for m in rg if m["strike"]["floor"] == x), None) for x in K_fill}
    ftxt = " / ".join(f"{pa(S, x, t, vol):.4f}" for x in K_fill if fl[x])
    rows.append([F(s["ts"], "%d %H:%M:%S"), f"{S:.1f}", n, "—" if v is None else f"{v*100:.2f}", f"{vol*100:.2f}",
                 ftxt, "—" if c7 is None else f"{c7*100:.1f}", "—" if c48 is None else f"{c48*100:.1f}",
                 "—" if fit_fix is None else f"{fit_fix[0]*100:.1f}", "—" if fit_j is None else f"{fit_j[0]*100:.1f} (off {fit_j[1]*1e4:+.0f}bp)"])
md(rows, ["tick (UTC)", "S $/oz", "bars", "bar realised vol %", "vol USED %", "bot fair YES @ " + "/".join(f"{x:g}" for x in K_fill),
          "candle 7d %", "candle 48h %", "ladder vol, S=ref %", "ladder vol, joint fit %"])

# ---- 2. fills: reproduce the logged fair --------------------------------------------------------------------
print("## 2. Each fill: logged fair vs fair recomputed from the posting tick\n")
rows, fill_ctx = [], []
for r in fills:
    ser, K, side, mid_id = parse_inst(r["inst"])
    best = None
    for k in range(tick_idx(r["ts"]), -1, -1):
        ti = tick_info.get(k) if ser == ser_g else None
        if ti is None:
            continue
        m = next((m for m in ti["rg"] if m["strike"]["floor"] == K), None)
        if not m:
            continue
        fy = min(0.995, max(0.005, pa(ti["S"], K, ti["t"], ti["vol"])))
        # the log's `fair` is the YES fair for either side (edge = fair_side - px)
        if abs(fy - r["fair"]) < 6e-5:
            best = (k, fy)
            break
    if best is None:
        rows.append([F(r["ts"], "%d %H:%M:%S"), f"{K:g}", side, r["qty"], r["px"], r["fair"], "NOT REPRODUCED", "", "", ""])
        fill_ctx.append(None)
        continue
    k, fy = best
    ti = tick_info[k]
    fill_ctx.append((k, fy))
    rows.append([F(r["ts"], "%d %H:%M:%S"), f"{K:g}", side, r["qty"], r["px"], r["fair"], f"{fy:.4f}", F(snaps[k]["ts"], "%H:%M:%S"),
                 f"{ti['vol']*100:.2f} (realised {ti['v']*100:.2f}, {ti['n']} bars)", f"{r['edge']:+.4f}"])
md(rows, ["fill ts (UTC)", "strike", "side", "qty", "px", "logged fair (YES)", "recomputed fair (YES)", "posting tick", "vol used %", "booked edge"])

# ---- 3. candle vol: head-of-research numbers, and what was knowable at each posting tick ----------------------
print("## 3. Hourly-candle realised vol (gaps > 3700 s skipped)\n")
tend = max(r[0] for r in candles[perp_g])
rows = []
for lab, hrs in (("48h", 48), ("7d", 168), ("30d", 720)):
    v, n = rv_candles(perp_g, tend, hrs)
    rows.append([f"gold, as of last candle {F(tend)}Z", lab, f"{v*100:.2f}", n])
for k in sorted({c[0] for c in fill_ctx if c}):
    for lab, hrs in (("48h", 48), ("7d", 168), ("30d", 720)):
        v, n = rv_candles(perp_g, snaps[k]["ts"], hrs)
        rows.append([f"gold, as of posting tick {F(snaps[k]['ts'], '%d %H:%M')}Z", lab, f"{v*100:.2f}", n])
md(rows, ["window end", "window", "vol %", "hourly returns"])

# ---- 4. markouts against independent values -------------------------------------------------------------------
print("## 4. Markout per fill vs independent values at +1 / +2 recorded steps (c per contract; + = value above our price)\n")
print("Values: A = perp ref -> fair with candle 7d vol as of that step; B = interpolation of the two neighbouring rungs' mids; "
      "C = leave-one-out ladder fit (vol+offset fitted without this rung). Side-adjusted (NO value = 1 - YES).\n")


def values(k, K, side):
    ti = tick_info[k]
    m = next((m for m in ti["rg"] if m["strike"]["floor"] == K), None)
    if not m:
        return None
    c7 = ti["c7"] or P["prior"][ser_g]
    A = pa(ti["S"], K, ti["t"], c7)
    B = nbr_value(ti["rg"], m)
    loo = fit_ladder(ti["rg"], ti["S"], ti["t"], exclude=m["id"], joint=True)
    C = pa(ti["S"] * (1 + loo[1]), K, ti["t"], loo[0]) if loo else None
    sgn = (lambda x: x) if side == "Y" else (lambda x: None if x is None else 1 - x)
    return sgn(A), sgn(B), sgn(C), m


rows, agg = [], {}
for r, fc in zip(fills, fill_ctx):
    ser, K, side, _ = parse_inst(r["inst"])
    if ser != ser_g:
        continue
    k0 = tick_idx(r["ts"])
    out = [F(r["ts"], "%d %H:%M:%S"), f"{K:g}{side}", r["qty"], r["px"]]
    for step in (1, 2):
        k = k0 + step
        if k >= len(snaps) or k not in tick_info:
            out += ["n/a", "n/a", "n/a"]
            continue
        v = values(k, K, side)
        if not v:
            out += ["n/a"] * 3
            continue
        mo = [None if x is None else (x - r["px"]) * 100 for x in v[:3]]
        out += [("n/a" if x is None else f"{x:+.1f}") for x in mo]
        for nm, x in zip("ABC", mo):
            if x is not None:
                a = agg.setdefault((step, K, side, nm), [0.0, 0])
                a[0] += x * r["qty"]
                a[1] += r["qty"]
    rows.append(out)
md(rows, ["fill", "rung", "qty", "px", "+1 A", "+1 B", "+1 C", "+2 A", "+2 B", "+2 C"])
rows = [[f"+{st}", f"{K:g}{sd}", nm, f"{a[0]/a[1]:+.2f}", a[1]] for (st, K, sd, nm), a in sorted(agg.items())]
md(rows, ["step", "rung", "value", "qty-weighted markout c/ct", "contracts"])

# ---- 5. counterfactual: fair and quote under other vols ----------------------------------------------------------
print("## 5. What the bot would have posted with a different vol input (inventory skew and adv margin taken as 0)\n")


def would_quote(ti, s, vol, K, side):
    """Replicates the quote block of on_tick for one rung/side. Returns (fair YES, quote px or None, reason)."""
    rg = ti["rg"]
    S, t = ti["S"], ti["t"]
    fairs = {m["id"]: min(0.995, max(0.005, pa(S, m["strike"]["floor"], t, vol))) for m in rg}
    cand = [m for m in rg if P["p_lo"] <= fairs[m["id"]] <= P["p_hi"] and abs(fairs[m["id"]] - mid_of(m)) <= P["max_gap"]]
    cand.sort(key=lambda m: abs(fairs[m["id"]] - 0.5))
    cand = cand[:P["rungs"]]
    m = next(m for m in rg if m["strike"]["floor"] == K)
    f = fairs[m["id"]]
    if m not in cand:
        why = "outside p_lo/p_hi" if not (P["p_lo"] <= f <= P["p_hi"]) else ("|fair-mid|>max_gap: rung skipped" if abs(f - mid_of(m)) > P["max_gap"] else "not among 4 nearest rungs")
        return f, None, why
    fs = f if side == "Y" else 1 - f
    bid_m = m["yb"] if side == "Y" else m["nb"]
    ask_m = m["ya"] if side == "Y" else m["na"]
    tk = 0.01
    z = norm_ppf(min(0.995, max(0.005, fs)))
    tl = max(m["close"] - s["ts"], 900.0)
    stale = min(0.3, math.exp(-0.5 * z * z) / 2.5066 * math.sqrt(1800.0 / tl))
    edge = max(P["inside"], P["adv_base"] + P["model_margin"]) + P["stale_k"] * stale   # maker fee 0 on this series (fee flag 0)
    px = min(fs - edge, ask_m - tk)
    px = round(int(px / tk + 1e-9) * tk, 4)
    if px < max(tk, (bid_m or 0) - 2 * tk) or px >= 0.99:
        return f, None, f"quote {px:.2f} < touch bid {bid_m:.2f} - 2c: pulled"
    return f, px, f"posts {px:.2f} (edge {edge*100:.1f}c, touch bid {bid_m:.2f} ask {ask_m:.2f})"


rows = []
seen = set()
for r, fc in zip(fills, fill_ctx):
    if not fc:
        continue
    ser, K, side, _ = parse_inst(r["inst"])
    k = fc[0]
    if (k, K, side) in seen:
        continue
    seen.add((k, K, side))
    ti, s = tick_info[k], snaps[k]
    variants = [("bot (bars+prior)", ti["vol"]), ("candle 7d as of tick", ti["c7"]), ("candle 48h as of tick", ti["c48"]),
                ("ladder vol, S=ref", ti["fit_fix"][0] if ti["fit_fix"] else None),
                ("ladder vol, joint fit", ti["fit_j"][0] if ti["fit_j"] else None),
                ("prior 16% (no blend)", P["prior"][ser_g])]
    fills_k = [x for x, c in zip(fills, fill_ctx) if c and c[0] == k and parse_inst(x["inst"])[1:3] == (K, side)]
    qty = sum(x["qty"] for x in fills_k)
    for name, vv in variants:
        if vv is None:
            continue
        f, px, why = would_quote(ti, s, vv, K, side)
        fs = f if side == "Y" else 1 - f
        prevented = qty if (px is None) else sum(x["qty"] for x in fills_k if x["px"] > px + 1e-9)
        rows.append([f"{K:g}{side} @ tick {F(s['ts'], '%H:%M')}", name, f"{vv*100:.1f}", f"{fs:.4f}", f"{(fs - r['px'])*100:+.1f}", why, f"{prevented}/{qty}"])
md(rows, ["rung / posting tick", "vol input", "vol %", "fair of side", "edge vs fill px (c)", "what the bot does", "contracts not filled at the fill px"])

# ---- 6. exposure ---------------------------------------------------------------------------------------------------
print("## 6. Inventory and resting orders (ledger data/accounts, read-only) and settlement scenarios\n")
acc = json.load(open(ROOT / f"data/accounts/{args.bot}.json"))
rows, tot_cost, tot_mk = [], 0.0, 0.0
for tok, p in acc["pos"].items():
    cost, mk = p["q"] * p["avg"], p["q"] * p["mk"]
    tot_cost += cost
    tot_mk += mk
    rows.append([tok[2:], p["q"], f"{p['avg']:.2f}", f"{p['mk']:.2f}", f"{cost:.2f}", f"{mk:.2f}", f"{mk-cost:+.2f}"])
md(rows, ["position", "qty", "avg", "ledger mark (bid)", "cost $", "marked $", "unrealised $"])
print(f"inventory cost ${tot_cost:.2f}, marked ${tot_mk:.2f}, unrealised {tot_mk-tot_cost:+.2f}; cash {acc['cash']:.2f}\n")
rows, tot_o = [], 0.0
for o in acc["orders"]:
    tot_o += o["qty"] * o["limit"]
    rows.append([o["inst"][2:], o["side"], o["qty"], o["limit"], f"{o['qty']*o['limit']:.2f}", f"{o['fair']:.4f}", F(o["ts"], "%d %H:%M:%S")])
md(rows, ["resting order", "side", "qty", "limit", "notional $", "YES fair logged", "posted"])
print(f"resting notional ${tot_o:.2f}\n")

last = max(tick_info)
ti = tick_info[last]
S_now = args.live_S or ti["S"]
close_ts = ti["rg"][0]["close"]
t_ref = tape[perp_g][-1][0] if args.live_S else snaps[last]["ts"]
t_now = (close_ts - t_ref) / YEAR_S
c7_end, _ = rv_candles(perp_g, tend, 168)
print(f"Expected value of the gold positions at S={S_now:.1f} $/oz, {t_now*YEAR_S/3600:.1f} h to close, under different vols:\n")
rows = []
for name, vv in (("bot vol at last tick", ti["vol"]), ("candle 7d (end of data)", c7_end), ("ladder vol (joint, last snap)", ti["fit_j"][0]),
                 ("candle 48h (end of data)", rv_candles(perp_g, tend, 48)[0]), ("30%", 0.30)):
    ev = 0.0
    for tok, p in acc["pos"].items():
        ser, K, side, _ = parse_inst(tok)
        if ser != ser_g:
            continue
        py = pa(S_now, K, t_now, vv)
        val = py if side == "Y" else 1 - py
        ev += p["q"] * (val - p["avg"])
    rows.append([name, f"{vv*100:.1f}", f"{ev:+.2f}"])
md(rows, ["vol", "%", "expected settlement P&L of the gold inventory $"])
print("Settlement P&L by gold close ($, no fees; Y wins if close > K, N wins if close <= K):\n")
rows = []
for ST in (3600, 3640, 3650, 3660, 3670, 3680, 3700, 3740):
    pl = 0.0
    for tok, p in acc["pos"].items():
        ser, K, side, _ = parse_inst(tok)
        if ser != ser_g:
            continue
        win = (ST > K) if side == "Y" else (ST <= K)
        pl += p["q"] * ((1.0 if win else 0.0) - p["avg"])
    rows.append([ST, f"{pl:+.2f}"])
md(rows, ["gold close", "P&L $"])

# ---- 6b. vol sensitivity of the two booked edges, and the vol at which the bot would still post ------------------
print("## 6b. Fair and edge vs the fill price as a function of the vol input\n")
rows = []
for k in sorted({c[0] for c in fill_ctx if c}):
    ti, s = tick_info[k], snaps[k]
    for (K, side, px) in {(parse_inst(x["inst"])[1], parse_inst(x["inst"])[2], x["px"]) for x, c in zip(fills, fill_ctx) if c and c[0] == k}:
        row = [f"{K:g}{side} @ tick {F(s['ts'], '%H:%M')} (S {ti['S']:.1f}, px {px})"]
        for vv in (0.08, 0.0925, 0.12, 0.16, 0.20, 0.211, 0.234, 0.288):
            fy = pa(ti["S"], K, ti["t"], vv)
            fs = fy if side == "Y" else 1 - fy
            row.append(f"{vv*100:.1f}%: {fs:.3f} ({(fs-px)*100:+.1f}c)")
        # highest vol at which the bot still posts (quote >= touch bid - 2c)
        post_v = None
        for i in range(8, 400):
            vv = i * 0.001
            f, qpx, why = would_quote(ti, s, vv, K, side)
            if qpx is not None:
                post_v = vv
        brk = None
        for i in range(8, 600):
            vv = i * 0.001
            fy = pa(ti["S"], K, ti["t"], vv)
            fs = fy if side == "Y" else 1 - fy
            if fs - px <= 0:
                brk = vv
                break
        row.append(f"posts only if vol <= {post_v*100:.1f}%" if post_v else "never posts")
        row.append(f"fair = fill px at vol {brk*100:.1f}%" if brk else "edge>0 up to 60%")
        rows.append(row)
md(rows, ["rung", "vol 8%", "9.25% (bot)", "12%", "16% (prior)", "20%", "21.1% (7d)", "23.4% (ladder)", "28.8% (30d)", "bot's own gate", "zero-edge vol"])

if args.live_quotes:
    print("## 6c. Live marks after the last snapshot (quotes passed on the command line; source: Kalshi public get_market / get_perps_market)\n")
    lt = args.live_ts or tape[perp_g][-1][0]
    t_l = (close_ts - lt) / YEAR_S
    rows = []
    for item in args.live_quotes.split(","):
        Ks, qs = item.split("=")
        K = float(Ks)
        yb, ya = [float(x) for x in qs.split("/")]
        pos = next((p for tok, p in acc["pos"].items() if parse_inst(tok)[1] == K), None)
        if not pos:
            continue
        tok = next(tok for tok in acc["pos"] if parse_inst(tok)[1] == K)
        side = parse_inst(tok)[2]
        bid_val = yb if side == "Y" else 1 - ya
        for name, vv in (("candle 7d", c7_end), ("ladder vol 23.6%", ti["fit_j"][0])):
            fy = pa(S_now, K, t_l, vv)
            val = fy if side == "Y" else 1 - fy
            rows.append([f"{K:g}{side}", pos["q"], pos["avg"], f"{yb:.2f}/{ya:.2f}", f"{bid_val:.2f}", f"{(bid_val-pos['avg'])*100:+.1f}", f"{(bid_val-pos['avg'])*pos['q']:+.2f}",
                         name, f"{val:.3f}", f"{(val-pos['avg'])*100:+.1f}"])
    md(rows, ["position", "qty", "avg", "live YES bid/ask", "live mark (bid)", "mark vs avg c", "mark P&L $", "independent vol", "model value", "model vs avg c"])
    Kl = max(parse_inst(tok)[1] for tok in acc["pos"] if parse_inst(tok)[2] == "Y")
    print(f"P(gold close <= {Kl:g}) from S_live={S_now:.1f}, {t_l*YEAR_S/3600:.1f} h: " + ", ".join(
        f"{n} {1-pa(S_now, Kl, t_l, v):.3f}" for n, v in (("7d vol", c7_end), ("ladder vol", ti["fit_j"][0]), ("30% vol", 0.30))) + "\n")

# ---- 7. WTI leg -----------------------------------------------------------------------------------------------------
print("## 7. WTI leg: bars when the perp is closed and the vol they give\n")
ser_w, perp_w = "KXWTI", P["perp"]["KXWTI"]
rows = []
for k, s in enumerate(snaps):
    q = s["perps"].get("P:" + perp_w)
    if not q:
        continue
    v, vol, n = bot_vol(perp_w, P["prior"][ser_w], s["ts"], q)
    rg = ladder_rungs(s, ser_w)
    if not rg:
        continue
    S = q["ref"] / q["cs"]
    t = (rg[0]["close"] - s["ts"]) / YEAR_S
    ff = fit_ladder(rg, S, t, joint=False)
    fj = fit_ladder(rg, S, t, joint=True)
    c7, _ = rv_candles(perp_w, s["ts"], 168)
    c30, _ = rv_candles(perp_w, s["ts"], 720)
    wb = [r for r in bars[perp_w] if r[0] <= s["ts"]][-P["vol_n"]:]
    nflat = sum(1 for a, b in zip(wb, wb[1:]) if a[2] == b[2])
    rows.append([F(s["ts"], "%d %H:%M"), q.get("open"), f"{S:.2f}", n, f"{nflat}/{max(len(wb)-1,0)}", "—" if v is None else f"{v*100:.2f}", f"{vol*100:.2f}",
                 "—" if c7 is None else f"{c7*100:.1f}", "—" if c30 is None else f"{c30*100:.1f}",
                 "—" if ff is None else f"{ff[0]*100:.1f}", "—" if fj is None else f"{fj[0]*100:.1f}"])
sel = [r for i, r in enumerate(rows) if i % 6 == 0 or i >= len(rows) - 8]
md(sel, ["tick (UTC)", "perp open", "ref $/bbl", "bars", "zero-return pairs", "bar realised vol %", "vol USED %", "candle 7d %", "candle 30d %",
         "ladder vol S=ref %", "ladder vol joint %"])
print("WTI resting-order fairs reproduced from the last slow snapshot at/before the order (fast steps re-use its quotes) with t from the order timestamp:\n")
rows = []
for o in acc["orders"]:
    ser, K, side, _ = parse_inst(o["inst"])
    if ser != ser_w:
        continue
    ks = tick_idx(o["ts"])
    q = snaps[ks]["perps"]["P:" + perp_w]
    v, vol, nb = bot_vol(perp_w, P["prior"][ser_w], snaps[ks]["ts"], q)
    close = o["mm"]["close"]
    t = (close - o["ts"]) / YEAR_S
    S = q["ref"] / q["cs"]
    fy = pa(S, K, t, vol)
    rg = ladder_rungs(snaps[ks], ser_w)
    ff = fit_ladder(rg, S, (close - snaps[ks]["ts"]) / YEAR_S, joint=False)
    c7, _ = rv_candles(perp_w, o["ts"], 168)
    f7 = pa(S, K, t, c7)
    fl = pa(S, K, t, ff[0]) if ff else None
    rows.append([o["inst"][2:], o["limit"], f"{o['fair']:.4f}", f"{fy:.4f}", f"{vol*100:.1f} (bars {v*100:.1f})", f"{f7:.4f} ({c7*100:.0f}%)",
                 "n/a" if fl is None else f"{fl:.4f} ({ff[0]*100:.0f}%)", F(snaps[ks]["ts"], "%H:%M:%S")])
md(rows, ["order", "limit (NO)", "logged YES fair", "recomputed", "vol used %", "YES fair at candle-7d vol", "YES fair at ladder vol", "snapshot used"])
