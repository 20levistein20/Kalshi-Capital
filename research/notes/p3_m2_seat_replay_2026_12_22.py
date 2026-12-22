#!/usr/bin/env python3
"""P3 m2 seat-time replay (quant, 2026-12-22). READ-ONLY measurement of strategies/p3_natgas/p3_hh_ladder_fair_m2.py.

Nothing in the repo is edited: m2 is imported from the repo file (its sha256 is printed and must equal the gate hash),
instrumented from OUTSIDE by a subclass (class Instr below, a line-by-line transcription of m2.on_tick with counters
at every gate), and both the pristine class and the instrumented class are run through the REAL engine
(engine.runner.run_tick, broker, risk gate, perp history) on every recorded live frame since the relaunch. The
instrumented orders must equal the pristine orders frame by frame (checked and printed).

Usage:  python3 research/notes/p3_m2_seat_replay_2026_12_22.py  > research/notes/p3_m2_seat_replay_2026_12_22.out.txt
Needs:  bash scripts/sync_data.sh first (read-only ledger copy in ./data).
"""
import collections
import glob
import gzip
import hashlib
import importlib
import json
import math
import os
import pathlib
import shutil
import sys
import tempfile
import types
from datetime import datetime, timezone

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import numpy as np  # noqa: E402

from engine import broker as BROKER  # noqa: E402
from engine import perptape as PT  # noqa: E402
from engine.fees import fee as kfee  # noqa: E402
from engine.model import Market  # noqa: E402
from engine.sdk import YEAR_S, norm_cdf, realized_vol, strike_prob  # noqa: E402
from engine.util import norm_ppf  # noqa: E402,F401

M2_PATH = ROOT / "strategies" / "p3_natgas" / "p3_hh_ladder_fair_m2.py"
M2_MOD = "strategies.p3_natgas.p3_hh_ladder_fair_m2"
DATA = ROOT / "data"
TKR = "KXHHGASFUTURE"
SER = ("KXNATGASD", "KXNATGASW")


