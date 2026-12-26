#!/usr/bin/env python3
"""FINE-FRAME VERSION (v2, 2026-12-26 bell F quant). Same replay as p8-lasthour-maker-fillsim-2026-12-26.py, with four changes:
  --fine            read panel.frames(fine=True): the full 30-minute frames plus the engine's near-close frames (every live tick,
                    ~2 min, markets within 3 h of the close, from 2026-12-26 13:30Z on; PARTIAL frames, `fine: 1`). The bot then decides
                    every ~120 s like the seated fast bot, instead of every 30 min.
  --from-close D    first close day (UTC, YYYY-MM-DD) to score (default 2026-12-19: the v1 sample)
  --to-close D      first close day NOT scored (default 2026-12-26: the v1 cutoff)
  --selftest-upsample  MECHANICS CHECK ONLY: replaces the frame stream by the recorded slow frames linearly interpolated onto a
                    120 s grid inside each event's last 2 h. It tests that ttl-in-time, cancel at close - 0.5 h and fill binning work
                    at 2-minute cadence. Interpolated quotes are NOT data; nothing it prints is evidence.
  With --fine the order's life is TIME-based (ttl x slow_minutes after the post, as the seated bot's ttl = 2 slow ticks), not
  frame-counted; without --fine the output must equal v1 byte for byte (checked, see the .md).
Quote in any use: fine frames exist only from 2026-12-26 13:30Z and only for markets within 3 h of their close; Brent and natgas
closes with fine frames start Monday 2026-12-28 (energy is shut until 12-27 23:00Z). n = close days, nested rungs one bet.

P8 (flow and market making): would the post-only NO-bid maker of strategies/p8_flow/p8_brent_lasthour_maker.py
have been FILLED, and what would it have earned, on the last-hour shoulder of KXBRENTD and KXNATGASD?

Reads (never writes) data/ through engine.panel (quote frames, outcomes, perps) and data/episodes (the recorder's trade
prints). Deterministic; no network; stdout only.   Run: python3 -I research/notes/p8-lasthour-maker-fillsim-2026-12-26.py

What this adds to p8-lasthour-recorded-books-2026-12-26 (five horizons, one frame each, asking whether ANY print crossed an
improved level): it replays the bot's own eligible() / quote() / on_tick() logic frame by frame through the whole 0.5-1.6 h
window (every recorded frame, with ttl, keep / replace / cancel, held-position room), fills it with the engine's maker rule
from engine/broker.py (_hits, process_resting), settles it from panel.outcomes net of the fee from engine.fees, and reads the
YES mid and the perp after each fill.

Replay clock. Recorded frames are the SLOW ticks (30 min). The seated bot would be fast (a decision every 120 s). The quote
logic is run only at recorded frames (nothing between them is recorded). An order lives ttl = 2 slow ticks, is kept while the
same price is wanted, is replaced when the wanted price changes (new queue position), and is cancelled when the rung stops
qualifying: at the next recorded frame, or at close - 30 min if that is earlier (a fast bot's first tick below h_lo = 0.5 h
would cancel it). Fills are processed in 120 s bins from the post time (the engine floors 0.5 x print per fast tick, so
fractions do not add up across ticks). No look-ahead: a decision at frame T uses only the frame at T and fills booked before T.
"""
import gzip
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402
from engine import fees as FEES  # noqa: E402

