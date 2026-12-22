#!/usr/bin/env python3
"""P8 FADE seat-time replay: any strategies/p8_flow/ ladder-overreaction-fade bot over every recorded live frame.
Read-only on data/ and strategies/ (runs the real engine in a temp sandbox that is deleted at the end).

  python3 -I research/notes/p8_fade_replay_2026_12_22.py strategies/p8_flow/p8_ladder_overreaction_fade_m3.py \
        [--params '{"jump_min": 0.03}'] [--ub] [--no-record] [--raw-tape] [--alloc 10000] [--checkbots P8-02,P8-03]

What it does (every number printed comes from code run here; nothing is typed in):
  A  the real engine (runner.run_tick, Broker, maker queue, gate, fees) over every frame of data/snaps (what the live loop
     saw), with the recorder's depth (`lv`) and prints overlaid from data/episodes at the same step. Prints stamped after
     their step are dropped (a lower bound) unless --ub keeps them (an upper bound). Unlike scripts/backtest.py (record=False,
     so ctx.hist is empty and every bot falls back to its own last-tick memory) this runs with record=True: the sandbox
     writes its own compact snapshots after each tick, so ctx.hist returns the same prior frames the live bot saw.
     --no-record reproduces the backtest.py plumbing for comparison.
  B  perp history as live (--raw-tape turns off the tape repair and gives scripts/backtest.py's frame-only tape): the hourly candle cache is replaced every frame by the real cache cut at complete hours
     (row start + 1 h <= frame time); the 2-min tape and 30-min bars are the sandbox's own, built from the replayed frames.
  C  a SHADOW FUNNEL: a probe wrapped round the strategy's on_tick (it only reads ctx and the strategy's own methods and
     parameters, after the real on_tick ran, from the pre-tick positions and memory) re-derives the m1/m3 entry chain per
     frame and series and counts every link (listed, in window, spread, not held, previous frame, jump, perp tape, fair,
     excess, band, ask, margin). The chain is the harness's copy of the m1/m3 entry code, so it is reconciled against the
     orders the bot really placed and every mismatch is printed. It also prints the bot's own counters (ctx.memory 'xstat')
     and ctx.log notes per frame.
  D  per frame: orders placed (tag, fair, limit, post-only), what the broker did with each, exits issued.
  E  fills under the engine's broker rules (stated in the output), entry markouts at +1/+2/+3 frames (bid-marked, as the
     engine marks) and the held-side mid change toward the pre-jump level, counts by series and by ladder event.
  F  the eligibility calendar per series and day (a code per frame: why the bot could not trade), first possible fill.
  G  self-check: the recorded live fills of bots P8-02 and P8-03 (data/fills) against what this replay enters.
"""
import collections
import copy
import datetime as dt
import json
import math
import pathlib
import shutil
import statistics
import sys

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B  # noqa: E402
from engine import broker as BR  # noqa: E402
from engine import runner as RUN  # noqa: E402
from engine.recorder import read_episode  # noqa: E402
from engine.sdk import YEAR_S, prob_above, strike_prob  # noqa: E402
from engine.store import read_lines  # noqa: E402