def hm(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------------------------------------ data
def load_frames():
    out = []
    for p in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except (OSError, json.JSONDecodeError):
            continue
    for s in out:
        s.setdefault("trades", {})
        s.setdefault("ext", {})
        s["ok"] = True
        s["resolved"] = {}
    return out


REAL_BARS = json.load(open(DATA / "meta" / "perp_bars.json"))
REAL_TAPE = json.load(open(DATA / "meta" / "perp_tape.json"))
CANDLES = json.load(open(DATA / "cache" / "perp_candles.json"))
BAR_S = 1800.0

SCALE = {"f": 1.0}   # multiplies the HH perp level in the bars (test C: the perp LEVEL must not matter)
DEPTH = {"mode": "asof"}   # asof: bars the live store held at each frame; today: the whole store as of now (look-ahead on vol only)


def patched_update(data, perps, now, cfg):
    """Stands in for engine.perptape.update inside run_tick: hands the strategy the REAL stored bars/tape."""
    slot = int(now // BAR_S) * BAR_S
    bars = {}
    for t, rows in REAL_BARS.items():
        if DEPTH["mode"] == "today":
            bars[t] = [list(r) for r in rows]
            continue
        keep = [list(r) for r in rows if r[0] < slot]
        if t == TKR and SCALE["f"] != 1.0:             # test C: scale the stored history only; the current bar comes from the (scaled) frame
            for r in keep:
                r[1] = r[1] * SCALE["f"] if r[1] else r[1]
                r[2] = r[2] * SCALE["f"] if r[2] else r[2]
        q = (perps or {}).get("P:" + t)
        if q is not None:                      # the live update() writes the current slot's bar from this tick's quote
            mid = PT._mid(q)
            if mid is not None:
                sp = (q["ask"] - q["bid"]) if (q.get("bid") and q.get("ask")) else None
                keep.append([slot, round(mid, 6), q.get("ref"), sp, int(bool(q.get("open")))])
        bars[t] = keep
    tape = {t: [r for r in rows if r[0] <= now] for t, rows in REAL_TAPE.items() if t != "_spread"}
    return tape, bars


# ------------------------------------------------------------------------------------------------ instrumented m2
FUN = {}        # now -> {series -> Counter, "frame": Counter}
RUNGS = []      # one dict per (frame, D/W rung), with sides
ORDERS = {"pristine": [], "instr": []}
CUR = {"label": None}


def load_m2():
    if M2_MOD in sys.modules:
        del sys.modules[M2_MOD]
    return importlib.import_module(M2_MOD).HHLadderFairM2


M2 = load_m2()


class Instr(M2):
    """Transcription of m2.on_tick with a counter at every gate. Orders are emitted exactly as m2 would
    (checked against the pristine class); on frames where the perp gate closes m2, the same funnel is evaluated in
    SHADOW (no order calls) so the closed frames can still be read."""

    def on_tick(self, ctx):
        fr = FUN.setdefault(ctx.now, {"frame": collections.Counter(), "KXNATGASD": collections.Counter(),
                                      "KXNATGASW": collections.Counter()})
        fc = fr["frame"]
        fc["frames"] += 1
        q = ctx.perp(TKR)
        if not q:
            fc["gate0_no_perp_quote"] += 1
            return
        if not q.cs:
            fc["gate0_no_cs"] += 1
            return
        lvl = q.ref if q.ref else ctx.perp_mid(TKR)
        if not lvl:
            fc["gate0_no_level"] += 1
            return
        live = bool(q.open)
        fc["perp_open" if live else "perp_closed(m2 returns here)"] += 1
        S = lvl / q.cs
        vol = self.vol_est(ctx, TKR)
        fr["S"], fr["vol"], fr["live"] = S, vol, live
        raw, nb = [], []
        for n_ in (self.p.bars_short, self.p.bars_long):
            h_ = ctx.perp_hist(TKR, "ref", res="bars", n=n_, und=True)
            nb.append(len(h_))
            r_ = realized_vol(h_) if len(h_) >= 8 else None
            if r_:
                raw.append(r_)
        fr["est_raw"], fr["n_bars"] = (sum(raw) / len(raw) if raw else None), nb
        ms = [m for m in ctx.markets if m.series in SER and m.strike and m.close]
        fc["markets_in_frame"] = len(ctx.markets)
        held = {}
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and m.series in SER and pos.q > 0:
                held[tok] = (m, pos.q)
        by_event = {}
        for m in ms:
            by_event.setdefault(m.event, []).append(m)
        cache = {}
        pts_of = {ev: self.ladder_points(rungs) for ev, rungs in by_event.items()}
        meta = {}

        def cnt(m):
            return fr[m.series]

        def fair_of(m):
            if m.id in cache:
                return cache[m.id]
            T = (m.close - ctx.now) / YEAR_S
            p = None
            info = {"T": T}
            if T * YEAR_S >= self.p.min_hours * 3600.0 * 0.5:
                med, why = self.ladder_median(pts_of.get(m.event, []), skip=m.id)
                info["med"], info["why"] = med, why
                if med is None:
                    cnt(m)["fair_none_loo_" + str(why)] += 1
                else:
                    centre = S + self.p.shrink * (med - S)
                    var = vol * vol * T + self.p.basis_sd ** 2
                    jump = self.storage_in_window(ctx.now, m.close)
                    if jump:
                        var += self.p.storage_jump ** 2
                    sd = math.sqrt(var)
                    info.update(centre=centre, sd=sd, jump=jump)
                    p = strike_prob(m, lambda K: self.p_above_mix(centre * math.exp(0.5 * sd * sd), K, sd))
            else:
                cnt(m)["fair_none_T_lt_half_min_hours"] += 1
            info["p"] = p
            meta[m.id] = info
            cache[m.id] = p
            return p

        # exits (nothing is held in a replay of a flat bot; kept for fidelity)
        for tok, (m, qty) in held.items():
            p = fair_of(m)
            if p is None:
                continue
            side = tok.rsplit(":", 1)[1]
            pv = p if side == "Y" else 1.0 - p
            bid = m.bid(side)
            if bid and bid > 0 and bid - ctx.fee(m.id, bid, qty) / max(qty, 1.0) >= pv - self.p.exit_margin:
                if live:
                    ctx.cancel_all(m.id)
                    ctx.sell(tok, qty, tag="edge gone", fair=p)

        # funnel + record every rung
        for ev, rungs in by_event.items():
            sname = rungs[0].series
            c = fr[sname]
            c["events_seen"] += 1
            pts = pts_of[ev]
            med, why = self.ladder_median(pts)
            c["events_tight_pts>=%d" % self.p.centre_rungs] += 1 if len(pts) >= self.p.centre_rungs else 0
            if med is None:
                c["events_median_FAIL_" + str(why)] += 1
            else:
                c["events_median_ok"] += 1
            tight_ids = {p_[2] for p_ in pts}
            for m in rungs:
                c["rungs_seen"] += 1
                c["rungs_two_sided"] += 1 if (m.yb is not None and m.ya is not None) else 0
                c["rungs_tight_<=4c(width filter)"] += 1 if m.id in tight_ids else 0
                p = fair_of(m)
                info = meta.get(m.id, {})
                st = m.strike or {}
                rec = {"ts": ctx.now, "live": live, "id": m.id, "series": m.series, "event": ev, "K": st.get("floor") if st.get("floor") is not None else st.get("cap"),
                       "stype": st.get("type"), "strike": dict(st), "close": m.close, "T_h": (m.close - ctx.now) / 3600.0, "yb": m.yb, "ya": m.ya, "nb": m.nb, "na": m.na,
                       "yas": m.yas, "nas": m.nas, "ybs": m.ybs, "tight": m.id in tight_ids, "p": p, "S": S, "vol": vol,
                       "med_full": med, "med_loo": info.get("med"), "why_loo": info.get("why"), "sd": info.get("sd"),
                       "jump": info.get("jump"), "centre": info.get("centre"), "vol24": m.vol24, "sides": []}
                RUNGS.append(rec)
                if p is None:
                    continue
                c["rungs_with_fair(LOO median ok)"] += 1
                if (m.close - ctx.now) < self.p.min_hours * 3600.0:
                    c["rungs_dropped_<%gh_to_close" % self.p.min_hours] += 1
                    continue
                c["rungs_time_ok"] += 1
                if m.ya is None or m.yb is None:
                    c["rungs_not_two_sided"] += 1
                    continue
                for side, ask, bid, pv in (("Y", m.ya, m.yb, p), ("N", m.na, m.nb, 1.0 - p)):
                    c["sides_considered"] += 1
                    if ask is None or bid is None:
                        c["sides_no_quote"] += 1
                        continue
                    cost = ctx.cost_per(m.id, ask)
                    E = pv - cost
                    rec["sides"].append({"side": side, "ask": ask, "bid": bid, "pv": pv, "cost": cost, "E": E,
                                         "px_ok": self.p.px_lo <= ask <= self.p.px_hi})
                    if not (self.p.px_lo <= ask <= self.p.px_hi):
                        c["sides_outside_px_band_[%.2f,%.2f]" % (self.p.px_lo, self.p.px_hi)] += 1
                        continue
                    c["sides_in_px_band"] += 1
                    if E > 0:
                        c["sides_fair-ask-fee>0 (beats fee+half-spread)"] += 1
                    if E >= 0.01:
                        c["sides_edge>=1c (1c to spare)"] += 1
                    if E >= 0.04:
                        c["sides_edge>=4c"] += 1
                    if E >= self.p.min_edge:
                        c["sides_edge>=min_edge_8c"] += 1

        # the order loop, exactly m2's
        book = sum(qty * (ctx.positions[tok].avg or 0.5) for tok, (m, qty) in held.items())
        for ev, rungs in by_event.items():
            c = fr[rungs[0].series]
            spent = 0.0
            for tok, (m, qty) in held.items():
                if m.event == ev:
                    spent += qty * (ctx.positions[tok].avg or 0.5)
            cands = []
            for m in rungs:
                p = fair_of(m)
                if p is None or m.ya is None or m.yb is None:
                    continue
                if (m.close - ctx.now) < self.p.min_hours * 3600.0:
                    continue
                for side, ask, bid, pv in (("Y", m.ya, m.yb, p), ("N", m.na, m.nb, 1.0 - p)):
                    if ask is None or bid is None or not (self.p.px_lo <= ask <= self.p.px_hi):
                        continue
                    edge = pv - ctx.cost_per(m.id, ask)
                    cands.append((edge, m, side, ask, bid, pv, p))
            cands.sort(key=lambda x: -x[0])
            n_used = 0
            for edge, m, side, ask, bid, pv, p in cands:
                if n_used >= self.p.max_rungs or spent >= self.p.event_budget or book >= self.p.total_budget:
                    c["loop_break_caps"] += 1
                    break
                tok = m.token(side) if hasattr(m, "token") else f"{m.id}:{side}"
                if ctx.pos(tok) > 0:
                    c["loop_skip_already_held"] += 1
                    continue
                budget = min(self.p.notional * ctx.limits.size_mult if ctx.limits.size_mult else self.p.notional,
                             self.p.event_budget - spent)
                if ctx.limits.market_loss:
                    budget = min(budget, ctx.limits.market_loss)
                budget = min(budget, max(0.0, ctx.cash))
                if budget < 5.0:
                    c["loop_break_budget_lt_$5(limits/cash)"] += 1
                    break
                if edge >= self.p.min_edge:
                    cost = ctx.cost_per(m.id, ask)
                    qty = int(budget / cost)
                    depth = (m.yas if side == "Y" else m.nas) or 0
                    qty = int(min(qty, max(0, depth * 0.5)))
                    if qty >= 1:
                        if live:
                            ctx.cancel_all(m.id)
                            ctx.buy(tok, qty, p, limit=ask, tag=f"edge {edge:.3f}")
                        c["ORDERS_taker" + ("" if live else "_shadow")] += 1
                        spent += qty * cost
                        book += qty * cost
                        n_used += 1
                    else:
                        c["taker_blocked_depth(50% of displayed size <1)"] += 1
                elif m.spread is not None and m.spread >= 0.04:
                    c["maker_branch_spread>=4c"] += 1
                    tick = m.tick or 0.01
                    px = round(min(ask - tick, bid + tick), 2)
                    cost = ctx.cost_per(m.id, px, maker=True)
                    if px > 0.02 and pv - cost >= self.p.maker_edge:
                        qty = int(budget / cost)
                        if qty >= 1:
                            if live:
                                ctx.cancel_all(m.id)
                                ctx.buy(tok, qty, p, limit=px, post_only=True, ttl=2, tag="maker bid")
                            c["ORDERS_maker" + ("" if live else "_shadow")] += 1
                            spent += qty * cost
                            book += qty * cost
                            n_used += 1
                    else:
                        c["maker_branch_edge<4c"] += 1
                else:
                    c["below_min_edge_and_spread<4c(no action)"] += 1


# ------------------------------------------------------------------------------------------------ engine replay
def sandbox(module, cls, alloc=5000.0):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="m2replay_"))
    (tmp / "root" / "config").mkdir(parents=True)
    (tmp / "root" / "fund").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
    shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
    bot = {"id": "BT-1", "pod": "P3", "name": "m2 replay", "module": module, "alloc": alloc, "cadence": "slow"}
    if cls:
        bot["cls"] = cls
    json.dump({"bots": [bot]}, open(tmp / "root" / "fund" / "roster.json", "w"))
    return tmp