DATA = os.path.join(ROOT, "data")
CFG = json.load(open(os.path.join(ROOT, "config", "fund.json")))
SERIES = ["KXBRENTD", "KXNATGASD"]
PERP_OF = {"KXBRENTD": "P:KXBRENTFUTURE", "KXNATGASD": "P:KXHHGASFUTURE"}
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--fine", action="store_true")
_ap.add_argument("--from-close", default="2026-12-19")
_ap.add_argument("--to-close", default="2026-12-26")
_ap.add_argument("--selftest-upsample", action="store_true")
ARGS = _ap.parse_args()
def _d(x):
    return datetime.strptime(x, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
FROM_CLOSE = _d(ARGS.from_close)
CUTOFF_CLOSE = _d(ARGS.to_close)    # v1: 2026-12-26 00:00 UTC (1798243200): only events closed before this and fully settled
SLOW_S = float(CFG["tick"]["slow_minutes"]) * 60.0
TICK_S = 120.0                       # fast tick spacing (config/fund.json tick.fast_seconds)
PRINT_FRACTION = CFG["execution"].get("maker_print_fraction", 0.5)

BOT = {"mid_lo": 0.10, "mid_hi": 0.25, "max_spread": 0.05, "h_lo": 0.5, "h_hi": 1.6, "shrink": 0.5, "min_margin": 0.04,
       "improve_ticks": 3, "lots": 10, "max_rungs": 2, "event_cap": 20.0, "ttl": 2}


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d %H:%M")


def hdr(t):
    print()
    print("=" * 118)
    print(t)
    print("=" * 118)


def table(rows, head):
    rows = [[str(c) for c in r] for r in rows]
    head = [str(c) for c in head]
    w = [max([len(head[i])] + [len(r[i]) for r in rows]) for i in range(len(head))]
    print("  ".join(head[i].ljust(w[i]) for i in range(len(head))))
    print("  ".join("-" * w[i] for i in range(len(head))))
    for r in rows:
        print("  ".join(r[i].ljust(w[i]) for i in range(len(head))))


def sfx(mid):
    return mid.split("-", 2)[-1]


def evname(e):
    return e.split("-", 1)[1]


# ------------------------------------------------------------------------------------------------ load frames
FRAMES = []                       # (ts, {rung id: record}, perps) for every recorded frame
EVENTS = {}                       # event -> {series, close, ids}
def _stream():
    if ARGS.selftest_upsample:
        yield from _upsampled()
    else:
        yield from panel.frames(DATA, fine=ARGS.fine)


def _upsampled():
    """MECHANICS CHECK ONLY: slow frames, plus linearly interpolated copies every 120 s inside each pair of slow frames that
    brackets the last 2 h of a close. Not data."""
    prev = None
    for fr in panel.frames(DATA):
        if prev is not None and 0 < fr["ts"] - prev["ts"] <= 3600:
            pm = {m["id"]: m for m in prev["markets"]}
            t = prev["ts"] + 120.0
            while t < fr["ts"] - 1e-6:
                w = (t - prev["ts"]) / (fr["ts"] - prev["ts"])
                rows = []
                for m in fr["markets"]:
                    q = pm.get(m["id"])
                    if not q or m.get("close") is None or not (0 < m["close"] - t <= 2 * 3600):
                        continue
                    r = dict(m)
                    for k in ("yb", "ya", "nb", "na"):
                        if q.get(k) is not None and m.get(k) is not None:
                            r[k] = round(q[k] + w * (m[k] - q[k]), 4)
                    rows.append(r)
                yield {"ts": t, "ok": True, "fine": 1, "markets": rows, "perps": {}}
                t += 120.0
        yield fr
        prev = fr


_last_full = [-1e18]
for fr in _stream():
    if fr.get("fine"):
        if fr["ts"] - _last_full[0] < 30.0:      # a full frame of the same tick already carries these markets
            continue
    else:
        _last_full[0] = fr["ts"]
    rec = {}
    for m in fr["markets"]:
        if m.get("series") in SERIES:
            rec[m["id"]] = m
            e = EVENTS.setdefault(m["event"], {"series": m["series"], "close": m["close"], "ids": set()})
            e["ids"].add(m["id"])
    FRAMES.append((fr["ts"], rec, fr.get("perps") or {}))
FRAMES.sort(key=lambda x: x[0])
OUT = panel.outcomes(DATA)

SEL = sorted((e for e, v in EVENTS.items() if FROM_CLOSE <= v["close"] < CUTOFF_CLOSE and all(i in OUT for i in v["ids"])),
             key=lambda e: (EVENTS[e]["series"], EVENTS[e]["close"]))
UNSEL = sorted(e for e in EVENTS if e not in SEL)
FRAMES = [x for x in FRAMES if x[0] < CUTOFF_CLOSE + 86400]       # fixed span so the output does not move as the ledger grows

# ------------------------------------------------------------------------------------------------ load the tape
TICKER = {}
for e in SEL:
    for i in EVENTS[e]["ids"]:
        TICKER[i[2:]] = i
PRINTS = defaultdict(dict)        # rung id -> {(ts, yp, n, side): None}  (de-duplicated across steps)
RAW_N, DUP_N = 0, 0
for d in sorted(Path(DATA, "episodes").iterdir()):
    p = d / "steps.jsonl.gz"
    if not p.exists():
        continue
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            s = json.loads(ln)
            for t in s.get("trades") or []:
                rid = TICKER.get(t["t"])
                if rid is None:
                    continue
                RAW_N += 1
                k = (round(t["ts"], 6), t["yp"], t["n"], t["side"])
                if k in PRINTS[rid]:
                    DUP_N += 1
                PRINTS[rid][k] = None
TAPE = {rid: sorted(ks) for rid, ks in PRINTS.items()}        # each print = (ts, yes price, contracts, taker side)


def prints_in(rid, t0, t1):
    """prints of one rung with t0 < ts <= t1"""
    return [p for p in TAPE.get(rid, []) if t0 < p[0] <= t1]


# ------------------------------------------------------------------------------------------------ the bot's logic
def eligible(m, now, P):
    """strategies/p8_flow/p8_brent_lasthour_maker.py eligible(), on a recorded market record. YES mid or None."""
    if m.get("status") != "active" or m.get("close") is None or m["close"] <= now:
        return None
    s = m.get("strike") or {}
    if s.get("type") != "greater" or s.get("floor") is None:
        return None
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
        return None
    if ya - yb > float(P["max_spread"]) + 1e-9:
        return None
    h = (m["close"] - now) / 3600.0
    if not (float(P["h_lo"]) <= h <= float(P["h_hi"])):
        return None
    mid = (yb + ya) / 2.0
    if not (float(P["mid_lo"]) <= mid < float(P["mid_hi"])):
        return None
    return mid


def cost_per(m, px):
    return px + FEES.fee(CFG, m, px, 100, True) / 100.0


def quote(m, fair_yes, P):
    """the bot's quote(): NO bid price or None"""
    tk = float(m.get("tick") or 0.01)
    nb = m.get("nb") if m.get("nb") is not None else round(1.0 - m["ya"], 4)
    na = m.get("na") if m.get("na") is not None else round(1.0 - m["yb"], 4)
    if nb is None or na is None or nb <= 0.0:
        return None
    ceil = 1.0 - fair_yes - float(P["min_margin"])
    ceil -= cost_per(m, ceil) - ceil
    ceil = math.floor(ceil / tk + 1e-9) * tk
    room = round((na - nb) / tk)
    px = nb + tk if room >= int(P["improve_ticks"]) else nb
    px = round(min(px, ceil), 4)
    if px < nb - 1e-9 or px >= na - 1e-9 or px <= 0.0:
        return None
    return px


def funnel(ms, now, P):
    c = dict(rungs=0, two=0, band=0, band_sp=0, elig=0)
    for m in ms:
        c["rungs"] += 1
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            continue
        c["two"] += 1
        mid = (yb + ya) / 2.0
        if P["mid_lo"] <= mid < P["mid_hi"]:
            c["band"] += 1
            if ya - yb <= P["max_spread"] + 1e-9:
                c["band_sp"] += 1
        if eligible(m, now, P) is not None:
            c["elig"] += 1
    return c


# ------------------------------------------------------------------------------------------------ the engine's maker fill rule
def hits(limit, pr):
    """engine/broker.py _hits for a NO bid (bside N): (hit, at_level). print = (ts, yes price, n, taker side)."""
    px = round(1.0 - pr[1], 6)                    # print price in the NO token
    if pr[3] != "yes" or px > limit + 1e-6:       # a NO bid is hit by a taker BUYING yes
        return False, False
    return True, abs(px - limit) < 1e-6


def fill_order(o, edges, mode):
    """process the order against prints in (o.ts, edges...]; mutate o (qty, q_ahead, ts); return [(print ts, take, limit)].
    mode 'engine': 0.5 x print, queue ahead eaten by at-level prints, whole lots per 120 s bin.
    mode 'generous': every yes-side print at or through the limit counts in full, no queue, no floor (a bound on the tape)."""
    fills = []
    t_prev = o["ts"]
    min_take = 1.0 if mode == "engine" else 1e-9
    for t_edge in edges:
        if o["qty"] < min_take:
            break
        got, last = 0.0, None
        for pr in prints_in(o["rid"], t_prev, t_edge):
            hit, at = hits(o["limit"], pr)
            if not hit:
                continue
            if mode == "generous":
                got += min(pr[2], o["qty"] - got)
                last = pr[0]
                continue
            avail = PRINT_FRACTION * float(pr[2])
            if at:
                q = o["q_ahead"]
                if q >= avail:
                    o["q_ahead"] = q - avail
                    continue
                avail -= q
                o["q_ahead"] = 0.0
            share = min(avail, max(0.0, o["qty"] - got))
            if share > 0:
                got += share
                last = pr[0]
        t_prev = t_edge
        take = math.floor(min(o["qty"], got) + 1e-9) if mode == "engine" else min(o["qty"], got)
        if take >= min_take:
            o["qty"] -= take
            fills.append((last, take, o["limit"]))
    o["ts"] = max(o["ts"], t_prev)
    return fills


def fill_edges(t0, stop, include_stop):
    """fast-tick bin edges after t0: t0 + 120 j below `stop`, then `stop` itself if the order is still alive at that tick."""
    edges, j = [], 1
    while t0 + TICK_S * j < stop - 1e-9:
        edges.append(t0 + TICK_S * j)
        j += 1
    if include_stop and stop > t0:
        edges.append(stop)
    return edges


# ------------------------------------------------------------------------------------------------ replay one event
def replay(event, P, mode):
    ev = EVENTS[event]
    close = ev["close"]
    frames = [(ts, rec, per) for ts, rec, per in FRAMES if any(i in rec for i in ev["ids"]) and ts < close]
    deadline = close - 3600.0 * P["h_lo"]          # first fast tick below h_lo cancels what rests
    pos = {}                                       # rung id -> [qty, cost]
    resting = {}                                   # rung id -> order
    orders, fills_out, ledger = [], [], []

    def book_fill(o, rid, ts_f, take, L):
        p = pos.setdefault(rid, [0.0, 0.0])
        p[0] += take
        p[1] += take * L
        o["filled"] = o.get("filled", 0.0) + take
        fills_out.append(dict(event=event, rid=rid, post_ts=o["post_ts"], fill_ts=ts_f, qty=take, limit=L, order=o))

    done = 1.0 if mode == "engine" else 1e-9
    for fi, (T, rec, per) in enumerate(frames):
        # 1. maker fills since the last tick, for orders alive at this tick (expiry comes before this tick's prints)
        for rid, o in sorted(resting.items()):
            expired = (T >= o["exp_ts"] - 1e-6) if ARGS.fine or ARGS.selftest_upsample else (fi >= o["exp_fi"])
            if not expired and T <= deadline:
                edges = fill_edges(o["ts"], T, True)
            else:
                edges = fill_edges(o["ts"], min(T, deadline), False)
            for ts_f, take, L in fill_order(o, edges, mode):
                book_fill(o, rid, ts_f, take, L)
            if expired:
                o["end"] = "expired"
                del resting[rid]
            elif o["qty"] < done:
                o["end"] = "filled"
                del resting[rid]
        # 2. the strategy at this tick, from this frame only
        rows = sorted(((rid, m) for rid, m in rec.items() if rid in ev["ids"]), key=lambda x: x[0])
        el = []
        for rid, m in rows:
            mid = eligible(m, T, P)
            if mid is not None:
                el.append((mid, rid, m))
        ledger.append((T, funnel([m for _, m in rows], T, P)))
        want = {}
        if el:
            held_n = sum(q for q, _ in pos.values())
            held_cost = sum(c for _, c in pos.values())
            n_room = P["lots"] * P["max_rungs"] - held_n
            d_room = P["event_cap"] - held_cost
            el.sort(key=lambda t: -t[0])
            for mid, rid, m in el[: int(P["max_rungs"])]:
                fair = round(float(P["shrink"]) * mid, 4)
                px = quote(m, fair, P)
                if px is None:
                    continue
                have = pos.get(rid, [0.0, 0.0])[0]
                cost = cost_per(m, px)
                qty = int(min(P["lots"] - have, n_room, math.floor(d_room / cost + 1e-9)))
                if qty < 1:
                    continue
                n_room -= qty
                d_room -= qty * cost
                want[rid] = (px, qty, fair, m, mid)
        for rid, o in list(resting.items()):
            w = want.get(rid)
            if w is None or abs(o["limit"] - w[0]) > 1e-9 or o["qty"] > w[1] + 1e-9:
                o["end"] = "cancelled"
                del resting[rid]
        for rid, (px, qty, fair, m, mid) in sorted(want.items()):
            if rid in resting and abs(resting[rid]["limit"] - px) <= 1e-9 and resting[rid]["qty"] <= qty + 1e-9:
                continue                                           # same price: keep the queue position and the expiry
            nb = m.get("nb") if m.get("nb") is not None else round(1.0 - m["ya"], 4)
            na = m.get("na") if m.get("na") is not None else round(1.0 - m["yb"], 4)
            improve = px > nb + 1e-9
            q_ahead = 0.0 if improve else float(m.get("yas") or 0.0)   # NO bid size at nb = YES ask size (nbs = yas)
            o = dict(rid=rid, event=event, fi=fi, post_ts=T, ts=T, exp_fi=fi + int(P["ttl"]), exp_ts=T + int(P["ttl"]) * SLOW_S, limit=px, qty=float(qty),
                     qty0=qty, q_ahead=q_ahead, q0=q_ahead, improve=improve, yb=m["yb"], ya=m["ya"], mid=mid, nb=nb,
                     na=na, h=(close - T) / 3600.0, fair=fair, end="open")
            resting[rid] = o
            orders.append(o)
    # after the last recorded frame nothing is recorded: what still rests runs to close - 30 min (no later frame to expire it)
    for rid, o in sorted(resting.items()):
        for ts_f, take, L in fill_order(o, fill_edges(o["ts"], deadline, False), mode):
            book_fill(o, rid, ts_f, take, L)
        o["end"] = "ran to close-0.5h"
    return frames, orders, fills_out, ledger


def mid_of(rec, rid):
    m = rec.get(rid)
    if m is None or m.get("yb") is None or m.get("ya") is None:
        return None
    return (m["yb"] + m["ya"]) / 2.0


def perp_mid(per, pid):
    q = per.get(pid)
    if not q:
        return None
    b, a = q.get("bid"), q.get("ask")
    return (b + a) / 2.0 if b and a else q.get("mark")


def market_record(rid):
    for _, rec, _ in FRAMES:
        if rid in rec:
            return rec[rid]


def settle(fill):
    yes = float(OUT[fill["rid"]][0])
    fee = FEES.fee(CFG, market_record(fill["rid"]), fill["limit"], fill["qty"], True)
    gross = fill["qty"] * ((1.0 - yes) - fill["limit"])
    return yes, gross, fee, gross - fee


# ------------------------------------------------------------------------------------------------ report
def run_variant(label, P, mode, detail):
    hdr(label)
    all_orders, all_fills = [], []
    for series in SERIES:
        evs = [e for e in SEL if EVENTS[e]["series"] == series]
        rows_a = []
        for e in evs:
            frames, orders, fills, ledger = replay(e, P, mode)
            all_orders += orders
            all_fills += fills
            win = [(T, c) for T, c in ledger if P["h_lo"] <= (EVENTS[e]["close"] - T) / 3600.0 <= P["h_hi"]]
            rows_a.append((e, len(win), sum(1 for _, c in win if c["elig"] > 0), len({o["post_ts"] for o in orders}),
                           len({o["rid"] for o in orders}), len(orders), sum(o["qty0"] for o in orders), len(fills),
                           sum(f["qty"] for f in fills)))
        print(f"\n--- {series}: (a)/(b) per event.  elig frames = recorded frames in the window with >= 1 in-band two-sided rung")
        table([[evname(r[0]), utc(EVENTS[r[0]]["close"]), r[1], r[2], r[3], r[4], r[5], r[6], r[7], f"{r[8]:g}"] for r in rows_a],
              ["event", "close UTC", "frames in window", "elig frames", "frames w/ order", "rungs quoted", "orders", "lots posted",
               "fill events", "lots filled"])
        print(f"{series}: events with >= 1 eligible frame {sum(1 for r in rows_a if r[2] > 0)} of {len(rows_a)}; events with >= 1 order "
              f"posted {sum(1 for r in rows_a if r[5] > 0)}; events with >= 1 simulated fill {sum(1 for r in rows_a if r[7] > 0)}; "
              f"eligible frames {sum(r[2] for r in rows_a)} of {sum(r[1] for r in rows_a)} frames in window; orders "
              f"{sum(r[5] for r in rows_a)}; lots posted {sum(r[6] for r in rows_a)}; lots filled {sum(r[8] for r in rows_a):g}")
    print("\n(d) settlement of every simulated fill (fee from engine.fees with the market's own fee tuple, maker=True)")
    if not all_fills:
        print("no simulated fills in this variant.")
    else:
        rows, pnl, wins, losses = [], 0.0, 0, 0
        for f in sorted(all_fills, key=lambda x: (x["event"], x["fill_ts"], x["rid"])):
            yes, gross, fee, net = settle(f)
            pnl += net
            wins += net > 0
            losses += net <= 0
            rows.append([evname(f["event"]), sfx(f["rid"]), utc(f["fill_ts"]), f"{f['qty']:g}", f"{f['limit']:.2f}",
                         f"{yes:g}", f"{gross:+.2f}", f"{fee:.2f}", f"{net:+.2f}"])
        table(rows, ["event", "rung", "fill UTC", "lots", "NO limit", "YES payout", "gross $", "fee $", "net $"])
        print(f"fills {len(all_fills)} (lots {sum(f['qty'] for f in all_fills):g}); winners {wins}; losers {losses}; net P&L ${pnl:+.2f}")
    if detail:
        print("\n(b) every order the replay posts: the exact price the bot would rest (post-only NO bid), lots, queue ahead at the post")
        rows = []
        for o in sorted(all_orders, key=lambda x: (x["event"], x["post_ts"], x["rid"])):
            rows.append([evname(o["event"]), sfx(o["rid"]), utc(o["post_ts"]), f"{o['h']:.2f}", f"{o['yb']:.2f}/{o['ya']:.2f}",
                         f"{o['nb']:.2f}/{o['na']:.2f}", "IMPROVE" if o["improve"] else "JOIN", f"{o['limit']:.2f}", f"{o['qty0']}",
                         f"{o['q0']:.2f}", f"{o.get('filled', 0.0):g}", o["end"]])
        table(rows, ["event", "rung", "post UTC", "h", "YES bid/ask", "NO bid/ask", "kind", "NO limit", "lots", "queue ahead", "filled",
                     "ended"])
    return all_orders, all_fills


def order_tape_table(orders):
    print("For each order the NOMINAL life = post frame to the earlier of its expiry frame (post + 2 frames, or the last frame) and")
    print("close - 30 min. 'yes-side prints' = prints where a taker BOUGHT YES (the only prints that can hit a NO bid). 'at/through' =")
    print("those with YES price >= 1 - limit (our level or better for the seller); 'of which at' = exactly at our level. 'any prints' =")
    print("every print of the rung in the life. dvol = change of the rung's recorded lifetime volume over the same frames (contracts).")
    rows = []
    for o in sorted(orders, key=lambda x: (x["event"], x["post_ts"], x["rid"])):
        close = EVENTS[o["event"]]["close"]
        frames = [(ts, rec) for ts, rec, _ in FRAMES if o["rid"] in rec and ts < close]
        idx = [i for i, (ts, _) in enumerate(frames) if abs(ts - o["post_ts"]) < 1e-6][0]
        t_end = min(frames[min(idx + 2, len(frames) - 1)][0], close - 1800.0)
        e_i = max(i for i, (ts, _) in enumerate(frames) if ts <= t_end + 1e-6)
        v0, v1 = frames[idx][1][o["rid"]].get("vol"), frames[e_i][1][o["rid"]].get("vol")
        pr = prints_in(o["rid"], o["post_ts"], t_end)
        yes_pr = [p for p in pr if p[3] == "yes"]
        thr = [p for p in yes_pr if round(1.0 - p[1], 6) <= o["limit"] + 1e-6]
        at = [p for p in thr if abs(round(1.0 - p[1], 6) - o["limit"]) < 1e-6]
        # tape-free check from the frames themselves: a frame whose lifetime volume rose since the previous frame and whose last
        # trade price is at or above our YES offer price Y = 1 - limit says something traded at or through our level in that interval
        # (our offer rests only while the best YES bid is below Y, so a trade at yp >= Y is a buyer lifting asks up to our offer or beyond)
        Y = round(1.0 - o["limit"], 4)
        n_at = n_thr = 0
        for k in range(idx + 1, e_i + 1):
            ra, rb = frames[k - 1][1][o["rid"]], frames[k][1][o["rid"]]
            if rb.get("vol") is not None and ra.get("vol") is not None and rb["vol"] > ra["vol"] and rb.get("last") is not None:
                n_at += rb["last"] >= Y - 1e-9
                n_thr += rb["last"] > Y + 1e-9
        rows.append([evname(o["event"]), sfx(o["rid"]), utc(o["post_ts"]), f"{o['limit']:.2f}", f"{o['q0']:.2f}",
                     f"{(t_end - o['post_ts']) / 60:.0f}", f"{sum(p[2] for p in pr):.1f}", f"{sum(p[2] for p in yes_pr):.1f}",
                     f"{sum(p[2] for p in thr):.1f}", f"{sum(p[2] for p in at):.1f}",
                     "-" if v0 is None or v1 is None else f"{v1 - v0:.1f}", n_at, n_thr])
    table(rows, ["event", "rung", "post UTC", "NO limit", "queue", "life min", "any prints", "yes-side prints", "at/through", "of which at",
                 "dvol", "frames last>=Y", "frames last>Y"])
    print("frames last>=Y / last>Y: tape-free check, number of frames in the life (after the post) where the rung's volume rose and its")
    print("recorded last trade price was at or above (resp. strictly above) our YES offer price Y = 1 - limit.")
    print("\nevery yes-side print at or through the limit of a V0 order, in its life (this is what the fill rests on):")
    rows = []
    for o in sorted(orders, key=lambda x: (x["event"], x["post_ts"], x["rid"])):
        close = EVENTS[o["event"]]["close"]
        frames = [(ts, rec) for ts, rec, _ in FRAMES if o["rid"] in rec and ts < close]
        idx = [i for i, (ts, _) in enumerate(frames) if abs(ts - o["post_ts"]) < 1e-6][0]
        t_end = min(frames[min(idx + 2, len(frames) - 1)][0], close - 1800.0)
        for p in prints_in(o["rid"], o["post_ts"], t_end):
            if p[3] == "yes" and round(1.0 - p[1], 6) <= o["limit"] + 1e-6:
                rows.append([evname(o["event"]), sfx(o["rid"]), f"{o['limit']:.2f}", datetime.fromtimestamp(p[0], timezone.utc).strftime("%m-%d %H:%M:%S"),
                             f"{p[1]:.2f}", f"{p[2]:.2f}", p[3]])
    if rows:
        table(rows, ["event", "rung", "NO limit", "print UTC", "yes price", "contracts", "taker side"])
    else:
        print("none")


def coverage():
    hdr("TAPE COVERAGE: how much of the traded volume does the recorded tape hold?")
    print("Traded volume = change of the rung's recorded lifetime `vol` between consecutive frames. Tape = sum of recorded prints (`n`)")
    print("with frame_a < ts <= frame_b, de-duplicated across steps. Intervals between consecutive frames from close - 1.6 h - 30 min to close.")
    print(f"Prints read for the {len(SEL)} selected events: {RAW_N} rows, {DUP_N} exact duplicates across steps removed.")
    for series in SERIES:
        rows = []
        for e in [x for x in SEL if EVENTS[x]["series"] == series]:
            ev = EVENTS[e]
            close = ev["close"]
            fr = [(ts, rec) for ts, rec, _ in FRAMES if close - 1.6 * 3600 - 1900 <= ts < close]
            dv_all = tp_all = dv_band = tp_band = 0.0
            n_dv = n_miss = n_tp = 0
            for (ta, ra), (tb, rb) in zip(fr, fr[1:]):
                for rid in sorted(ev["ids"]):
                    if rid not in ra or rid not in rb:
                        continue
                    va, vb = ra[rid].get("vol"), rb[rid].get("vol")
                    if va is None or vb is None:
                        continue
                    dv = max(0.0, vb - va)
                    tp = sum(p[2] for p in prints_in(rid, ta, tb))
                    dv_all += dv
                    tp_all += tp
                    n_dv += dv > 0
                    n_miss += dv > 0 and tp == 0
                    n_tp += tp > 0
                    mid = mid_of(ra, rid)
                    if mid is not None and 0.10 <= mid < 0.25:
                        dv_band += dv
                        tp_band += tp
            rows.append([evname(e), dv_all, tp_all, dv_band, tp_band, n_dv, n_miss, n_tp])
        print(f"\n--- {series}")
        table([[r[0], f"{r[1]:.0f}", f"{r[2]:.0f}", "-" if r[1] == 0 else f"{100 * r[2] / r[1]:.0f}%", f"{r[3]:.0f}", f"{r[4]:.0f}",
                "-" if r[3] == 0 else f"{100 * r[4] / r[3]:.0f}%", r[5], r[6], r[7]] for r in rows],
              ["event", "dvol all rungs", "tape all", "cover", "dvol band rungs", "tape band", "cover", "rung-intervals dvol>0",
               "of them tape = 0", "rung-intervals tape>0"])
        sa, st = sum(r[1] for r in rows), sum(r[2] for r in rows)
        sb, sbt = sum(r[3] for r in rows), sum(r[4] for r in rows)
        print(f"{series} total: dvol {sa:.0f}, tape {st:.0f} ({100 * st / sa if sa else 0:.0f}%); rungs with YES mid in [0.10, 0.25) at the "
              f"interval start: dvol {sb:.0f}, tape {sbt:.0f} ({100 * sbt / sb if sb else 0:.0f}%); rung-intervals with volume but no "
              f"print {sum(r[6] for r in rows)} of {sum(r[5] for r in rows)}")


def adverse(fills, orders):
    hdr("(e) ADVERSE SELECTION: YES mid of the rung and the perp in the frames before and after each V0 fill")
    print("sign: the maker is SHORT YES, so a positive dMid (YES mid up after the fill) is adverse; the perp is KXBRENTFUTURE for Brent rungs")
    print("and KXHHGASFUTURE for gas rungs (mid of bid/ask at the frame, % change from the last frame at or before the fill).")
    rows = []
    for f in sorted(fills, key=lambda x: (x["event"], x["fill_ts"], x["rid"])):
        ev = EVENTS[f["event"]]
        pid = PERP_OF[ev["series"]]
        frames = [(ts, rec, per) for ts, rec, per in FRAMES if f["rid"] in rec and ts < ev["close"]]
        before = [x for x in frames if x[0] <= f["fill_ts"]]
        after = [x for x in frames if x[0] > f["fill_ts"]]
        b = before[-1]
        mb, pb = mid_of(b[1], f["rid"]), perp_mid(b[2], pid)
        line = [evname(f["event"]), sfx(f["rid"]), utc(f["fill_ts"]), f"{f['limit']:.2f}", "-" if mb is None else f"{mb:.3f}",
                "-" if pb is None else f"{pb:.4f}"]
        for k in range(3):
            if k < len(after):
                ma, pa = mid_of(after[k][1], f["rid"]), perp_mid(after[k][2], pid)
                line.append("-" if ma is None or mb is None else f"{(ma - mb) * 100:+.1f}c")
                line.append("-" if pa is None or pb is None else f"{100 * (pa / pb - 1):+.2f}%")
            else:
                line += ["(close)", "(close)"]
        rows.append(line)
    if rows:
        table(rows, ["event", "rung", "fill UTC", "NO limit", "YES mid before", "perp mid before", "dMid +1 frame", "dPerp +1", "dMid +2",
                     "dPerp +2", "dMid +3", "dPerp +3"])
    print(f"n = {len(rows)} simulated fills in {len({r[0] for r in rows})} events: " + ("no read." if len(rows) < 8 else "see table."))
    print("\nFill-free reference, NOT conditional on a fill: YES mid of every posted rung at the post frame vs the next frames, cents.")
    rows = []
    for o in sorted(orders, key=lambda x: (x["event"], x["post_ts"], x["rid"])):
        ev = EVENTS[o["event"]]
        frames = [(ts, rec, per) for ts, rec, per in FRAMES if o["rid"] in rec and ts < ev["close"]]
        b = [x for x in frames if abs(x[0] - o["post_ts"]) < 1e-6][0]
        after = [x for x in frames if x[0] > o["post_ts"]]
        mb = mid_of(b[1], o["rid"])
        line = [ev["series"], evname(o["event"]), sfx(o["rid"]), utc(o["post_ts"]), f"{mb:.3f}"]
        for k in range(3):
            ma = mid_of(after[k][1], o["rid"]) if k < len(after) else None
            line.append("(close)" if k >= len(after) else ("-" if ma is None else f"{(ma - mb) * 100:+.1f}c"))
        rows.append(line)
    table(rows, ["series", "event", "rung", "post UTC", "mid at post", "+1 frame", "+2", "+3"])
    d = [float(r[5][:-1]) for r in rows if r[5] not in ("-", "(close)")]
    if d:
        print(f"first-frame drift of the posted rungs: n = {len(d)} orders (nested rungs of one event are one bet, so the events are fewer), "
              f"mean {sum(d) / len(d):+.2f}c, up {sum(1 for x in d if x > 0)}, down {sum(1 for x in d if x < 0)}, flat {sum(1 for x in d if x == 0)}")


def settlement_of_posted(orders):
    hdr("WHAT THE POSTED RUNGS WERE WORTH AT SETTLEMENT (descriptive; ignores whether the order was filled)")
    print("If an order at NO limit L had filled: pays (1 - YES payout) - L per contract. One row per distinct (rung, limit).")
    rows, seen, tot = [], set(), {}
    for o in sorted(orders, key=lambda x: (x["event"], x["post_ts"], x["rid"])):
        yes = float(OUT[o["rid"]][0])
        k = (o["rid"], o["limit"])
        if k in seen:
            continue
        seen.add(k)
        s = EVENTS[o["event"]]["series"]
        rows.append([s, evname(o["event"]), sfx(o["rid"]), f"{o['limit']:.2f}", f"{yes:g}", f"{(1 - yes) - o['limit']:+.2f}"])
        tot.setdefault(s, []).append((1 - yes) - o["limit"])
    table(rows, ["series", "event", "rung", "NO limit", "YES payout", "per contract $"])
    for s, v in sorted(tot.items()):
        print(f"{s}: {len(v)} distinct (rung, price) orders over {len({r[1] for r in rows if r[0] == s})} events, "
              f"mean {sum(v) / len(v):+.3f} per contract, {sum(1 for x in v if x < 0)} would have lost")


def main():
    hdr("0. INVENTORY")
    print(f"selected events (closed before 2026-12-26 00:00 UTC, every rung with a recorded outcome): {len(SEL)}")
    for s in SERIES:
        es = [e for e in SEL if EVENTS[e]["series"] == s]
        print(f"  {s}: n = {len(es)} close days: " + ", ".join(f"{evname(e)} ({utc(EVENTS[e]['close'])} UTC, {len(EVENTS[e]['ids'])} rungs)"
                                                              for e in es))
    print("not analysed (open or not settled): " + ", ".join(f"{EVENTS[e]['series']} {evname(e)}" for e in UNSEL))
    gaps = sorted(b - a for a, b in zip([t for t, _, _ in FRAMES], [t for t, _, _ in FRAMES][1:]))
    print(f"recorded frames in the panel carrying these series up to 2026-12-27: {len(FRAMES)}; spacing min {gaps[0] / 60:.0f} / median "
          f"{gaps[len(gaps) // 2] / 60:.1f} / max {gaps[-1] / 60:.0f} minutes")
    print("fee tuples seen on these rungs (['k', multiplier, maker flag]): " +
          ", ".join(sorted({json.dumps(m.get("fee")) for _, rec, _ in FRAMES for m in rec.values()})))
    print(f"engine maker rule: print fraction {PRINT_FRACTION}, fast tick {TICK_S:g} s; bot params {json.dumps(BOT, sort_keys=True)}")

    hdr("(a) FUNNEL: every recorded frame inside the 0.5-1.6 h window")
    print("rungs = rungs recorded; two = both sides quoted; band = YES mid in [0.10, 0.25); band+sp = and ya - yb <= 0.05; elig = and the bot's")
    print("eligible() (greater-than strike, active, in window); noq = of the top-2 eligible rungs by mid, how many get quote() = None.")
    for series in SERIES:
        rows = []
        for e in [x for x in SEL if EVENTS[x]["series"] == series]:
            ev = EVENTS[e]
            for T, rec, _ in FRAMES:
                if not any(i in rec for i in ev["ids"]) or T >= ev["close"]:
                    continue
                h = (ev["close"] - T) / 3600.0
                if not (BOT["h_lo"] <= h <= BOT["h_hi"]):
                    continue
                ms = [m for i, m in rec.items() if i in ev["ids"]]
                c = funnel(ms, T, BOT)
                els = sorted(((eligible(m, T, BOT), m) for m in ms if eligible(m, T, BOT) is not None), key=lambda t: -t[0])
                noq = sum(1 for mid, m in els[: BOT["max_rungs"]] if quote(m, round(BOT["shrink"] * mid, 4), BOT) is None)
                rows.append([evname(e), utc(T), f"{h:.2f}", c["rungs"], c["two"], c["band"], c["band_sp"], c["elig"], noq])
        print(f"\n--- {series}")
        table(rows, ["event", "frame UTC", "h to close", "rungs", "two-sided", "band", "band+sp", "elig", "noq"])
        print(f"{series}: frames in window {len(rows)}; frames with >= 1 eligible rung {sum(1 for r in rows if r[7] > 0)}; events with >= 1 "
              f"eligible frame {len({r[0] for r in rows if r[7] > 0})} of {len([x for x in SEL if EVENTS[x]['series'] == series])}")

    print("\nWhy Brent has no eligible rung: every rung of a KXBRENTD event with ANY quote (bid or ask) between 0.05 and 0.40 in the window frames")
    print("(yb/ya shown as bid/ask, '-' = no quote on that side; the bot needs both sides, mid in [0.10, 0.25), spread <= 0.05).")
    rows = []
    for e in [x for x in SEL if EVENTS[x]["series"] == "KXBRENTD"]:
        ev = EVENTS[e]
        for T, rec, _ in FRAMES:
            if T >= ev["close"] or not (BOT["h_lo"] <= (ev["close"] - T) / 3600.0 <= BOT["h_hi"]):
                continue
            for rid in sorted(ev["ids"]):
                m = rec.get(rid)
                if not m:
                    continue
                yb, ya = m.get("yb"), m.get("ya")
                if any(x is not None and 0.05 <= x <= 0.40 for x in (yb, ya)):
                    rows.append([evname(e), utc(T), sfx(rid), "-" if yb is None else f"{yb:.2f}", "-" if ya is None else f"{ya:.2f}",
                                 f"{m.get('ybs') or 0:g}", f"{m.get('yas') or 0:g}", f"{m.get('vol') or 0:g}"])
    table(rows, ["event", "frame UTC", "rung", "yb", "ya", "yb size", "ya size", "vol"])

    o0, f0 = run_variant("V0  THE BOT AS WRITTEN (improve_ticks 3), engine maker rule (0.5 x print, queue ahead, whole lots per 120 s tick)",
                         dict(BOT), "engine", True)
    hdr("(c) THE TAPE DURING EACH V0 ORDER'S LIFE")
    order_tape_table(o0)
    coverage()
    adverse(f0, o0)
    settlement_of_posted(o0)

    P2 = dict(BOT)
    P2["improve_ticks"] = 2
    o1, f1 = run_variant("V1  SENSITIVITY: improve_ticks 2 (the convention of the earlier books note), engine maker rule", P2, "engine", False)
    o2, f2 = run_variant("V2  UPPER BOUND ON THE TAPE: the bot as written; every yes-side print at or through the limit counts in full, "
                         "no queue, no 0.5, no floor", dict(BOT), "generous", False)
    hdr("SUMMARY TABLE (all variants)")
    rows = []
    for label, od, fl in (("V0 as written, engine rule", o0, f0), ("V1 improve_ticks 2, engine rule", o1, f1),
                          ("V2 as written, tape upper bound", o2, f2)):
        for series in SERIES:
            es = {e for e in SEL if EVENTS[e]["series"] == series}
            oo = [o for o in od if o["event"] in es]
            ff = [f for f in fl if f["event"] in es]
            nets = [settle(f)[3] for f in ff]
            rows.append([label, series, len(es), len({o["event"] for o in oo}), len(oo), len({f["event"] for f in ff}), len(ff),
                         f"{sum(f['qty'] for f in ff):.1f}", sum(1 for x in nets if x > 0), sum(1 for x in nets if x <= 0),
                         f"{sum(nets):+.2f}"])
    table(rows, ["variant", "series", "events", "events quoted", "orders", "events filled", "fill events", "lots filled", "winners",
                 "losers", "net $"])
    print("\nDone. All numbers above come from this script's run over data/ as synced; nothing in data/ was modified.")


main()