UTC = dt.timezone.utc
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def hhmm(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%M")


def day(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d")


def c(x, nd=2):
    return "n/a" if x is None else f"{x * 100:+.{nd}f}c"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def sname(tok):
    return tok[2:] if tok.startswith("K:") else tok


# ----------------------------------------------------------------------------------------------- frames
def load_frames(ub):
    snaps = B.ledger_snaps(str(ROOT / "data"), 14)
    eps = {}
    for d in sorted((ROOT / "data" / "episodes").glob("*")):
        meta, steps, _ = read_episode(d)
        for s in steps:
            eps[round(s["ts"], 3)] = s
    out, cov = [], {"frames": 0, "with_step": 0, "prints": 0, "prints_dropped": 0}
    for sn in snaps:
        st = eps.get(round(sn["ts"], 3))
        sn = dict(sn)
        sn["markets"] = [dict(m) for m in sn["markets"]]
        trades = {}
        cov["frames"] += 1
        if st:
            cov["with_step"] += 1
            books = st.get("books") or {}
            for m in sn["markets"]:
                b = books.get(m["id"][2:])
                if b and (b.get("yes") or b.get("no")):
                    m["lv"] = {"yes": b.get("yes") or [], "no": b.get("no") or []}
            for p in st.get("trades") or []:
                if ub or p["ts"] <= sn["ts"]:
                    trades.setdefault("K:" + p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
                    cov["prints"] += 1
                else:
                    cov["prints_dropped"] += 1
        sn["trades"] = trades
        out.append(sn)
    return out, cov


# ----------------------------------------------------------------------------------------------- tap
class Tap:
    def __init__(self):
        self.i = None
        self.now = None
        self.exec_log = []          # one row per order the broker was given
        self.rows = {}              # (frame, series) -> shadow row
        self.frame = {}             # frame -> {"notes", "xstat", "xdelta", "fades_new", "errors"}
        self.events = []            # jump events (|jump| >= jump_min with a previous frame)
        self.probe_err = []


TAP = Tap()
RAW_TAPE = {"on": False}            # --raw-tape: the sandbox tape as scripts/backtest.py builds it (frame rows only, stamped round(ts))
SEAT = {"ts": None}                 # frames before this are replayed (history builds) but the bot is not called


class Probe:
    """Wraps the strategy: runs the real on_tick, then reads (never writes) ctx for the shadow funnel."""

    def __init__(self, inner):
        self.__dict__["inner"] = inner

    def __getattr__(self, k):
        return getattr(self.__dict__["inner"], k)

    def on_tick(self, ctx):
        inner = self.__dict__["inner"]
        if SEAT["ts"] is not None and ctx.now < SEAT["ts"]:
            return None
        mem = ctx.memory
        pre = {"pos": {t: p["q"] for t, p in ctx._acct["pos"].items()},
               "last": copy.deepcopy(mem.get("last")),
               "fades": set((mem.get("fades") or {}).keys()),
               "xstat": dict(mem.get("xstat") or {})}
        ret = inner.on_tick(ctx)
        try:
            shadow(inner, ctx, pre)
        except Exception as e:          # the probe must never change the replay
            TAP.probe_err.append((TAP.i, f"{type(e).__name__}: {e}"))
        return ret


def shadow(strat, ctx, pre):
    p = strat.p
    now = ctx.now
    i = TAP.i
    mem = ctx.memory
    xs = dict(mem.get("xstat") or {})
    fr = TAP.frame.setdefault(i, {})
    fr["notes"] = list(ctx._logs)
    fr["xstat"] = xs
    fr["xdelta"] = {k: v - pre["xstat"].get(k, 0) for k, v in xs.items() if v - pre["xstat"].get(k, 0)}
    fades = mem.get("fades") or {}
    fr["fades_new"] = {t: copy.deepcopy(fades[t]) for t in fades if t not in pre["fades"]}
    fr["fades_open"] = len(fades)
    lim = ctx.limits
    mult = float(lim.get("size_mult")) if lim.get("size_mult") is not None else 1.0
    fr["fades_pre"] = len(pre["fades"])
    fr["max_open"] = int(p.get("max_open", 4))
    fr["blocked"] = bool(lim.get("blocked")) or mult <= 0
    jmin = float(p.get("jump_min", 0.04))
    margin = float(p.get("margin", 0.03))
    stop_min = float(p.get("stop_min", 40.0))
    spr_max = float(p.get("max_spread", 0.06))
    p_lo, p_hi, max_gap = float(p.get("p_lo", 0.10)), float(p.get("p_hi", 0.90)), float(p.get("max_gap", 0.20))
    max_open = int(p.get("max_open", 4))
    series = p.get("series") or {}
    for ser, perp in series.items():
        r = collections.Counter()
        info = {"ser": ser, "i": i, "ts": now, "perp_open": False, "gate": None, "vol": None, "vsrc": "-", "k": 0, "S": None,
                "capacity_off": bool(lim.get("blocked")) or mult <= 0, "code": None}
        q = ctx.perp(perp)
        info["perp_open"] = bool(q and q.get("open"))
        if info["perp_open"] and hasattr(strat, "cal_block"):
            info["gate"] = strat.cal_block(ctx, ser, perp)
        S = None
        vol = None
        if q and q.get("open"):
            S = (q.get("ref") / (q.get("cs") or 1.0)) if q.get("ref") else ctx.perp_mid(perp, und=True)
            if hasattr(strat, "und_ref"):
                S = strat.und_ref(ctx, perp)
            info["S"] = S
            if S and p.get("off_enable") and hasattr(strat, "off_get"):         # m4: a usable ladder-anchored offset or no trade in the series
                o_, why_ = strat.off_get(ctx, ser, S, now - 1.0)
                info["off_series"] = o_
                if o_ is None:
                    info["off_gate"] = why_
            vp = float((p.get("vol_prior") or {}).get(ser, 0.3))
            hn = p.get("vol_hn")
            if hn is None:
                vol, info["vsrc"] = vp, "prior(no vol_hn param)"
            else:
                hh = ctx.perp_hist(perp, "mid", res="hourly", n=int(hn), und=True)
                acc, span, k = 0.0, 0.0, 0
                for (t0_, a_), (t1_, b_) in zip(hh, hh[1:]):
                    dt_ = t1_ - t0_
                    if a_ and b_ and a_ > 0 and b_ > 0 and 0.0 < dt_ <= 3960.0:
                        acc += math.log(b_ / a_) ** 2
                        span += dt_
                        k += 1
                v = math.sqrt(acc / span * YEAR_S) if (k >= 24 and span > 0) else None
                w = float(p.get("vol_w", 0.5))
                vol = vp if v is None else (1.0 - w) * vp + w * v
                vol = max(float(p.get("vol_floor", 0.75)) * vp, min(2.0 * vp, vol))
                info["vsrc"] = "hourly" if v is not None else "prior(k<24)"
                info["k"], info["raw_vol"] = k, v
            info["vol"] = vol
        listed = [m for m in ctx.markets if m.series == ser and m.yb is not None and m.ya is not None and m.get("strike") and m.close]
        r["listed"] = len(listed)
        for m in listed:
            tl = m.close - now
            inwin = stop_min * 60.0 <= tl <= 30 * 3600.0
            if inwin:
                r["win"] += 1
            spr_ok = (m.ya - m.yb) <= spr_max
            held = pre["pos"].get(m.token("Y"), 0) > 0 or pre["pos"].get(m.token("N"), 0) > 0
            h = ctx.hist(m.id, "mid", 3)
            if len(h) >= 2:
                (t_prev, mid_prev), (t_now, mid_now) = h[-2], h[-1]
                src = "hist"
            else:
                pv = (pre["last"] or {}).get(m.id)
                if not pv:
                    t_prev = None
                else:
                    t_prev, mid_prev = pv
                    t_now, mid_now = now, (m.yb + m.ya) / 2.0
                src = "memory"
            prevok = t_prev is not None and 0 < t_now - t_prev <= 5400.0
            reason = None
            ev = None
            if prevok:
                r["prev_src_" + src] += 1
                jump = mid_now - mid_prev
                if abs(jump) >= jmin:
                    ev = {"i": i, "ts": now, "ser": ser, "id": m.id, "jump": jump, "mid_prev": mid_prev, "mid_now": mid_now,
                          "dt_prev": t_now - t_prev, "tl_h": tl / 3600.0, "spr": m.ya - m.yb}
            # the bot's own order of tests (m1/m3): perp open, calendar, window, spread, held, previous frame, jump, tape, fair ...
            if not info["perp_open"]:
                reason = "perp closed"
            elif info["gate"]:
                reason = "calendar: " + info["gate"]
            elif info.get("off_gate"):
                reason = "offset gate (" + info["off_gate"] + ")"
            elif info["capacity_off"]:
                reason = "blocked/size_mult 0"
            if S and S > 0 and (reason is None or ev is not None):
                pass
            # market-level chain (counts only when the perp is open and not gated, like the bot)
            live_ok = reason is None
            if live_ok:
                if not inwin:
                    reason = "window"
                elif not spr_ok:
                    reason = "spread"
                elif held:
                    reason = "held"
                elif not prevok:
                    reason = "no previous frame"
                else:
                    r["free"] += 1
            if live_ok and inwin:
                r["win_ok"] += 1
            if live_ok and inwin and spr_ok:
                r["spr_ok"] += 1
            if live_ok and inwin and spr_ok and not held and prevok:
                r["prev_ok"] += 1
                if ev is not None:
                    r["jump"] += 1
            # tests after the jump, evaluated whenever there is a jump and a perp quote (even when an earlier gate killed it),
            # so a jump killed by a gate still shows what the fair would have said
            first_fail = reason
            late = None
            if ev is not None and S and S > 0 and vol:
                S_prev = strat.tape_at(ctx, perp, t_prev) if hasattr(strat, "tape_at") else None
                ev["S"], ev["S_prev"] = S, S_prev
                off = 0.0
                if p.get("off_enable") and hasattr(strat, "off_get"):
                    off_ = strat.off_get(ctx, ser, S, t_prev)[0]
                    ev["off"] = off_
                    off = off_ if off_ is not None else 0.0
                if not S_prev:
                    late = "no perp tape at the previous frame"
                elif p.get("off_enable") and hasattr(strat, "off_get") and ev.get("off") is None:
                    late = "no usable ladder offset at the previous frame"
                else:
                    f_now = strike_prob(m, lambda K: prob_above(S + off, K, (m.close - now) / YEAR_S, vol))
                    f_prev = strike_prob(m, lambda K: prob_above(S_prev + off, K, max(m.close - t_prev, 1.0) / YEAR_S, vol))
                    ev["f_now"], ev["f_prev"] = f_now, f_prev
                    if f_now is None or f_prev is None:
                        late = "no fair"
                    else:
                        jump = ev["jump"]
                        explained = f_now - f_prev
                        excess = jump - explained
                        ev["explained"], ev["excess"] = explained, excess
                        if abs(excess) < jmin or excess * jump <= 0:
                            late = "excess below jump_min / wrong sign"
                        elif not (p_lo <= f_now <= p_hi) or abs(f_now - mid_prev) > max_gap:
                            late = "band (p_lo/p_hi or max_gap)"
                        else:
                            side = "N" if excess > 0 else "Y"
                            ask = m.ya if side == "Y" else m.na
                            fs = f_now if side == "Y" else 1.0 - f_now
                            ev["side"], ev["ask"] = side, ask
                            if not ask or ask >= 0.97:
                                late = "ask missing or >= 0.97"
                            else:
                                cost = ctx.cost_per(m.id, ask)
                                ev["fs"], ev["cost"] = fs, cost
                                if fs - cost < margin:
                                    late = "margin (fair - ask - fee %+.1fc < %.1fc)" % ((fs - cost) * 100, margin * 100)
                                else:
                                    late = "PASS"
            elif ev is not None:
                late = "no vol/perp quote" if not (S and S > 0 and vol) else None
            if ev is not None:
                ev["gate_reason"] = first_fail
                ev["late"] = late
                ev["final"] = first_fail if first_fail else late
                TAP.events.append(ev)
                if late == "PASS":
                    r["fair_pass_ignoring_gates"] += 1
                if first_fail is None and late and late != "PASS" and "no previous" not in late:
                    # reached the fair tests under the bot's own gates
                    r["tape_fail" if late.startswith("no perp tape") else "fair_fail" if late.startswith("no fair") else
                      "exc_fail" if late.startswith("excess") else "band_fail" if late.startswith("band") else
                      "ask_fail" if late.startswith("ask") else "margin_fail" if late.startswith("margin") else "other_fail"] += 1
                if first_fail is None and late == "PASS":
                    r["cand"] += 1
        # status code for the eligibility calendar
        if r["listed"] == 0:
            code = "n"
        elif not info["perp_open"]:
            code = "p"
        elif info["gate"]:
            code = "g"
        elif info.get("off_gate"):
            code = "o"
        elif info["capacity_off"]:
            code = "b"
        elif r["win"] == 0:
            code = "w"
        elif r["win_ok"] and r["spr_ok"] == 0:
            code = "s"
        elif r["spr_ok"] and r["prev_ok"] == 0:
            code = "f" if r["free"] == 0 else "h"
        elif r["prev_ok"] == 0:
            code = "h"
        else:
            code = "E"
            if r["jump"]:
                code = "J"
            if r["cand"]:
                code = "C"
        info["code"] = code
        info["cnt"] = dict(r)
        TAP.rows[(i, ser)] = info


# ----------------------------------------------------------------------------------------------- driver
def merge_tape(tape_p, real, now):
    """The live tape has a point every 2 minutes; a replay that only has the 30-minute frames gives tape_at() a point up to
    30 minutes stale half the time (the engine stamps tape rows round(now), the frame ts is a float, so a row can sit up to
    0.5 s AFTER the ts it should serve). Merge the real 2-minute rows (ts <= now; the ledger keeps only the last 24 h) into the
    sandbox tape, dropping sandbox rows that a real row already covers (+-3 s)."""
    if not tape_p.exists():
        return
    cur = json.load(open(tape_p))
    for t, rows in real.items():
        if t.startswith("_"):
            continue
        rr = [r for r in rows if r[0] <= now]
        have = {r[0] for r in rr}
        keep = [r for r in cur.get(t, []) if not any((r[0] + k) in have for k in range(-3, 4))]
        cur[t] = sorted(keep + rr, key=lambda r: r[0])
    json.dump(cur, open(tape_p, "w"))


def floor_tape(tape_p, now):
    """The row the sandbox just wrote is stamped round(now); stamp it floor(now) so it can serve ts = now."""
    if not tape_p.exists():
        return
    cur = json.load(open(tape_p))
    fl = int(math.floor(now))
    for t, rows in cur.items():
        if t.startswith("_") or not rows:
            continue
        if rows[-1][0] > now and rows[-1][0] - now < 1.0:
            rows[-1][0] = fl
    json.dump(cur, open(tape_p, "w"))


def run(path, params, frames, record, alloc, label, seat_ts=None):
    modname, cls = B._load(path)
    tmp = B._sandbox(modname, cls.POD, params, alloc=alloc)
    cand = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))
    cand_dir = tmp / "data" / "cache"
    cand_dir.mkdir(parents=True, exist_ok=True)
    TAP.__init__()
    SEAT["ts"] = seat_ts
    real_tape = json.load(open(ROOT / "data" / "meta" / "perp_tape.json"))
    tape_p = tmp / "data" / "meta" / "perp_tape.json"
    orig_load, orig_exec = RUN.load_strategy, BR.Broker.execute

    def load(bot, ov=None):
        return Probe(orig_load(bot, ov))

    def execute(self, acct, order):
        rej0 = acct.get("rej", 0)
        out = orig_exec(self, acct, order)
        rej = acct.get("rej", 0) > rej0
        TAP.exec_log.append({"i": TAP.i, "ts": TAP.now, "order": dict(order), "fills": [dict(f) for f in out] if isinstance(out, list) else None,
                             "rej": rej, "why": acct.get("last_reject") if rej else None})
        return out

    RUN.load_strategy, BR.Broker.execute = load, execute
    errors, status = [], []
    try:
        for i, snap in enumerate(frames):
            TAP.i, TAP.now = i, snap["ts"]
            cut = {"ts": cand.get("ts"), "candles": {t: [r for r in rows if r[0] + 3600.0 <= snap["ts"]] for t, rows in (cand.get("candles") or {}).items()}}
            json.dump(cut, open(cand_dir / "perp_candles.json", "w"))
            if not RAW_TAPE["on"]:
                merge_tape(tape_p, real_tape, snap["ts"])
            s = RUN.run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=record)
            errors += [(i, e["err"]) for e in s["errors"] if e.get("bot") == "BT-1"]
            if not RAW_TAPE["on"]:
                floor_tape(tape_p, snap["ts"])
            a = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
            status.append({"i": i, "rej": a.get("rej"), "last_reject": a.get("last_reject"), "n_fills": a.get("n_fills")})
        fills = []
        fdir = tmp / "data" / "fills"
        if fdir.exists():
            for pth in sorted(fdir.glob("*.jsonl")):
                fills += [f for f in read_lines(pth) if f.get("bot") == "BT-1"]
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
    finally:
        RUN.load_strategy, BR.Broker.execute = orig_load, orig_exec
        shutil.rmtree(tmp, ignore_errors=True)
    return {"label": label, "cls": cls, "fills": fills, "acct": acct, "errors": errors, "status": status}


