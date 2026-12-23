#!/usr/bin/env python3
"""P6 quant: audit of every P6-03 (p6_gold_ladder_fair_m1, KXGOLDD ladder vs the gold perp) fill.

READ-ONLY. Reads data/fills/*.jsonl (P6-03 rows), data/accounts/P6-03.json (only the `subj` fair logged at the last
fill, used for the exit's logged fair), data/meta/{settled,perp_tape,perp_bars}.json, data/cache/perp_candles.json and
data/snaps/*/*.json.gz. Writes nothing; prints markdown to stdout. Imports the helper functions of
research/notes/code/p6_gold_settlement_basis.py (same conventions: underlying = price / cs; YES = candle close ABOVE
the strike; zero-drift lognormal; trading-hour clock with the Fri 22:00 - Sun 23:00 UTC closure removed; candle `ts` is
the END of the candle).

Rerun (repo root, numpy + scipy, tens of seconds, deterministic):
    python3 research/notes/code/p6_p603_fill_audit.py                 # with the two EXTERNAL settlement results below
    python3 research/notes/code/p6_p603_fill_audit.py --no-external   # ledger only (settlement section degrades)
    python3 research/notes/code/p6_p603_fill_audit.py --extra-result K:KXGOLDD-...-T<strike>=0|1   # add more (flagged EXTERNAL)

EXTERNAL inputs (not in the ledger; each is printed with its provenance wherever used):
    EXTERNAL_RESULTS below = `result` / `status` fields of the public Kalshi get_market tool, read 2026-12-23 18:30Z.
    If data/meta/settled.json later holds the same market, the ledger value is used and a mismatch is printed.

Sections: 1 fills, 2 re-price at two independent vols (per LESSONS rule 1), 3 settlement and mark-outs,
4 basis (n closes), 5 delta rule, 6 screen replay. No strategy file is touched; nothing dated is written into a strategy.
"""
import argparse
import glob
import importlib.util
import json
import math
import statistics
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("gb", ROOT / "research/notes/code/p6_gold_settlement_basis.py")
gb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gb)

BOT = "P6-03"
CS = 0.001
HRS_YR = 8760.0
EXTERNAL_RESULTS = {  # market id -> (result 1=yes/0=no, provenance)
    "K:KXGOLDD-26DEC2217-T3600": (0, "EXTERNAL public get_market, status finalized, result no, fetched 2026-12-23T18:30:22Z"),
    "K:KXGOLDD-26DEC2217-T3590": (1, "EXTERNAL public get_market, status finalized, result yes, fetched 2026-12-23T18:30:25Z"),
    # 12-21 close: T3608 and T3618 (YES) are in the ledger; the upper bound is external (also read by the 12-22 basis note)
    "K:KXGOLDD-26DEC2117-T3628": (0, "EXTERNAL public get_market, status finalized, result no, fetched 2026-12-23T18:37:12Z"),
}
# bot parameters (copied from the seated strategy's PARAMS)
P = {"edge_min": 0.05, "vol_floor": 0.12, "vol_long": 0.15, "vol_blend": 0.5, "vol_bump": 0.30, "min_hours": 0.75,
     "px_lo": 0.04, "px_hi": 0.96, "exit_tol": 0.005}
utc = gb.utc
f1 = gb.f1
table = gb.table


def kfee(px, qty, mult=1.0):
    """Kalshi taker fee for a whole order, rounded UP to the cent: ceil(0.07 * qty * p * (1-p))."""
    return math.ceil(0.07 * mult * qty * px * (1 - px) * 100 - 1e-9) / 100.0


def fee_ct(px, qty):
    return kfee(px, qty) / qty


def pyes(L, K, h, vol):
    return gb.p_above(L, K, h, vol)


def delta_c(L, K, h, vol, d=0.5):
    """cents of YES fair per $1 of gold (central difference)."""
    return 100.0 * (pyes(L + d, K, h, vol) - pyes(L - d, K, h, vol)) / (2 * d)


def invert_vol(p_target, L, K, h):
    f = lambda v: pyes(L, K, h, v) - p_target
    try:
        return brentq(f, 0.01, 3.0, xtol=1e-7)
    except ValueError:
        return float("nan")


def closed_seconds(a, b):
    """verbatim from the bot (Fri 22:00 - Sun 23:00 UTC), for the replica of its vol input."""
    if b <= a:
        return 0.0
    wk = 7 * 86400.0
    mon0 = 4 * 86400.0
    w = math.floor((a - mon0) / wk) - 1
    total = 0.0
    for _ in range(60):
        s = mon0 + w * wk + 4 * 86400 + 22 * 3600
        e = mon0 + w * wk + 6 * 86400 + 23 * 3600
        if s >= b:
            break
        total += max(0.0, min(b, e) - max(a, s))
        w += 1
    return total


def bot_vol_replica(candles, bars, now, candle_cut):
    """Replica of the bot's vol_est: hourly closes (candles with end label <= candle_cut) stitched with the engine's 30-min
    bars at whole hours (as engine/perptape.py does), consecutive 1h steps, 7-day window, closure steps dropped, blend 0.5/0.15."""
    out = [(c[0], c[4] / CS) for c in candles if c[0] <= candle_cut and c[4] is not None]
    last = out[-1][0] if out else 0
    for r in bars:
        if r[0] <= now and r[0] > last + 3500 and r[1] is not None and int(r[0]) % 3600 == 0:
            out.append((r[0], r[1] / CS))
    if not out:
        return None, None
    t_end = out[-1][0]
    acc = span = 0.0
    for (t0, a), (t1, b) in zip(out, out[1:]):
        if t1 - t0 != 3600 or t1 < t_end - 7 * 86400 or not (a and b and a > 0 and b > 0):
            continue
        if closed_seconds(t0, t1) > 0:
            continue
        acc += math.log(b / a) ** 2
        span += 3600.0
    if span < 60 * 3600:
        return None, None
    rv = math.sqrt(acc / span * 365.0 * 86400.0)
    return rv, max(P["vol_floor"], P["vol_blend"] * rv + (1 - P["vol_blend"]) * P["vol_long"])


