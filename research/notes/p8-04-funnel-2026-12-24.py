#!/usr/bin/env python3
"""P8-04 funnel: WHERE does strategies/p8_flow/p8_perp_ladder_maker_m1.py (class PerpLadderMaker, post-only maker on the
KXGOLDD / KXWTI daily ladders) die, gate by gate, on every recorded frame?  READ-ONLY: reads data/snaps, data/episodes,
data/meta/perp_tape.json, perp_bars.json, data/cache/perp_candles.json, the bot file and (facts only) pods/P8/overrides.json
and data/accounts/P8-04.json; writes nothing (stdout only).  Run from the repo root:
    python3 -I research/notes/p8-04-funnel-2026-12-24.py

Template: research/notes/maker811_funnel.py (copied, not imported): the engine's own Context per recorded frame via
engine.runner.build_view + engine.perptape.PerpHistory, perp tape / bars / candles cut to what existed at the frame's ts.

No look-ahead: for a frame at ts the Context shows (a) the snap's markets and perps, (b) tape rows with ts' <= ts,
(c) bar rows of COMPLETED 30-min slots (slot + 1800 <= ts) plus the CURRENT slot rebuilt from the snap's own perp quote
exactly as engine/perptape.update writes it (the bars file holds the slot's FINAL value, which can be up to 29 min after ts),
(d) hourly candles with end_period_ts <= ts, (e) prints and depth that the engine recorded for that very step
(data/episodes steps have the same ts as the snaps; prints are those since the previous step).
Runs
  A  stateless funnel   fresh bot memory per frame: counts what each gate removes, every (rung, side) pair, the bid it would
                        post vs the best bid/ask, and the order the bot emits (checked against bot.on_tick's own orders).
  A' same with the edge reduced to its floor (stale_k=0, adv_base=0, model_margin=0 -> edge = inside = 0.03) by PARAMS
                        override on an instance; the bot file is untouched.
  S  stateful replay    persistent memory + resting orders through the engine's own Broker (no risk gate), recorded prints.
  E  engine path        scripts/backtest.py's snaps path (run_tick in a temp sandbox) as a cross-check of '0 fills'.
"""
import collections
import datetime
import glob
import gzip
import json
import math
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from engine.broker import Broker                                   # noqa: E402
from engine.model import Obj                                       # noqa: E402
from engine.perptape import PerpHistory                            # noqa: E402
from engine.runner import build_view                               # noqa: E402
from engine.sdk import Context, History, strike_prob, prob_above, norm_ppf   # noqa: E402
from strategies.p8_flow.p8_perp_ladder_maker_m1 import PerpLadderMaker       # noqa: E402

DATA = ROOT / "data"
CFG = json.load(open(ROOT / "config" / "fund.json"))
P = PerpLadderMaker.PARAMS
SERIES = P["series"]                                 # {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE"}
LADDERS = list(SERIES)
FLOOR = {"stale_k": 0.0, "adv_base": 0.0, "model_margin": 0.0}          # edge -> max(inside=0.03, fee part) only
FLOOR015 = dict(FLOOR, inside=0.015)                                    # extra: lower edge of the bot's own BANDS
VARIANTS = {"base": {}, "floor": FLOOR, "floor015": FLOOR015}
BUCKETS = [(0, 3), (3, 6), (6, 12), (12, 24), (24, 30)]
BNAMES = ["0-3h", "3-6h", "6-12h", "12-24h", "24-30h", ">30h", "no c0"]
GATES = ["g1 perp open", "g2 fair_inputs", "g3 rungs w/ yb,ya,close", "g4 a close >45min away", "g5 nearest close <=30h",
         "g6 rung fair in [.12,.88]", "g7 |fair-mid|<=.12", "g8 order emitted"]


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def bucket(h):
    if h is None:
        return "no c0"
    for k, (lo, hi) in enumerate(BUCKETS):
        if lo <= h < hi or (k == len(BUCKETS) - 1 and h == hi):
            return BNAMES[k]
    return ">30h"


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(f * (len(xs) - 1) + 0.5))] if xs else None


def qs(xs, nd=4):
    if not xs:
        return "n=0"
    return "n=%d min %.*f p10 %.*f p25 %.*f p50 %.*f p75 %.*f p90 %.*f max %.*f" % (
        len(xs), nd, min(xs), nd, q(xs, .1), nd, q(xs, .25), nd, q(xs, .5), nd, q(xs, .75), nd, q(xs, .9), nd, max(xs))


# ------------------------------------------------------------------------------------------------ data
def load_frames():
    out = []
    for p in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except (OSError, ValueError):
            pass
    out.sort(key=lambda s: s["ts"])
    return out


def load_episodes():
    """step ts -> {'books': {ticker: {'yes','no'}}, 'trades': {'K:<ticker>': [prints with ts <= step ts]}} (the recorder's own)."""
    out = {}
    for p in sorted(glob.glob(str(DATA / "episodes" / "*" / "steps.jsonl.gz"))):
        for line in gzip.open(p, "rt"):
            s = json.loads(line)
            tr = {}
            for pr in s.get("trades") or []:
                if pr["ts"] <= s["ts"]:
                    tr.setdefault("K:" + pr["t"], []).append({"ts": pr["ts"], "yp": pr["yp"], "n": pr["n"], "side": pr["side"]})
            out[s["ts"]] = {"books": s.get("books") or {}, "trades": tr}
    return out