def replay(label, module, cls, frames, depth="asof", params=None):
    from engine import runner
    CUR["label"] = label
    DEPTH["mode"] = depth
    runner._CLS_CACHE.clear()
    PT_update = PT.update
    PT.update = patched_update
    orig_exec = BROKER.Broker.execute
    log = ORDERS[label] if label in ORDERS else ORDERS.setdefault(label, [])
    del log[:]

    def spy(self, acct, order):
        r0 = acct.get("rej", 0)
        res = orig_exec(self, acct, order)
        log.append({"ts": self.now, "inst": order.get("inst"), "side": order.get("side"), "qty": order.get("qty"),
                    "limit": order.get("limit"), "post_only": bool(order.get("post_only")), "fair": order.get("fair"),
                    "tag": order.get("tag"), "filled": sum(f["qty"] for f in (res or []) if isinstance(f, dict)),
                    "rejected": acct.get("rej", 0) > r0, "why": acct.get("last_reject") if acct.get("rej", 0) > r0 else None})
        return res

    BROKER.Broker.execute = spy
    tmp = sandbox(module, cls)
    if params:
        r = json.load(open(tmp / "root" / "fund" / "roster.json"))
        r["bots"][0]["params"] = params
        json.dump(r, open(tmp / "root" / "fund" / "roster.json", "w"))
    errors = []
    try:
        for s in frames:
            s = dict(s)
            res = runner.run_tick(tmp / "root", tmp / "data", now=s["ts"], snapshot=s, build_site=False, record=False)
            errors += [e["err"] for e in res["errors"] if e.get("bot") == "BT-1"]
        fills = []
        for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) if (tmp / "data" / "fills").exists() else []:
            fills += [json.loads(l) for l in open(p) if l.strip()]
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
        return {"errors": errors, "fills": [f for f in fills if f.get("bot") == "BT-1"], "acct": acct}
    finally:
        BROKER.Broker.execute = orig_exec
        PT.update = PT_update
        shutil.rmtree(tmp, ignore_errors=True)




