#!/usr/bin/env python3
"""P4 / bot P4-07: is the 'last-hour shoulder premium' a QUOTE BOUNCE?  MEASUREMENT ONLY: no bot, no edge claimed.

Reproduce (about 10 s; read-only on data/, engine.panel and engine.fees only, no network, no account tools):
    python3 research/notes/p4-p407-flicker-2026-12-29.py > research/notes/p4-p407-flicker-2026-12-29.out.txt
(the backtest line quoted in the write-up is a separate command:
    python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_lasthour_shoulder.py --mode fine --days 3)

Question (desk trader): does the YES bid on a live rung of a daily KXAAAGASD / KXDIESELD ladder revert within 30
minutes after a move of 3c or more, so that P4-07's NO fills are paid by a bidder who is pulled rather than by retail
takers overpaying for lottery tickets?

Data: panel.frames(data, fine=True, start=2026-12-27, end=2026-12-29 11:45Z) restricted to the near-close frames (fine == 1, ok): one frame
per live tick, about 120 s apart.  They are two-minute QUOTES (top of book and displayed size), not trades: nothing here
says anything was traded at a price.  The full 30-minute frames carry the same quotes at the same instants on a slow
tick, so they are not added.  Events used: every KXAAAGASD / KXDIESELD event whose close is not after the last frame.

Definitions, all fixed BEFORE the first number was looked at (nothing tuned afterwards):
  * prices in whole cents; two-sided = bid and ask both quoted and ask > bid; mid = (bid + ask) / 2;  h = hours to close.
  * a frame is "linked" to the previous frame of the whole near-close tape when they are <= GAP = 200 s apart.
  * FLICKER (primary, pre-declared): at a frame t of a rung with two-sided quotes, YES mid <= 35c, 0.25 <= h <= 2.0,
    where the five frames t-5..t-1 are all linked to t and two-sided on that rung, and the YES BID at t is >= 3c above
    the median of the bids of those five frames ("med5").  One flicker per episode: a frame whose previous frame of the
    same rung was itself over the trigger line is the same flicker, not a new one.
  * FLICKER (alternative, ONE robustness check): the same rung/window/mid/history conditions, but the trigger is the
    YES bid at t >= 3c above the bid at t-1.
  * horizon: the first frame of the rung at or after t+10, t+20, t+30 minutes (frame TIME, never frame count); if that
    instant is after the close, the last frame before the close ("close frame") stands in ("at the close if sooner").
    The window is t .. min(t+30 min, close).  A flicker is DISCARDED when that window holds a gap over 200 s between
    consecutive frames of the tape, when the last frame is more than 200 s short of the window end, or when the rung
    is missing from a frame used.  Each discard is counted.
  * REVERTED at a horizon: the YES bid there is <= med5 of the flicker frame (a missing bid counts as 0).  Primary
    reading = reverted at the +30 frame (or the close frame if sooner); the 10/20 minute fractions and 'ever back
    within the window' are printed as well.
  * NO ask = 1 - YES bid (the price a taker pays for NO).  change in NO ask = NO ask later - NO ask at the flicker
    frame, in cents; positive = the NO got dearer = the bid fell back = what a seller of the premium wants.
  * unit of independence = the EVENT (one ladder close; its nested rungs are one bet).  Per-event numbers are averages
    over its flickers, and the pooled lines print both the flicker-weighted figure and the mean over events.
  * settlement: NO bought at the flicker-frame NO ask p, payoff 1 - (YES result), fee = taker fee of a 100-contract
    lot ceil(0.07 * 100 * p * (1-p)) cents / 100 contracts, from engine.fees.  Results from panel.outcomes(data);
    an event with no result is PENDING and is never filled in.
  * the bot's rule (strategies/p4_fuel/p4_aaa_lasthour_shoulder.py, read-only): a 'greater' rung, two-sided, spread
    <= 5c, YES mid 10-25c, 0.5 <= h <= 1.25, edge = 1 - 0.5*mid - NO ask - fee >= 0.03, NO ask <= 0.92,
    quantity <= 40% of the displayed YES bid size, once per event; it acts on slow ticks (the 30-minute full frames).
  * no significance test: with fewer than 10 independent events the verdict is CANNOT TELL whatever the numbers say
    (pre-declared).  Every table printed is a numbered cut and the total is printed at the end.
"""
import calendar
import collections
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import fees, panel  # noqa: E402