def frame_at_or_before(frames, ts):
    best = None
    for fr in frames:
        if fr["ts"] <= ts + 1e-6:
            best = fr
        else:
            break
    return best


def frame_near(frames, target, lo_tol=120.0):
    c = [fr for fr in frames if fr["ts"] >= target - lo_tol]
    return min(c, key=lambda fr: abs(fr["ts"] - target)) if c else None


def mkt(frame, mid):
    for m in frame["markets"]:
        if m["id"] == mid:
            return m
    return None


def parse_inst(inst):
    mid, side = inst.rsplit(":", 1)
    return mid, side, float(mid.rsplit("-T", 1)[1]), mid.rsplit("-T", 1)[0]


def side_fair(p_yes, side):
    return p_yes if side == "Y" else 1.0 - p_yes


def isnan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-external", action="store_true")
    ap.add_argument("--extra-result", action="append", default=[])
    a = ap.parse_args()

    frames = gb.load_frames()
    candles = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]["KXGOLDPERP"]
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))["KXGOLDPERP"]
    tape = json.load(open(ROOT / "data/meta/perp_tape.json"))["KXGOLDPERP"]
    acct = json.load(open(ROOT / ("data/accounts/%s.json" % BOT)))
    fills = []
    for p in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for line in open(p):
            if line.strip():
                r = json.loads(line)
                if r.get("bot") == BOT:
                    fills.append(r)
    fills.sort(key=lambda r: r["ts"])

    print("# p6_p603_fill_audit output (every number below is printed by this script)\n")
    print("Inputs: %d frames %s to %s UTC; %d P6-03 fill rows; hourly candles %d rows, last end-label %s UTC; perp tape %s to %s UTC; "
          "account `n_fills` %s, `real` %s, `fees` %s.\n" % (
              len(frames), utc(frames[0]["ts"], "%m-%d %H:%M"), utc(frames[-1]["ts"], "%m-%d %H:%M"), len(fills), len(candles),
              utc(candles[-1][0], "%m-%d %H:%M"), utc(tape[0][0], "%m-%d %H:%M"), utc(tape[-1][0], "%m-%d %H:%M"),
              acct.get("n_fills"), f1(acct.get("real")), f1(acct.get("fees"))))

    # ------------------------------------------------------------------------------------------------ 1 fills
    print("## 1. The fills (raw ledger rows; exit rows with one `ts` are ONE order walked across book levels)\n")
    rows = []
    for r in fills:
        mid, side, K, ev = parse_inst(r["inst"])
        fr = frame_at_or_before(frames, r["ts"])
        close = next(m["close"] for m in fr["markets"] if m["id"] == mid)
        rows.append([utc(r["ts"], "%m-%d %H:%M:%S"), r["inst"].replace("K:", ""), r["side"], r["qty"], r["px"], r["fee"], r["tag"],
                     r.get("fair", "-"), r.get("edge", "-"), "%s (dt %.3fs)" % (utc(fr["ts"], "%H:%M:%S"), r["ts"] - fr["ts"]), utc(close, "%m-%d %H:%MZ")])
    table(["fill ts", "inst", "side", "qty", "px", "fee $", "tag", "logged fair", "logged edge", "frame at/before", "close"], rows)
    print("Fee check: Kalshi fee `ceil(0.07*qty*p*(1-p))` per fill row reproduces the recorded fee on %d of %d rows (rounded up on the whole fill row, "
          "so the per-contract fee depends on the lot).\n" % (sum(abs(kfee(r["px"], r["qty"]) - r["fee"]) < 0.005 for r in fills), len(fills)))
    buys = [r for r in fills if r["side"] == "buy"]
    sells = [r for r in fills if r["side"] == "sell"]
    cost = sum(r["qty"] * r["px"] for r in buys)
    proceeds = sum(r["qty"] * r["px"] for r in sells)
    fees_b, fees_s = sum(r["fee"] for r in buys), sum(r["fee"] for r in sells)
    print("Ledger P&L re-added: buys $%s + fee $%s, sells $%s - fee $%s => net realised %s (account `real` %s, `fees` %s).\n" % (
        f1(cost), f1(fees_b), f1(proceeds), f1(fees_s), f1(proceeds - fees_s - cost - fees_b), f1(acct.get("real")), f1(acct.get("fees"))))
    b0 = buys[0]
    print("Logged-fair convention: for the NO buy, 1 - logged fair - px = %s equals the logged edge %s, so the logged `fair` %s is the **YES** fair p0 (the bot passes "
          "fair=p0 for both sides) and the NO fair is %s. The fee is NOT in the logged edge.\n" % (f1(1 - b0["fair"] - b0["px"], 4), f1(b0["edge"], 4), f1(b0["fair"], 4), f1(1 - b0["fair"], 4)))

    # ------------------------------------------------------------------------------------------------ 2 re-price
    print("## 2. Re-price every fill at two independent vols (LESSONS rule 1)\n")
    print("Vol (a) = trailing 7-day trading-hour realised vol of hourly perp candles whose END label is <= the fill time (no later candle). "
          "Vol (b) = ladder-implied vol from the same-close frame at/before the fill (rungs: two-sided, spread <= 5c, mid in [.03,.97]): "
          "**VI** vol-only fit with the level fixed at ref, **VI-loo** the same excluding the traded rung, **VJ-loo** free level AND vol excluding the traded rung "
          "(then the traded rung is priced at the fitted level: the rung against its neighbours). `bot vol` is inverted from the logged fair at the frame's "
          "ref and trading hours to close (the bot's own input, not a logged field). Edge = fair(side) - px - fee/ct for a buy (px is the ask, so the half-spread "
          "is already inside px; `edge vs mid` shows it separately); for an exit edge = px - fee/ct - fair(side) (> 0 = sold above fair).\n")
    orders, seen = [], {}
    for r in fills:
        k = (r["ts"], r["inst"], r["side"])
        if k in seen:
            o = seen[k]
            o["qty"] += r["qty"]
            o["notional"] += r["qty"] * r["px"]
            o["fee"] += r["fee"]
            o["levels"].append((r["qty"], r["px"], r["fee"]))
        else:
            o = dict(ts=r["ts"], inst=r["inst"], side=r["side"], qty=r["qty"], notional=r["qty"] * r["px"], fee=r["fee"], tag=r["tag"],
                     fair=r.get("fair"), levels=[(r["qty"], r["px"], r["fee"])])
            seen[k] = o
            orders.append(o)
    for o in orders:
        mid_id, side, K, ev = parse_inst(o["inst"])
        fr = frame_at_or_before(frames, o["ts"])
        m = mkt(fr, mid_id)
        close = m["close"]
        pf = gb.perp_of(fr)
        ref, pmid = pf["ref"], pf["mid"]
        h = gb.trading_hours_between(fr["ts"], close)
        avgpx = o["notional"] / o["qty"]
        subj = acct.get("subj", {}).get("U:GOLD@%d" % int(close), {}) or {}
        logged_yes = o["fair"] if o["fair"] is not None else subj.get("fair")
        logged_src = "fill row" if o["fair"] is not None else "data/accounts/%s.json subj fair (stamped %s)" % (BOT, utc(subj.get("fair_ts", 0), "%H:%M:%S"))
        vbot = invert_vol(logged_yes, ref, K, h)
        va, na_, age = gb.candle_vol(candles, fr["ts"])
        rep = []
        for lab, cut in (("candles to 00:00 same day + bars", math.floor(fr["ts"] / 86400) * 86400),
                         ("candles to 00:00 day before + bars", math.floor(fr["ts"] / 86400) * 86400 - 86400),
                         ("all candles ended by fill + bars", fr["ts"])):
            rv, bv = bot_vol_replica(candles, bars, fr["ts"], cut)
            rep.append((lab, rv, bv))
        rg = gb.rungs_of(fr, close, "F1")
        rg_loo = [x for x in rg if x[0] != K]
        vi = gb.fit_vol(rg, h, ref) if len(rg) >= 3 else None
        vi_loo = gb.fit_vol(rg_loo, h, ref) if len(rg_loo) >= 3 else None
        Lj = vj = rmj = None
        if len(rg_loo) >= 3:
            Lj, vj, rmj = gb.fit_joint(rg_loo, h, ref)
        o["fr_m"] = m
        # perp context: hourly candle closes just before the fill (candle end-label <= fill) vs ref/mid at the fill
        prev_c = [c_ for c_ in candles if c_[0] <= fr["ts"]][-1]
        nxt_c = [c_ for c_ in candles if c_[0] > fr["ts"]][:1]
        o["ctx_candle"] = "perp candle ending %s closed $%s; the next candle (to %s) opened $%s, range $%s-$%s; ref/mid at the fill $%s/$%s" % (
            utc(prev_c[0], "%H:%M"), f1(prev_c[4] / CS), utc(nxt_c[0][0], "%H:%M") if nxt_c else "-", f1(nxt_c[0][1] / CS) if nxt_c else "-",
            f1(nxt_c[0][3] / CS) if nxt_c else "-", f1(nxt_c[0][2] / CS) if nxt_c else "-", f1(ref), f1(pmid))
        o.update(dict(fr=fr, K=K, side_=side, ref=ref, pmid=pmid, h=h, close=close, vbot=vbot, va=va, vi=vi, vi_loo=vi_loo, Lj=Lj, vj=vj,
                      logged_yes=logged_yes, avgpx=avgpx, mid_id=mid_id, ev=ev))
        print("### %s %s %s %d @ %s on %s (frame %s, dt %.3fs)\n" % (utc(o["ts"], "%m-%d %H:%M:%S"), o["side"].upper(), side, o["qty"],
                                                                   f1(avgpx, 4), mid_id.replace("K:", ""), utc(fr["ts"], "%H:%M:%S"), o["ts"] - fr["ts"]))
        print("- Level the bot used: perp **ref $%s** (mid $%s, mid - ref $%s); strike $%s; hours to close on the trading clock **%.3f** (wall clock %.3f). "
              "Logged YES fair %s (source: %s)." % (f1(ref), f1(pmid), f1(pmid - ref), f1(K, 0), h, (close - fr["ts"]) / 3600.0, f1(logged_yes, 4), logged_src))
        print("- **Vol the bot used (inverted from its logged fair): %s**. Replica of its vol input from the repo's candles/bars (depends on the unknown cache refresh time; "
              "a consistency check, not a fact): %s." % (f1(vbot, 4), "; ".join("%s: rv %s -> blend %s" % (lab, f1(rv, 3), f1(bv, 3)) for lab, rv, bv in rep)))
        print("- Vol (a), 7-day trading-hour realised as known at the fill: **%s** (n=%d hourly returns, last candle ended %.2f h before the fill). Vol (b): **VI %s**, **VI-loo %s**, "
              "VJ-loo level $%s (ref %+.2f) vol %s (rmse %sc)." % (f1(va, 3), na_, age, f1(vi, 3), f1(vi_loo, 3), f1(Lj), (Lj - ref) if Lj else float("nan"), f1(vj, 3), f1((rmj or 0) * 100, 2)))
        print("- Perp context (hourly candles, perp trade price; the 24 h tape no longer holds this minute): %s." % o["ctx_candle"])
        print("- Rungs in the frame fit (F1): %d (%s)\n" % (len(rg), ", ".join("%g@%.3f" % (x[0], x[1]) for x in rg)))
        qb, qa = (m.get("nb"), m.get("na")) if side == "N" else (m.get("yb"), m.get("ya"))
        hs = (qa - qb) / 2.0 if (qa is not None and qb is not None) else None
        mid_side = (qa + qb) / 2.0 if hs is not None else None
        fc = o["fee"] / o["qty"]
        variants = [("bot (logged fair)", vbot, ref), ("(a) 7d realised", va, ref), ("(a) 7d realised, level = perp mid", va, pmid),
                    ("(b) VI (fit incl. rung)", vi, ref), ("(b) VI-loo", vi_loo, ref)]
        if Lj:
            variants.append(("(b) VJ-loo, level = fitted L", vj, Lj))
        erows = []
        for nm, v, L in variants:
            if isnan(v):
                continue
            py = pyes(L, K, h, v)
            fs = side_fair(py, side)
            if o["side"] == "buy":
                edge_mid = fs - mid_side if mid_side is not None else None
                net = fs - avgpx - fc
                erows.append([nm, f1(v, 3), f1(L), f1(py, 4), f1(fs, 4), f1(edge_mid * 100, 1) if edge_mid is not None else "-", f1(hs * 100, 1) if hs is not None else "-",
                              f1(fc * 100, 2), f1((fs - avgpx) * 100, 1), f1(net * 100, 1), "YES" if net > 0 else "NO"])
            else:
                net = avgpx - fc - fs
                erows.append([nm, f1(v, 3), f1(L), f1(py, 4), f1(fs, 4), "-", "-", f1(fc * 100, 2), f1((avgpx - fs) * 100, 1), f1(net * 100, 1), "sold above fair" if net > 0 else "sold below fair"])
        table(["fair source", "vol", "level $", "YES fair", "fair(%s)" % side, "edge vs frame mid c", "half-spread c", "fee/ct c", "edge before fee c", "net edge c",
               "clears fee+half-spread" if o["side"] == "buy" else "exit vs fair"], erows)
        if o["side"] == "buy":
            fee100 = kfee(avgpx, 100) / 100.0
            pvs = [pyes(ref, K, h, vbot * (1 + P["vol_bump"])), pyes(ref, K, h, vbot * (1 - P["vol_bump"])), pyes(ref, K, h, vbot)]
            fc_band = (1.0 - max(pvs)) if side == "N" else min(pvs)
            print("Bot's own screen reproduced (ask %s, 100-lot cost %s): band-worst fair %s -> band edge %s c vs edge_min %s c." % (
                f1(qa, 2), f1(avgpx + fee100, 4), f1(fc_band, 4), f1((fc_band - avgpx - fee100) * 100, 1), f1(P["edge_min"] * 100, 1)))
            both = all(r[-1] == "YES" for r in erows if r[0] in ("(a) 7d realised", "(b) VI (fit incl. rung)", "(b) VI-loo"))
            print("**Clears fee + half-spread at BOTH independent vols (a) and (b), level = ref? %s.** (Frame %s ask %s vs paid %s.) "
                  "Note the edge is almost vol-independent when the strike is near the level: it is a level gap, see the `level = perp mid` and VJ-loo rows.\n" % (
                      "YES" if both else "NO", side, f1(qa, 2), f1(avgpx, 4)))
        else:
            print("Execution-book check: exit levels %s; the frame's `%s` bid/ask are %s/%s. A frame's quotes are fetched over the 1-2 minutes after its ts and the ladder was moving; "
                  "the fill prices are what the ledger paid, so for the exit the frame half-spread (%s c) is not used.\n" % (
                      ", ".join("%d@%.2f" % (q, p) for q, p, _ in o["levels"]), side, f1(qb, 2), f1(qa, 2), f1(hs * 100, 1) if hs is not None else "-"))

    # ------------------------------------------------------------------------------------------------ 3 settlement
    print("## 3. Settlement, hold-to-settlement P&L, mark-outs\n")
    res, src = {}, {}
    sj = json.load(open(ROOT / "data/meta/settled.json"))
    for k, v in sj.items():
        if "KXGOLDD-" in k:
            res[k], src[k] = float(v[0]), "ledger data/meta/settled.json"
    extras = {} if a.no_external else dict(EXTERNAL_RESULTS)
    for e in a.extra_result:
        k, v = e.split("=")
        extras[k] = (int(v), "EXTERNAL --extra-result (provenance supplied by the caller)")
    for k, (v, prov) in extras.items():
        if k in res:
            print("NOTE: ledger already holds %s = %s; external value %s %s." % (k, res[k], v, "AGREES" if res[k] == v else "DISAGREES (ledger kept)"))
        else:
            res[k], src[k] = float(v), prov
    print("Settled KXGOLDD results used (ledger first, then EXTERNAL):\n")
    table(["market", "result (1=YES)", "source"], [[k.replace("K:", ""), int(v), src[k]] for k, v in sorted(res.items())])
    for o in orders:
        if o["side"] != "buy":
            continue
        lo, hi, yes, no, bad = gb.interval_for(o["ev"], res)
        print("Event %s (close %s): highest settled-YES strike lo = %s, lowest settled-NO strike hi = %s => **%s < S* <= %s** (width $%s). Ledger settled.json holds a rung of this event: %s.\n" % (
            o["ev"].replace("K:", ""), utc(o["close"], "%m-%d %H:%MZ"), f1(lo, 0) if lo else "none", f1(hi, 0) if hi else "none", f1(lo, 0) if lo else "?", f1(hi, 0) if hi else "?",
            f1(hi - lo, 0) if lo and hi else "unbounded", "yes" if any(k.startswith(o["ev"]) and src[k].startswith("ledger") for k in res) else "NO"))
    print("**Hold to settlement vs the bot's actual exit** (fees as in the ledger; the NO leg wins iff S* <= strike):\n")
    rows = []
    buy_o = [o for o in orders if o["side"] == "buy"]
    sell_o = [o for o in orders if o["side"] == "sell"]
    for b in buy_o:
        mid_id, side, K, ev = parse_inst(b["inst"])
        yes_res = res.get(mid_id)
        if yes_res is None:
            print("No settled result for %s: hold-to-settlement not computable.\n" % mid_id)
            continue
        win = (yes_res == 1.0) if side == "Y" else (yes_res == 0.0)
        payout = b["qty"] * (1.0 if win else 0.0)
        hold = payout - b["notional"] - b["fee"]
        same = [s for s in sell_o if s["inst"] == b["inst"]]
        actual = sum(s["notional"] - s["fee"] for s in same) - b["notional"] - b["fee"]
        sold_q = sum(s["qty"] for s in same)
        rows.append([mid_id.replace("K:", ""), side, b["qty"], f1(b["avgpx"], 4), "%s (YES result %d)" % ("WON" if win else "LOST", yes_res), sold_q,
                     f1(sum(s["notional"] for s in same) / sold_q if sold_q else None, 4), f1(actual), f1(hold), f1(hold - actual), f1(100 * hold / b["qty"], 1), f1(100 * actual / b["qty"], 1)])
    table(["rung", "side", "qty", "buy px", "outcome of the side held", "qty sold early", "avg exit px", "actual net $ (ledger)", "hold-to-settle net $", "hold - actual $", "hold c/ct", "actual c/ct"], rows)
    print("Per exit piece (each book level is a separate fill row): selling q at px instead of holding to settlement changes P&L by q*(px - payout) - fee:\n")
    rows = []
    for s in sell_o:
        mid_id, side, K, ev = parse_inst(s["inst"])
        yes_res = res.get(mid_id)
        if yes_res is None:
            continue
        payout = 1.0 if ((yes_res == 1.0) == (side == "Y")) else 0.0
        for q, p, fe in s["levels"]:
            rows.append([utc(s["ts"], "%H:%M:%S"), side, q, f1(p, 2), f1(fe), f1(payout, 0), f1(q * (p - payout) - fe)])
    table(["exit ts", "side", "qty", "px", "fee $", "payout/ct at settlement", "exit minus hold $"], rows)
    print("Caveats: one subject, one close, one coin-flip outcome (fair about 0.5): this settled result is not evidence of edge or of its absence (LESSONS: P8-01, P8-03). "
          "Holding would also have run the bid-marked HWM ladder (the P8-03 mechanism); the counterfactual ignores that.\n")
    print("**Mark-outs** (recorded frame nearest to fill + 30 / + 60 min; mark = the traded side's bid, as the ledger marks; independent value = model fair(side) at that frame's ref with the "
          "7-day vol known then; positive = good for the trade, i.e. for a buy value rose, for an exit value fell after the sale):\n")
    rows = []
    for o in orders:
        mid_id, side, K, ev = parse_inst(o["inst"])
        for dsec in (1800, 3600):
            fr2 = frame_near(frames, o["ts"] + dsec)
            if fr2 is None or abs(fr2["ts"] - o["ts"] - dsec) > 300:
                continue
            m2 = mkt(fr2, mid_id)
            if m2 is None:
                rows.append([utc(o["ts"], "%H:%M:%S"), o["side"], "+%dm" % (dsec // 60), "market absent", "", "", "", "", "", "", ""])
                continue
            b2, a2 = (m2.get("nb"), m2.get("na")) if side == "N" else (m2.get("yb"), m2.get("ya"))
            pf2 = gb.perp_of(fr2)
            h2 = gb.trading_hours_between(fr2["ts"], o["close"])
            v2, _, _ = gb.candle_vol(candles, fr2["ts"])
            fv = side_fair(pyes(pf2["ref"], K, h2, v2), side)
            sg = 1.0 if o["side"] == "buy" else -1.0
            mo_bid = sg * (b2 - o["avgpx"]) if b2 is not None else None
            mo_fair = sg * (fv - o["avgpx"])
            # decomposition for a buy: change in the market mid = change in the model fair (gold moved) + closure of the model-minus-market gap
            decomp = "n/a"
            if o["side"] == "buy" and b2 is not None and a2 is not None and o["va"]:
                fv0 = side_fair(pyes(o["ref"], K, o["h"], o["va"]), side)
                q0b, q0a = (o["fr_m"].get("nb"), o["fr_m"].get("na")) if side == "N" else (o["fr_m"].get("yb"), o["fr_m"].get("ya"))
                mid0, mid1 = (q0b + q0a) / 2.0, (b2 + a2) / 2.0
                decomp = "mid %+.1f = model-fair move %+.1f + gap closure %+.1f" % ((mid1 - mid0) * 100, (fv - fv0) * 100, ((fv0 - mid0) - (fv - mid1)) * 100)
            rows.append([utc(o["ts"], "%H:%M:%S"), o["side"], "+%dm (frame %s, %+.0fs)" % (dsec // 60, utc(fr2["ts"], "%H:%M"), fr2["ts"] - o["ts"] - dsec),
                         f1(pf2["ref"]), f1(b2, 2) if b2 is not None else "none", f1(a2, 2) if a2 is not None else "none", f1(fv, 4), f1(o["avgpx"], 4),
                         f1(mo_bid * 100, 1) if mo_bid is not None else "n/a", f1(mo_fair * 100, 1), f1(mo_bid * o["qty"], 1) if mo_bid is not None else "n/a", decomp])
    table(["fill ts", "side", "horizon (frame)", "ref $ then", "side bid", "side ask", "model fair(side) then", "fill px", "mark-out vs bid c/ct", "mark-out vs model fair c/ct", "mark-out $ vs bid",
           "decomposition (c, buy only; model = 7d vol, level ref, as known then)"], rows)
    print("Staleness caveat: a frame's rung quotes are fetched after the frame ts and can lag the perp when gold moves; compare the `ref $ then` column with the ladder-implied level in section 4 "
          "before reading any mark-out against the bid as a value signal. At the exit the fills (NO 0.47-0.49 in sizes 20/44/198 = 50% of 40/88/396 displayed) priced off a fresher book than the frame's "
          "quote.\n")

    # ------------------------------------------------------------------------------------------------ 4 basis
    print("## 4. Basis: ladder level and perp ref/mid against the settlement, by close\n")
    closes = {}
    for fr in frames:
        for m in fr["markets"]:
            if m.get("series") == "KXGOLDD":
                closes.setdefault(m["close"], m["id"].rsplit("-T", 1)[0])
    settled_closes = []
    for c, ev in sorted(closes.items()):
        lo, hi, yes, no, bad = gb.interval_for(ev, res)
        if lo is not None or hi is not None:
            settled_closes.append((c, ev, lo, hi))
    print("Closes in the frames with at least one settled rung (ledger + external): **n = %d**: %s. Unsettled/future closes are not used.\n" % (
        len(settled_closes), ", ".join("%s [%s < S* <= %s]" % (utc(c, "%m-%d %H:%MZ"), f1(lo, 0) if lo else "-", f1(hi, 0) if hi else "-") for c, ev, lo, hi in settled_closes)))
    print("Level at the close (tape row at/before T if the 24 h tape still holds it, else the last frame before T; ref and mid, $; `excl` = distance of the level outside (lo, hi], + = S* above):\n")
    rows = []
    for c, ev, lo, hi in settled_closes:
        r = gb.last_at_or_before(tape, c)
        if r and c - r[0] < 300 and r[0] > tape[0][0]:
            ref, pm, how = r[4] / CS, (r[1] + r[2]) / 2 / CS, "tape %s" % utc(r[0], "%H:%M:%S")
        else:
            pfs = [x for x in (gb.perp_of(fr) for fr in frames if fr["ts"] <= c) if x]
            ref, pm, how = pfs[-1]["ref"], pfs[-1]["mid"], "FRAME %s (tape no longer holds this close)" % utc(pfs[-1]["ts"], "%H:%M:%S")
        ins = lambda L: (lo is None or L > lo) and (hi is None or L <= hi)
        rows.append([utc(c, "%m-%d %H:%MZ"), "(%s, %s]" % (f1(lo, 0), f1(hi, 0)) if lo and hi else "one-sided", how, f1(ref), f1(pm), f1(pm - ref),
                     "inside" if ins(ref) else "OUTSIDE by %s" % f1(abs(gb.dist_to_interval(ref, lo, hi))), "inside" if ins(pm) else "OUTSIDE by %s" % f1(abs(gb.dist_to_interval(pm, lo, hi)))])
    table(["close", "interval", "level row", "ref $", "mid $", "mid - ref $", "ref vs interval", "mid vs interval"], rows)
    ev22 = [x for x in settled_closes if utc(x[0], "%m-%d") == "12-22"]
    if ev22:
        c, ev, lo, hi = ev22[0]
        print("Perp ref and mid around the 12-22 close from the tape (fetch-time stamped):\n")
        rr = []
        for r in tape:
            if c - 600 <= r[0] <= c + 360:
                rr.append([utc(r[0], "%H:%M:%S"), f1(r[4] / CS), f1((r[1] + r[2]) / 2 / CS), f1((r[1] + r[2]) / 2 / CS - r[4] / CS),
                           "inside" if lo is not None and hi is not None and lo < r[4] / CS <= hi else "outside",
                           "inside" if lo is not None and hi is not None and lo < (r[1] + r[2]) / 2 / CS <= hi else "outside"])
        table(["tape ts", "ref $", "mid $", "mid-ref $", "ref in (lo,hi]", "mid in (lo,hi]"], rr)
        cd = [x for x in candles if x[0] == c]
        if cd:
            print("Hourly perp candle with end-label at the close: open %s high %s low %s close %s (perp trade price; not the settlement feed).\n" % tuple(f1(cd[0][i] / CS) for i in (1, 2, 3, 4)))
    print("Ladder-implied level minus ref in the last 90 minutes of each settled close (zero-drift lognormal, V7 = 7-day trading-hour realised vol as known at the frame, "
          "free level fitted to the F1 rungs, as in the 12-22 basis note):\n")
    allr, rows = [], []
    for c, ev, lo, hi in settled_closes:
        for fr in frames:
            if not (c - 5400 <= fr["ts"] < c):
                continue
            pf = gb.perp_of(fr)
            rg = gb.rungs_of(fr, c, "F1")
            if not pf or len(rg) < 1:
                continue
            h = gb.trading_hours_between(fr["ts"], c)
            v7, _, _ = gb.candle_vol(candles, fr["ts"])
            L, rm = gb.fit_level(rg, h, v7, pf["ref"])
            allr.append(dict(c=c, d_ref=L - pf["ref"], d_mid=L - pf["mid"]))
            rows.append([utc(c, "%m-%d"), utc(fr["ts"], "%H:%M:%S"), "%.1f" % ((c - fr["ts"]) / 60), len(rg), f1(v7, 3), f1(pf["ref"]), f1(pf["mid"]), f1(L), f1(L - pf["ref"]), f1(L - pf["mid"]),
                         f1(rm * 100, 2), f1(gb.dist_to_interval(L, lo, hi)) if (lo is not None or hi is not None) else "-"])
    table(["close", "frame", "min to close", "rungs", "V7", "ref $", "mid $", "implied L $", "L - ref $", "L - mid $", "fit rmse c", "S* - L lower bound $ (0 = L inside)"], rows)
    per_close = {}
    for r in allr:
        per_close.setdefault(r["c"], []).append(r["d_ref"])
    print("Per close (last 90 min), L - ref: " + "; ".join("%s: n=%d frames, mean %s, signs %s" % (utc(c, "%m-%d"), len(v), f1(statistics.mean(v)), "".join("+" if x > 0 else "-" for x in v)) for c, v in sorted(per_close.items())) +
          ". **n = %d closes, %d frames** (frames of one close are 30 min apart and share gold's drift, so the effective sample is closer to the number of closes).\n" % (len(per_close), len(allr)))
    if ev22:
        c, ev, lo, hi = ev22[0]
        print("Whole-day path for the 12-22 close (every frame with >= 3 F1 rungs and >= 0.75 h left): where the ladder centred itself relative to the perp ref/mid.\n")
        rows, dd, dm = [], [], []
        for fr in frames:
            if not (c - 20 * 3600 <= fr["ts"] < c - 2700):
                continue
            pf = gb.perp_of(fr)
            rg = gb.rungs_of(fr, c, "F1")
            if not pf or len(rg) < 3:
                continue
            h = gb.trading_hours_between(fr["ts"], c)
            v7, _, _ = gb.candle_vol(candles, fr["ts"])
            L, rm = gb.fit_level(rg, h, v7, pf["ref"])
            Lj, vj, rmj = gb.fit_joint(rg, h, pf["ref"])
            dd.append(L - pf["ref"])
            dm.append(L - pf["mid"])
            rows.append([utc(fr["ts"], "%H:%M"), "%.2f" % h, len(rg), f1(pf["ref"]), f1(pf["mid"]), f1(L - pf["ref"]), f1(L - pf["mid"]), f1(rm * 100, 2), f1(Lj - pf["ref"]), f1(vj, 3), f1(v7, 3)])
        table(["frame", "h to close", "rungs", "ref $", "mid $", "L(V7) - ref $", "L(V7) - mid $", "rmse c", "L(joint) - ref $", "joint vol", "V7"], rows)
        if dd:
            print("L(V7) - ref over %d frames of the 12-22 close: mean %s, median %s, sd %s, min %s, max %s; positive %d / negative %d; lag-1 autocorrelation %s (frames are not independent). "
                  "L(V7) - mid: mean %s, median %s.\n" % (len(dd), f1(statistics.mean(dd)), f1(statistics.median(dd)), f1(statistics.pstdev(dd)), f1(min(dd)), f1(max(dd)),
                                                           sum(x > 0 for x in dd), sum(x < 0 for x in dd), f1(float(np.corrcoef(dd[:-1], dd[1:])[0, 1]) if len(dd) > 3 else None),
                                                           f1(statistics.mean(dm)), f1(statistics.median(dm))))
    # persistence of the ladder-level offset across ALL closes in the record (needs no settlement, so unsettled closes are included)
    print("Persistence of d = L(V7) - ref across consecutive frames of one close (all closes in the record, frames with >= 3 F1 rungs and >= 0.75 h left; no settlement needed). "
          "If d were a persistent basis, next-frame d would track this-frame d; a transient quote lag reverts:\n")
    pairs, byc = [], {}
    for c_, ev_ in sorted(closes.items()):
        seq = []
        for fr in frames:
            if not (c_ - 24 * 3600 <= fr["ts"] < c_ - 2700):
                continue
            pf = gb.perp_of(fr)
            rg = gb.rungs_of(fr, c_, "F1")
            if not pf or len(rg) < 3:
                continue
            h = gb.trading_hours_between(fr["ts"], c_)
            v7, _, _ = gb.candle_vol(candles, fr["ts"])
            L, rm = gb.fit_level(rg, h, v7, pf["ref"])
            seq.append((fr["ts"], L - pf["ref"]))
        byc[c_] = seq
        for (t0, d0), (t1, d1) in zip(seq, seq[1:]):
            if 1500 <= t1 - t0 <= 2400:
                pairs.append((d0, d1, c_))
    if len(pairs) > 5:
        x = np.array([p_[0] for p_ in pairs])
        y = np.array([p_[1] for p_ in pairs])
        slope = float(np.polyfit(x, y, 1)[0])
        big = [p_ for p_ in pairs if abs(p_[0]) >= 3.0]
        print("Closes with frames: %s; consecutive-frame pairs n=%d; regression slope of next d on this d = %s (1 = persistent, 0 = fully transient); corr %s. "
              "Pairs with |d| >= $3: n=%d, mean this d %s -> next d %s.\n" % (
                  ", ".join("%s (%d frames)" % (utc(c_, "%m-%d"), len(s_)) for c_, s_ in byc.items()), len(pairs), f1(slope, 2), f1(float(np.corrcoef(x, y)[0, 1]), 2), len(big),
                  f1(statistics.mean(p_[0] for p_ in big)) if big else "-", f1(statistics.mean(p_[1] for p_ in big)) if big else "-"))
    mr = {}
    for fr in frames:
        pf = gb.perp_of(fr)
        if pf and pf["mid"]:
            mr.setdefault(utc(fr["ts"], "%m-%d"), []).append(pf["mid"] - pf["ref"])
    print("Perp mid minus ref ($) over ALL recorded frames, by UTC day:\n")
    table(["day", "n frames", "median", "mean", "min", "max"], [[d, len(v), f1(statistics.median(v)), f1(statistics.mean(v)), f1(min(v)), f1(max(v))] for d, v in sorted(mr.items())])
    allmr = [x for v in mr.values() for x in v]
    print("Pooled n=%d frames: median %s, 5th/95th percentile %s/%s.\n" % (len(allmr), f1(statistics.median(allmr)), f1(float(np.percentile(allmr, 5))), f1(float(np.percentile(allmr, 95)))))

    # ------------------------------------------------------------------------------------------------ 5 delta rule
    print("## 5. Delta rule: abstain from near-ATM rungs in the last hour unless edge > delta x $1.5\n")
    print("delta = |cents of the rung's YES fair per $1 of gold| (central difference at each vol, level ref). Near-ATM = |strike - ref| <= 1 sd of gold to close "
          "(sd = vol x ref x sqrt(h/8760)). `rule applies` = near-ATM AND h <= 1 (the rule as proposed). `verdict` = would edge > delta x $1.5 hold (net edge after fee, section 2; "
          "for an exit, net edge = sold above fair). `edge in $` = net edge / delta: how many dollars of gold the edge is worth.\n")
    rows = []
    for o in orders:
        K, ref, h = o["K"], o["ref"], o["h"]
        for nm, v in (("bot", o["vbot"]), ("(a) 7d", o["va"]), ("(b) VI-loo", o["vi_loo"])):
            if isnan(v):
                continue
            dlt = abs(delta_c(ref, K, h, v))
            sd = v * ref * math.sqrt(h / HRS_YR)
            fs = side_fair(pyes(ref, K, h, v), o["side_"])
            net = (fs - o["avgpx"] - o["fee"] / o["qty"]) if o["side"] == "buy" else (o["avgpx"] - o["fee"] / o["qty"] - fs)
            near = abs(K - ref) <= sd
            rows.append([utc(o["ts"], "%H:%M"), o["side"], nm, f1(v, 3), f1(h, 2), "%s sd" % f1(abs(K - ref) / sd, 2), "yes" if near else "no", f1(dlt, 2), f1(dlt * 1.5, 1),
                         f1(net * 100, 1), "yes" if (near and h <= 1.0) else "NO (h > 1)", "PASS" if net * 100 > dlt * 1.5 else "FAIL", f1(net * 100 / dlt, 1)])
    table(["fill", "side", "vol", "vol value", "h to close", "|K - ref|", "near-ATM", "delta c/$1", "bar = delta x 1.5 (c)", "net edge c", "rule applies", "verdict if applied", "edge in $ of gold"], rows)
    print("ATM delta and the bar over the clock (bot's inverted vol at the entry frame, level = strike = entry ref):\n")
    o0 = orders[0]
    rows = []
    for hh in (13.0, 7.3, 3.0, 1.5, 1.0, 0.5, 0.25):
        v = o0["vbot"]
        rows.append([hh, f1(v * o0["ref"] * math.sqrt(hh / HRS_YR)), f1(abs(delta_c(o0["ref"], o0["ref"], hh, v)), 2), f1(1.5 * abs(delta_c(o0["ref"], o0["ref"], hh, v)), 1)])
    table(["h to close", "sd of gold $", "ATM delta c/$1", "bar c (delta x 1.5)"], rows)

    # ------------------------------------------------------------------------------------------------ 6 screen replay
    if ev22:
        c, ev, lo, hi = ev22[0]
        print("## 6. How often would a bot-style screen have fired on the 12-22 close? (replica, not the live bot)\n")
        print("Screen: every frame of the close with >= %.2f h left, both sides of each rung with ask in [%.2f, %.2f], fair at the replica vol = max(%.2f, %.1f x 7d realised as known at the frame + %.1f x %.2f) "
              "at level ref, band-worst fair at +-%.0f%% vol, cost = ask + 100-lot fee; hit if band edge >= %.0fc. The replica vol is NOT the bot's own (section 2): this counts what the formula "
              "does on recorded frames, not what the live bot did on live ticks.\n" % (P["min_hours"], P["px_lo"], P["px_hi"], P["vol_floor"], P["vol_blend"], 1 - P["vol_blend"], P["vol_long"],
                                                                                     P["vol_bump"] * 100, P["edge_min"] * 100))
        rows, nfr = [], 0
        for fr in frames:
            if not (c - 24 * 3600 <= fr["ts"] < c):
                continue
            pf = gb.perp_of(fr)
            h = gb.trading_hours_between(fr["ts"], c)
            if not pf or h < P["min_hours"]:
                continue
            nfr += 1
            rv, _, _ = gb.candle_vol(candles, fr["ts"])
            vol = max(P["vol_floor"], P["vol_blend"] * rv + (1 - P["vol_blend"]) * P["vol_long"])
            best = None
            for m in fr["markets"]:
                if m.get("series") != "KXGOLDD" or m["close"] != c or (m.get("strike") or {}).get("type") != "greater":
                    continue
                K = m["strike"]["floor"]
                p0 = pyes(pf["ref"], K, h, vol)
                ps = [pyes(pf["ref"], K, h, v) for v in (vol * (1 - P["vol_bump"]), vol * (1 + P["vol_bump"]))]
                for side, ask in (("Y", m.get("ya")), ("N", m.get("na"))):
                    if ask is None or not (P["px_lo"] <= ask <= P["px_hi"]):
                        continue
                    fair_c = min(ps + [p0]) if side == "Y" else 1.0 - max(ps + [p0])
                    edge = fair_c - (ask + kfee(ask, 100) / 100.0)
                    if best is None or edge > best[0]:
                        best = (edge, K, side, ask, abs(delta_c(pf["ref"], K, h, vol)))
            if best and best[0] >= P["edge_min"]:
                rows.append([utc(fr["ts"], "%H:%M"), "%.2f" % h, f1(vol, 3), f1(pf["ref"]), "%g %s @%.2f" % (best[1], best[2], best[3]), f1(best[0] * 100, 1), f1(best[4], 2), f1(1.5 * best[4], 1)])
        print("Frames examined %d; frames with a screen hit at the replica vol: %d.\n" % (nfr, len(rows)))
        if rows:
            table(["frame", "h", "replica vol", "ref $", "best rung/side/ask", "band edge c", "delta c/$1", "bar c"], rows)


if __name__ == "__main__":
    main()