# ----------------------------------------------------------------------------------------------- analysis helpers
def held_side_marks(m, side):
    if m is None:
        return None, None
    b, a = (m.get("yb"), m.get("ya")) if side == "Y" else (m.get("nb"), m.get("na"))
    mid = (b + a) / 2.0 if (b is not None and a is not None) else None
    return mid, b


def entries_of(res, frames, by):
    """One record per buy order the bot placed, with its fills (taker at the order's frame, later maker fills) and markouts."""
    ex = [e for e in TAP.exec_log if e["order"].get("side") == "buy"]
    fills = [f for f in res["fills"] if f["side"] == "buy"]
    ts_idx = {round(f["ts"], 3): i for i, f in enumerate(frames)}
    used = set()
    out = []
    for e in ex:
        o = e["order"]
        tok = o["inst"]
        got = []
        for k, f in enumerate(fills):
            if k in used or f["inst"] != tok:
                continue
            fi = ts_idx.get(round(f["ts"], 3))
            if fi is not None and fi >= e["i"] and (fi == e["i"] or o.get("post_only")):
                got.append((k, f, fi))
        for k, f, fi in got:
            used.add(k)
        rec = {"e": e, "tok": tok, "i": e["i"], "ts": e["ts"], "side": tok[-1], "mid_id": tok[:-2], "fills": [f for _, f, _ in got],
               "fi": min([fi for _, _, fi in got], default=None)}
        q = sum(f["qty"] for f in rec["fills"])
        rec["qty"] = q
        rec["px"] = (sum(f["qty"] * f["px"] for f in rec["fills"]) / q) if q else None
        rec["fee"] = sum(f.get("fee", 0.0) for f in rec["fills"])
        out.append(rec)
    return out