DATA = ROOT / "data"
SERIES = ("KXAAAGASD", "KXDIESELD")
START = calendar.timegm((2026, 12, 27, 0, 0, 0))
END = calendar.timegm((2026, 12, 29, 11, 45, 0))   # pinned so a rerun reproduces; frames after it are not used (every event used closed at 04:59Z, hours before)
GAP = 200.0
H_LO, H_HI = 0.25, 2.0
MID_MAX = 35          # cents
MOVE = 3              # cents
HORIZONS = (10, 20, 30)   # minutes
MIN_EVENTS = 10
CUTS = []


def cut(title):
    CUTS.append(title)
    print(f"\n[cut {len(CUTS)}] {title}")


def hms(ts):
    return time.strftime("%m-%d %H:%M:%S", time.gmtime(ts))


def cents(x):
    return None if x is None else int(round(float(x) * 100))


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


# --------------------------------------------------------------------------------------------- load
def load():
    T, slow, recs, meta = [], set(), collections.defaultdict(dict), {}
    for fr, src in panel.frames(str(DATA), fine=True, start=START, end=END, with_source=True):
        if not fr.get("ok", True):
            continue
        if not fr.get("fine"):
            slow.add(fr["ts"])          # a full 30-minute frame: a slow tick (the bot acts here)
            continue
        idx = len(T)
        T.append(fr["ts"])
        for m in fr["markets"]:
            if m.get("series") not in SERIES or m.get("status", "active") != "active":
                continue
            rid = m["id"]
            recs[rid][idx] = (cents(m.get("yb")), cents(m.get("ya")), float(m.get("ybs") or 0.0),
                              float(m.get("yas") or 0.0))
            if rid not in meta:
                st = m.get("strike") or {}
                meta[rid] = {"series": m["series"], "event": m["event"], "close": float(m["close"]),
                             "type": st.get("type"), "floor": st.get("floor"), "fee_mult": (m.get("fee") or ["k", 1.0])[1]}
    return T, slow, recs, meta


def two(s):
    return s is not None and s[0] is not None and s[1] is not None and s[1] > s[0]


def fee_pc(px, mult=1.0):
    """taker fee per contract on a 100-lot, dollars"""
    return fees.kalshi_fee(px, 100, mult) / 100.0


# --------------------------------------------------------------------------------------------- flickers
def raw_triggers(T, recs, meta, defn):
    """{rid: {idx: (ref_bid_cents, med5)}} for every frame where the trigger line is crossed (before dedupe, window)."""
    out = {}
    for rid, fr in recs.items():
        d = {}
        for i, s in fr.items():
            if i < 5 or not two(s):
                continue
            if any(T[j + 1] - T[j] > GAP for j in range(i - 5, i)):
                continue
            hist = [fr.get(j) for j in range(i - 5, i)]
            if not all(two(h) for h in hist):
                continue
            med = statistics.median([h[0] for h in hist])
            ref = med if defn == "med5" else hist[-1][0]
            if s[0] - ref >= MOVE:
                d[i] = (ref, med)
        out[rid] = d
    return out


