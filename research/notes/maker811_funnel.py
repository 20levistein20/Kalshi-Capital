#!/usr/bin/env python3
"""MAKER-811 funnel: does strategies/p8_flow/p8_fastclock_flat_maker.py post quotes when run through the engine's own
Context on the recorded live frames?  READ-ONLY: reads data/snaps, data/meta/perp_tape.json, perp_bars.json and the
bot file; writes nothing (stdout only).  Run from the repo root:  python3 -I research/notes/maker811_funnel.py

Three runs over every recorded 30-minute frame in data/snaps:
  A  real_tape    Context built like engine/runner.py builds it (build_view + PerpHistory), with the tape and the bars
                  the engine holds sliced to rows with ts <= the frame's ts (no look-ahead).
  B  forced_flat  same Context, but bot.perp_state is replaced by an instance override returning "flat" for every perp
                  (the bot file is not touched): shows whether everything DOWNSTREAM of the perp gate emits orders.
  C  engine_path  scripts/backtest.py's own snaps path (ledger_snaps -> engine.runner.run_tick in a temp sandbox): the
                  tape the engine builds in a replay is only the replayed frames' own perp rows (one per frame).
Also: unit checks (ctx.now vs tape ts), m.tick, resting-order fields, next-day ladder inventory.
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
from engine.sdk import Context, History                            # noqa: E402
from strategies.p8_flow.p8_fastclock_flat_maker import FastClockFlatMaker   # noqa: E402

DATA = ROOT / "data"
CFG = json.load(open(ROOT / "config" / "fund.json"))
SERIES = FastClockFlatMaker.PARAMS["series"]
P = FastClockFlatMaker.PARAMS


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def load_frames():
    out = []
    for p in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        try:
            out.append(json.load(gzip.open(p, "rt")))
        except (OSError, ValueError):
            pass
    out.sort(key=lambda s: s["ts"])
    return out


def slice_hist(tape, bars, ts):
    tp = {k: [r for r in v if r[0] <= ts] for k, v in tape.items() if isinstance(v, list)}
    bp = {k: [r for r in v if r[0] <= ts] for k, v in bars.items() if isinstance(v, list)}
    return PerpHistory(tp, bp, None)


def make_ctx(snap, hist, tick, acct=None, limits=None):
    view = build_view(snap, {})
    view["perps"] = {pid: Obj(q) for pid, q in (snap.get("perps") or {}).items()}
    view["perp_hist"] = hist
    view["rules"] = {}
    acct = acct if acct is not None else {"mem": {}, "orders": [], "pos": {}, "cash": 10000.0, "watch": [], "perp": {}}
    lim = limits or {"market_loss": 500.0, "subject_loss": 1500.0, "fund_subject_loss": 30000.0, "room": 1e5,
                     "size_mult": 1.0, "state": "green", "blocked": False}
    ctx = Context(now=snap["ts"], tick=tick, bot="MK811", pod="P8", cfg=CFG, acct=acct, equity=10000.0, view=view,
                  history=History([]), limits=lim)
    return ctx, view, acct


def series_of_tok(ctx, tok):
    m = ctx.get(tok)
    return m.series if m is not None else "?"


def funnel_frame(ctx, bot, state_of):
    """Per-series gate counts, replicated from the bot's own on_tick text (same operators and thresholds)."""
    rows = {}
    for ser, perp in SERIES.items():
        mk = [m for m in ctx.markets if m.series == ser]
        quoted = [m for m in mk if m.yb is not None and m.ya is not None and m.nb is not None and m.close]
        far = [m for m in quoted if (m.close - ctx.now) > float(P["min_hours"]) * 3600.0]
        wide, hist = [], collections.Counter()
        for m in far:
            tk = float(m.tick or 0.01)
            hist[round((m.ya - m.yb) / tk)] += 1
            if round((m.ya - m.yb) / tk) >= int(P["min_spread_ticks"]):
                wide.append(m)
        inmid = [m for m in wide if P["p_lo"] <= (m.yb + m.ya) / 2.0 <= P["p_hi"]]
        ev = collections.defaultdict(list)
        for m in inmid:
            ev[m.event].append(m)
        rungs = sum(min(int(P["rungs"]), len(v)) for v in ev.values())
        st, nrows = state_of[ser]
        rows[ser] = {"mk": len(mk), "quoted": len(quoted), "far": len(far), "wide": len(wide), "mid": len(inmid),
                     "events": len(ev), "rungs_if_gate_open": rungs, "state": st, "tape_rows": nrows,
                     "spread_hist": hist}
    return rows