def markouts(rec, frames, by, fades_state, resolved_final):
    i0 = rec["fi"] if rec["fi"] is not None else rec["i"]
    px = rec["px"] if rec["px"] is not None else rec["e"]["order"].get("limit")
    rec["px_used"] = px
    side, mid_id = rec["side"], rec["mid_id"]
    st = fades_state.get(rec["i"], {}).get(rec["tok"])
    mid0, _ = held_side_marks(by[i0].get(mid_id), side)
    pre = jm = None
    if st and len(st) >= 3 and st[1] is not None:
        pre, jm = st[1], st[2]                       # yes-side mids the bot used (pre-jump, jumped)
        rec["pre_src"] = "bot state"
    else:
        for j in range(i0 - 1, max(-1, i0 - 6), -1):
            m = by[j].get(mid_id)
            if m is not None and m.get("yb") is not None and m.get("ya") is not None:
                pre = (m["yb"] + m["ya"]) / 2.0
                break
        m = by[rec["i"]].get(mid_id)
        jm = (m["yb"] + m["ya"]) / 2.0 if m is not None and m.get("yb") is not None and m.get("ya") is not None else None
        rec["pre_src"] = "frames"
    rec["pre"], rec["jm"] = pre, jm
    jsz = abs(jm - pre) if (pre is not None and jm is not None) else None
    rec["jump_abs"] = jsz
    for k in (1, 2, 3):
        j = i0 + k
        rec[f"dt{k}"] = (frames[j]["ts"] - frames[i0]["ts"]) / 3600.0 if j < len(frames) else None
        bidv = midv = None
        tag = ""
        if j < len(frames):
            m = by[j].get(mid_id)
            if m is not None:
                midv, bidv = held_side_marks(m, side)
                if bidv is None:
                    tag = "nobid"
            else:
                rv = frames[j].get("resolved") or {}
                if mid_id in rv or mid_id in resolved_final and resolved_final[mid_id][1] <= frames[j]["ts"]:
                    pay = float(rv[mid_id]) if mid_id in rv else float(resolved_final[mid_id][0])
                    bidv = pay if side == "Y" else 1.0 - pay
                    tag = "S"
        rec[f"bid{k}"] = None if (bidv is None or px is None) else bidv - px
        rec[f"tag{k}"] = tag
        rec[f"tow{k}"] = None if (midv is None or mid0 is None) else midv - mid0          # held-side mid change = toward pre-jump
        rec[f"ret{k}"] = None if (rec[f"tow{k}"] is None or not jsz) else rec[f"tow{k}"] / jsz
    return rec


# ----------------------------------------------------------------------------------------------- report
def hdr(t):
    print(f"\n===== {t} =====")