def find_flickers(T, recs, meta, defn, last_ts):
    trig = raw_triggers(T, recs, meta, defn)
    flick, disc = [], collections.Counter()
    for rid, d in sorted(trig.items()):
        mt = meta[rid]
        if mt["close"] > last_ts:
            continue
        for i in sorted(d):
            s = recs[rid][i]
            h = (mt["close"] - T[i]) / 3600.0
            if not (H_LO <= h <= H_HI) or (s[0] + s[1]) / 2.0 > MID_MAX:
                continue
            if (i - 1) in d and T[i] - T[i - 1] <= GAP:     # same episode as the previous frame
                continue
            ref, med = d[i]
            f = {"rid": rid, "event": mt["event"], "series": mt["series"], "i": i, "t": T[i], "close": mt["close"],
                 "h": h, "bid": s[0], "ask": s[1], "bs": s[2], "as": s[3], "med": med, "ref": ref}
            hend = min(T[i] + 1800.0, mt["close"])
            before = [j for j in range(i, len(T)) if T[j] < mt["close"]]       # frames of the tape before the close
            cj = before[-1]                                                      # the close frame
            if mt["close"] - T[cj] > GAP:
                disc["no frame within 200 s of the close"] += 1
                continue
            # window frames: from t up to the first frame at or after the window end (that frame may be the +30 frame)
            js = [j for j in before if T[j] <= hend]
            nxt = [j for j in before if T[j] > hend]
            if nxt and hend < mt["close"] and T[js[-1]] < hend:
                js.append(nxt[0])
            if any(T[js[k + 1]] - T[js[k]] > GAP for k in range(len(js) - 1)) or (hend >= mt["close"] and mt["close"] - T[js[-1]] > GAP):
                disc["gap > 200 s in the next 30 min / to the close"] += 1
                continue
            vals, bad = {}, False
            for k in HORIZONS:
                tgt = T[i] + 60.0 * k
                cand = [j for j in before if T[j] >= tgt] if tgt <= mt["close"] else []
                j, atclose = (cand[0], False) if cand else (cj, True)
                r = recs[rid].get(j)
                if r is None:
                    bad = True
                    break
                vals[k] = (r[0] if r[0] is not None else 0, r[1], atclose, T[j])
            rc = recs[rid].get(cj)
            if bad or rc is None:
                disc["rung missing from a frame used"] += 1
                continue
            f["vals"] = vals
            f["close_bid"] = rc[0] if rc[0] is not None else 0
            f["close_t"] = T[cj]
            f["ever"] = any((recs[rid][j][0] if recs[rid][j][0] is not None else 0) <= med
                            for j in js if j > i and T[j] <= hend and recs[rid].get(j) is not None)
            f["full30"] = (T[i] + 1800.0 <= mt["close"])
            flick.append(f)
    return flick, disc, trig


def is_rev(f, k):
    return f["vals"][k][0] <= f["med"]


def d_no(f, k):
    """change in NO ask in cents from the flicker frame to horizon k (positive: NO got dearer)"""
    return f["bid"] - f["vals"][k][0]


def d_no_close(f):
    return f["bid"] - f["close_bid"]


def per_event(fl):
    g = collections.defaultdict(list)
    for f in fl:
        g[f["event"]].append(f)
    return g


def mean(x):
    return sum(x) / len(x) if x else float("nan")


def summarize(fl):
    """flicker-weighted and event-mean (events equal weight) summaries"""
    g = per_event(fl)
    rows = {}
    for e, fs in g.items():
        rows[e] = {"n": len(fs), "rev30": mean([is_rev(f, 30) for f in fs]), "d30": mean([d_no(f, 30) for f in fs]),
                   "dcl": mean([d_no_close(f) for f in fs]), "rev10": mean([is_rev(f, 10) for f in fs]),
                   "rev20": mean([is_rev(f, 20) for f in fs]), "ever": mean([f["ever"] for f in fs])}
    return rows