def perp_state_info(ctx, bot):
    """(state, usable tape rows) per series, with the same filter the bot uses."""
    out = {}
    for ser, perp in SERIES.items():
        n = len([v for _, v in ctx.perp_hist(perp, "mid", res="tape") if v and v > 0])
        out[ser] = (bot.perp_state(ctx, perp), n)
    return out


def run_mode(frames, tape, bars, mode):
    res = []
    for i, snap in enumerate(frames):
        hist = slice_hist(tape, bars, snap["ts"])
        ctx, view, acct = make_ctx(snap, hist, i + 1)
        bot = FastClockFlatMaker()
        if mode == "forced_flat":
            bot.perp_state = lambda c, perp: "flat"
        real_state = {}
        for ser, perp in SERIES.items():                       # real states and tape rows, whatever the mode
            n = len([v for _, v in ctx.perp_hist(perp, "mid", res="tape") if v and v > 0])
            real_state[ser] = (FastClockFlatMaker.perp_state(bot, ctx, perp), n)
        state_used = real_state if mode == "real_tape" else {s: ("flat", real_state[s][1]) for s in SERIES}
        bot.on_tick(ctx)
        orders = [o for o in ctx.orders if o["side"] == "buy"]
        f = funnel_frame(ctx, bot, state_used)
        per_ser_orders = collections.Counter(series_of_tok(ctx, o["inst"]) for o in orders)
        # offer the emitted orders to the real Broker (no risk gate): how many rest?
        br = Broker(CFG, snap["ts"], i + 1, view["by_id"], {}, None, perps=view["perps"])
        acct_b = {"mem": {}, "orders": [], "pos": {}, "cash": 10000.0, "rej": 0, "n_fills": 0, "subj": {}, "watch": []}
        for o in orders[: CFG["tick"]["max_orders_per_tick"]]:
            br.execute(acct_b, o)
        res.append({"i": i, "ts": snap["ts"], "n_markets": len(snap["markets"]), "funnel": f, "orders": len(orders),
                    "per_ser_orders": per_ser_orders, "broker_rest": len(acct_b["orders"]), "broker_rej": acct_b.get("rej", 0),
                    "last_reject": acct_b.get("last_reject"), "real_state": real_state,
                    "first_orders": [(o["inst"], o["qty"], o["limit"]) for o in orders[:4]], "log": ctx._logs[:1]})
    return res


def table(title, res):
    print(f"\n=== {title} ===")
    agg = {s: collections.Counter() for s in SERIES}
    st = {s: collections.Counter() for s in SERIES}
    for r in res:
        for s, d in r["funnel"].items():
            for k in ("mk", "quoted", "far", "wide", "mid", "events", "rungs_if_gate_open"):
                agg[s][k] += d[k]
            st[s][d["state"]] += 1
            if d["state"] in ("flat", "shut"):
                agg[s]["rungs_after_perp_gate"] += d["rungs_if_gate_open"]
                agg[s]["frames_gate_open"] += 1
        for s, n in r["per_ser_orders"].items():
            agg[s]["orders"] += n
    hdr = ("series", "mkts", "quoted+close", "close>12h", "spr>=3t", "mid.05-.95", "perp:shut/flat/moving/unk",
           "frames_gate_open", "rungs_wanted", "orders")
    print("(each count is summed over %d frames; 'mkts' = market-frames)" % len(res))
    print("%-10s %7s %12s %9s %8s %10s %26s %16s %12s %7s" % hdr)
    tot = collections.Counter()
    for s in SERIES:
        a, c = agg[s], st[s]
        print("%-10s %7d %12d %9d %8d %10d %26s %16d %12d %7d" % (
            s, a["mk"], a["quoted"], a["far"], a["wide"], a["mid"],
            "/".join(str(c[k]) for k in ("shut", "flat", "moving", "unknown")), a["frames_gate_open"],
            a["rungs_after_perp_gate"], a["orders"]))
        tot.update(a)
    print("%-10s %7d %12d %9d %8d %10d %26s %16d %12d %7d" % (
        "TOTAL", tot["mk"], tot["quoted"], tot["far"], tot["wide"], tot["mid"],
        "/".join(str(sum(st[s][k] for s in SERIES)) for k in ("shut", "flat", "moving", "unknown")),
        tot["frames_gate_open"], tot["rungs_after_perp_gate"], tot["orders"]))
    n_orders = sum(r["orders"] for r in res)
    first = next((r for r in res if r["orders"] > 0), None)
    print(f"total orders emitted by on_tick: {n_orders}; frames with >=1 order: {sum(1 for r in res if r['orders'])}; "
          f"broker-accepted resting (no risk gate): {sum(r['broker_rest'] for r in res)}; "
          f"broker rejects: {sum(r['broker_rej'] for r in res)}")
    if first:
        print(f"FIRST frame with an order: #{first['i']} ts={first['ts']:.0f} {iso(first['ts'])}  orders={first['orders']} "
              f"by series={dict(first['per_ser_orders'])}  e.g. {first['first_orders'][:2]}")
    else:
        print("FIRST frame with an order: NONE")
    # consistency: the bot's own order count must equal 2 * rungs (minus cap/touch drops)
    mism = [(r["i"], r["orders"], 2 * sum(d["rungs_if_gate_open"] for d in r["funnel"].values() if d["state"] in ("flat", "shut")))
            for r in res if r["orders"] != 2 * sum(d["rungs_if_gate_open"] for d in r["funnel"].values() if d["state"] in ("flat", "shut"))]
    print(f"frames where emitted orders != 2*rungs (replicated gates; diffs = reopen/touch/cap drops): {len(mism)}"
          + (f"  first few (frame, emitted, 2*rungs): {mism[:6]}" if mism else ""))