def make_hist(tape, bars, candles, snap, cmode):
    ts = snap["ts"]
    tp = {k: [r for r in v if r[0] <= ts] for k, v in tape.items() if isinstance(v, list)}
    bar_s = float(CFG["perps"].get("bar_minutes", 30)) * 60.0
    slot = int(ts // bar_s) * bar_s
    bp = {}
    for k, v in bars.items():
        if not isinstance(v, list):
            continue
        rows = [r for r in v if r[0] + bar_s <= ts]                    # completed slots only
        pq = (snap.get("perps") or {}).get("P:" + k)
        if pq:                                                          # current slot as engine/perptape.update writes it
            b, a = pq.get("bid"), pq.get("ask")
            mid = (b + a) / 2.0 if (b and a) else (pq.get("mark") or pq.get("last") or pq.get("ref"))
            if mid is not None:
                sp = (a - b) if (b and a) else None
                rows.append([slot, round(mid, 6), pq.get("ref"), sp, int(bool(pq.get("open")))])
        bp[k] = rows
    cd = None
    if cmode == "sliced":                                               # a fresh hourly refresh at ts: end_period_ts <= ts
        cd = {"ts": ts, "candles": {k: [r for r in v if r[0] <= ts] for k, v in candles["candles"].items()}}
    elif cmode == "daily":                                              # refreshed once a day at the cache file's time of day
        ft = candles["ts"]
        n = math.ceil((ft - ts) / 86400.0) if ts < ft else 0
        rt = ft - n * 86400.0
        cd = {"ts": rt, "candles": {k: [r for r in v if r[0] <= rt] for k, v in candles["candles"].items()}}
    return PerpHistory(tp, bp, cd)


def make_ctx(snap, hist, tick, acct=None, ep=None, size_mult=1.0):
    view = build_view(snap, {})
    view["perps"] = {pid: Obj(qq) for pid, qq in (snap.get("perps") or {}).items()}
    view["perp_hist"] = hist
    view["rules"] = {}
    if ep is not None:
        view["trades"] = ep["trades"]
        for mid, m in view["by_id"].items():                           # depth where the recorder holds more than the top
            if m.get("series") in SERIES:
                b = ep["books"].get(mid[2:])
                if b and (len(b.get("yes") or []) > 1 or len(b.get("no") or []) > 1):
                    m["lv"] = {"yes": b.get("yes") or [], "no": b.get("no") or []}
    acct = acct if acct is not None else {"mem": {}, "orders": [], "pos": {}, "cash": 2500.0, "watch": [], "perp": {}}
    lim = {"market_loss": 500.0, "subject_loss": 1500.0, "fund_subject_loss": 30000.0, "room": 1e5,
           "size_mult": size_mult, "state": "green", "blocked": False}
    ctx = Context(now=snap["ts"], tick=tick, bot="P8-04", pod="P8", cfg=CFG, acct=acct, equity=2500.0, view=view,
                  history=History([]), limits=lim)
    return ctx, view, acct


# ------------------------------------------------------------------------------------------------ gate replication
def ladder_gates(ctx, bot, ser, perp):
    """Gates 1-7 replicated from PerpLadderMaker.on_tick (same operators / thresholds), using the bot's own fair_inputs."""
    p, now = bot.p, ctx.now
    qd = ctx.perp(perp)
    r = {"ser": ser, "g1": bool(qd and qd.get("open"))}
    fv = bot.fair_inputs(ctx, ser, perp)
    r["fv"] = fv
    r["g2"] = fv is not None
    ms = [m for m in ctx.markets if m.series == ser and m.yb is not None and m.ya is not None and m.get("strike") and m.close]
    r["n_ms"] = len(ms)
    r["g3"] = bool(ms)
    ok = [m for m in ms if (m.close - now) > p.stop_min * 60.0]
    r["g4"] = bool(ok)
    c0 = min(m.close for m in ok) if ok else None
    ms_q = [m for m in ok if m.close == c0] if ok else []
    r["h0"] = ((c0 - now) / 3600.0) if c0 is not None else None
    r["g5"] = bool(ms_q) and (ms_q[0].close - now) <= p.max_hours * 3600.0
    r["bucket"] = bucket(r["h0"])
    r["n_q"] = len(ms_q)
    r["ms_q"] = ms_q
    fairs = {}
    if fv is not None:
        S, vol = fv
        for m in ms:
            t_m = max(m.close - now, 0.0) / (365.0 * 86400.0)
            f = strike_prob(m, lambda K, t_m=t_m: prob_above(S, K, t_m, vol))
            if f is not None:
                fairs[m.id] = min(0.995, max(0.005, f))
    r["fairs"] = fairs
    band = [m for m in ms_q if m.id in fairs and p.p_lo <= fairs[m.id] <= p.p_hi]
    gap_ok = [m for m in band if abs(fairs[m.id] - (m.yb + m.ya) / 2.0) <= p.max_gap]
    r["band"], r["gap_ok"] = band, gap_ok
    cand = [m for m in ms_q if m.id in fairs and p.p_lo <= fairs[m.id] <= p.p_hi
            and abs(fairs[m.id] - (m.yb + m.ya) / 2.0) <= p.max_gap]
    cand.sort(key=lambda m: abs(fairs[m.id] - 0.5))
    r["cand"] = cand[: int(p.rungs)]
    r["alive"] = r["g1"] and r["g2"] and r["g3"] and r["g4"] and r["g5"]
    return r


def pair_quotes(ctx, bot, g, br):
    """Per (rung, side) of the top-`rungs` rungs: the quote the bot's order code computes (fresh memory: no inventory,
    adv=0, no flow), with the same operators as on_tick, and the verdict of its px floor `px < max(tk, bid - 2 tk)`."""
    p, now = bot.p, ctx.now
    out = []
    if not g["alive"]:
        return out
    a_margin = p.adv_base + min(p.adv_cap, max(0.0, 0.0))
    for m in g["cand"]:
        f = g["fairs"][m.id]
        tk = float(m.tick or 0.01)
        for side in ("Y", "N"):
            fs = f if side == "Y" else 1.0 - f
            bid_m = m.yb if side == "Y" else m.nb
            ask_m = m.ya if side == "Y" else m.na
            z = norm_ppf(min(0.995, max(0.005, fs)))
            tl_s = max(m.close - now, 900.0)
            stale = min(0.3, math.exp(-0.5 * z * z) / 2.5066 * math.sqrt(1800.0 / tl_s))
            edge = max(p.inside, ctx.cost_per(m.id, fs, True) - fs + a_margin + p.model_margin) + p.stale_k * stale
            px = fs - edge
            px = min(px, ask_m - tk)
            px = int(px / tk + 1e-9) * tk
            px = round(px, 4)
            dropped = px < max(tk, (bid_m or 0.0) - 2 * tk) or px >= 0.99
            k = round((px - bid_m) / tk)                      # ticks relative to the best bid of this side
            spread_t = round((ask_m - bid_m) / tk)
            if px >= ask_m - 1e-9:
                cls = "cross"
            elif k > 0:
                cls = "inside"
            elif k == 0:
                cls = "at_bid"
            else:
                cls = "below_%d" % min(-k, 9) if -k <= 2 else "below_3+"
            ahead = br._queue_ahead(m, side, "buy", px) if not dropped else None
            out.append({"id": m.id, "side": side, "fs": fs, "px": px, "bid": bid_m, "ask": ask_m, "tk": tk, "k": k, "cls": cls,
                        "stale": stale, "edge": edge, "dropped": dropped, "spread_t": spread_t, "half": (ask_m - bid_m) / 2.0,
                        "gap": fs - px, "vol24": m.vol24, "ahead": ahead, "depth": bool(m.get("lv")),
                        "fp_floor": bool(dropped and k == -2 and px >= tk and px < 0.99),
                        "qty": int(max(1.0, p.notional * 1.0 / max(px, 0.05))), "tok": m.token(side), "close_h": (m.close - now) / 3600.0})
    return out


def print_hit(px, side, bside, prints):
    """prints that would consume a resting buy of token `bside` at `px` (engine.broker.Broker._hits)."""
    n = 0.0
    for pr in prints:
        h, _ = Broker._hits({"limit": px, "side": "buy"}, bside, pr)
        if h:
            n += pr["n"]
    return n


# ------------------------------------------------------------------------------------------------ run A (stateless)
def run_stateless(frames, eps, tape, bars, candles, cmode, full=True):
    bots = {v: PerpLadderMaker(pr) for v, pr in VARIANTS.items()}
    recs, mism = [], []
    for i, snap in enumerate(frames):
        hist = make_hist(tape, bars, candles, snap, cmode)
        ep = eps.get(snap["ts"])
        real = {}
        for v, bot in bots.items():                                    # the bot's own orders on a fresh Context
            c2, view2, _ = make_ctx(snap, hist, i + 1, ep=ep)
            bot.on_tick(c2)
            real[v] = sorted((o["inst"], o["qty"], o["limit"]) for o in c2.orders if o["side"] == "buy")
            if any(o["side"] != "buy" for o in c2.orders):
                mism.append((i, v, "non-buy order emitted"))
        ctx, view, _ = make_ctx(snap, hist, i + 1, ep=ep)
        br = Broker(CFG, snap["ts"], i + 1, view["by_id"], view["trades"], None, perps=view["perps"])
        for ser, perp in SERIES.items():
            g = ladder_gates(ctx, bots["base"], ser, perp)
            g["i"], g["ts"] = i, snap["ts"]
            g["pairs"] = {}
            for v, bot in bots.items():
                g["pairs"][v] = pair_quotes(ctx, bot, g, br)
            # prints / coverage on this ladder's rungs (ctx.trades is what the bot sees)
            rungs_all = [m for m in ctx.markets if m.series == ser]
            g["cov_all"] = sum(1 for m in rungs_all if (ep is not None and m.id[2:] in ep["books"]))
            g["prn_all"] = sum(1 for m in rungs_all if ctx.trades(m.id))
            g["n_all"] = len(rungs_all)
            g["cov_cand"] = sum(1 for m in g["cand"] if (ep is not None and m.id[2:] in ep["books"]))
            g["prn_cand"] = sum(1 for m in g["cand"] if ctx.trades(m.id))
            g["prn_cand_n"] = sum(len(ctx.trades(m.id)) for m in g["cand"])
            g["prn_cand_ctr"] = sum(pr["n"] for m in g["cand"] for pr in ctx.trades(m.id))
            for v in bots:                                              # same-window prints at/through each quote
                for pq in g["pairs"][v]:
                    if not pq["dropped"]:
                        pq["touch"] = print_hit(pq["px"], pq["side"], pq["side"], ctx.trades(pq["id"]))
            # slim: drop heavy objects
            g["ms_q"] = [(m.id, (m.yb + m.ya) / 2.0, g["fairs"].get(m.id)) for m in g["ms_q"]]
            g["band"] = len(g["band"])
            g["gap_ok"] = len(g["gap_ok"])
            g["cand_n"] = len(g["cand"])
            del g["cand"]
            g["fairs"] = None
            recs.append(g)
        emitted = {v: sorted((pq["tok"], pq["qty"], pq["px"]) for g in recs[-len(SERIES):] for pq in g["pairs"][v] if not pq["dropped"])
                   for v in bots}
        for v in bots:
            if emitted[v] != real[v]:
                mism.append((i, v, "replicated %d orders vs bot %d" % (len(emitted[v]), len(real[v]))))
    return recs, mism


# ------------------------------------------------------------------------------------------------ reporting for run A
def fate(g, v):
    if not g["g1"]:
        return "g1 perp closed/absent"
    if not g["g2"]:
        return "g2 no (S, vol)"
    if not g["g3"]:
        return "g3 no rung w/ yb,ya,close"
    if not g["g4"]:
        return "g4 no close >45min away"
    if not g["g5"]:
        return "g5 nearest close >30h"
    if g["band"] == 0:
        return "g6 no rung fair in [.12,.88]"
    if g["gap_ok"] == 0:
        return "g7 every in-band rung |fair-mid|>.12"
    em = [pq for pq in g["pairs"][v] if not pq["dropped"]]
    if not em:
        return "g8 all pairs below bid-2tk (px floor)"
    return "SURVIVES: >=1 order emitted"


FATES = ["g1 perp closed/absent", "g2 no (S, vol)", "g3 no rung w/ yb,ya,close", "g4 no close >45min away", "g5 nearest close >30h",
         "g6 no rung fair in [.12,.88]", "g7 every in-band rung |fair-mid|>.12", "g8 all pairs below bid-2tk (px floor)",
         "SURVIVES: >=1 order emitted"]


def report_funnel(recs, title):
    print("\n" + "=" * 118)
    print(title)
    print("=" * 118)
    keys = [(s, b) for s in LADDERS for b in BNAMES + ["ALL"]]
    agg = {k: collections.Counter() for k in keys}
    for g in recs:
        for key in ((g["ser"], g["bucket"]), (g["ser"], "ALL")):
            a = agg[key]
            a["ticks"] += 1
            a["g1"] += g["g1"]
            a["g12"] += g["g1"] and g["g2"]
            a["g123"] += g["g1"] and g["g2"] and g["g3"]
            a["g1234"] += g["g1"] and g["g2"] and g["g3"] and g["g4"]
            a["g5"] += g["alive"]
            a["s1"] += g["g1"]
            a["s2"] += g["g2"]
            a["s3"] += g["g3"]
            a["s4"] += g["g4"]
            a["s5"] += g["g5"]
            if g["alive"]:
                a["r5"] += g["n_q"]
                a["r6"] += g["band"]
                a["r7"] += g["gap_ok"]
                a["f6"] += g["band"] > 0
                a["f7"] += g["gap_ok"] > 0
                a["capcut"] += max(0, g["gap_ok"] - int(P["rungs"]))
                a["pairs"] += 2 * g["cand_n"]
            for v in VARIANTS:
                a["fate_" + v + "_" + fate(g, v)] += 1
    print("TABLE 1  ladder-ticks (frames x ladder) surviving each gate CUMULATIVELY (a tick must pass every earlier gate).")
    print("         Bucket = hours to the nearest close that is >45 min away (the group the bot would quote); 'no c0' = no such close.")
    print("         Gates 1-5 are per ladder-tick; g5 survivors are the ticks that reach the rung loop (the bot's `quotable`).")
    print("%-8s %-7s %6s %8s %8s %8s %8s %8s" % ("ladder", "bucket", "ticks", "g1 open", "g2 S,vol", "g3 rungs", "g4 >45m", "g5 <=30h"))
    for s in LADDERS:
        for b in BNAMES + ["ALL"]:
            a = agg[(s, b)]
            if a["ticks"]:
                print("%-8s %-7s %6d %8d %8d %8d %8d %8d" % (s, b, a["ticks"], a["g1"], a["g12"], a["g123"], a["g1234"], a["g5"]))
    tot = collections.Counter()
    for s in LADDERS:
        tot.update(agg[(s, "ALL")])
    print("%-8s %-7s %6d %8d %8d %8d %8d %8d" % ("BOTH", "ALL", tot["ticks"], tot["g1"], tot["g12"], tot["g123"], tot["g1234"], tot["g5"]))
    print("\n  stand-alone pass counts (each gate alone, ignoring the others; g2 includes the perp-open test inside fair_inputs):")
    for s in LADDERS:
        a = agg[(s, "ALL")]
        print("  %-8s ticks %d: g1 %d, g2 %d, g3 %d, g4 %d, g5 %d" % (s, a["ticks"], a["s1"], a["s2"], a["s3"], a["s4"], a["s5"]))

    print("\nTABLE 2  rung level, on the ladder-ticks that passed g1-g5 (rungs = markets of the nearest quotable close):")
    print("%-8s %-7s %6s | %8s %8s %8s | %8s %8s | %8s %9s" % (
        "ladder", "bucket", "ticks", "rungs@g5", "g6 band", "g7 gap", "ticks>=1@g6", "ticks>=1@g7", "cap(4) cut", "pairs->g8"))
    for s in LADDERS:
        for b in BNAMES + ["ALL"]:
            a = agg[(s, b)]
            if a["g5"]:
                print("%-8s %-7s %6d | %8d %8d %8d | %11d %11d | %10d %9d" % (
                    s, b, a["g5"], a["r5"], a["r6"], a["r7"], a["f6"], a["f7"], a["capcut"], a["pairs"]))
    t = collections.Counter()
    for s in LADDERS:
        t.update(agg[(s, "ALL")])
    print("%-8s %-7s %6d | %8d %8d %8d | %11d %11d | %10d %9d" % ("BOTH", "ALL", t["g5"], t["r5"], t["r6"], t["r7"], t["f6"], t["f7"], t["capcut"], t["pairs"]))

    print("\nTABLE 3  final fate of each ladder-tick = the FIRST gate at which it has nothing left (units: ladder-ticks). g8 depends on the edge variant.")
    for v in VARIANTS:
        print("  variant %-8s (params override %s)" % (v, VARIANTS[v] or "none: the bot as written"))
        print("    %-42s %8s %8s %8s" % ("fate", LADDERS[0], LADDERS[1], "BOTH"))
        for ft in FATES:
            c = [agg[(s, "ALL")]["fate_%s_%s" % (v, ft)] for s in LADDERS]
            print("    %-42s %8d %8d %8d" % (ft, c[0], c[1], sum(c)))


def report_pairs(recs, title, vname):
    print("\n" + "=" * 118)
    print(title)
    print("=" * 118)
    CL = ["below_3+", "below_2", "below_1", "at_bid", "inside", "cross"]
    rows = collections.defaultdict(collections.Counter)
    for g in recs:
        for pq in g["pairs"][vname]:
            for key in ((g["ser"], g["bucket"]), (g["ser"], "ALL"), ("BOTH", "ALL")):
                a = rows[key]
                a["pairs"] += 1
                a["dropped"] += pq["dropped"]
                a["fp_floor"] += pq["fp_floor"]
                if not pq["dropped"]:
                    a["emitted"] += 1
                    a[pq["cls"]] += 1
                    a["vol24>0"] += bool(pq["vol24"] and pq["vol24"] > 0)
                    a["depth"] += pq["depth"]
                else:
                    a["drop_" + pq["cls"]] += 1
    print("variant %s: (rung, side) pairs of the top-4 rungs that reach the order code; 'dropped' = px < max(tick, best_bid - 2 ticks) (bot cancels / skips);" % vname)
    print("emitted = a post-only bid is sent; its price vs THAT side's best bid / best ask: below_N = N ticks under the best bid (behind the queue),")
    print("at_bid = joins the best bid's queue, inside = strictly between best bid and best ask (first in line), cross = at/through the ask (rejected by the Broker).")
    print("%-8s %-7s %6s %7s %8s | %8s %8s %8s %8s %8s %6s | %7s" % (
        "ladder", "bucket", "pairs", "dropped", "emitted", "below_3+", "below_2", "below_1", "at_bid", "inside", "cross", "vol24>0"))
    for s in LADDERS + ["BOTH"]:
        for b in BNAMES + ["ALL"]:
            a = rows.get((s, b))
            if a and a["pairs"]:
                print("%-8s %-7s %6d %7d %8d | %8d %8d %8d %8d %8d %6d | %7d" % (
                    s, b, a["pairs"], a["dropped"], a["emitted"], a["below_3+"], a["below_2"], a["below_1"], a["at_bid"], a["inside"],
                    a["cross"], a["vol24>0"]))
    a = rows[("BOTH", "ALL")]
    em = a["emitted"]
    print("  emitted quotes AT or BELOW the best bid (behind the queue): %d (%.1f%%); inside the spread: %d (%.1f%%); would cross: %d" % (
        em - a["inside"] - a["cross"], 100.0 * (em - a["inside"] - a["cross"]) / max(1, em), a["inside"], 100.0 * a["inside"] / max(1, em), a["cross"]))
    print("  dropped pairs by where their price would have been: " + ", ".join("%s %d" % (c, a["drop_" + c]) for c in CL))
    print("  dropped by a floating-point artefact (px exactly 2 ticks under the bid but `px < bid - 2*tk` is True in float): %d" % a["fp_floor"])
    em_l = [pq for g in recs for pq in g["pairs"][vname] if not pq["dropped"]]
    all_l = [pq for g in recs for pq in g["pairs"][vname]]
    print("  distribution over ALL pairs of (quote price - best bid) in ticks [the bot floor is -2]:",
          dict(sorted(collections.Counter(max(-8, min(8, pq["k"])) for pq in all_l).items())))
    print("  spread in ticks of the emitted quotes' books:", dict(sorted(collections.Counter(pq["spread_t"] for pq in em_l).items())))
    print("  fair_side - quote_price, emitted quotes : " + qs([pq["gap"] for pq in em_l]))
    print("  half-spread of the emitted quotes' books: " + qs([pq["half"] for pq in em_l]))
    print("  half-spread of ALL top-4 pairs' books   : " + qs([pq["half"] for pq in all_l]))
    print("  required edge (fair_side - px before rounding: 0.03 + 0.8*stale + margins) of ALL pairs: " + qs([pq["edge"] for pq in all_l]))
    print("  (fair_side - best_bid) of ALL pairs      : " + qs([pq["fs"] - pq["bid"] for pq in all_l]))
    print("  displayed size ahead of the emitted quote (Broker._queue_ahead): " + qs([pq["ahead"] for pq in em_l if pq["ahead"] is not None], 1))
    print("  queue ahead where the quote joins/sits behind the best bid: %d quotes; of which book depth is recorded: %d" % (
        sum(1 for pq in em_l if pq["k"] <= 0), sum(1 for pq in em_l if pq["k"] <= 0 and pq["depth"])))
    u = {(pq["id"], pq["side"]) for pq in em_l}
    uv = {pq["id"] for pq in em_l if pq["vol24"] and pq["vol24"] > 0}
    ur = {pq["id"] for pq in em_l}
    print("  emitted quotes with recorded vol24 > 0: %d of %d (%.1f%%); distinct rungs quoted %d, with vol24>0 at some frame %d" % (
        a["vol24>0"], em, 100.0 * a["vol24>0"] / max(1, em), len(ur), len(uv)))
    print("  emitted quotes where a same-window print would have touched the price (print on the hitting side at <= px): %d of %d" % (
        sum(1 for pq in em_l if pq.get("touch", 0) > 0), em))
    return rows


# ------------------------------------------------------------------------------------------------ run S (stateful)
def run_stateful(frames, eps, tape, bars, candles, cmode, params, label):
    bot = PerpLadderMaker(params)
    acct = {"mem": {}, "orders": [], "pos": {}, "cash": 2500.0, "rej": 0, "n_fills": 0, "subj": {}, "watch": [], "bot": "P8-04",
            "pod": "P8", "real": 0.0, "fees": 0.0, "n_closed": 0, "n_wins": 0, "perp": {}}
    st = collections.Counter()
    rej = collections.Counter()
    fills = []
    for i, snap in enumerate(frames):
        hist = make_hist(tape, bars, candles, snap, cmode)
        ep = eps.get(snap["ts"])
        ctx, view, _ = make_ctx(snap, hist, i + 1, acct=acct, ep=ep)
        br = Broker(CFG, snap["ts"], i + 1, view["by_id"], view["trades"], None, perps=view["perps"])
        for o in acct["orders"]:                                        # prints that reach a resting order, before the engine settles them
            if o["side"] != "buy" or o["inst"][-1] not in "YN":
                continue
            mid, bside = o["inst"][:-2], o["inst"][-1]
            for pr in view["trades"].get(mid, []):
                if pr["ts"] > o["ts"]:
                    h, at = Broker._hits(o, bside, pr)
                    if h:
                        st["hit_prints"] += 1
                        st["hit_at_level" if at else "hit_through"] += 1
                        st["hit_contracts_x50%"] += 0.5 * pr["n"]
        n0 = acct["n_fills"]
        nf = len(br.fills)
        br.process_resting(acct)
        st["fills"] += acct["n_fills"] - n0
        for f in br.fills[nf:]:
            fills.append((i, f["inst"], f["qty"], f["px"]))
        bot.on_tick(ctx)
        orders = ctx.orders[: CFG["tick"]["max_orders_per_tick"]]
        st["orders_emitted"] += len(orders)
        for o in orders:
            r0, lr0 = acct["rej"], acct.get("last_reject")
            n_o = len(acct["orders"])
            br.execute(acct, o)
            if acct["rej"] > r0:
                rej[(acct.get("last_reject") or "")[:60]] += 1
            elif len(acct["orders"]) > n_o:
                st["rested"] += 1
        acct["watch"] = ctx._watch
        st["frames_with_resting"] += bool(acct["orders"])
        st["max_resting"] = max(st["max_resting"], len(acct["orders"]))
        st["resting_order_frames"] += len(acct["orders"])
    print("  %-30s emitted %4d  rested %4d  rejected %d %s  resting-order-frames %d (max %d, frames with >=1: %d)  "
          "FILLS %d  prints reaching a resting order: %d (at level %d, through %d, 50%% contracts %.1f)" % (
              label, st["orders_emitted"], st["rested"], sum(rej.values()), dict(rej), st["resting_order_frames"], st["max_resting"],
              st["frames_with_resting"], st["fills"], st["hit_prints"], st["hit_at_level"], st["hit_through"], st["hit_contracts_x50%"]))
    if fills:
        print("    fills (frame time, token, qty, px)%s: %s" % (" first 8 of %d" % len(fills) if len(fills) > 8 else "",
                                                               [(iso(frames[i]["ts"]), t[2:], qq, px) for i, t, qq, px in fills[:8]]))
    return st


# ------------------------------------------------------------------------------------------------ main
def main():
    frames = load_frames()
    eps = load_episodes()
    tape = json.load(open(DATA / "meta" / "perp_tape.json"))
    bars = json.load(open(DATA / "meta" / "perp_bars.json"))
    candles = json.load(open(DATA / "cache" / "perp_candles.json"))
    print("P8-04 FUNNEL  strategies/p8_flow/p8_perp_ladder_maker_m1.py  class PerpLadderMaker  (paper money; read-only replay)")
    print("frames in data/snaps: %d  %s .. %s ; episode steps with the same ts: %d ; frames with a step: %d" % (
        len(frames), iso(frames[0]["ts"]), iso(frames[-1]["ts"]), len(eps), sum(1 for f in frames if f["ts"] in eps)))
    print("perp_tape rows/perp %d (%s..%s, 24 h only); perp_bars rows %d (%s..%s); candle file fetched %s, rows/perp %d (%s..%s, end_period_ts)" % (
        len(tape["KXGOLDPERP"]), iso(tape["KXGOLDPERP"][0][0]), iso(tape["KXGOLDPERP"][-1][0]), len(bars["KXGOLDPERP"]),
        iso(bars["KXGOLDPERP"][0][0]), iso(bars["KXGOLDPERP"][-1][0]), iso(candles["ts"]), len(candles["candles"]["KXGOLDPERP"]),
        iso(candles["candles"]["KXGOLDPERP"][0][0]), iso(candles["candles"]["KXGOLDPERP"][-1][0])))
    print("bot params: " + ", ".join("%s=%s" % (k, P[k]) for k in ("inside", "adv_base", "stale_k", "model_margin", "rungs", "p_lo", "p_hi", "max_gap",
                                                                    "stop_min", "max_hours", "ttl", "refresh", "max_eta", "vol_w", "vol_floor", "vol_prior")))
    print("variants: base = bot as written; floor = PARAMS stale_k=0, adv_base=0, model_margin=0 (edge = inside 0.03); floor015 = floor with inside=0.015 (the bot's own BANDS lower edge).")

    # facts about the seat (read-only)
    try:
        ov = json.load(open(ROOT / "pods" / "P8" / "overrides.json")).get("P8-04") or {}
        ac = json.load(open(DATA / "accounts" / "P8-04.json"))
        print("seat facts: pods/P8/overrides.json P8-04 pause=%s; data/accounts/P8-04.json paused=%s n_fills=%s rej=%s resting=%d status=%s watch=%s" % (
            ov.get("pause"), ac.get("paused"), ac.get("n_fills"), ac.get("rej"), len(ac.get("orders") or []), ac.get("status"), ac.get("watch")))
        print("   pause reason (override 'why', first 160 chars): " + str(ov.get("why"))[:160])
    except (OSError, ValueError) as e:
        print("seat facts unavailable:", e)

    # data checks
    fees = collections.Counter()
    ticks = collections.Counter()
    nobook = 0
    for fr in frames:
        for m in fr["markets"]:
            if m["series"] in SERIES:
                fees[(m["series"], tuple(m.get("fee") or []))] += 1
                ticks[(m["series"], m.get("tick"))] += 1
    print("fee fields on the two ladders (series, fee) -> market-frames:", dict(fees), "(fee[2]==0: no maker fee, so cost_per(maker)-fair = 0)")
    print("tick on the two ladders:", dict(ticks))
    print("frames carrying 'trades' in data/snaps: %d; markets carrying 'lv' depth in data/snaps: %d  (snaps record neither: scripts/backtest.py replays with no prints; "
          "prints/depth exist only in data/episodes)" % (sum(1 for f in frames if f.get("trades")), sum(1 for f in frames for m in f["markets"] if m.get("lv"))))

    # ---------------------------------------------------------------- run A
    recs, mism = run_stateless(frames, eps, tape, bars, candles, "sliced")
    print("\ncross-check: replicated order set == the bot's own on_tick orders on every frame, for base/floor/floor015: mismatches %d %s" % (
        len(mism), mism[:4]))
    report_funnel(recs, "RUN A  stateless funnel, hourly vol from candles(end_period_ts<=ts) + completed bars + current bar  [headline]")
    rows_b = report_pairs(recs, "RUN A  gate 8 detail, variant base (the bot as written)", "base")
    rows_f = report_pairs(recs, "RUN A'  gate 8 detail, variant floor (stale_k=0, adv_base=0, model_margin=0 -> edge = 0.03 only)", "floor")
    report_pairs(recs, "RUN A''  gate 8 detail, variant floor015 (floor with inside=0.015)", "floor015")
    b, f = rows_b[("BOTH", "ALL")], rows_f[("BOTH", "ALL")]
    print("\nEDGE-TO-FLOOR EFFECT: quotes emitted base %d -> floor %d (+%d); inside the spread base %d -> floor %d (+%d); at best bid base %d -> floor %d; "
          "below the bid (but within 2 ticks) base %d -> floor %d" % (
              b["emitted"], f["emitted"], f["emitted"] - b["emitted"], b["inside"], f["inside"], f["inside"] - b["inside"], b["at_bid"], f["at_bid"],
              b["below_1"] + b["below_2"], f["below_1"] + f["below_2"]))
    for s in LADDERS:
        bb, ff = rows_b[(s, "ALL")], rows_f[(s, "ALL")]
        print("   %-7s emitted %d -> %d, inside %d -> %d" % (s, bb["emitted"], ff["emitted"], bb["inside"], ff["inside"]))

    # model fair vs the book
    print("\nMODEL FAIR vs BOOK MID (rungs of the quotable group on ladder-ticks passing g1-g5; fair - mid, in dollars):")
    for s in LADDERS:
        d, dab, vols = [], [], []
        for g in recs:
            if g["ser"] == s and g["alive"]:
                vols.append(g["fv"][1])
                for _id, mid, fr in g["ms_q"]:
                    if fr is not None and P["p_lo"] <= fr <= P["p_hi"]:
                        d.append(fr - mid)
                        dab.append(abs(fr - mid))
        print("  %-7s in-band rungs %d: fair-mid %s ; share |.|<=0.12: %.1f%% ; vol used %s" % (
            s, len(d), qs(d), 100.0 * sum(1 for x in dab if x <= P["max_gap"]) / max(1, len(dab)), qs(vols, 3)))

    # prints
    print("\nPRINTS (ctx.trades) for these rungs, from data/episodes (the recorder's own; none exist in data/snaps):")
    tot = collections.Counter()
    for g in recs:
        t = tot
        t["rungs_all"] += g["n_all"]
        t["cov_all"] += g["cov_all"]
        t["prn_all"] += g["prn_all"]
        t["cov_cand"] += g["cov_cand"]
        t["prn_cand"] += g["prn_cand"]
        t["cand"] += g["cand_n"]
        t["prn_cand_n"] += g["prn_cand_n"]
        t["prn_cand_ctr"] += g["prn_cand_ctr"]
    print("  all KXGOLDD+KXWTI rung-frames: %d ; recorded by the episode step (book present): %d ; with >=1 print: %d" % (
        tot["rungs_all"], tot["cov_all"], tot["prn_all"]))
    print("  rungs the bot would quote (top-4 per ladder-tick, g1-g8 path before the px floor): rung-frames %d ; recorded %d ; with >=1 print in the "
          "30-min window: %d (%d prints, %.0f contracts)" % (tot["cand"], tot["cov_cand"], tot["prn_cand"], tot["prn_cand_n"], tot["prn_cand_ctr"]))
    pv = collections.Counter()
    for g in recs:
        for pq in g["pairs"]["base"]:
            if not pq["dropped"]:
                pv["q"] += 1
    print("  by ladder (rung-frames with a print / rung-frames): " + "; ".join(
        "%s all-rungs %d/%d, cand %d/%d" % (s, sum(g["prn_all"] for g in recs if g["ser"] == s), sum(g["n_all"] for g in recs if g["ser"] == s),
                                           sum(g["prn_cand"] for g in recs if g["ser"] == s), sum(g["cand_n"] for g in recs if g["ser"] == s)) for s in LADDERS))

    # ---------------------------------------------------------------- sensitivity to the vol input
    print("\nSENSITIVITY of run A to the hourly-vol source (counts BOTH ladders): quotable ticks(g5) | rungs g6 | rungs g7 | pairs->g8 | emitted base | emitted floor | inside base | inside floor")
    for cm in ("sliced", "daily", "none"):
        rr, mm = (recs, mism) if cm == "sliced" else run_stateless(frames, eps, tape, bars, candles, cm)
        g5 = sum(1 for g in rr if g["alive"])
        r6 = sum(g["band"] for g in rr if g["alive"])
        r7 = sum(g["gap_ok"] for g in rr if g["alive"])
        pr = sum(2 * g["cand_n"] for g in rr if g["alive"])
        eb = sum(1 for g in rr for pq in g["pairs"]["base"] if not pq["dropped"])
        ef = sum(1 for g in rr for pq in g["pairs"]["floor"] if not pq["dropped"])
        ib = sum(1 for g in rr for pq in g["pairs"]["base"] if not pq["dropped"] and pq["cls"] == "inside")
        iff = sum(1 for g in rr for pq in g["pairs"]["floor"] if not pq["dropped"] and pq["cls"] == "inside")
        vv = [g["fv"][1] for g in rr if g["fv"]]
        print("  vol source %-7s: %4d | %5d | %5d | %5d | %5d | %5d | %4d | %4d   (vol median %.3f; replicate-vs-bot mismatches %d)" % (
            cm, g5, r6, r7, pr, eb, ef, ib, iff, q(vv, .5), len(mm)))

    # ---------------------------------------------------------------- the live window
    seat = [b for b in json.load(open(ROOT / "fund" / "roster.json"))["bots"] if b["id"] == "P8-04"][0]["seated"]
    win = [fr for fr in frames if seat - 1800 <= fr["ts"] <= seat + 7200]
    print("\nSEAT WINDOW: P8-04 seated %s (fund/roster.json); frames from 30 min before to 2 h after, replayed with fresh memory (bot as written):" % iso(seat))
    wr, _ = run_stateless(win, eps, tape, bars, candles, "sliced")
    for g in wr:
        pb = g["pairs"]["base"]
        print("  %s %-8s perp_open=%s h_to_close=%s rungs@g5=%d band=%d gap_ok=%d top4=%d pairs=%d emitted=%d  px-bid(ticks) of the pairs: %s" % (
            iso(g["ts"]), g["ser"], g["g1"], ("%.1f" % g["h0"]) if g["h0"] is not None else "-", g["n_q"] if g["alive"] else 0, g["band"], g["gap_ok"],
            g["cand_n"], len(pb), sum(1 for pq in pb if not pq["dropped"]), [pq["k"] for pq in pb]))

    # ---------------------------------------------------------------- run S
    print("\nRUN S  stateful replay through the engine's Broker (persistent memory, resting orders, ttl 4 ticks, queue = displayed size at the price,")
    print("       prints at the price consume the queue at 50%, prints through the price fill at 50%; recorded prints/depth from data/episodes; NO risk gate, cash $2,500):")
    for v in ("base", "floor", "floor015"):
        run_stateful(frames, eps, tape, bars, candles, "sliced", VARIANTS[v], "variant " + v)
    fr_seat = [fr for fr in frames if fr["ts"] >= seat]
    print("  (same, restricted to the %d frames from the seating time on, fresh memory at the seat)" % len(fr_seat))
    for v in ("base", "floor"):
        run_stateful(fr_seat, eps, tape, bars, candles, "sliced", VARIANTS[v], "variant %s from seating" % v)
    print("  (same, but prints withheld, as scripts/backtest.py replays them)")
    eps_np = {ts: {"books": e["books"], "trades": {}} for ts, e in eps.items()}
    run_stateful(frames, eps_np, tape, bars, candles, "sliced", {}, "variant base, no prints")

    # ---------------------------------------------------------------- run E
    print("\nRUN E  engine path: scripts/backtest.py snaps path (ledger_snaps -> engine.runner.run_tick in a temp sandbox, perp tape/bars rebuilt from the replayed frames only)")
    try:
        import backtest as BT
        from engine.runner import run_tick
        snaps = BT.ledger_snaps(DATA, 14)
        tmp = BT._sandbox("strategies.p8_flow.p8_perp_ladder_maker_m1", "P8", None, 10000.0)
        try:
            errs, rest_frames, mx, last = [], 0, 0, None
            for snap in snaps:
                s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
                errs.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
                a = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
                n = len(a.get("orders") or [])
                rest_frames += n > 0
                mx = max(mx, n)
                last = a
            print("  replayed %d frames; errors %s; frames with >=1 resting order %d (max %d); n_fills %s; rejects %s last_reject %s" % (
                len(snaps), errs[:2], rest_frames, mx, last.get("n_fills"), last.get("rej"), last.get("last_reject")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    except Exception as e:                                               # report, do not hide
        print("  engine-path run failed:", type(e).__name__, e)


if __name__ == "__main__":
    main()