def print_event_table(fl, label):
    rows = summarize(fl)
    print(f"  {label}: n flickers {len(fl)}, n events with a flicker {len(rows)}")
    print("  event                  n  reverted@+30  reverted@+10  @+20  ever<=med  d(NO ask)->+30 c  d(NO ask)->close c")
    for e in sorted(rows):
        r = rows[e]
        print(f"  {e:<22} {r['n']:>2}  {r['rev30']*100:>10.0f}%  {r['rev10']*100:>10.0f}%  {r['rev20']*100:>4.0f}%"
              f"  {r['ever']*100:>8.0f}%  {r['d30']:>16.1f}  {r['dcl']:>17.1f}")
    if rows:
        print(f"  POOLED over flickers (n={len(fl)}): reverted@+30 {mean([is_rev(f,30) for f in fl])*100:.0f}%  "
              f"@+10 {mean([is_rev(f,10) for f in fl])*100:.0f}%  @+20 {mean([is_rev(f,20) for f in fl])*100:.0f}%  "
              f"ever {mean([f['ever'] for f in fl])*100:.0f}%  mean d(NO ask)->+30 {mean([d_no(f,30) for f in fl]):+.2f}c  "
              f"->close {mean([d_no_close(f) for f in fl]):+.2f}c")
        print(f"  MEAN OVER {len(rows)} EVENTS: reverted@+30 {mean([r['rev30'] for r in rows.values()])*100:.0f}%  "
              f"@+10 {mean([r['rev10'] for r in rows.values()])*100:.0f}%  @+20 {mean([r['rev20'] for r in rows.values()])*100:.0f}%  "
              f"ever {mean([r['ever'] for r in rows.values()])*100:.0f}%  mean d(NO ask)->+30 "
              f"{mean([r['d30'] for r in rows.values()]):+.2f}c  ->close {mean([r['dcl'] for r in rows.values()]):+.2f}c")
        print(f"  flickers with a full 30 min before the close: {sum(f['full30'] for f in fl)} of {len(fl)} "
              f"(the rest use the close frame as their +30)")


def print_flicker_detail(fl, label):
    print(f"  {label}: one line per flicker: bid/NO ask (c) at the flicker frame, then at +10, +20, +30 (a = the close frame "
          f"stands in), the close frame; R = bid <= med5 of the flicker frame")
    print("  rung (event suffix-strike)          time(UTC)   h    bid/ask  sz bid/ask  med5 | +10 bid/NO  | +20 bid/NO  | +30 bid/NO  | close bid/NO")
    for f in sorted(fl, key=lambda x: (x["event"], x["t"], x["rid"])):
        def cell(k):
            b, a, atc, _ = f["vals"][k]
            return f"{b:>3}/{100-b:<3}{'a' if atc else ' '}{'R' if b <= f['med'] else '.'}"
        print(f"  {f['rid'][2:]:<36} {hms(f['t'])[6:]:<10} {f['h']:.2f}  {f['bid']:>3}/{f['ask']:<3}  {f['bs']:>6.0f}/{f['as']:<6.0f} {f['med']:>4.0f} | "
              f"{cell(10)} | {cell(20)} | {cell(30)} | {f['close_bid']:>3}/{100-f['close_bid']:<3}{'R' if f['close_bid'] <= f['med'] else '.'}")


# --------------------------------------------------------------------------------------------- settlement
def settlement(fl, label, out, vals_by_event):
    cut(f"settlement of a NO bought at the flicker-frame ask, {label}, net of the taker fee (100-lot, rounded up)")
    g = per_event(fl)
    tot = []
    print("  event                  n   settle print   YES results (of n)   mean net per contract (c)   status")
    for e in sorted(g):
        fs = g[e]
        res = [out.get(f["rid"]) for f in fs]
        if any(r is None for r in res):
            print(f"  {e:<22} {len(fs):>2}   {'-':>12}   {'-':>18}   {'-':>26}   PENDING (no print yet; not guessed)")
            continue
        nets = []
        for f, r in zip(fs, res):
            p = (100 - f["bid"]) / 100.0
            nets.append((1.0 - r[0]) - p - fee_pc(p, meta_mult[f["rid"]]))
        tot.extend(nets)
        sv = vals_by_event.get(e)
        print(f"  {e:<22} {len(fs):>2}   {sv['v'] if sv else float('nan'):>12.4f}   {sum(1 for r in res if r[0] >= 0.5):>18}   "
              f"{mean(nets)*100:>26.2f}   settled")
    done = [e for e in g if all(out.get(f['rid']) is not None for f in g[e])]
    print(f"  settled events with flickers: {len(done)}; flickers in them: {len(tot)}; "
          f"mean net per contract over those flickers {mean(tot)*100:+.2f}c" if tot else "  no settled flicker")
    return


