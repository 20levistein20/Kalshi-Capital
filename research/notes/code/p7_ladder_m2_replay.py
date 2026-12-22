#!/usr/bin/env python3
"""P7 copper ladder: replay m1 (parent) and m2 (trading-hour vol) through the engine's real Context.

Reads only the ledger (data/snaps, data/meta/perp_{tape,bars}.json, data/cache/perp_candles.json, data/meta/settled.json,
data/fills) and the strategy files. Nothing under data/ is written, no network, no orders.

Look-ahead control (every snapshot t is replayed with the history the engine would have had AT t):
  * perp_tape rows with ts <= t;
  * perp_bars: slots strictly before slot(t) as stored (a finished slot's last tick is before t), plus ONE row for slot(t) built
    from the snapshot's own perp quote (the stored row of slot(t) is overwritten by later ticks, so it is not used);
  * perp_candles: live refresh is once a day (cache ts 00:21Z); candles available at t are those with ts <= the most recent
    00:21Z at or before t (candle ts is END_period_ts: the close at ts), nothing newer. The engine's stitch then fills the
    remaining hours with whole-hour bars;
  * settled results only if public by t (settled.json first-seen time).

  python3 research/notes/code/p7_ladder_m2_replay.py [--json out.json]
"""
import argparse, bisect, datetime as dt, glob, gzip, importlib.util, json, math, pathlib, re, statistics as st, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.sdk import Context, Obj, prob_above, strike_prob, YEAR_S          # noqa: E402
from engine.perptape import PerpHistory                                       # noqa: E402
from engine.runner import build_view                                          # noqa: E402

T = "KXCOPPERPERP"
SER = ("KXCOPPERD", "KXCOPPERW")
CFG = json.load(open(ROOT / "config" / "fund.json"))
TAPE = json.load(open(ROOT / "data/meta/perp_tape.json"))
BARS = json.load(open(ROOT / "data/meta/perp_bars.json"))
CAND = json.load(open(ROOT / "data/cache/perp_candles.json"))
SETTLED = json.load(open(ROOT / "data/meta/settled.json"))
CAND_REFRESH_OFFSET = (CAND["ts"] % 86400)          # time of day of the live daily candle refresh (00:21:13Z)


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%MZ")


def load(path):
    spec = importlib.util.spec_from_file_location(pathlib.Path(path).stem, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == mod.__name__ and hasattr(v, "on_tick")][0]


M1 = load("strategies/p7_industrial/p7_copper_ladder_fair_m1.py")
M2 = load("strategies/p7_industrial/p7_copper_ladder_fair_m2.py")


def snaps():
    out = []
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except Exception:
            pass
    out.sort(key=lambda s: s["ts"])
    return out