def report(res, frames, by, cov, args, path, params):
    cls = res["cls"]
    n = len(frames)
    gaps = [(frames[k + 1]["ts"] - frames[k]["ts"]) / 60.0 for k in range(n - 1)]
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    ffrac, mpf = cfg["execution"]["fill_fraction"], cfg["execution"]["maker_print_fraction"]
    hdr(f"{pathlib.Path(path).stem} params={params or {}} alloc={args['alloc']:.0f} record={args['record']} prints={'ub (all)' if args['ub'] else 'lb (ts<=step)'}")
    print(f"frames {n}: {hhmm(frames[0]['ts'])} .. {hhmm(frames[-1]['ts'])} UTC; gap min/median/max {min(gaps):.1f}/{med(gaps):.1f}/{max(gaps):.1f} min; "
          f"gaps > 45 min: {[(hhmm(frames[k]['ts']), round(g)) for k, g in enumerate(gaps) if g > 45]}")
    print(f"episode overlay: {cov['with_step']} of {cov['frames']} frames matched an episode step (depth + prints); prints overlaid {cov['prints']}, "
          f"dropped as stamped after their step {cov['prints_dropped']}")
    print(f"strategy errors {len(res['errors'])} {res['errors'][:3]}; probe errors {len(TAP.probe_err)} {TAP.probe_err[:3]}"
          + ("   *** PROBE FAILED: the funnel below is NOT valid ***" if TAP.probe_err else ""))
    print(f"BROKER RULES USED (engine/broker.py `_taker`, config/fund.json execution): a taker buy walks the market's displayed asks in the frame, best price first, over every level priced at or "
          f"inside the order's limit (the bots set limit = the frame's summary ask, so a deeper level that is cheaper than the summary ask also fills, and nothing dearer does); it takes at most "
          f"{ffrac:.0%} of each level's displayed size (floor, shared with no other bot here, as live shares it); depth is the recorder's `lv` (top 5) when the market is in the episode step, "
          f"else the frame's top-of-book size; fills are stamped at the frame ts and priced at the displayed ask: no latency (live fetches quotes 91-121 s after the stamp), no slippage, no queue for takers. "
          f"Post-only orders rest and fill only on prints at or through the limit, after the queue ahead, each print counted at {mpf:.0%}; a limit that would cross is rejected. Marks are the held token's bid. "
          f"Fees from config (taker fee schedule; maker fees only where the series charges them).")

    series = list((cls.PARAMS.get("series") or {}).keys())
    rows = TAP.rows
    # ------------------------------------------------------------------------ B per-frame funnel
    hdr("B. per-frame funnel (shadow chain, harness copy of the m1/m3 entry logic) and the bot's own counters")
    print("cols per series: code | perp open | calendar gate | vol used (source, hourly returns k) | listed win win_ok spr_ok prev_ok jump | excess/band/margin fails | cand")
    print("codes: n none listed  p perp closed  g calendar gate  o ladder-offset gate (m4)  b blocked  w none in 40min-30h window  s all in-window spreads wide  f no previous frame/held  h held  E eligible, no jump  J jump seen, none passes  C candidate (a buy)")
    nfade_orders = collections.Counter(e["i"] for e in TAP.exec_log if e["order"].get("side") == "buy")
    for i in range(n):
        parts = []
        for ser in series:
            r = rows.get((i, ser))
            if not r:
                parts.append(f"{ser}: (no probe row)")
                continue
            cn = r["cnt"]
            fails = "/".join(str(cn.get(k, 0)) for k in ("exc_fail", "band_fail", "margin_fail"))
            vol = "-" if r["vol"] is None else f"{r['vol']:.3f}({r['vsrc'][:4]},k{r['k']})"
            parts.append(f"{ser} {r['code']} p{int(r['perp_open'])} g[{(r['gate'] or ('off:' + r['off_gate'] if r.get('off_gate') else '-'))[:6]}] v{vol} L{cn.get('listed', 0)} w{cn.get('win_ok', 0)} s{cn.get('spr_ok', 0)} "
                         f"pv{cn.get('prev_ok', 0)} j{cn.get('jump', 0)} x{fails} c{cn.get('cand', 0)}")
        fr = TAP.frame.get(i, {})
        cum = " ".join(f"{k}={v}" for k, v in sorted((fr.get("xstat") or {}).items()))
        dl = " ".join(f"{k}+{v}" for k, v in sorted((fr.get("xdelta") or {}).items()))
        print(f"{i:3d} {hhmm(frames[i]['ts'])} | " + " | ".join(parts) + f" | buys {nfade_orders.get(i, 0)} | xstat Δ[{dl}] Σ[{cum}] open {fr.get('fades_open', 0)}"
              + (f" | notes {fr['notes']}" if fr.get("notes") else ""))
    print("\n-- B2. funnel sums by series and UTC day (rung-frames: one count per listed rung per frame; links in the bot's order; 'jump' = |jump| >= jump_min events that reached that link; "
          "*_fail = jump events that died at that link; fair_pass_ignoring_gates = jump events whose fair tests pass even if a calendar/window/spread/held gate had barred them)")
    keys = ["frames", "listed", "win_ok", "spr_ok", "prev_ok", "jump", "exc_fail", "band_fail", "margin_fail", "ask_fail", "tape_fail", "cand", "fair_pass_ignoring_gates"]
    print(f"{'series day':<14}" + "".join(f"{k[:12]:>13}" for k in keys) + "   buys")
    agg = collections.defaultdict(collections.Counter)
    for (i, ser), r in rows.items():
        for key in ((ser, "ALL"), (ser, day(frames[i]["ts"]))):
            a = agg[key]
            a["frames"] += 1
            for k, v in r["cnt"].items():
                a[k] += v
            a["buys"] += sum(1 for e in TAP.exec_log if e["i"] == i and e["order"].get("side") == "buy" and sname(e["order"]["inst"]).startswith(ser + "-"))
    for key in sorted(agg):
        a = agg[key]
        print(f"{key[0] + ' ' + key[1]:<14}" + "".join(f"{a.get(k, 0):>13}" for k in keys) + f"{a['buys']:>7}")
    # reconciliation
    tot_c = sum(r["cnt"].get("cand", 0) for r in rows.values())
    tot_b = sum(1 for e in TAP.exec_log if e["order"].get("side") == "buy")
    mism = []
    for i in range(n):
        cands = sum(rows[(i, s)]["cnt"].get("cand", 0) for s in series if (i, s) in rows)
        b = nfade_orders.get(i, 0)
        if cands != b:
            f_ = TAP.frame.get(i, {})
            capped = cands > b and (f_.get("fades_pre", 0) + b >= f_.get("max_open", 4) or f_.get("blocked"))
            mism.append((hhmm(frames[i]["ts"]), cands, b, "explained: max_open reached" if capped else "UNEXPLAINED"))
    print(f"RECONCILIATION shadow candidates {tot_c} vs buy orders the bot placed {tot_b}; frames where they differ: {len(mism)} {mism[:12]} "
          f"(candidates > buys is expected when max_open stops the bot's loop early; anything marked UNEXPLAINED means the shadow chain no longer mirrors the strategy)")
    vs = collections.Counter((r["ser"], r["vsrc"]) for r in rows.values() if r["perp_open"])
    print("vol source at perp-open frames:", sorted(vs.items()))
    # jump events
    hdr("B3. every jump event (|one-frame mid move| >= jump_min with a previous frame within 90 min), what killed it")
    evs = TAP.events
    kills = collections.Counter((e["ser"], (e["final"] or "?").split(" (")[0]) for e in evs)
    print(f"{len(evs)} events; by series and killer:", sorted(kills.items()))
    for e in evs:
        d = f" excess {e['excess'] * 100:+.1f}c explained {e['explained'] * 100:+.1f}c f_now {e['f_now']:.3f}" if e.get("excess") is not None else ""
        a = f" side {e.get('side')} ask {e.get('ask')} fs {e.get('fs'):.3f} cost {e.get('cost'):.3f}" if e.get("fs") is not None else ""
        print(f"   {hhmm(e['ts'])} {sname(e['id'])} jump {e['jump'] * 100:+.1f}c (mid {e['mid_prev']:.3f}->{e['mid_now']:.3f}, {e['dt_prev'] / 60:.0f} min, {e['tl_h']:.1f} h to close, spread {e['spr'] * 100:.0f}c){d}{a} -> {e['final']}")

    # ------------------------------------------------------------------------ D orders
    hdr("D. orders placed, per frame (tag, fair, limit) and what the broker did")
    buys = [e for e in TAP.exec_log if e["order"].get("side") == "buy"]
    sells = [e for e in TAP.exec_log if e["order"].get("side") == "sell"]
    print(f"{len(buys)} buy orders, {len(sells)} sell orders")
    for e in TAP.exec_log:
        o = e["order"]
        fl = e["fills"]
        if e["rej"]:
            what = "REJECTED: " + str(e["why"])
        elif fl:
            what = "filled " + "+".join("%d@%.2f" % (f["qty"], f["px"]) for f in fl)
        elif o.get("post_only"):
            what = "rests (post-only)"
        else:
            what = "NOT FILLED, not rejected (no displayed size at or inside the limit after the %d%% rule)" % round(ffrac * 100)
        print(f"   {hhmm(e['ts'])} {o['side']:<4} {sname(o['inst'])} qty {o.get('qty')} limit {o.get('limit')} {'post-only ttl %s' % o.get('ttl') if o.get('post_only') else 'taker'} "
              f"fair {None if o.get('fair') is None else round(o['fair'], 4)} tag '{o.get('tag')}' -> {what}")

    # ------------------------------------------------------------------------ E fills and markouts
    fills = [f for f in res["fills"] if f["side"] in ("buy", "sell")]
    hdr("E. fills the broker gave (all rows incl. exits and settlements)")
    print(f"{len(fills)} rows, {sum(f['qty'] for f in fills):.0f} contracts, fees ${sum(f.get('fee', 0.0) for f in fills):.2f}, maker rows {sum(1 for f in fills if f.get('maker'))}")
    for f in res["fills"]:
        print(f"   {hhmm(f['ts'])} {f['side']:<6} {sname(f['inst'])} {f['qty']:.0f} @ {f['px']:.3f} fee {f.get('fee', 0.0):.2f} {'maker' if f.get('maker') else 'taker'} tag '{f.get('tag')}' fair {f.get('fair')} edge {f.get('edge')}")
    fades_state = {i: TAP.frame.get(i, {}).get("fades_new", {}) for i in range(n)}
    settled = json.load(open(ROOT / "data" / "meta" / "settled.json")) if (ROOT / "data" / "meta" / "settled.json").exists() else {}
    ents = [markouts(r, frames, by, fades_state, settled) for r in entries_of(res, frames, by)]
    hdr(f"E2. entries ({len(ents)} buy orders): requested vs filled, markouts at +1/+2/+3 frames (bid-marked, held token; S = settlement value), held-side mid change toward the pre-jump level")
    for r in ents:
        o = r["e"]["order"]
        depth = by[r["i"]].get(r["mid_id"], {}).get("lv")
        dtxt = f"depth {len(depth['no' if r['side'] == 'Y' else 'yes'])} lv" if depth else "top of book only"
        print(f" {hhmm(r['ts'])} {sname(r['tok'])} requested {o.get('qty')} filled {r['qty']:.0f} @ {('%.3f' % r['px']) if r['px'] is not None else 'n/a'} (limit {o.get('limit')}, {dtxt}) fee ${r['fee']:.2f} fair {None if o.get('fair') is None else round(o['fair'], 3)}"
              f"{'' if r['qty'] else '  UNFILLED (markout from the limit)'}")
        print(f"      pre-jump {None if r['pre'] is None else round(r['pre'], 3)} jumped {None if r['jm'] is None else round(r['jm'], 3)} ({r['pre_src']}, |jump| {c(r['jump_abs'])})   "
              + "  ".join(f"+{k}f({'n/a' if r[f'dt{k}'] is None else '%.1fh' % r[f'dt{k}']}): bid {c(r[f'bid{k}'])}{r[f'tag{k}'] and ' [' + r[f'tag{k}'] + ']'} toward {c(r[f'tow{k}'])} ({'n/a' if r[f'ret{k}'] is None else '%+.0f%%' % (r[f'ret{k}'] * 100)} of jump)" for k in (1, 2, 3)))
    filled = [r for r in ents if r["qty"]]
    hdr("E3. entry markout summary")
    for name, grp in (("filled entries", filled), ("all entry orders (unfilled from the limit)", ents)):
        print(f" {name}: n={len(grp)}")
        for k in (1, 2, 3):
            xs = [r[f"bid{k}"] for r in grp]
            ws = [(r[f"bid{k}"], r["qty"] or 1.0) for r in grp if r[f"bid{k}"] is not None]
            wavg = (sum(a * w for a, w in ws) / sum(w for _, w in ws)) if ws else None
            tw = [r[f"tow{k}"] for r in grp]
            rt = [r[f"ret{k}"] for r in grp]
            pos = sum(1 for x in xs if x is not None and x > 0)
            nn = len([x for x in xs if x is not None])
            print(f"   +{k} frame: bid markout mean {c(mean(xs))} median {c(med(xs))} qty-weighted {c(wavg)} positive {pos}/{nn}; "
                  f"mid toward pre-jump mean {c(mean(tw))} median {c(med(tw))}; share of the jump retraced mean {('n/a' if mean(rt) is None else '%+.0f%%' % (mean(rt) * 100))} (n={len([x for x in rt if x is not None])})")
    print(f" entry fees: ${sum(r['fee'] for r in filled):.2f} on {sum(r['qty'] for r in filled):.0f} contracts = {('n/a' if not filled else '%.2fc' % (sum(r['fee'] for r in filled) / sum(r['qty'] for r in filled) * 100))}/contract; "
          f"booked edge at fill mean {c(mean([f.get('edge') for f in fills if f['side'] == 'buy']))}")
    # settlement outcome of entries (as if held, only where settled)
    sv = []
    for r in filled:
        if r["mid_id"] in settled:
            pay = float(settled[r["mid_id"]][0])
            v = (pay if r["side"] == "Y" else 1.0 - pay) - r["px"]
            sv.append(v)
    if sv:
        print(f" held to settlement (settled.json): {len(sv)} entries, mean {c(mean(sv))}/contract before fees, wins {sum(1 for v in sv if v > 0)}  (one subject-day; not a sample)")

    hdr("E4. counts by series and by ladder event (buy orders placed / filled entries / contracts / exits issued)")
    cs = collections.defaultdict(collections.Counter)
    for r in ents:
        mk = by[r["i"]].get(r["mid_id"], {})
        ser = sname(r["tok"]).split("-")[0]
        ev = mk.get("event") or sname(r["mid_id"]).rsplit("-", 1)[0]
        for key in (("series", ser), ("event", sname(ev) if str(ev).startswith("K:") else ev)):
            cs[key]["orders"] += 1
            cs[key]["filled"] += 1 if r["qty"] else 0
            cs[key]["contracts"] += r["qty"]
    for e in sells:
        ser = sname(e["order"]["inst"]).split("-")[0]
        cs[("series", ser)]["exits"] += 1
    for key in sorted(cs):
        a = cs[key]
        print(f"   {key[0]:<7} {key[1]:<28} buy orders {a['orders']:>3} filled {a['filled']:>3} contracts {a['contracts']:>6.0f} exit orders {a['exits']:>3}")
    ex_tag = collections.Counter((e["order"].get("tag") or "-") for e in sells)
    print("   exit orders by tag:", sorted(ex_tag.items()))
    ex_fill = collections.Counter((f.get("tag") or "-") for f in res["fills"] if f["side"] == "sell")
    print("   exit fills by tag:", sorted(ex_fill.items()), "| settlements:", sum(1 for f in res["fills"] if f["side"] == "settle"))
    acct = res["acct"]
    print(f"   account at end: positions {[(sname(t), p['q']) for t, p in acct.get('pos', {}).items()]} resting {[(sname(o['inst']), o['side'], o['qty'], o['limit']) for o in acct.get('orders', [])]} rej {acct.get('rej')} last_reject {acct.get('last_reject')} last_error {acct.get('last_error')}")

    # ------------------------------------------------------------------------ F calendar
    hdr("F. eligibility calendar per series (one code per recorded frame; why the bot could or could not trade)")
    print("legend: n none listed | p perp closed | g calendar gate | o ladder-offset gate (m4) | b blocked | w nothing in the 40 min..30 h window | s in-window spreads all wide | f/h no previous frame or held | E eligible, no jump | J jump seen, failed a test | C candidate (bot buys)")
    first = {}
    for ser in series:
        print(f" {ser}")
        bydays = collections.defaultdict(list)
        for i in range(n):
            r = rows.get((i, ser))
            if r:
                bydays[day(frames[i]["ts"])].append((i, r))
        for d in sorted(bydays):
            lst = bydays[d]
            strip = "".join(r["code"] for _, r in lst)
            cnt = collections.Counter(r["code"] for _, r in lst)
            gates = collections.Counter((r["gate"] or ("offset:" + r["off_gate"])) for _, r in lst if r["gate"] or r.get("off_gate"))
            print(f"   {d} from {hhmm(frames[lst[0][0]]['ts'])[6:]}Z, {len(lst)} frames: {strip}")
            print(f"        counts {dict(sorted(cnt.items()))}{' gate reasons ' + str(dict(gates)) if gates else ''}")
        elig = [(i, r) for i in range(n) for r in [rows.get((i, ser))] if r and r["code"] in ("E", "J", "C")]
        cands = [(i, r) for i, r in elig if r["code"] == "C"]
        first[ser] = (elig[0][0] if elig else None, cands[0][0] if cands else None)
        tot = len([1 for i in range(n) if (i, ser) in rows])
        print(f"   tradable-in-principle frames (E/J/C) {len(elig)} of {tot}; first {'none' if not elig else hhmm(frames[elig[0][0]]['ts'])}; "
              f"first candidate (a buy under the bot's own tests) {'none' if not cands else hhmm(frames[cands[0][0]]['ts'])}")
    fb = [e for e in TAP.exec_log if e["order"].get("side") == "buy" and e["fills"]]
    print(f" FIRST POSSIBLE FILL in the recorded frames: {'none (no buy filled)' if not fb else hhmm(fb[0]['ts']) + ' ' + sname(fb[0]['order']['inst'])}; "
          f"first candidate frame over all series: {min([hhmm(frames[v[1]]['ts']) for v in first.values() if v[1] is not None], default='none')}")
    print(" Patient or blind: a series is 'patient' when it spends its frames at E/J (eligible, no setup) and 'blind' when it is p/g/w/s/f most of the time; the per-day counts above are that split.")