# --------------------------------------------------------------------------------------------- the bot's rule
def bot_rows(T, recs, meta, slow, last_ts):
    """every frame in which a rung is in the bot's cell, with the bot's own edge test; the bot's replay for once-per-event"""
    cell_rows, by_ev = [], collections.defaultdict(list)
    for rid, fr in recs.items():
        mt = meta[rid]
        if mt["close"] > last_ts or mt["type"] != "greater":
            continue
        for i, s in fr.items():
            h = (mt["close"] - T[i]) / 3600.0
            if not (0.5 <= h <= 1.25) or not two(s):
                continue
            yb, ya = s[0] / 100.0, s[1] / 100.0
            if round(ya - yb, 4) > 0.05 + 1e-9:
                continue
            mid = 0.5 * (yb + ya)
            if not (0.10 <= mid <= 0.25):
                continue
            no_ask = round(1.0 - yb, 4)
            fee = fee_pc(no_ask, mt["fee_mult"])
            edge = (1.0 - 0.5 * mid) - no_ask - fee
            row = {"rid": rid, "event": mt["event"], "i": i, "t": T[i], "h": h, "bid": s[0], "ask": s[1], "bs": s[2],
                   "as": s[3], "mid": mid, "no_ask": no_ask, "fee": fee, "edge": edge,
                   "pass": edge >= 0.03 and no_ask <= 0.92, "slow": T[i] in slow}
            cell_rows.append(row)
            by_ev[mt["event"]].append(row)
    return cell_rows, by_ev


def episodes(flick, T, recs):
    """{(rid, i): flicker index} for every frame inside a flicker episode: from the flicker frame while bid - ref >= 3c, linked"""
    inside = {}
    for n, f in enumerate(flick):
        rid, i = f["rid"], f["i"]
        j = i
        while True:
            s = recs[rid].get(j)
            if s is None or s[0] is None or s[0] - f["ref"] < MOVE:
                break
            inside[(rid, j)] = n
            if j + 1 >= len(T) or T[j + 1] - T[j] > GAP:
                break
            j += 1
    return inside