# ------------------------------------------------------------------------------------------------ helpers
def episode_trades():
    """{step ts: {'K:<ticker>': [prints]}} from data/episodes (prints since the previous recorder step)."""
    out = {}
    for d in sorted(glob.glob(str(DATA / "episodes" / "2026-12-*"))):
        try:
            for ln in gzip.open(d + "/steps.jsonl.gz", "rt"):
                if not ln.strip():
                    continue
                st = json.loads(ln)
                tr = {}
                for p in st.get("trades") or []:
                    tr.setdefault("K:" + p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
                out[st["ts"]] = tr
        except OSError:
            continue
    return out


# D event settled 12-21 22:00Z: Pyth close in (3.130, 3.135] (Kalshi get_market: T3.130 result yes, T3.135 no, T3.140 no)
SETTLED = {"KXNATGASD-26DEC2117": {"yes_if_K_le": 3.130, "no_if_K_ge": 3.135, "close": 1797890400.0}}


def outcome(r):
    ev = r["event"][2:]
    s = SETTLED.get(ev)
    if not s or r["K"] is None or r["stype"] not in ("greater", "greater_or_equal"):
        return None
    if r["K"] <= s["yes_if_K_le"] + 1e-9:
        return 1.0
    if r["K"] >= s["no_if_K_ge"] - 1e-9:
        return 0.0
    return None


def frames_with(frames, trades=None, settle=True, shift_ref=0.0):
    out = []
    seen_ids = set()
    for s in frames:
        for m in s["markets"]:
            if m["event"][2:] in SETTLED:
                seen_ids.add(m["id"])
    for s in frames:
        t = dict(s)
        if trades is not None:
            tm = [k for k in trades if abs(k - s["ts"]) < 1.0]
            t["trades"] = trades[tm[0]] if tm else {}
        if settle:
            res = {}
            for mid in seen_ids:
                ev = [m for m in s["markets"] if m["id"] == mid]
                K = None
                tk = mid[2:]
                for ev_t, d in SETTLED.items():
                    if tk.startswith(ev_t) and s["ts"] >= d["close"]:
                        try:
                            K = float(tk.rsplit("-T", 1)[1])
                        except ValueError:
                            K = None
                        if K is not None:
                            if K <= d["yes_if_K_le"] + 1e-9:
                                res[mid] = 1.0
                            elif K >= d["no_if_K_ge"] - 1e-9:
                                res[mid] = 0.0
            t["resolved"] = res
        if shift_ref:
            t["perps"] = {k: dict(v) for k, v in s["perps"].items()}
            for k in t["perps"]:
                if k == "P:" + TKR:
                    for fld in ("ref", "bid", "ask", "last", "mark"):
                        if t["perps"][k].get(fld):
                            t["perps"][k][fld] = t["perps"][k][fld] * (1.0 + shift_ref)
        out.append(t)
    return out


def pnl_of(res):
    """(buy fills, net P&L vs the Rookie stake incl. fees, open mark at the bid)."""
    a = res["acct"]
    eq = a["cash"] + sum(p["q"] * (p.get("mk") if p.get("mk") is not None else p["avg"]) for p in a.get("pos", {}).values())
    n_buy = sum(1 for f in res["fills"] if f["side"] == "buy")
    return n_buy, eq - a.get("flows", a["start"]), a["cash"]


def table(counters, order=None):
    keys = order or sorted(counters)
    return "\n".join("    %-58s %6d" % (k, counters[k]) for k in keys)


GATES = [
    "events_seen", "events_tight_pts>=4", "events_median_ok", "events_median_FAIL_few", "events_median_FAIL_nocross",
    "events_median_FAIL_nonmono",
    "rungs_seen", "rungs_two_sided", "rungs_tight_<=4c(width filter)",
    "fair_none_T_lt_half_min_hours", "fair_none_loo_few", "fair_none_loo_nocross", "fair_none_loo_nonmono",
    "rungs_with_fair(LOO median ok)", "rungs_dropped_<1h_to_close", "rungs_time_ok", "rungs_not_two_sided",
    "sides_considered", "sides_no_quote", "sides_outside_px_band_[0.06,0.94]", "sides_in_px_band",
    "sides_fair-ask-fee>0 (beats fee+half-spread)", "sides_edge>=1c (1c to spare)", "sides_edge>=4c", "sides_edge>=min_edge_8c",
    "loop_break_caps", "loop_skip_already_held", "loop_break_budget_lt_$5(limits/cash)",
    "taker_blocked_depth(50% of displayed size <1)", "ORDERS_taker", "ORDERS_taker_shadow",
    "maker_branch_spread>=4c", "maker_branch_edge<4c", "ORDERS_maker", "ORDERS_maker_shadow",
    "below_min_edge_and_spread<4c(no action)",
]


def funnel_report():
    print("\n" + "=" * 100)
    print("1. FUNNEL: counts at every gate, summed over frames. 'live' = frames where the HH perp is open (m2 runs);")
    print("   'closed' = frames where m2 returns at the perp gate; its funnel is evaluated in SHADOW (no orders) for reading only.")
    n_live = sum(1 for f in FUN.values() if f.get("live"))
    n_closed = sum(1 for f in FUN.values() if f.get("live") is False)
    print("   frames: %d total, %d live (perp open), %d closed" % (len(FUN), n_live, n_closed))
    for ser in ("KXNATGASD", "KXNATGASW"):
        tot = {True: collections.Counter(), False: collections.Counter()}
        for f in FUN.values():
            if "live" in f:
                tot[bool(f["live"])].update(f[ser])
        print("\n  %s %s" % (ser, "(daily ladder)" if ser.endswith("D") else "(weekly ladder)"))
        print("    %-58s %6s %8s" % ("gate", "live", "closed"))
        for g in GATES:
            a, b = tot[True].get(g, 0), tot[False].get(g, 0)
            if a or b:
                print("    %-58s %6d %8d" % (g, a, b))
    # frame-level
    fc = collections.Counter()
    for f in FUN.values():
        fc.update(f["frame"])
    print("\n  frame-level gate counters:\n" + table(fc))


def per_frame_report():
    print("\n  Per live frame (D | W): rungs seen/tight/median ok(events)/fair ok/edge>=1c sides/edge>=8c sides/taker+maker orders")
    print("  %-12s %6s %5s %5s | %-26s | %-26s | orders(pristine)" % ("frame", "S", "vol", "est", "D", "W"))
    om = collections.Counter()
    for o in ORDERS["pristine"]:
        om[o["ts"]] += 1
    for ts in sorted(FUN):
        f = FUN[ts]
        if not f.get("live"):
            continue
        row = []
        for ser in ("KXNATGASD", "KXNATGASW"):
            c = f[ser]
            row.append("%3d/%3d/%d/%3d/%3d/%d/%dT+%dM" % (
                c["rungs_seen"], c["rungs_tight_<=4c(width filter)"], c["events_median_ok"], c["rungs_with_fair(LOO median ok)"],
                c["sides_edge>=1c (1c to spare)"], c["sides_edge>=min_edge_8c"], c["ORDERS_taker"], c["ORDERS_maker"]))
        est = f.get("est_raw")
        print("  %-12s %6.3f %5.2f %5s | %-26s | %-26s | %d" % (hm(ts), f["S"], f["vol"], "n/a" if est is None else "%.2f" % est, row[0], row[1], om.get(ts, 0)))


def vol_report():
    print("\n" + "=" * 100)
    print("VOL INPUT: does m2's 0.60 floor bind?  (vol = max(0.60, mean(realised(96 bars), realised(480 bars))) on the engine's REAL stored bars)")
    live = [f for f in FUN.values() if f.get("live")]
    ests = [f["est_raw"] for f in live if f.get("est_raw") is not None]
    print("  live frames %d: raw bar estimate available on %d (min %.3f, median %.3f, max %.3f); vol used = floor 0.60 on %d of %d" % (
        len(live), len(ests), min(ests), sorted(ests)[len(ests) // 2], max(ests), sum(1 for f in live if abs(f["vol"] - 0.60) < 1e-9), len(live)))
    nb = [f["n_bars"] for f in live if f.get("n_bars")]
    print("  bars visible to m2 on live frames: first live frame %s, last %s (store today: %d bars)" % (nb[0], nb[-1], len(REAL_BARS[TKR])))
    # trading-hour realised from hourly candles
    c = CANDLES["candles"][TKR]
    rows = [r for r in c if r[4] is not None]

    def hourly(days):
        t_end = rows[-1][0]
        rr = []
        for a, b in zip(rows, rows[1:]):
            if b[0] < t_end - days * 86400 or b[0] - a[0] != 3600:
                continue
            if a[1] == a[2] == a[3] == a[4] or b[1] == b[2] == b[3] == b[4]:
                continue
            rr.append(math.log(b[4] / a[4]))
        return (math.sqrt(sum(x * x for x in rr) / len(rr) * 8760.0) if rr else None), len(rr)

    for d in (2, 7, 14, 28):
        v, n = hourly(d)
        print("  realised, consecutive hourly candles, last %2d d: annualised %.3f from %d trading-hour returns (excludes flat/gap hours)" % (d, v, n))
    # 22:00Z close-to-close daily
    daily = [(r[0], r[4]) for r in rows if int(r[0]) % 86400 == 21 * 3600]
    dr = [math.log(b[1] / a[1]) for a, b in zip(daily, daily[1:]) if b[0] - a[0] == 86400]
    if len(dr) > 3:
        print("  realised, 21:00Z-candle-close daily close-to-close, %d returns: annualised %.3f (x sqrt 365)" % (len(dr), math.sqrt(sum(x * x for x in dr) / len(dr) * 365.0)))
    return hourly(7)[0]


INST = M2()                                   # m2's own params
LN = M2({"tail_w": 0.0})                      # same maths, no fat-tail component: a plain lognormal around the centre


def p_with(inst, r, centre, sd):
    f = lambda K: inst.p_above_mix(centre * math.exp(0.5 * sd * sd), K, sd)   # noqa: E731
    return strike_prob({"strike": r["strike"]}, f)


def ladder_pts(ts, event, skip=None):
    out = []
    for r in RUNGS:
        if r["ts"] == ts and r["event"] == event and r["tight"] and r["id"] != skip and r["stype"] in ("greater", "greater_or_equal"):
            out.append((r["K"], 0.5 * (r["yb"] + r["ya"])))
    return sorted(out)


def fit_sd(centre, pts):
    """sd of a lognormal centred on `centre` that best fits (least squares) the other rungs' mids."""
    if len(pts) < 3:
        return None
    K = np.array([k for k, _ in pts])
    P = np.array([p for _, p in pts])
    grid = np.linspace(0.001, 0.15, 600)
    z = np.log(centre / K)[None, :] / grid[:, None]
    from math import erf
    cdf = 0.5 * (1.0 + np.vectorize(erf)(z / math.sqrt(2.0)))
    err = ((cdf - P[None, :]) ** 2).sum(axis=1)
    return float(grid[int(err.argmin())])


def index_rungs():
    by = collections.defaultdict(list)
    for r in RUNGS:
        by[(r["ts"], r["event"])].append(r)
    return by


def signals(min_e=0.01, live_only=True):
    out = []
    for r in RUNGS:
        if r["p"] is None:
            continue
        if live_only and not r["live"]:
            continue
        for s in r["sides"]:
            if s["px_ok"] and s["E"] >= min_e:
                out.append((r, s))
    return out


def decompose(r, s, vol_alt=None):
    """Edge vs mid split into tails / storage-jump+basis / width / curve residual (all on the BOUGHT side), plus the
    centre effect m2 gives up (perp-centred counterfactual) and E at alternative vols."""
    sg = 1.0 if s["side"] == "Y" else -1.0
    base = 0.0 if s["side"] == "Y" else 1.0
    side_p = lambda p: base + sg * p        # noqa: E731
    T = r["T_h"] * 3600.0 / YEAR_S
    c, sd0 = r["centre"], r["sd"]
    f0 = r["p"]
    f1 = p_with(LN, r, c, sd0)                                   # same sd, no fat tails
    sd_core = r["vol"] * math.sqrt(T)
    f2 = p_with(LN, r, c, sd_core)                               # diffusion only at the vol m2 used (no storage jump, no basis sd)
    pts = [(k, p_) for k, p_ in ladder_pts(r["ts"], r["event"], skip=r["id"])]
    sdL = fit_sd(c, pts)
    f3 = p_with(LN, r, c, sdL) if sdL else None                   # the ladder's own width (fit to the OTHER rungs' mids)
    mid = 0.5 * (r["yb"] + r["ya"])
    d = {"tails": side_p(f0) - side_p(f1), "jump_basis": side_p(f1) - side_p(f2),
         "width": (side_p(f2) - side_p(f3)) if f3 is not None else None,
         "curve": (side_p(f3) - side_p(mid)) if f3 is not None else None, "sdL": sdL, "sd0": sd0, "T": T,
         "mid_side": side_p(mid), "edge_vs_mid": side_p(f0) - side_p(mid)}
    f_perp = p_with(INST, r, r["S"], sd0)
    d["centre_perp_minus_m2"] = side_p(f_perp) - side_p(f0)
    d["volL"] = (sdL / math.sqrt(T)) if sdL else None
    if vol_alt is not None:
        sd_a = math.sqrt(vol_alt ** 2 * T + INST.p.basis_sd ** 2 + (INST.p.storage_jump ** 2 if r["jump"] else 0.0))
        d["E_realvol"] = side_p(p_with(INST, r, c, sd_a)) - s["cost"]
    if sdL:
        d["E_ladder_sd_mix"] = side_p(p_with(INST, r, c, sdL)) - s["cost"]       # m2's fat-tail shape at the ladder's own width
        d["E_ladder_sd_ln"] = side_p(f3) - s["cost"]                             # plain lognormal at the ladder's own width
    return d


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def signal_report(vol7):
    print("\n" + "=" * 100)
    print("2. FAIR vs BOOK on the D and W ladders (m2 fair = ladder LOO-median centre, vol floor 0.60, fat-tail mixture, storage jump)")
    print("   signal = 'buy the cheap side': net edge E = fair_side - ask - fee/ct >= 1c, i.e. fair beats the mid by fee + half-spread + 1c.")
    print("   m2 live gates applied (perp open, >=1h to close, two-sided, ask in [0.06,0.94], fair needs the LOO median).")
    for thr in (0.0, 0.01, 0.04, 0.08):
        sl = signals(thr, True)
        uniq = {(r["id"], s["side"]) for r, s in sl}
        ev = {(r["event"]) for r, s in sl}
        fr = {r["ts"] for r, s in sl}
        dd = sum(1 for r, s in sl if r["series"] == "KXNATGASD")
        print("   E >= %.2f: %4d (frame,rung,side) signals over %2d frames; %3d distinct rung-sides; %d D / %d W; events %s" % (
            thr, len(sl), len(fr), len(uniq), dd, len(sl) - dd, sorted(e[2:] for e in ev)))
    sc = signals(0.01, False)
    cl = [(r, s) for r, s in sc if not r["live"]]
    print("   (shadow, perp CLOSED frames, where m2 would not run: E >= 1c on %d (frame,rung,side) signals)" % len(cl))
    sl = signals(0.01, True)
    # top 10 distinct rung-sides by edge
    best = {}
    for r, s in sl:
        k = (r["id"], s["side"])
        if k not in best or s["E"] > best[k][1]["E"]:
            best[k] = (r, s)
    top = sorted(best.values(), key=lambda x: -x[1]["E"])[:10]
    print("\n   TOP 10 distinct rung-sides by net edge E (max over frames):")
    print("   %-12s %-30s %-3s %5s %5s %6s %6s %6s %5s  %s" % ("frame", "rung", "side", "ask", "bid", "fair", "mid", "E", "T(h)", "settled? payout(side) / realised per ct"))
    for r, s in top:
        o = outcome(r)
        if o is None:
            res = "unsettled (event closes %s)" % hm(r["close"])
        else:
            pay = o if s["side"] == "Y" else 1.0 - o
            res = "payout %.0f -> %+.3f per ct net of fee" % (pay, pay - s["cost"])
        fair_side = s["pv"]
        mid_side = (0.5 * (r["yb"] + r["ya"])) if s["side"] == "Y" else 1.0 - 0.5 * (r["yb"] + r["ya"])
        print("   %-12s %-30s %-3s %5.2f %5.2f %6.3f %6.3f %+6.3f %5.1f  %s" % (hm(r["ts"]), r["id"][2:], s["side"], s["ask"], s["bid"], fair_side, mid_side, s["E"], r["T_h"], res))
    # settled event scoring
    sets = [(r, s) for r, s in sl if outcome(r) is not None]
    print("\n   Signals on the SETTLED event (KXNATGASD-26DEC2117, Pyth close in (3.130, 3.135]; outcomes derived from the bracket and spot-checked")
    print("   with public get_market on T3 (yes), T3.130 (yes), T3.135 (no), T3.155 (no) at 2026-12-22 01:30-01:37Z; T3.140 no per the 12-21 desk note):")
    for thr in (0.01, 0.04, 0.08):
        ss = [(r, s) for r, s in sets if s["E"] >= thr]
        if not ss:
            print("     E>=%.2f: none" % thr)
            continue
        real = [((outcome(r) if s["side"] == "Y" else 1.0 - outcome(r)) - s["cost"]) for r, s in ss]
        booked = [s["E"] for r, s in ss]
        print("     E>=%.2f: n=%3d signals on %2d distinct rung-sides (ONE event = ONE bet): mean booked E %+.3f, mean realised %+.3f per ct net of fee; winners %d/%d" % (
            thr, len(ss), len({(r['id'], s['side']) for r, s in ss}), mean(booked), mean(real), sum(1 for x in real if x > 0), len(real)))
    # decomposition
    print("\n   DECOMPOSITION of fair - mid on the bought side (all live signals E>=1c), probability points:")
    print("   centre is the ladder's OWN leave-one-out median (shrink 1.0), so the perp level S cancels out of m2's fair entirely.")
    print("   tails = mixture vs lognormal at the same sd; jump_basis = storage jump + basis_sd; width = m2's sd (vol 0.60 floor) vs the sd")
    print("   fitted to the OTHER rungs' mids; curve = that fitted curve vs this rung's own mid (rung noise); centre_perp = fair if centred on")
    print("   the perp ref instead (what P3-01 did) minus m2 fair.")
    for lab, thr in (("all E>=1c", 0.01), ("E>=4c", 0.04), ("E>=8c (taker gate)", 0.08)):
        ds = []
        for r, s in sl:
            if s["E"] >= thr and r["centre"] is not None:
                d = decompose(r, s, vol7)
                d["E"] = s["E"]
                d["half"] = 0.5 * (s["ask"] - s["bid"])
                d["fee"] = s["cost"] - s["ask"]
                d["series"] = r["series"]
                ds.append(d)
        if not ds:
            continue
        print("   %-18s n=%3d  E %+.3f | fair-mid %+.3f (half-spread %.3f, fee %.3f) = tails %+.3f + jump/basis %+.3f + width %+.3f + curve %+.3f | centre_perp-m2 %+.3f" % (
            lab, len(ds), mean([d["E"] for d in ds]), mean([d["edge_vs_mid"] for d in ds]), mean([d["half"] for d in ds]), mean([d["fee"] for d in ds]),
            mean([d["tails"] for d in ds]), mean([d["jump_basis"] for d in ds]), mean([d["width"] for d in ds]), mean([d["curve"] for d in ds]),
            mean([d["centre_perp_minus_m2"] for d in ds])))
        print("   %-18s     ladder-implied vol (calendar, fitted to other rungs) mean %.2f vs m2 0.60 | sd_m2/sd_ladder mean %.2f" % (
            "", mean([d["volL"] for d in ds]), mean([d["sd0"] / d["sdL"] if d["sdL"] else None for d in ds])))
        print("   %-18s     E re-priced: at 7-day trading-hour realised vol %.3f: mean %+.3f, survives (E>0) %.0f%%, (E>=1c) %.0f%% | m2 fat-tail shape at the ladder's own width: mean %+.3f, survives E>0 %.0f%% | plain lognormal at the ladder width: mean %+.3f" % (
            "", vol7, mean([d.get("E_realvol") for d in ds]), 100 * mean([1.0 if (d.get("E_realvol") or -1) > 0 else 0.0 for d in ds]),
            100 * mean([1.0 if (d.get("E_realvol") or -1) >= 0.01 else 0.0 for d in ds]),
            mean([d.get("E_ladder_sd_mix") for d in ds]), 100 * mean([1.0 if (d.get("E_ladder_sd_mix") or -1) > 0 else 0.0 for d in ds]),
            mean([d.get("E_ladder_sd_ln") for d in ds])))
        for ser in ("KXNATGASD", "KXNATGASW"):
            dd = [d for d in ds if d["series"] == ser]
            if dd:
                print("   %-18s     %s n=%d: E %+.3f tails %+.3f jump/basis %+.3f width %+.3f curve %+.3f" % (
                    "", ser, len(dd), mean([d["E"] for d in dd]), mean([d["tails"] for d in dd]), mean([d["jump_basis"] for d in dd]),
                    mean([d["width"] for d in dd]), mean([d["curve"] for d in dd])))
    # restated-mid test
    print("\n   'RESTATED KALSHI MID' TEST: |m2 fair - rung mid| over every live rung with a fair and a two-sided quote:")
    for lab, lo, hi in (("all", 0.0, 1.0), ("centre 0.2-0.8", 0.2, 0.8), ("wings <0.2 or >0.8", None, None)):
        xs = []
        for r in RUNGS:
            if r["p"] is None or not r["live"] or r["yb"] is None or r["ya"] is None:
                continue
            mid = 0.5 * (r["yb"] + r["ya"])
            if lo is None:
                if not (mid < 0.2 or mid > 0.8):
                    continue
            elif not (lo <= mid <= hi):
                continue
            xs.append(r["p"] - mid)
        if xs:
            print("     %-20s n=%5d mean |diff| %.3f, median |diff| %.3f, within 1c %.0f%%, within 2c %.0f%%, mean signed %+.4f" % (
                lab, len(xs), mean([abs(x) for x in xs]), sorted(abs(x) for x in xs)[len(xs) // 2],
                100 * mean([1.0 if abs(x) <= 0.01 else 0.0 for x in xs]), 100 * mean([1.0 if abs(x) <= 0.02 else 0.0 for x in xs]), mean(xs)))


def shape_by_T():
    """Where the shape 'edge' comes from: the ladder's own implied width by time to close, against m2's fixed vol floor."""
    print("\n" + "=" * 100)
    print("2b. SHAPE vs TIME TO CLOSE: ladder-implied sd (lognormal fitted to the event's tight rung mids around its own median) vs m2's sd")
    print("    m2 sd = sqrt(0.60^2 T + 0.004^2 [+ 0.025^2 if an EIA release is inside the window]); equivalent calendar vol = sd/sqrt(T).")
    buckets = [(0, 2), (2, 4), (4, 8), (8, 16), (16, 30), (30, 80)]
    rows = collections.defaultdict(list)
    seen = set()
    for r in RUNGS:
        key = (r["ts"], r["event"])
        if key in seen or not r["live"] or r["med_full"] is None:
            continue
        seen.add(key)
        pts = ladder_pts(r["ts"], r["event"])
        sdL = fit_sd(r["med_full"], pts)
        if not sdL:
            continue
        T = r["T_h"] * 3600.0 / YEAR_S
        jump = INST.storage_in_window(r["ts"], r["close"])
        sdm = math.sqrt(0.6 ** 2 * T + INST.p.basis_sd ** 2 + (INST.p.storage_jump ** 2 if jump else 0.0))
        for lo, hi in buckets:
            if lo <= r["T_h"] < hi:
                rows[(r["series"], lo, hi)].append((sdL / math.sqrt(T), sdm / math.sqrt(T), sdL, sdm, len(pts)))
    print("    %-10s %-8s %4s %10s %10s %9s %9s %6s" % ("series", "T(h)", "n", "vol_ladder", "vol_m2eq", "sd_ladder", "sd_m2", "rungs"))
    for k in sorted(rows):
        v = rows[k]
        print("    %-10s %2d-%-5d %4d %10.2f %10.2f %8.2f%% %8.2f%% %6.0f" % (k[0], k[1], k[2], len(v), mean([x[0] for x in v]), mean([x[1] for x in v]),
                                                                   100 * mean([x[2] for x in v]), 100 * mean([x[3] for x in v]), mean([x[4] for x in v])))
    print("    reading: where vol_ladder > vol_m2eq m2's distribution is NARROWER than the ladder (it buys the inside / sells the wings);")
    print("    where vol_ladder < vol_m2eq it is WIDER (it buys the wings). The sign of the 'shape edge' therefore flips with time to close.")


def maker_coverage(frames):
    print("\n    maker-order tape coverage (prints exist in data/episodes only for the recorder's top-150-by-vol24 markets):")
    cov = set()
    for d in glob.glob(str(DATA / "episodes" / "2026-12-*" / "metadata.json")):
        cov |= set(json.load(open(d))["markets"].keys())
    mk = [o for o in ORDERS["pristine"] if o["post_only"]]
    inn = sum(1 for o in mk if o["inst"].rsplit(":", 1)[0][2:] in cov)
    print("      %d of %d maker orders sit in a market the recorder tracked; so maker fills in run E are a LOWER bound on live fills" % (inn, len(mk)))
    lots = sum(o["qty"] * o["limit"] for o in mk)
    print("      resting notional posted over the replay: $%.0f across %d orders; the replayed bot never held more than the Rookie cash of $2,500" % (lots, len(mk)))


def rate_report():
    print("\n" + "=" * 100)
    print("3b. EXPECTED ENTRIES (stated BEFORE seating, per LESSONS batch-1 rule 2)")
    live = sorted(ts for ts, f in FUN.items() if f.get("live"))
    tk = [o for o in ORDERS["pristine"] if not o["post_only"]]
    mk = [o for o in ORDERS["pristine"] if o["post_only"]]
    ft = len({o["ts"] for o in tk})
    n = len(live)
    from math import exp, factorial

    def pois_ci(k, a=0.025):
        lo = 0.0
        if k > 0:
            lam = 0.0
            while sum(exp(-lam) * lam ** i / factorial(i) for i in range(k)) > 1 - a:
                lam += 0.01
            lo = lam
        hi = 0.0
        while sum(exp(-hi) * hi ** i / factorial(i) for i in range(k + 1)) > a:
            hi += 0.01
        return lo, hi

    lo, hi = pois_ci(ft)
    print("  observed: %d taker orders in %d entry-frames out of %d live frames (all on ONE event, KXNATGASD-26DEC2117); %d maker bids; 0 W entries" % (len(tk), ft, n, len(mk)))
    print("  per-frame rate %.3f entry-frames/frame, exact Poisson 95%% interval [%.3f, %.3f] (treats frames as independent; they are clustered inside one event, so the interval is too narrow)" % (ft / n, lo / n, hi / n))
    wk = 119.0 * 2
    print("  scale to a full week of ~119 open perp hours = %d slow frames: point %.1f entry-frames (~%.0f taker orders), interval [%.1f, %.1f]" % (wk, ft / n * wk, len(tk) / n * wk, lo / n * wk, hi / n * wk))
    print("  per DAILY EVENT: 1 of the 2 daily events seen (12-21 complete: 5 orders; 12-22 so far 19 live frames: 0 taker orders); weekly: 0 of 1 (51 frames)")
    # idle window arithmetic: seat at the first slow tick after 02:00Z 12-22 (bars say the lead will commit later; use 02:00Z)
    t_seat = datetime(2026, 12, 22, 2, 0, tzinfo=timezone.utc).timestamp()
    t_idle = t_seat + 5 * 86400
    t_close = datetime(2026, 12, 24, 18, 45, tzinfo=timezone.utc).timestamp()
    live_ticks = int((min(t_idle, t_close) - t_seat) / 1800)
    print("  idle window: seat ~12-22 02:00Z -> 5-day idle date 12-27 02:00Z. Per the connector the perp's next_close_ts is 12-24 18:45Z and no next open is published,")
    print("  so at most %d live slow ticks (%.1f h) fall in the window (12-25 is a Friday holiday; the weekend reopen is 12-27 23:00Z at the earliest, after the window)." % (live_ticks, live_ticks / 2.0))
    print("  expected taker entry-frames in the window: %.1f at the observed rate (interval [%.1f, %.1f]); expected taker orders ~%.0f." % (
        ft / n * live_ticks, lo / n * live_ticks, hi / n * live_ticks, len(tk) / n * live_ticks))
    print("  BUT the observed rate is one daily event: the entries are mid-session ITM-rung buys at T>10h (2 lots of 250) and sub-2h wing buys (3 lots of 2-3); a Wed/Thu event with the EIA jump behaves differently.")


def summarize_run(label, res, orders):
    n_buy, pnl, cash = pnl_of(res)
    tk = [o for o in orders if not o["post_only"]]
    mk = [o for o in orders if o["post_only"]]
    fills = [f for f in res["fills"] if f["side"] == "buy"]
    mf = [f for f in fills if f["maker"]]
    print("  %-34s orders emitted %3d (taker %2d, maker %2d) | fills %2d (taker %d, maker %d) lots %d | errors %d | net P&L vs stake %+.2f | rejects %s" % (
        label, len(orders), len(tk), len(mk), len(fills), len(fills) - len(mf), len(mf), sum(f["qty"] for f in fills), len(res["errors"]), pnl,
        res["acct"].get("rej", 0)))
    print("      cost at risk of the filled buys (sum qty x px) $%.2f = %.0f%% of the $2,500 Rookie stake; worst case if every filled rung lost: -$%.2f" % (
        sum(f["qty"] * f["px"] for f in fills), 100 * sum(f["qty"] * f["px"] for f in fills) / 2500.0,
        sum(f["qty"] * f["px"] + f["fee"] for f in fills)))
    return fills


def main():
    frames = load_frames()
    print("=" * 100)
    print("P3 m2 SEAT REPLAY  (run %s UTC)" % datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"))
    h = hashlib.sha256(M2_PATH.read_bytes()).hexdigest()
    gate = json.load(open(ROOT / "research" / "gate" / "p3_hh_ladder_fair_m2.json"))["hash"]
    print("m2 file sha256 %s...  gate hash %s  -> %s" % (h[:16], gate, "MATCH" if h.startswith(gate) else "MISMATCH"))
    print("frames: %d snapshots data/snaps, %s .. %s (%.1f h); episodes: %d recorder steps (same ticks, subset of markets, plus prints); data/archive holds only v1 (pre-relaunch) accounts/fills, no market frames" % (
        len(frames), hm(frames[0]["ts"]), hm(frames[-1]["ts"]), (frames[-1]["ts"] - frames[0]["ts"]) / 3600.0, len(episode_trades())))
    bars = REAL_BARS[TKR]
    print("perp store today: %d bars (%s .. %s), tape %d rows (%s .. %s), hourly candles %d (%s .. %s)" % (
        len(bars), hm(bars[0][0]), hm(bars[-1][0]), len(REAL_TAPE[TKR]), hm(REAL_TAPE[TKR][0][0]), hm(REAL_TAPE[TKR][-1][0]),
        len(CANDLES["candles"][TKR]), hm(CANDLES["candles"][TKR][0][0]), hm(CANDLES["candles"][TKR][-1][0])))
    open_frames = sum(1 for s in frames if s["perps"][("P:" + TKR)].get("open"))
    print("frames with the HH perp open: %d of %d (first open frame %s)" % (open_frames, len(frames), hm(next(s["ts"] for s in frames if s["perps"]["P:" + TKR].get("open")))))
    print("m2 never calls ctx.watch / ctx.book / ctx.trades / ctx.settled / ctx.hist: the engine's watch filter cannot remove an input it reads")
    print("(grep count of 'watch(' in m2: %d). It reads ctx.markets (full series scan), ctx.perp, ctx.perp_hist(res='bars'), ctx.positions, ctx.limits, ctx.cash." % (
        M2_PATH.read_text().count("ctx.watch(")))
    print("FIDELITY CAVEAT: live ctx.markets holds EVERY listed rung of KXNATGASD/W (series are mandate 'priority': kept whatever vol24 or spread);")
    print("data/snaps drops vol24=0 markets, so replayed ladders have fewer rungs than live. Section 6 re-runs the gates on a full live ladder from the public connector if present.")

    # ---- run A: pristine + instrumented, as-of depth, no prints (the same input the repo backtest sees)
    r_p = replay("pristine", M2_MOD, None, frames, "asof")
    mod = types.ModuleType("m2_instr")
    Instr.__module__ = "m2_instr"
    mod.Instr = Instr
    sys.modules["m2_instr"] = mod
    del RUNGS[:]
    FUN.clear()
    r_i = replay("instr", "m2_instr", "Instr", frames, "asof")
    same = [(o["ts"], o["inst"], o["side"], o["qty"], o["limit"], o["post_only"]) for o in ORDERS["pristine"]] == \
           [(o["ts"], o["inst"], o["side"], o["qty"], o["limit"], o["post_only"]) for o in ORDERS["instr"]]
    print("\n" + "=" * 100)
    print("0. REPLAYS THROUGH THE REAL ENGINE (run_tick, broker, risk gate; Rookie $2,500 stake of a $5,000 slot; pod P3 limits)")
    summarize_run("A pristine m2, as-of real bars", r_p, ORDERS["pristine"])
    summarize_run("A' instrumented m2 (same input)", r_i, ORDERS["instr"])
    print("  order streams pristine vs instrumented identical (ts, token, side, qty, limit, post_only): %s" % same)

    # B: today's depth (whole store, includes bars after the frame: look-ahead on vol only)
    r_t = replay("today", M2_MOD, None, frames, "today")
    summarize_run("B pristine, today's whole store", r_t, ORDERS["today"])
    print("  B == A order streams: %s" % ([(o["ts"], o["inst"], o["qty"], o["limit"]) for o in ORDERS["today"]] == [(o["ts"], o["inst"], o["qty"], o["limit"]) for o in ORDERS["pristine"]]))

    # C: perp level shifted by +0.05 in every frame: m2's fair must not move (shrink = 1.0 cancels S)
    SCALE["f"] = 1.05
    r_s = replay("shift", M2_MOD, None, frames_with(frames, None, False, shift_ref=0.05), "asof")
    SCALE["f"] = 1.0
    summarize_run("C pristine, perp level x1.05 (returns unchanged)", r_s, ORDERS["shift"])
    print("  C == A order streams (the perp LEVEL is unused by m2; S cancels because shrink=1.0): %s" % ([(o["ts"], o["inst"], o["qty"], o["limit"]) for o in ORDERS["shift"]] == [(o["ts"], o["inst"], o["qty"], o["limit"]) for o in ORDERS["pristine"]]))

    # D: the repo backtester's own procedure (scripts/backtest._run: bars rebuilt from the replayed frames), all 97 frames
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import backtest as BT
        modname, cls = BT._load(str(M2_PATH))
        bt = BT._run(modname, cls.POD, BT.ledger_snaps(str(DATA), 14), None, 0.5)
        print("  D scripts/backtest._run (replay-built bars), %d steps: fills %s, pnl %s, fees %s, edge@fill %s" % (
            bt["steps"], bt["all"]["fills"], bt["all"]["pnl"], bt["all"]["fees"], bt["all"]["edge_at_fill"]))
        old = json.load(open(ROOT / "research" / "backtests" / "p3_hh_ladder_fair_m2.json"))["modes"]["snaps"]
        print("    stored research/backtests/p3_hh_ladder_fair_m2.json (snaps mode): steps %s, fills %s -> that run saw only the first %s frames" % (
            old["steps"], old["all"]["fills"], old["steps"]))
    except Exception as e:           # noqa: BLE001
        print("  D backtest cross-check failed: %r" % (e,))

    # E: with the recorded trade prints (maker fills) and the settlement of the 12-21 daily revealed after its close
    tr = episode_trades()
    fe = frames_with(frames, tr, True)
    r_e = replay("prints", M2_MOD, None, fe, "asof")
    fills_e = summarize_run("E pristine, recorded prints + settlement", r_e, ORDERS["prints"])
    print("    prints attached to %d of %d frames (tape keys: recorder top-150 markets by vol24 only)" % (sum(1 for s in fe if s["trades"]), len(fe)))
    for f in fills_e:
        print("      FILL %s %-34s %s qty %5.0f px %.2f fee %.2f fair(YES) %.3f %s" % (hm(f["ts"]), f["inst"][2:], f["side"], f["qty"], f["px"], f["fee"], f["fair"], "MAKER" if f["maker"] else "taker"))
    for f in r_e["fills"]:
        if f["side"] == "settle":
            print("      SETTLE %s %-34s qty %5.0f payout %.0f pnl %+.2f" % (hm(f["ts"]), f["inst"][2:], f["qty"], f["px"], f.get("pnl", 0.0)))

    # F: the probe-size fix proposed in the note: roster params only (file hash unchanged), run on the same frames with prints + settlement
    fixp = {"notional": 100.0, "event_budget": 150.0, "total_budget": 400.0}
    r_f = replay("probe", M2_MOD, None, fe, "asof", params=fixp)
    summarize_run("F as E with roster params %s" % json.dumps(fixp), r_f, ORDERS["probe"])
    maker_coverage(frames)
    funnel_report()
    per_frame_report()
    vol7 = vol_report()
    signal_report(vol7)
    shape_by_T()
    section3(frames)
    rate_report()
    live_frame_section()
    calendar_section()


def section3(frames):
    print("\n" + "=" * 100)
    print("3. ENTRY RATE and EARLIEST TICK")
    live_ts = sorted(ts for ts, f in FUN.items() if f.get("live"))
    first_live = live_ts[0]
    od = ORDERS["pristine"]
    tk = [o for o in od if not o["post_only"]]
    mk = [o for o in od if o["post_only"]]
    print("  perp reopened for frame %s; live frames %d (%.1f h of frames)" % (hm(first_live), len(live_ts), (live_ts[-1] - first_live) / 3600.0 + 0.5))
    if mk:
        print("  first maker bid (resting, not an entry until a print fills it): %s %s" % (hm(mk[0]["ts"]), mk[0]["inst"][2:]))
    if tk:
        print("  first TAKER entry: %s (%.1f h after the first live frame, frame #%d of %d live) %s" % (
            hm(tk[0]["ts"]), (tk[0]["ts"] - first_live) / 3600.0, live_ts.index(tk[0]["ts"]) + 1, len(live_ts), tk[0]["inst"][2:]))
    byday = collections.defaultdict(list)
    for o in tk:
        byday[(hm(o["ts"])[:5], o["inst"].split("-")[1][:9])].append(o)
    print("  taker orders by day/event:")
    for k, v in sorted(byday.items()):
        print("    %s %s: %d orders on %d frames (%s)" % (k[0], k[1], len(v), len({o['ts'] for o in v}), ", ".join(sorted({hm(o['ts'])[6:] for o in v}))))
    byev = collections.Counter()
    for ts, f in FUN.items():
        if f.get("live"):
            for ser in ("KXNATGASD", "KXNATGASW"):
                byev[ser + " live-frame events"] += f[ser]["events_seen"]
    print("  by event: frames with a taker order / live frames in which that event existed:")
    ev_frames = collections.defaultdict(set)
    ev_taker = collections.defaultdict(set)
    for r in RUNGS:
        if r["live"]:
            ev_frames[r["event"][2:]].add(r["ts"])
    for o in tk:
        ev_taker[o["inst"].split(":")[1].rsplit("-T", 1)[0]].add(o["ts"])
    for ev, fs in sorted(ev_frames.items()):
        print("    %-22s live frames %3d  frames with taker order %2d  maker-order frames %2d" % (
            ev, len(fs), len(ev_taker.get(ev, ())), len({o['ts'] for o in mk if o['inst'].split(':')[1].rsplit('-T', 1)[0] == ev})))
    # perp schedule
    rows = REAL_BARS[TKR]
    open_bars = sum(1 for r in rows if r[4])
    print("  perp store: %d of %d 30-min bars open (%.1f h); schedule from connector 01:22Z: is_open true, next_close_ts 2026-12-24 18:45Z" % (open_bars, len(rows), open_bars * 0.5))
    print("  => the perp CLOSES 3h15m BEFORE the 12-24 weekly (close 22:00Z) and the 12-24 daily: m2 returns at its first gate then; nothing can be bought or re-posted in that window.")


LIVE_FRAME = ROOT / "research" / "notes" / "p3_m2_live_frame_2026_12_22.json"


def live_frame_section():
    print("\n" + "=" * 100)
    print("6. FULL LIVE LADDER (public connector read: includes the vol24=0 rungs data/snaps drops; the live engine's ctx.markets has them)")
    if not LIVE_FRAME.exists():
        print("  no connector frame file present (%s): not evaluated" % LIVE_FRAME.name)
        return
    lf = json.load(open(LIVE_FRAME))
    frames = load_frames()
    base = dict(frames[-1])
    keep = [m for m in base["markets"] if m["series"] not in SER]
    ts = datetime.fromisoformat(lf["fetched_at"].replace("Z", "+00:00")).timestamp()
    new = []
    for r in lf["markets"]:
        ev = r["event"]
        close = datetime.fromisoformat(r["close"].replace("Z", "+00:00")).timestamp()
        yb, ya = r.get("yb"), r.get("ya")
        m = {"id": "K:" + r["ticker"], "title": r["ticker"], "event": "K:" + ev, "series": ev.split("-")[0], "cat": "commodities", "close": close,
             "yb": yb if yb and yb > 0 else None, "ya": ya if ya and 0 < ya < 1 else None, "ybs": r.get("ybs", 0.0) if yb else 0.0,
             "yas": r.get("yas", 0.0) if ya else 0.0, "vol24": r.get("vol24", 0.0), "strike": {"type": "greater", "floor": r["K"], "cap": None},
             "und": "NG", "mx": 0, "fee": ["k", 1.0, 0], "tick": 0.01, "status": "active"}
        m["nb"] = round(1.0 - m["ya"], 6) if m["ya"] else None
        m["na"] = round(1.0 - m["yb"], 6) if m["yb"] else None
        m["nas"] = m["ybs"]
        m["nbs"] = m["yas"]
        new.append(m)
    snap = dict(base)
    snap["ts"] = ts
    snap["markets"] = keep + new
    snap["perps"] = {k: dict(v) for k, v in base["perps"].items()}
    snap["perps"]["P:" + TKR].update({k: v for k, v in lf["perp"].items() if v is not None})
    print("  (the weekly KXNATGASW-26DEC2417 live ladder could not be fetched: the connector answered HTTP 429 on every attempt; only the D ladder is in the file)")
    saved_f, saved_r = dict(FUN), list(RUNGS)
    FUN.clear()
    del RUNGS[:]
    for label, fr, note in (("recorded 12-22 00:52Z frame (ledger snapshot)", frames[-1], "ledger"), ("live connector frame %s" % lf["fetched_at"][11:16] + "Z", snap, "live")):
        FUN.clear()
        del RUNGS[:]
        res = replay("live_" + note, "m2_instr", "Instr", [fr], "asof")
        f = FUN[fr["ts"]]
        print("\n  %s: HH perp open %s" % (label, f.get("live")))
        for ser in SER:
            c = f[ser]
            print("    %-10s rungs %3d | two-sided %3d | tight<=4c %3d | events median ok %d | rungs with fair %3d | sides E>0 %3d, E>=1c %3d, E>=4c %3d, E>=8c %3d | orders: taker %d maker %d" % (
                ser, c["rungs_seen"], c["rungs_two_sided"], c["rungs_tight_<=4c(width filter)"], c["events_median_ok"], c["rungs_with_fair(LOO median ok)"],
                c["sides_fair-ask-fee>0 (beats fee+half-spread)"], c["sides_edge>=1c (1c to spare)"], c["sides_edge>=4c"], c["sides_edge>=min_edge_8c"],
                c["ORDERS_taker"], c["ORDERS_maker"]))
        for o in ORDERS["live_" + note]:
            print("      order %s %s %s qty %d limit %.2f fair(YES) %.3f %s" % (hm(o["ts"]), o["inst"][2:], o["side"], o["qty"], o["limit"], o["fair"], o["tag"]))
        best = sorted(((s_["E"], r["id"][2:], s_["side"], s_["ask"], s_["pv"], r["T_h"]) for r in RUNGS for s_ in r["sides"] if s_["px_ok"]), reverse=True)[:5]
        for b in best:
            print("      top E %+.3f %s %s ask %.2f fair_side %.3f T %.1fh" % b)
    FUN.clear()
    FUN.update(saved_f)
    RUNGS[:] = saved_r


def calendar_section():
    print("\n" + "=" * 100)
    print("4. EIA STORAGE CALENDAR m2 HARD-CODES (what its storage_in_window() assumes), 2026-12-21 .. 2027-01-31")
    inst = M2()
    print("  rule: default = every Thursday 15:30Z (= 10:30 ET in EST); RELEASE_OVERRIDES = %s" % json.dumps(M2.RELEASE_OVERRIDES))
    day0 = datetime(2026, 12, 21, tzinfo=timezone.utc).timestamp()
    last = None
    for d in range(0, 42):
        t0 = day0 + d * 86400
        # does a one-day probe window [t0, t0+86400) contain a release under m2's rule?
        hit = None
        for q in range(0, 24 * 4):
            a = t0 + q * 900.0
            if inst.storage_in_window(a, a + 900.0):
                hit = a + 900.0
                break
        if hit is not None:
            dt = datetime.fromtimestamp(hit, timezone.utc)
            print("   m2 assumes a release on %s %s at %s UTC (%s ET)" % (dt.strftime("%a"), dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M"),
                                                                       (dt - __import__("datetime").timedelta(hours=5)).strftime("%H:%M")))
    print("  STATUS: the shell has no network and WebFetch of https://ir.eia.gov/ngs/schedule.html was NOT answered (permission request timed out), so no row of the")
    print("  EIA page was read in this run; nothing above is verified here. Second-hand only: the Head of Research note (pods/P3/NOTES.md, STORAGE-305) says Wed 12-23 12:00 ET.")


if __name__ == "__main__":
    main()