# ----------------------------------------------------------------------------------------------- self-check
def ledger_rows(bot):
    out = []
    for pth in sorted((ROOT / "data" / "fills").glob("*.jsonl")):
        out += [f for f in read_lines(pth) if f.get("bot") == bot]
    return out


def selfcheck(res, bot, t0, t1, label, tol_s=2.0, quiet=False):
    """Live ledger entries (tag 'fade') and exits (tag 'exit ...') of one bot against this replay's orders. Returns (matched, total)."""
    led = ledger_rows(bot)
    ent = [f for f in led if f["side"] == "buy" and str(f.get("tag") or "").startswith("fade")]
    ext = [f for f in led if f["side"] == "sell" and str(f.get("tag") or "").startswith("exit")]
    groups = collections.OrderedDict()
    for f in ent:
        groups.setdefault((round(f["ts"], 3), f["inst"]), []).append(f)
    rep = collections.defaultdict(list)
    for e in TAP.exec_log:
        if e["order"].get("side") == "buy":
            rep[e["order"]["inst"]].append(e)
    print(f"\n -- {bot} vs replay of {label}: bot window {hhmm(t0)}..{hhmm(t1)}Z; live entries {len(groups)} groups ({len(ent)} fill rows), live exits {len(ext)}")
    nmatch = 0
    for (ts, inst), fs in groups.items():
        q = sum(f["qty"] for f in fs)
        lv = "+".join("%d@%.2f" % (f["qty"], f["px"]) for f in fs)
        fair = fs[0].get("fair")
        same = [e for e in rep.get(inst, []) if abs(e["ts"] - ts) <= tol_s]
        near = sorted(rep.get(inst, []), key=lambda e: abs(e["ts"] - ts))[:1]
        line = f"   LIVE {hhmm(ts)}Z {sname(inst)} {q:.0f} ({lv}) fair {fair} '{fs[0].get('tag')}'"
        if same:
            e = same[0]
            rf = e["fills"] or []
            rq = sum(f["qty"] for f in rf)
            rl = "+".join("%d@%.2f" % (f["qty"], f["px"]) for f in rf)
            dfair = None if (fair is None or e["order"].get("fair") is None) else e["order"]["fair"] - fair
            dpx = (sum(f["px"] * f["qty"] for f in rf) / rq - sum(f["px"] * f["qty"] for f in fs) / q) if (rq and q) else None
            why = "" if rq else f" [replay order not filled: {e['why'] or 'no displayed ask at the limit'}]"
            print(line + f"\n      REPLAY MATCH (same frame, same token): requested {e['order'].get('qty')} filled {rq:.0f} ({rl}) fair {round(e['order']['fair'], 4)} '{e['order'].get('tag')}'; "
                  f"fair diff {c(dfair)}, avg px diff {c(dpx)}{why}")
            nmatch += 1
        elif near:
            e = near[0]
            print(line + f"\n      REPLAY MISMATCH: same token, other frame: {hhmm(e['ts'])}Z ({(e['ts'] - ts) / 60:+.0f} min) fair {round(e['order']['fair'], 4)}")
        else:
            print(line + "\n      REPLAY MISMATCH: no entry on that token at any frame")
    sells = {}
    for f in res["fills"]:
        if f["side"] == "sell":
            sells.setdefault((round(f["ts"], 3), f["inst"]), []).append(f)
    xm = 0
    for f in ext:
        key = (round(f["ts"], 3), f["inst"])
        r = [x for k, x in sells.items() if k[1] == f["inst"] and abs(k[0] - f["ts"]) <= tol_s]
        ok = bool(r)
        xm += ok
        if not quiet:
            print(f"   LIVE EXIT {hhmm(f['ts'])}Z {sname(f['inst'])} {f['qty']:.0f}@{f['px']:.2f} '{f.get('tag')}' -> replay "
                  + ("same frame: " + "+".join("%d@%.2f" % (y['qty'], y['px']) for y in r[0]) + " '" + str(r[0][0].get("tag")) + "'" if ok else "no sell on that token in that frame"))
    mine = {(ts, inst) for (ts, inst) in groups}
    extra = [e for tok, es in rep.items() for e in es if t0 <= e["ts"] <= t1 and not any(abs(e["ts"] - ts) <= tol_s and tok == inst for ts, inst in mine)]
    print(f"   RESULT {bot}/{label}: entries reproduced {nmatch} of {len(groups)}; exits reproduced {xm} of {len(ext)}; replay entries inside the bot's live window that the ledger lacks: {len(extra)} "
          + str([(hhmm(e['ts']), sname(e['order']['inst'])) for e in sorted(extra, key=lambda e: e['ts'])][:8]))
    return nmatch, len(groups)