# --------------------------------------------------------------------------------------------- main
def main():
    T, slow, recs, meta = load()
    global meta_mult
    meta_mult = {rid: (m["fee_mult"] if m["fee_mult"] is not None else 1.0) for rid, m in meta.items()}
    last_ts = T[-1]
    events = sorted({m["event"] for m in meta.values() if m["close"] <= last_ts})
    ev_close = {m["event"]: m["close"] for m in meta.values()}
    out = panel.outcomes(str(DATA))
    import json
    sv = json.load(open(DATA / "meta" / "settle_values.json"))
    print("P4 / P4-07 flicker study.  Measurement only.  Two-minute QUOTES, not trades.")
    print(f"near-close frames {len(T)} from {hms(T[0])}Z to {hms(T[-1])}Z (last frame); full 30-minute ticks seen {len(slow)}")
    print(f"events with close <= last frame ({len(events)}): " + ", ".join(f"{e} (close {hms(ev_close[e])}Z)" for e in events))
    print(f"close days: {len({day_of(ev_close[e]) for e in events})}   rungs: {sum(1 for r in meta if meta[r]['event'] in events)}")
    pend = []
    for e in events:
        rs = [r for r in meta if meta[r]["event"] == e]
        have = sum(1 for r in rs if out.get(r) is not None)
        print(f"  {e}: results for {have} of {len(rs)} rungs; settle_values print: "
              f"{sv[e]['v'] if e in sv else 'PENDING (not recorded yet, never guessed)'}")
        if have < len(rs):
            pend.append(e)
    # sanity: results agree with the printed value
    bad = 0
    for e in events:
        if e in sv:
            for r in (r for r in meta if meta[r]["event"] == e):
                o = out.get(r)
                if o is not None and meta[r]["floor"] is not None and (1.0 if sv[e]["v"] > meta[r]["floor"] else 0.0) != o[0]:
                    bad += 1
    print(f"sanity: rungs whose recorded result disagrees with 'print > strike': {bad}")

    # ------------------------------------------------------------------------------- exposure
    cut("exposure: rung-frames that could carry a flicker (two-sided, mid <= 35c, 0.25-2.0 h, 5 linked two-sided frames before)")
    print("  event                   rungs  rung-frames   rungs ever two-sided in the window (any history)")
    for e in events:
        n_f, rs, rs_any = 0, set(), set()
        for rid in (r for r in meta if meta[r]["event"] == e):
            for i, s_ in recs[rid].items():
                h = (meta[rid]["close"] - T[i]) / 3600.0
                if not (H_LO <= h <= H_HI) or not two(s_) or (s_[0] + s_[1]) / 2.0 > MID_MAX:
                    continue
                rs_any.add(rid)
                if i >= 5 and all(T[j + 1] - T[j] <= GAP for j in range(i - 5, i)) and all(two(recs[rid].get(j)) for j in range(i - 5, i)):
                    n_f += 1
                    rs.add(rid)
        print(f"  {e:<22} {len(rs):>6} {n_f:>12} {len(rs_any):>10}")

    # ------------------------------------------------------------------------------- 1, 2
    res = {}
    for defn, label in (("med5", "PRIMARY (pre-declared): bid >= 3c above the trailing 5-frame median of the bid"),
                        ("prev", "ALTERNATIVE (one robustness check): bid >= 3c above the previous frame's bid")):
        fl, disc, trig = find_flickers(T, recs, meta, defn, last_ts)
        res[defn] = (fl, disc, trig)
        cut(f"flickers, {label}")
        print(f"  discarded (counted): {sum(disc.values())}" + "".join(f"\n    {v} x {k}" for k, v in disc.items()))
        print_event_table(fl, defn)
        if defn == "med5":
            cut("every primary flicker, quotes at flicker, +10, +20, +30 and the close")
            print_flicker_detail(fl, "primary")
        else:
            cut("every alternative flicker, quotes at flicker, +10, +20, +30 and the close")
            print_flicker_detail(fl, "alternative")

    # ------------------------------------------------------------------------------- 3
    cut("P4-07's entry rule on the recorded frames: the cell (YES mid 10-25c, spread <= 5c, 0.5-1.25 h), event by event")
    cell_rows, by_ev = bot_rows(T, recs, meta, slow, last_ts)
    inside = {d: episodes(res[d][0], T, recs) for d in ("med5", "prev")}
    print("  event                   frames in cell  rungs  slow ticks in cell  frames passing the bot's edge/px test")
    for e in events:
        rows = by_ev.get(e, [])
        print(f"  {e:<22} {len(rows):>14} {len({r['rid'] for r in rows}):>6} {len({r['t'] for r in rows if r['slow']}):>19} "
              f"{sum(1 for r in rows if r['pass']):>38}")
    print(f"  events with at least one rung in the cell: {sum(1 for e in events if by_ev.get(e))} of {len(events)}")
    cut("every frame that passes the whole rule (fill-eligible): was it part of a flicker (primary / alternative)?")
    print("  S = a slow tick (the bot acts), F1 = inside a primary flicker episode (bid still >= 3c over the frozen median),"
          " F2 = inside an alternative one")
    print("  rung                              time(UTC)    h    bid/ask  bid size  edge   S F1 F2")
    n_el = n_sl = n_f1 = n_f2 = n_sf1 = 0
    for r in sorted((r for e in events for r in by_ev.get(e, []) if r["pass"]), key=lambda r: (r["event"], r["t"], r["rid"])):
        f1 = (r["rid"], r["i"]) in inside["med5"]
        f2 = (r["rid"], r["i"]) in inside["prev"]
        n_el += 1
        n_sl += r["slow"]
        n_f1 += f1
        n_f2 += f2
        n_sf1 += (r["slow"] and f1)
        print(f"  {r['rid'][2:]:<33} {hms(r['t'])[6:]:<10} {r['h']:.2f}  {r['bid']:>3}/{r['ask']:<3}  {r['bs']:>8.0f}  {r['edge']:.3f}  "
              f"{'S' if r['slow'] else '.'} {'F1' if f1 else '. '} {'F2' if f2 else '. '}")
    print(f"  fill-eligible frames {n_el}; on slow ticks {n_sl}; inside a primary flicker {n_f1} (of which slow {n_sf1}); "
          f"inside an alternative flicker {n_f2}")
    # replay of the once-per-event rule on slow ticks, to compare with scripts/backtest.py
    cut("replay of the bot's once-per-event choice on the slow ticks (to compare with the backtest's fills)")
    print("  event                  first slow tick passing   rung                       bid/ask  qty  NO price  part of F1/F2")
    for e in events:
        rows = sorted((r for r in by_ev.get(e, []) if r["pass"] and r["slow"]), key=lambda r: (r["t"], -r["edge"]))
        if not rows:
            print(f"  {e:<22} none")
            continue
        t0 = rows[0]["t"]
        r = max((x for x in rows if x["t"] == t0), key=lambda x: x["edge"])
        unit = r["no_ask"] + r["fee"]
        qty = min(int(math.floor(100.0 / unit)), int(math.floor(r["bs"] * 0.4)))
        print(f"  {e:<22} {hms(t0)[6:]:<24} {r['rid'][2:]:<26} {r['bid']:>3}/{r['ask']:<3}  {qty:>3}  {r['no_ask']:.2f}      "
              f"{'F1' if (r['rid'], r['i']) in inside['med5'] else '-'}/{'F2' if (r['rid'], r['i']) in inside['prev'] else '-'}")

    cut("the fill's own rung (KXAAAGASD-26DEC29-3.3300), every near-close frame from 03:30Z to the close")
    rid = "K:KXAAAGASD-26DEC29-3.3300"
    print("  time(UTC)   h     bid/ask   bid size / ask size   NO ask")
    for i in sorted(recs[rid]):
        if T[i] < calendar.timegm((2026, 12, 29, 3, 30, 0)) or T[i] >= meta[rid]["close"]:
            continue
        s_ = recs[rid][i]
        print(f"  {hms(T[i])[6:]:<10} {(meta[rid]['close'] - T[i]) / 3600.0:.2f}  {s_[0] if s_[0] is not None else '-':>4}/{s_[1] if s_[1] is not None else '-':<4}  "
              f"{s_[2]:>9.0f} / {s_[3]:<9.0f}  {100 - s_[0] if s_[0] is not None else '-'}")

    # ------------------------------------------------------------------------------- 4
    svals = {e: sv.get(e) for e in events}
    settlement(res["med5"][0], "primary flickers", out, svals)
    settlement(res["prev"][0], "alternative flickers", out, svals)
    print(f"  pending events (no result recorded): {', '.join(pend) if pend else 'none'}")
    ev_flick = {d: len({f['event'] for f in res[d][0]}) for d in res}
    print("\nSUMMARY")
    print(f"  close days {len({day_of(ev_close[e]) for e in events})}, events {len(events)}, primary flickers {len(res['med5'][0])} "
          f"in {ev_flick['med5']} events (discarded {sum(res['med5'][1].values())}), alternative flickers {len(res['prev'][0])} "
          f"in {ev_flick['prev']} events (discarded {sum(res['prev'][1].values())})")
    print(f"  independent events with a flicker: {ev_flick['med5']} < {MIN_EVENTS}: "
          + ("CANNOT TELL (n too small), no test run" if ev_flick["med5"] < MIN_EVENTS else "enough events for a count-based reading"))
    print(f"  cuts printed: {len(CUTS)}  (the 'looks' number)")
    for n, c in enumerate(CUTS, 1):
        print(f"    {n}. {c}")


if __name__ == "__main__":
    main()