def main():
    frames = load_frames()
    tape = json.load(open(DATA / "meta" / "perp_tape.json"))
    bars = json.load(open(DATA / "meta" / "perp_bars.json"))
    print(f"frames in data/snaps: {len(frames)}  {iso(frames[0]['ts'])} .. {iso(frames[-1]['ts'])}")
    gold = tape["KXGOLDPERP"]
    print(f"perp_tape.json: {len(gold)} rows per perp, {iso(gold[0][0])} .. {iso(gold[-1][0])} "
          f"({(gold[-1][0]-gold[0][0])/3600:.2f} h);  perp_bars.json: {len(bars['KXGOLDPERP'])} rows, "
          f"{iso(bars['KXGOLDPERP'][0][0])} .. {iso(bars['KXGOLDPERP'][-1][0])}")
    need = int(P["min_tape"])
    t120 = gold[need - 1][0] if len(gold) >= need else None
    print(f"tape row #{need} (first time ctx.perp_hist can return >= {need} rows from this file) is at {iso(t120) if t120 else 'n/a'}")
    in_tape = [s for s in frames if s["ts"] >= gold[0][0]]
    ge120 = [s for s in frames if t120 and s["ts"] >= t120]
    print(f"frames at/after tape start: {len(in_tape)}; frames with >= {need} tape rows available (no look-ahead): {len(ge120)}")

    # ---------------- unit / field checks
    print("\n=== unit and field checks ===")
    s0 = frames[-1]
    print(f"ctx.now (last frame) = {s0['ts']!r} ({type(s0['ts']).__name__}); tape last ts = {gold[-1][0]!r} ({type(gold[-1][0]).__name__}); "
          f"both epoch seconds: {1.5e9 < s0['ts'] < 2.5e9 and 1.5e9 < gold[-1][0] < 2.5e9}; "
          f"last frame - last tape row = {s0['ts'] - gold[-1][0]:.0f}s")
    allts = [r[0] for v in tape.values() if isinstance(v, list) for r in v]
    print(f"every tape ts within epoch-seconds range: {all(1.5e9 < t < 2.5e9 for t in allts)}; "
          f"market 'close' values (six series, last frame) e.g. {[m['close'] for m in s0['markets'] if m['series'] in SERIES][:2]}")
    ticks = collections.Counter()
    miss = collections.Counter()
    for fr in frames:
        for m in fr["markets"]:
            if m["series"] in SERIES:
                ticks[(m["series"], m.get("tick"))] += 1
                for k in ("yb", "ya", "nb", "na"):
                    if m.get(k) is None:
                        miss[(m["series"], k)] += 1
    print("m.tick distribution on the six series (series, tick) -> market-frames:", dict(ticks))
    print("six-series market-frames with a MISSING yb/ya/nb/na:", dict(miss) if miss else "none")
    opn = collections.Counter()
    for fr in frames:
        for pid, q in (fr.get("perps") or {}).items():
            if pid[2:] in SERIES.values():
                opn[(pid[2:], q.get("open"))] += 1
    print("perp 'open' values across frames (perp, open) -> frames:", dict(opn))
    # na == 1 - yb , nb == 1 - ya ?
    bad = sum(1 for fr in frames for m in fr["markets"] if m["series"] in SERIES and None not in (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"))
              and (abs(m["na"] - (1 - m["yb"])) > 1e-6 or abs(m["nb"] - (1 - m["ya"])) > 1e-6))
    print("six-series market-frames where na != 1-yb or nb != 1-ya:", bad)

    # ---------------- runs
    ra = run_mode(frames, tape, bars, "real_tape")
    rb = run_mode(frames, tape, bars, "forced_flat")
    table("A real_tape: bot as written, tape/bars sliced to ts<=frame (what the engine holds)", ra)
    table("B forced_flat: perp_state overridden to 'flat' (counterfactual, downstream plumbing only)", rb)

    print("\n=== perp state and tape rows per frame (A) ===")
    print("%-3s %-12s %-5s %s" % ("#", "frame", "rows", "state per series (G W B S C N) [rows used by bot: min..max across the six perps]"))
    for r in ra:
        sts = " ".join(f"{s[2:5]}:{r['real_state'][s][0][:2]}" for s in SERIES)
        rows = [r["real_state"][s][1] for s in SERIES]
        print("%-3d %-12s %3d..%-3d %s  orders=%d" % (r["i"], iso(r["ts"]), min(rows), max(rows), sts, r["orders"]))

    # frames where the file legitimately holds >=120 rows for every perp (no look-ahead): the only frames where the 'flat/moving' logic runs
    ok = [r for r in ra if all(r["real_state"][s][1] >= need for s in SERIES)]
    print(f"\n=== A restricted to the {len(ok)} frames with >= {need} tape rows for all six perps ===")
    stc = collections.Counter(v[0] for r in ok for v in r["real_state"].values())
    print("state counts (series x frames):", dict(stc), "; orders emitted:", sum(r["orders"] for r in ok),
          "; frames with >=1 order:", sum(1 for r in ok if r["orders"]), "of", len(ok),
          "; first:", (f"#{next(r for r in ok if r['orders'])['i']} {iso(next(r for r in ok if r['orders'])['ts'])}" if any(r['orders'] for r in ok) else "none"))
    table("A restricted to the frames with >= %d tape rows (the only frames where flat/moving is computed)" % need, ok)
    po = collections.Counter()
    for r in ok:
        po.update(r["per_ser_orders"])
    print("orders by series in those frames:", dict(po))
    # why 'unknown'
    print("\n=== why 'unknown' (A) ===")
    why = collections.Counter()
    for r in ra:
        for s, (st, n) in r["real_state"].items():
            if st == "unknown":
                why["perp quote missing" if n == -1 else (f"open perp but {'<' + str(need)} tape rows" if n < need else "other")] += 1
            elif st == "shut":
                why["shut (q.open falsy; decided before the tape is read)"] += 1
    print(dict(why))
    first_ok = next((r for r in ra if all(r["real_state"][s][1] >= need for s in SERIES)), None)
    print("first frame at which all six perps have >= %d tape rows: %s" % (need, (f"#{first_ok['i']} {iso(first_ok['ts'])}") if first_ok else "none"))
    # perp_hist tape returns rows at all in replay? (mode A: yes; engine path: see C)

    # ---------------- flat-quantile diagnostics at the last frame
    print("\n=== 'flat' quantile diagnostics at the last frame in A (thr = 2/3 quantile of |10-min log move| over the sliced tape) ===")
    snap = frames[-1]
    ctx, _, _ = make_ctx(snap, slice_hist(tape, bars, snap["ts"]), 1)
    for ser, perp in SERIES.items():
        h = [v for _, v in ctx.perp_hist(perp, "mid", res="tape") if v and v > 0]
        n = int(P["flat_rows"])
        if len(h) > n + 5:
            mv = sorted(abs(math.log(h[i] / h[i - n])) for i in range(n, len(h)))
            thr = mv[min(len(mv) - 1, int(P["flat_q"] * len(mv)))]
            zero = sum(1 for x in mv if x < 1e-9) / len(mv)
            last = abs(math.log(h[-1] / h[-n - 1]))
            print(f"{ser:10s} {perp:14s} rows={len(h)} open={ctx.perp(perp).get('open')} thr={thr:.3e} last10min={last:.3e} "
                  f"share of exactly-zero 10-min moves={zero:.2f}  state={FastClockFlatMaker().perp_state(ctx, perp)}")

    # ---------------- resting-order fields via the real Broker
    print("\n=== ctx.resting entries (engine.sdk.Context.resting over acct['orders'] written by engine.broker.Broker._rest) ===")
    chain_acct = {"mem": {}, "orders": [], "pos": {}, "cash": 10000.0, "rej": 0, "n_fills": 0, "subj": {}, "watch": []}
    cancels = reposts = kept = 0
    seen_fields = None
    chain = [s for s in frames if s["ts"] >= gold[0][0] + 3600 * 12][:12]       # 12 consecutive frames, orders carried, no expiry
    for i, snap in enumerate(chain):
        hist = slice_hist(tape, bars, snap["ts"])
        ctx, view, _ = make_ctx(snap, hist, i + 1, acct=chain_acct)
        bot = FastClockFlatMaker()
        if ctx.resting and seen_fields is None:
            o = ctx.resting[0]
            seen_fields = {k: o.get(k) for k in ("id", "inst", "side", "limit", "qty", "exp", "ts")}
            seen_fields["attr_access"] = (o.id, o.inst, o.side, o.limit)
        before = list(chain_acct["orders"])
        bot.on_tick(ctx)
        after_ids = {o["id"] for o in chain_acct["orders"]}
        cancels += sum(1 for o in before if o["id"] not in after_ids)
        kept += sum(1 for o in before if o["id"] in after_ids)
        br = Broker(CFG, snap["ts"], i + 1, view["by_id"], {}, None, perps=view["perps"])
        acct_pre = len(chain_acct["orders"])
        for o in ctx.orders[: CFG["tick"]["max_orders_per_tick"]]:
            br.execute(chain_acct, o)
        reposts += len(chain_acct["orders"]) - acct_pre
    print("real tape (bot as written), 12 consecutive frames from 12 h into the tape, orders carried frame to frame, NO expiry:")
    print("  first resting entry seen by a later on_tick:", seen_fields)
    print(f"  orders cancelled by the bot={cancels}, kept at the same price (queue position kept)={kept}, newly resting={reposts}")
    # ttl=1: what does the engine do with such an order at the next slow tick?
    if chain_acct["orders"]:
        o0 = chain_acct["orders"][0]
        tmp_acct = {"orders": [dict(o0)], "pos": {}, "cash": 10000.0}
        same = Broker(CFG, 0, o0["exp"] - 1, {}, {}, None).process_resting(tmp_acct)
        n_same = len(tmp_acct["orders"])
        tmp_acct = {"orders": [dict(o0)], "pos": {}, "cash": 10000.0}
        Broker(CFG, 0, o0["exp"], {}, {}, None).process_resting(tmp_acct)
        print(f"  ttl=1 order: exp={o0['exp']} (= tick_no+1); Broker.process_resting at tick_no=exp-1 keeps it ({n_same} left), "
              f"at tick_no=exp (the next SLOW tick) drops it ({len(tmp_acct['orders'])} left)")
    # max resting
    print(f"  engine caps: max_orders_per_tick={CFG['tick']['max_orders_per_tick']}, max_resting_orders={CFG['execution']['max_resting_orders']}, "
          f"max_watch_per_bot={CFG['execution']['max_watch_per_bot']}; emitted orders per frame (A) max={max(r['orders'] for r in ra)}, "
          f"(B) max={max(r['orders'] for r in rb)}; frames with >25 emitted: A={sum(1 for r in ra if r['orders']>25)} B={sum(1 for r in rb if r['orders']>25)}")

    # ---------------- next-day ladders
    print("\n=== six daily series: ladder inventory by hours-to-close, last frame and over all frames ===")
    snap = frames[-1]
    print(f"last frame {iso(snap['ts'])}:")
    for ser in SERIES:
        ms = [m for m in snap["markets"] if m["series"] == ser]
        b = collections.Counter()
        for m in ms:
            h = (m["close"] - snap["ts"]) / 3600.0
            full = None not in (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"))
            b[("<3h" if h < 3 else "3-12h" if h < 12 else "12-36h" if h < 36 else ">36h", "full" if full else "partial")] += 1
        evs = sorted({(m["event"], round((m["close"] - snap["ts"]) / 3600.0, 1)) for m in ms})
        print(f"  {ser:10s} n={len(ms):2d} {dict(b)} events(event, h_to_close)={evs}")
    far_full = collections.Counter()
    far_any = collections.Counter()
    for fr in frames:
        for m in fr["markets"]:
            if m["series"] in SERIES and (m["close"] - fr["ts"]) > 12 * 3600:
                far_any[m["series"]] += 1
                if None not in (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na")):
                    far_full[m["series"]] += 1
    print("all frames, market-frames >12h to close (any / with yb,ya,nb,na all populated):",
          {s: (far_any[s], far_full[s]) for s in SERIES})
    fr_with = collections.Counter()
    for fr in frames:
        got = {m["series"] for m in fr["markets"] if m["series"] in SERIES and (m["close"] - fr["ts"]) > 12 * 3600
               and None not in (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"))}
        for s in got:
            fr_with[s] += 1
    print("frames (of %d) with >=1 fully-quoted rung >12h to close:" % len(frames), {s: fr_with[s] for s in SERIES})

    # spread histogram (ticks) for far rungs, all frames
    sh = {s: collections.Counter() for s in SERIES}
    for r in ra:
        for s, d in r["funnel"].items():
            sh[s].update(d["spread_hist"])
    print("\nspread (in ticks) of fully-quoted rungs >12h to close, all frames (spread_ticks: market-frames):")
    for s in SERIES:
        print(f"  {s:10s}", dict(sorted(sh[s].items())))

    # ---------------- D: admit's replay path (data/episodes, every=10)
    print("\n=== D admit replay path: engine.replay.episode_snapshots(data/episodes/<day>, every=10) -> Context ===")
    try:
        from engine.replay import episode_snapshots
        for d in sorted((DATA / "episodes").glob("*/steps.jsonl.gz")):
            meta, esn = episode_snapshots(d.parent, every=10)
            n_o, n_unk, n_perps, hist_rows = 0, 0, 0, 0
            for k, sn in enumerate(esn):
                n_perps += len(sn.get("perps") or {})
                ctx, view, _ = make_ctx(sn, PerpHistory({}, {}, None), k + 1)
                bot = FastClockFlatMaker()
                bot.on_tick(ctx)
                n_o += len([o for o in ctx.orders if o["side"] == "buy"])
                n_unk += sum(1 for ser, perp in SERIES.items() if bot.perp_state(ctx, perp) == "unknown")
                hist_rows += len(ctx.perp_hist("KXGOLDPERP", "mid", res="tape"))
            print(f"  {d.parent.name}: steps(every=10)={len(esn)} snapshots carry perps={n_perps} perp_hist rows={hist_rows} "
                  f"'unknown' series-steps={n_unk}/{6*len(esn)} orders={n_o}")
    except Exception as e:
        print("episode path failed:", type(e).__name__, e)

    # ---------------- C: engine path
    print("\n=== C engine_path: scripts/backtest.py snaps path (ledger_snaps -> engine.runner.run_tick in a temp sandbox) ===")
    try:
        import backtest as BT
        from engine.runner import run_tick
        modname = "strategies.p8_flow.p8_fastclock_flat_maker"
        snaps = BT.ledger_snaps(DATA, 14)
        tmp = BT._sandbox(modname, "P8", None, 10000.0)
        notes, errors, rows_seen = [], [], []
        n_orders_acc = 0
        try:
            for snap in snaps:
                s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
                errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
                a = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
                notes.append((snap["ts"], list(a.get("notes") or []), len(a.get("orders") or []), a.get("n_fills", 0), a.get("rej", 0), a.get("last_reject")))
                tp = json.load(open(tmp / "data" / "meta" / "perp_tape.json"))
                rows_seen.append(len(tp.get("KXGOLDPERP", [])))
            print(f"replayed {len(snaps)} frames; errors: {errors[:3]}")
            print(f"sandbox tape rows for KXGOLDPERP after each frame: min={min(rows_seen)} max={max(rows_seen)} (bot needs {need})")
            print(f"resting orders after any frame: max={max(n[2] for n in notes)}; total fills={notes[-1][3]}; rejects={notes[-1][4]} last={notes[-1][5]}")
            c = collections.Counter()
            for ts, nt, _, _, _, _ in notes:
                for x in nt:
                    if x.startswith("perp "):
                        for tok in x.split(" ")[1].split(","):
                            c[tok.split(":")[1]] += 1
            print("bot's own log 'perp xxx:st' state codes over all frames x series:", dict(c), "(sh=shut fl=flat mo=moving un=unknown)")
            print("first 3 log lines:", [n[1] for n in notes[:3]], "... last:", notes[-1][1])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    except Exception as e:                           # report, do not hide
        print("engine-path run failed:", type(e).__name__, e)


if __name__ == "__main__":
    main()