def seat_checks(path, params, frames, args, bots):
    """G. Re-run with the bot seated at its live birth time (frames before it only build history, as live), under the
    roster allocation, for (a) the strategy under test and (b) the bot's own recorded module when that is a different file."""
    hdr(f"G. self-check against the recorded live entries and exits of {', '.join(bots)} (data/fills, tag 'fade' / 'exit')")
    roster = {b["id"]: b for b in json.load(open(ROOT / "fund" / "roster.json"))["bots"]}
    print("method: a fresh sandbox account per run; frames before the bot's live birth are run (history, perp tape, vol) but the bot is not called, "
          "so it enters the first live frame with no inventory, like the live account; roster allocation; entry match = same token within 2 s of the live tick.")
    tot = {}
    for bot in bots:
        try:
            a = json.load(open(ROOT / "data" / "accounts" / f"{bot}.json"))
        except OSError:
            print(f" {bot}: no account file")
            continue
        born = a.get("born") or frames[0]["ts"]
        t1 = dt.datetime(2026, 12, 21, 20, 10, tzinfo=UTC).timestamp() if bot == "P8-02" else (a.get("died") or frames[-1]["ts"])
        own = ROOT / (a["module"].replace(".", "/") + ".py")
        h_now = RUN.file_hash(ROOT, a["module"])
        print(f"\n {bot} '{a.get('name')}': module {a['module']}, hash when seated {a.get('hash')}, hash of the file now {h_now} -> {'same code' if h_now == a.get('hash') else 'CODE CHANGED SINCE SEATING'}; "
              f"born {hhmm(born)}Z, roster alloc {roster[bot]['alloc']:.0f}" + (", window end = the 20:10Z pause (pods/P8/NOTES.md)" if bot == "P8-02" else ""))
        files = [("strategy under test", path, params)]
        if own.resolve() != path.resolve():
            files.append(("the bot's own recorded module", own, None))
        for lab, fp, prm in files:
            r = run(fp, prm, frames, args["record"], float(roster[bot]["alloc"]), fp.stem, seat_ts=born)
            tot[(bot, lab)] = selfcheck(r, bot, born, t1, f"{fp.stem} [{lab}]")
    print("\n SELF-CHECK SUMMARY (entries reproduced / live entries): " + "; ".join(f"{b} {lab}: {m}/{n}" for (b, lab), (m, n) in tot.items()))
    print(" Differences to expect even where tokens and ticks match: quantity (the live gate sized to live cash; other bots ate the same displayed size), "
          "the live quote being fetched 91-121 s after the stamp, and the live tape/candles being a few minutes fresher than the replay's.")