def hist_at(t, snap):
    """PerpHistory as the engine would hold it at tick t."""
    tape = {k: ([r for r in v if r[0] <= t] if k != "_spread" else v) for k, v in TAPE.items()}
    slot = int(t // 1800) * 1800.0
    bars = {}
    for k, v in BARS.items():
        rows = [r for r in v if r[0] < slot]
        q = (snap.get("perps") or {}).get("P:" + k)
        if q:
            b, a = q.get("bid"), q.get("ask")
            mid = (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last") or q.get("ref"))
            if mid is not None:
                rows.append([slot, round(mid, 6), q.get("ref"), (a - b) if (a and b) else None, int(bool(q.get("open")))])
        bars[k] = rows
    # last live refresh at or before t
    day = math.floor(t / 86400.0) * 86400.0
    ref_t = day + CAND_REFRESH_OFFSET
    if ref_t > t:
        ref_t -= 86400.0
    cand = {"ts": ref_t, "candles": {k: [r for r in v if r[0] <= ref_t] for k, v in CAND["candles"].items()}}
    return PerpHistory(tape, bars, cand)


def make_ctx(snap, acct=None, now=None):
    t = snap["ts"]
    settled = {mid: v[0] for mid, v in SETTLED.items() if v[1] <= t}
    view = build_view(snap, settled)
    view["perps"] = {pid: Obj(q) for pid, q in (snap.get("perps") or {}).items()}
    view["perp_hist"] = hist_at(t, snap)
    view["rules"] = {}
    a = acct or {"mem": {}, "pos": {}, "orders": [], "cash": 5000.0, "perp": {}, "watch": []}
    return Context(now=t, tick=0, bot="REPLAY", pod="P7", cfg=CFG, acct=a, equity=5000.0, view=view, history=None, limits={})


def new_acct(prior=()):
    pos = {}
    for r in prior:
        p = pos.setdefault(r["inst"], {"q": 0.0, "avg": 0.0, "fee": 0.0})
        newq = p["q"] + r["qty"]
        p["avg"] = (p["avg"] * p["q"] + r["px"] * r["qty"]) / newq
        p["q"] = newq
    return {"mem": {}, "pos": pos, "orders": [], "cash": 5000.0, "perp": {}, "watch": []}


def level_info(S, ctx):
    """(spot, vol_used, log) from strategy.level()."""
    ctx._logs = []
    lv = S.level(ctx)
    return lv, list(ctx._logs)


def mk(cls, params=None):
    return cls(params)


def funnel(S, ctx, lv):
    """Count rungs through each gate of on_tick's entry path (mirror of the strategy's entry loop, no orders)."""
    c = dict(rungs=0, horizon=0, p_band=0, both_quotes=0, taker=0, maker=0, none=0)
    if lv is None:
        return c
    s, vol = lv
    for m in [m for m in ctx.markets if m.series in SER and m.strike]:
        c["rungs"] += 1
        f = S.rung_fairs(ctx, m, s, vol)
        if f is None:
            continue
        c["horizon"] += 1
        lo, base, hi = f
        if not (S.p.p_lo <= base <= S.p.p_hi):
            continue
        c["p_band"] += 1
        if m.ya is None or m.yb is None:
            continue
        c["both_quotes"] += 1
        p_min, p_max = min(lo, base, hi), max(lo, base, hi)
        sides = (("Y", p_min, m.ya, m.yb), ("N", 1.0 - p_max, m.na, m.nb))
        kind = "none"
        for side, pw, ask, bid in sides:
            if ask is None or bid is None:
                continue
            if pw - ctx.cost_per(m.id, ask) >= S.p.min_edge:
                kind = "taker"
                break
            tick = m.tick or 0.01
            px = round(bid + tick, 4)
            if px >= ask - 1e-9 or ask - bid < 3 * tick - 1e-9:
                continue
            if pw - ctx.cost_per(m.id, px, maker=True) >= S.p.maker_edge:
                kind = "maker"
                break
        c[kind] += 1
    return c


def run_orders(S, ctx):
    ctx.orders.clear()
    ctx._logs = []
    S.on_tick(ctx)
    out = []
    for o in ctx.orders:
        out.append((o["inst"].split(":", 1)[1] if ":" in o["inst"] else o["inst"], o["side"], o["qty"], o.get("limit"),
                    round(o.get("fair") or 0, 4), "maker" if o.get("post_only") else "taker"))
    return out


# ---------------------------------------------------------------------------------------------- implied vol helpers
CLOSE_RE = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)(\d\d)")


def t_eff_years(S, now, close):
    t_h = (close - now) / 3600.0
    return max(t_h - S.closed_hours(now, close), 0.05) * 3600.0 / YEAR_S


def solve_vol(s, k, ty, p_target):
    """vol with prob_above(s,k,ty,vol) == p_target, bisection on the monotone side (None if not bracketed)."""
    f = lambda v: prob_above(s, k, ty, v) - p_target
    lo, hi = 0.01, 3.0
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        fm = f(mid)
        if fm * flo > 0:
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def ladder_fit(S, ctx, event, s, max_spread=0.05, offset_grid=None):
    """LS fit of one vol to the rung mids of an event at spot s (rungs with mid 0.04-0.96 and spread <= 5c).
    Returns (vol, n_rungs, median per-rung implied vol)."""
    rungs = [m for m in ctx.markets if m.event == event and m.strike and m.ya is not None and m.yb is not None
             and 0.04 <= (m.ya + m.yb) / 2 <= 0.96 and (m.ya - m.yb) <= max_spread + 1e-9]
    if len(rungs) < 3:
        return None
    ty = t_eff_years(S, ctx.now, rungs[0].close)
    best = None
    for i in range(5, 120):
        v = i / 100.0
        sse = 0.0
        for m in rungs:
            p = strike_prob(m, lambda k: prob_above(s, k, ty, v))
            sse += (p - (m.ya + m.yb) / 2) ** 2
        if best is None or sse < best[0]:
            best = (sse, v)
    imps = []
    for m in rungs:
        k = m.strike["floor"]
        v = solve_vol(s, k, ty, (m.ya + m.yb) / 2)
        if v:
            imps.append(v)
    return best[1], len(rungs), (st.median(imps) if imps else None)


def ladder_fit2(S, ctx, event, s, max_spread=0.05):
    """Joint LS fit of (spot offset, vol) to an event's rung mids (same rung screen as ladder_fit). Offset grid -3c..+3c step 0.1c.
    Vol and offset are only weakly separable when every rung is on one side of spot."""
    rungs = [m for m in ctx.markets if m.event == event and m.strike and m.ya is not None and m.yb is not None
             and 0.04 <= (m.ya + m.yb) / 2 <= 0.96 and (m.ya - m.yb) <= max_spread + 1e-9]
    if len(rungs) < 3:
        return None
    ty = t_eff_years(S, ctx.now, rungs[0].close)
    best = None
    for io in range(-30, 31):
        off = io / 1000.0
        for i in range(5, 120, 1):
            v = i / 100.0
            sse = 0.0
            for m in rungs:
                p = strike_prob(m, lambda k: prob_above(s + off, k, ty, v))
                sse += (p - (m.ya + m.yb) / 2) ** 2
            if best is None or sse < best[0]:
                best = (sse, off, v)
    return best[1], best[2], len(rungs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    SN = snaps()
    ts_list = [s["ts"] for s in SN]
    out = {"snaps": len(SN), "first": iso(SN[0]["ts"]), "last": iso(SN[-1]["ts"])}
    m1_18, m1_22, m2 = mk(M1), mk(M1, {"vol_floor": 0.22}), mk(M2)
    print("snapshots %d (%s .. %s)" % (len(SN), iso(SN[0]["ts"]), iso(SN[-1]["ts"])))

    # ===== A. vol input over every snapshot (history truncated to the tick) ==============================================
    rows = []
    for s in SN:
        q = (s.get("perps") or {}).get("P:" + T)
        if not q or not q.get("open"):
            continue
        ctx = make_ctx(s)
        r = {}
        for nm, S in (("m1_18", m1_18), ("m1_22", m1_22), ("m2", m2)):
            lv, lg = level_info(S, ctx)
            r[nm] = lv[1] if lv else None
        # raw (unfloored) m1 realised vol, to see what the bars say
        h = ctx.perp_hist(T, res="bars", n=336, und=True)
        from engine.sdk import realized_vol
        r["m1_raw"] = realized_vol(h) if len(h) > 24 else None
        r["m1_rows"] = len(h)
        r["ts"] = s["ts"]
        rows.append(r)
    print("\nA. input vol on the %d snapshots where the copper perp is open (history truncated to the tick)" % len(rows))
    print("   %-12s %8s %8s %8s %8s %6s" % ("tick", "m1 raw", "m1@.18", "m1@.22", "m2", "m1rows"))
    for r in rows[:: max(1, len(rows) // 12)] + [rows[-1]]:
        f = lambda x: "  none  " if x is None else "%8.3f" % x
        print("   %-12s %s %s %s %s %6d" % (iso(r["ts"]), f(r["m1_raw"]), f(r["m1_18"]), f(r["m1_22"]), f(r["m2"]), r["m1_rows"]))
    ok = [r for r in rows if r["m2"] is not None]
    print("   m2 vol over open ticks: n %d, min %.3f, median %.3f, max %.3f; floor (0.22) binds on %d of %d; m2 None (stand aside) on %d" % (
        len(ok), min(r["m2"] for r in ok), st.median(r["m2"] for r in ok), max(r["m2"] for r in ok),
        sum(1 for r in ok if r["m2"] <= 0.2200001), len(ok), len(rows) - len(ok)))
    okm1 = [r for r in rows if r["m1_18"] is not None]
    print("   m1 vol: floor 0.18 binds on %d of %d open ticks; m1 raw bar vol min %.3f median %.3f max %.3f" % (
        sum(1 for r in okm1 if r["m1_18"] <= 0.1800001), len(okm1),
        min(r["m1_raw"] for r in okm1 if r["m1_raw"]), st.median(r["m1_raw"] for r in okm1 if r["m1_raw"]), max(r["m1_raw"] for r in okm1 if r["m1_raw"])))
    out["A_vol"] = {"n_open_ticks": len(rows), "m2_min": min(r["m2"] for r in ok), "m2_med": st.median(r["m2"] for r in ok),
                    "m2_max": max(r["m2"] for r in ok), "m2_none": len(rows) - len(ok),
                    "m1_floor_bind": sum(1 for r in okm1 if r["m1_18"] <= 0.1800001), "m1_n": len(okm1),
                    "series": [(iso(r["ts"]), r["m1_raw"], r["m1_18"], r["m2"]) for r in rows]}

    # ===== B. funnel and orders on the newest snapshots and on every open tick (fresh book) ==============================
    def funnel_row(s):
        ctx = make_ctx(s)
        res = {}
        for nm, S in (("m1_18", m1_18), ("m1_22", m1_22), ("m2", m2)):
            lv, _ = level_info(S, ctx)
            res[nm] = (lv, funnel(S, ctx, lv), run_orders(S, ctx))
        return ctx, res

    print("\nB. gate funnel on the newest snapshots (fresh book; rungs -> in horizon -> base fair in [6%,94%] -> both sides quoted -> taker/maker/none)")
    newest = [s for s in SN[-4:]]
    out["B_newest"] = []
    for s in newest:
        ctx, res = funnel_row(s)
        q = ctx.perp(T)
        print("  tick %s perp ref %.4f" % (iso(s["ts"]), (q.ref / (q.cs or 1)) if q and q.ref else float("nan")))
        for nm in ("m1_18", "m1_22", "m2"):
            lv, c, od = res[nm]
            print("    %-6s vol %s  rungs %2d horizon %2d p-band %2d quoted %2d | taker %d maker %d none %d | orders: %d (%d taker, %d maker)" % (
                nm, "none" if lv is None else "%.3f" % lv[1], c["rungs"], c["horizon"], c["p_band"], c["both_quotes"], c["taker"], c["maker"], c["none"],
                len(od), sum(1 for o in od if o[5] == "taker"), sum(1 for o in od if o[5] == "maker")))
            assert c["taker"] + c["maker"] >= 0
        for o in res["m2"][2]:
            print("       m2 order:", o)
        out["B_newest"].append({"ts": iso(s["ts"]), **{nm: {"vol": (res[nm][0][1] if res[nm][0] else None), "funnel": res[nm][1],
                                                          "orders": res[nm][2]} for nm in res}})

    # ===== C. every open tick: how often does each bot have something to do? ================================================
    tot = {nm: dict(ticks=0, taker_ticks=0, maker_ticks=0, taker_orders=0, maker_orders=0, taker_events=set()) for nm in ("m1_18", "m1_22", "m2")}
    per_day = {}
    for s in SN:
        q = (s.get("perps") or {}).get("P:" + T)
        if not q or not q.get("open"):
            continue
        ctx = make_ctx(s)
        for nm, S in (("m1_18", m1_18), ("m1_22", m1_22), ("m2", m2)):
            lv, _ = level_info(S, ctx)
            od = run_orders(S, ctx)
            tk = [o for o in od if o[5] == "taker"]
            mkr = [o for o in od if o[5] == "maker"]
            T_ = tot[nm]
            T_["ticks"] += 1
            T_["taker_ticks"] += bool(tk)
            T_["maker_ticks"] += bool(mkr)
            T_["taker_orders"] += len(tk)
            T_["maker_orders"] += len(mkr)
            for o in tk:
                T_["taker_events"].add(o[0].rsplit("-T", 1)[0])
            if nm == "m2" and (tk or mkr):
                per_day.setdefault(dt.datetime.fromtimestamp(s["ts"], dt.UTC).strftime("%m-%d"), []).append((iso(s["ts"]), len(tk), len(mkr)))
    print("\nC. every open-market snapshot, fresh book (no risk caps, no queue): ticks where the bot would send an order")
    for nm, T_ in tot.items():
        print("   %-6s open ticks %3d | ticks with a taker order %3d (%d orders, events %s) | ticks with a maker bid %3d (%d orders)" % (
            nm, T_["ticks"], T_["taker_ticks"], T_["taker_orders"], sorted(T_["taker_events"]), T_["maker_ticks"], T_["maker_orders"]))
    print("   m2 by day (tick, takers, makers):", {k: v for k, v in per_day.items()})
    out["C_all_ticks"] = {nm: {k: (sorted(v) if isinstance(v, set) else v) for k, v in T_.items()} for nm, T_ in tot.items()}
    out["C_m2_by_day"] = per_day

    # ===== D. P7-01 fills: back-solve fair -> vol; m2 vs ladder-implied at the fill tick ====================================
    fills = []
    for f in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for ln in open(f):
            r = json.loads(ln)
            if r["bot"] == "P7-01" and r["side"] == "buy":
                fills.append(r)
    print("\nD. P7-01 buy fills (%d): back-solved vol of the logged fair, m1/m2 input vol at that tick, ladder-implied vol, edge at each" % len(fills))
    print("   edge = P(YES) at the vol - (fill px + fee/qty); the fill took the ask, so this is the cost the bot paid")
    print("   %-26s %5s %5s %6s %6s | vol: %5s %5s %5s %5s | edge c at: bot  m2   fit  med | m2 taker gate (>=5c on its worst case)" % (
        "rung", "qty", "px", "fair", "spot", "bot", "m2", "fit", "med"))
    d_rows = []
    by_snap = {}
    for r in fills:
        i = min(range(len(SN)), key=lambda j: abs(SN[j]["ts"] - r["ts"]))
        by_snap.setdefault(i, []).append(r)
    for i, rs in by_snap.items():
        s = SN[i]
        ctx = make_ctx(s)
        lvm2, lg = level_info(m2, ctx)
        lvm1, _ = level_info(m1_18, ctx)
        spot = lvm2[0] if lvm2 else None
        q = ctx.perp(T)
        spot_ref = (q.ref / (q.cs or 1.0)) if q.ref else ctx.perp_mid(T, und=True)
        for r in rs:
            mid_ = r["inst"].split(":")[1] if r["inst"].count(":") >= 2 else r["inst"]
            mid = "K:" + r["inst"].split(":")[1] if r["inst"].startswith("K:") else r["inst"]
            m = ctx.get(mid)
            k = m.strike["floor"]
            ty = t_eff_years(m1_18, r["ts"], m.close)
            vbot = solve_vol(spot_ref, k, ty, r["fair"])
            fit = ladder_fit(m1_18, ctx, m.event, spot_ref)
            cost = r["px"] + r["fee"] / r["qty"]
            vm2 = lvm2[1] if lvm2 else None
            e = lambda v: None if v is None else (prob_above(spot_ref, k, ty, v) - cost) * 100
            # m2's own taker gate at the snapshot's ask (worst case across the +-15% band, the strategy's own rung_fairs)
            f2 = m2.rung_fairs(ctx, m, spot_ref, vm2) if vm2 else None
            gate = None
            if f2:
                pw = min(f2)
                gate = (pw - ctx.cost_per(m.id, m.ya)) * 100
            d_rows.append({"rung": mid.replace("K:", ""), "qty": r["qty"], "px": r["px"], "fair": r["fair"], "spot": spot_ref, "v_bot": vbot,
                           "v_m2": vm2, "v_fit": fit[0] if fit else None, "v_med": fit[2] if fit else None, "n_fit": fit[1] if fit else None,
                           "edge_bot": e(vbot), "edge_m2": e(vm2), "edge_fit": e(fit[0] if fit else None),
                           "edge_med": e(fit[2] if fit else None), "m2_gate_c": gate, "tick": iso(s["ts"]), "ts": r["ts"]})
    d_rows.sort(key=lambda x: x["ts"])
    nn = lambda x, w=5, p=3: ("%*s" % (w, "n/a")) if x is None else ("%*.*f" % (w, p, x))
    for x in d_rows:
        print("   %-26s %5d %5.2f %6.4f %6.4f | vol: %s %s %s %s | edge c: %s %s %s %s | %s" % (
            x["rung"], x["qty"], x["px"], x["fair"], x["spot"], nn(x["v_bot"]), nn(x["v_m2"]), nn(x["v_fit"]), nn(x["v_med"]),
            nn(x["edge_bot"], 6, 1), nn(x["edge_m2"], 6, 1), nn(x["edge_fit"], 6, 1), nn(x["edge_med"], 6, 1),
            "-" if x["m2_gate_c"] is None else ("%+.1fc %s" % (x["m2_gate_c"], "PASS" if x["m2_gate_c"] >= 5 else "no"))))
    lots = sum(x["qty"] for x in d_rows)
    for key, lab in (("edge_bot", "bot vol (floor)"), ("edge_m2", "m2 vol"), ("edge_fit", "ladder fit vol"), ("edge_med", "ladder median implied vol")):
        vals = [(x[key], x["qty"]) for x in d_rows if x[key] is not None]
        print("   lot-weighted edge at %-26s %+.2fc/lot over %d lots (%d rungs)" % (lab, sum(a_ * b for a_, b in vals) / sum(b for _, b in vals), sum(b for _, b in vals), len(vals)))
    out["D_fills"] = d_rows

    # ===== E. m1 vs m2 orders on the fill-tick snapshots (fresh book and with P7-01's prior positions) ======================
    print("\nE. unmodified m1 (floor 0.18 as P7-01 ran, and floor 0.22 as P7-03 was to be seated) and m2 on the fill-tick snapshots")
    out["E_fill_ticks"] = []
    for i, rs in sorted(by_snap.items()):
        s = SN[i]
        prior = [r for r in fills if r["ts"] < rs[0]["ts"] - 1]
        for lab, acct in (("fresh book", None), ("with P7-01 prior positions", new_acct(prior))):
            ctx = make_ctx(s, acct)
            line = []
            ent = {"tick": iso(s["ts"]), "book": lab, "logged_fills": len(rs)}
            for nm, S in (("m1@.18", m1_18), ("m1@.22", m1_22), ("m2", m2)):
                lv, _ = level_info(S, ctx)
                c = funnel(S, ctx, lv)
                od = run_orders(S, ctx)
                ent[nm] = {"vol": lv[1] if lv else None, "funnel": c, "n_taker": sum(1 for o in od if o[5] == "taker"), "n_maker": sum(1 for o in od if o[5] == "maker"), "orders": od}
                line.append("%s vol %s rungs %d/hor %d/band %d/quoted %d -> %d taker %d maker" % (
                    nm, "none" if lv is None else "%.3f" % lv[1], c["rungs"], c["horizon"], c["p_band"], c["both_quotes"], ent[nm]["n_taker"], ent[nm]["n_maker"]))
            print("   %s [%s] (P7-01 logged %d fills): %s" % (iso(s["ts"]), lab, len(rs), " | ".join(line)))
            for o in ent["m2"]["orders"]:
                print("        m2:", o)
            out["E_fill_ticks"].append(ent)

    # ===== F. newest snapshots: edge sign per rung at m2's vol vs ladder fit vol ============================================
    print("\nF. newest snapshot %s: per rung, best-side edge (c, after fee, at the ask) at m2's vol vs the event's ladder-fit vol" % iso(SN[-1]["ts"]))
    s = SN[-1]
    ctx = make_ctx(s)
    lvm2, _ = level_info(m2, ctx)
    q = ctx.perp(T)
    spot = (q.ref / (q.cs or 1.0)) if q.ref else ctx.perp_mid(T, und=True)
    print("   perp ref %.4f, m2 vol %.3f" % (spot, lvm2[1]))
    fits = {}
    out["F_newest"] = []
    agree = tot_r = 0
    for m in sorted([m for m in ctx.markets if m.series in SER and m.strike], key=lambda m: (m.event, m.strike["floor"])):
        if m.event not in fits:
            fits[m.event] = ladder_fit(m2, ctx, m.event, spot)
            print("   %s ladder fit vol %s (%s rungs, median implied %s)" % (m.event.replace("K:", ""), nn(fits[m.event][0] if fits[m.event] else None),
                                                                              fits[m.event][1] if fits[m.event] else 0, nn(fits[m.event][2] if fits[m.event] else None)))
        fv = fits[m.event][0] if fits[m.event] else None
        ty = t_eff_years(m2, ctx.now, m.close)
        k = m.strike["floor"]
        if m.ya is None or m.yb is None:
            continue

        def best(v):
            p = prob_above(spot, k, ty, v)
            ey = p - ctx.cost_per(m.id, m.ya)
            en = (1 - p) - ctx.cost_per(m.id, m.na) if m.na is not None else -9
            return ("Y", ey * 100) if ey >= en else ("N", en * 100)
        b2 = best(lvm2[1])
        bf = best(fv) if fv else None
        tot_r += 1
        if bf and (b2[1] > 0) == (bf[1] > 0):
            agree += 1
        row = {"rung": m.id.replace("K:", ""), "bid": m.yb, "ask": m.ya, "m2_side": b2[0], "m2_edge_c": b2[1], "fit_side": bf[0] if bf else None, "fit_edge_c": bf[1] if bf else None}
        out["F_newest"].append(row)
        print("   %-26s yes %.2f/%.2f | m2 vol: best %s %+5.1fc | fit vol: best %s %s" % (
            row["rung"], m.yb, m.ya, b2[0], b2[1], bf[0] if bf else "-", "%+5.1fc" % bf[1] if bf else "n/a"))
    print("   rungs where the sign of the best-side edge agrees between m2's vol and the ladder-fit vol: %d of %d" % (agree, tot_r))

    # ===== G. every m2 taker order of the replay: edge at m2's vol vs at the event's ladder-fit vol (same tick) ===================
    print("\nG. m2's own taker orders over all open ticks (fresh book): rung, strike vs spot, ask-implied vol, m2 vol, ladder-fit vol, edge c (after fee) at each")
    g_rows = []
    for s in SN:
        q = (s.get("perps") or {}).get("P:" + T)
        if not q or not q.get("open"):
            continue
        ctx = make_ctx(s)
        lv, _ = level_info(m2, ctx)
        spot = (q["ref"] / (q.get("cs") or 1.0)) if q.get("ref") else None
        fits = {}
        fits2 = {}
        for o in run_orders(m2, ctx):
            if o[5] != "taker" or o[1] != "buy":
                continue
            m = ctx.get("K:" + o[0].split(":")[0])
            ev = m.event
            if ev not in fits:
                fits[ev] = ladder_fit(m2, ctx, ev, spot)
            fit = fits[ev]
            k = m.strike["floor"]
            ty = t_eff_years(m2, ctx.now, m.close)
            cost = ctx.cost_per(m.id, m.ya)
            askv = solve_vol(spot, k, ty, m.ya)
            if ev not in fits2:
                fits2[ev] = ladder_fit2(m2, ctx, ev, spot)
            f2_ = fits2[ev]
            g_rows.append({"off": f2_[0] if f2_ else None, "v_joint": f2_[1] if f2_ else None,
                           "edge_joint_c": None if not f2_ else (prob_above(spot + f2_[0], k, ty, f2_[1]) - cost) * 100,"tick": iso(s["ts"]), "rung": m.id.replace("K:", ""), "otm": k > spot, "qty": o[2], "ask": m.ya, "v_ask": askv,
                           "v_m2": lv[1], "v_fit": fit[0] if fit else None,
                           "edge_m2_c": (prob_above(spot, k, ty, lv[1]) - cost) * 100,
                           "edge_fit_c": None if not fit else (prob_above(spot, k, ty, fit[0]) - cost) * 100})
    for x in g_rows:
        print("   %s %-26s %s ask %.2f (implied vol %s) | m2 vol %.3f fit %s | edge c: m2 %+5.1f  fit %s" % (
            x["tick"], x["rung"], "OTM" if x["otm"] else "ITM", x["ask"], nn(x["v_ask"]), x["v_m2"], nn(x["v_fit"]), x["edge_m2_c"],
            "n/a" if x["edge_fit_c"] is None else "%+5.1f" % x["edge_fit_c"]) +
              ("  | joint fit: offset %+.1fc vol %.2f edge %+5.1f" % (x["off"] * 100, x["v_joint"], x["edge_joint_c"]) if x["off"] is not None else ""))
    ok_ = [x for x in g_rows if x["edge_fit_c"] is not None]
    print("   %d taker orders, %d on OTM rungs, %d distinct events; mean edge at m2 vol %+.2fc, at ladder-fit vol %+.2fc; edge at fit vol > 0 on %d of %d" % (
        len(g_rows), sum(1 for x in g_rows if x["otm"]), len({x["rung"].rsplit("-T", 1)[0] for x in g_rows}),
        st.mean(x["edge_m2_c"] for x in g_rows), st.mean(x["edge_fit_c"] for x in ok_), sum(1 for x in ok_ if x["edge_fit_c"] > 0), len(ok_)))
    okj = [x for x in g_rows if x["edge_joint_c"] is not None]
    print("   edge at the joint (offset, vol) fit: mean %+.2fc over %d orders, > 0 on %d; median offset %+.2fc" % (
        st.mean(x["edge_joint_c"] for x in okj), len(okj), sum(1 for x in okj if x["edge_joint_c"] > 0), st.median(x["off"] for x in okj) * 100))
    out["G_m2_takers"] = g_rows

    # ===== I. the ladder's centre against the perp ref: joint fit over every open tick, per series =============================
    print("\nI. joint (offset, vol) fit per event over every open tick (offset = ladder centre minus perp ref, cents; negative = ladder centred below the perp)")
    offs = {"KXCOPPERD": [], "KXCOPPERW": []}
    for s in SN:
        q = (s.get("perps") or {}).get("P:" + T)
        if not q or not q.get("open") or not q.get("ref"):
            continue
        ctx = make_ctx(s)
        spot = q["ref"] / (q.get("cs") or 1.0)
        for ev in sorted({m.event for m in ctx.markets if m.series in SER}):
            f_ = ladder_fit2(m2, ctx, ev, spot)
            if f_:
                offs["KXCOPPERD" if "COPPERD" in ev else "KXCOPPERW"].append((f_[0], f_[1], ev))
    for k_, v_ in offs.items():
        if v_:
            print("   %s: %d fits, median offset %+.2fc (%d negative, %d positive), median vol %.3f" % (
                k_, len(v_), st.median(x[0] for x in v_) * 100, sum(1 for x in v_ if x[0] < 0), sum(1 for x in v_ if x[0] > 0), st.median(x[1] for x in v_)))
            out["I_" + k_] = {"n": len(v_), "med_off_c": st.median(x[0] for x in v_) * 100, "neg": sum(1 for x in v_ if x[0] < 0), "med_vol": st.median(x[1] for x in v_)}

    # ===== H. how much of m2's vol is one or two hours? (newest tick and the tick before the 12-15 outlier hour leaves the window) ====
    print("\nH. outlier sensitivity of the 7-day RMS (steps the strategy keeps, newest ticks)")
    out["H"] = []
    for s in SN[-3:]:
        ctx = make_ctx(s)
        h = ctx.perp_hist(T, res="hourly", n=7 * 24 + 24, und=True)
        lo_t = ctx.now - 7 * 86400.0
        st_ = [(t1, math.log(b / a)) for (t0, a), (t1, b) in zip(h, h[1:]) if t0 >= lo_t and t1 <= ctx.now and abs(t1 - t0 - 3600) <= 60 and m2.closed_hours(t0, t1) < 1e-9]
        tot = sum(v * v for _, v in st_)
        top = sorted(st_, key=lambda x: -x[1] ** 2)[:3]
        v_all = math.sqrt(tot / (len(st_) * 3600.0) * YEAR_S)
        v_ex = math.sqrt((tot - top[0][1] ** 2) / ((len(st_) - 1) * 3600.0) * YEAR_S)
        v_ex2 = math.sqrt((tot - sum(v * v for _, v in top[:2])) / ((len(st_) - 2) * 3600.0) * YEAR_S)
        print("   %s: %d steps, vol %.3f; without the largest hour %.3f, without the two largest %.3f; top-3 hours (end, ret%%, share of variance): %s" % (
            iso(s["ts"]), len(st_), v_all, v_ex, v_ex2, [(iso(t), round(v * 100, 2), round(v * v / tot, 3)) for t, v in top]))
        out["H"].append({"tick": iso(s["ts"]), "n": len(st_), "vol": v_all, "ex1": v_ex, "ex2": v_ex2})

    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(out, indent=1, default=str))
        print("wrote", a.json)


if __name__ == "__main__":
    main()