def main():
    argv = sys.argv[1:]
    params = None
    if "--params" in argv:
        k = argv.index("--params")
        params = json.loads(argv[k + 1])
        del argv[k:k + 2]
    alloc = 10000.0
    if "--alloc" in argv:
        k = argv.index("--alloc")
        alloc = float(argv[k + 1])
        del argv[k:k + 2]
    bots = ["P8-02", "P8-03"]
    if "--checkbots" in argv:
        k = argv.index("--checkbots")
        bots = [b for b in argv[k + 1].split(",") if b]
        del argv[k:k + 2]
    ub = "--ub" in argv
    RAW_TAPE["on"] = "--raw-tape" in argv
    record = "--no-record" not in argv
    pos = [a for a in argv if not a.startswith("--")]
    if not pos:
        raise SystemExit(__doc__)
    path = pathlib.Path(pos[0])
    if not path.is_absolute():
        path = (pathlib.Path.cwd() / path).resolve()
    frames, cov = load_frames(ub)
    by = [{m["id"]: m for m in f["markets"]} for f in frames]
    args = {"alloc": alloc, "record": record, "ub": ub}
    res = run(path, params, frames, record, alloc, path.stem)
    report(res, frames, by, cov, args, path, params)
    if bots:
        seat_checks(path, params, frames, args, bots)


if __name__ == "__main__":
    main()
