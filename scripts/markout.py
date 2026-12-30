#!/usr/bin/env python3
"""One markout tool: who is paid on a ladder, the resting order, the one who follows the flow, or nobody
(read-only; paper; no venue call).

Every traded interval the engine recorded with a fresh book before it is one STEP: a market's `vol` went up between two
rows at most 200 s apart. Near a close (last 3 h) the rows are the near-close frames, every live tick; anywhere else
they are the volume-step rows (`pv`, since 2026-12-29 19Z: engine/fine.py). The side is read from `last` against the
book BEFORE: at or under the old bid a taker sold YES, at or over the old ask a taker bought YES, inside: dropped.

Six books per step, cents a contract, each net of its own fee:
  aggr      the taker who made the print, at `last`                      (is the flow informed?)
  mk@touch  a resting order AT the old touch, FIRST in its queue         (the incumbent: an upper bound, not you)
  join      the same order BEHIND the size displayed there: it gets only what the step leaves after that queue
  mk+1      a post-only quote ONE TICK INSIDE the old touch, where the old spread was 2+ ticks: first in line
  follow    a taker who sees the row and trades the aggressor's way at the row's own touch
  fade      the same, against the aggressor
Marks: `+0` the row's own mid; each horizon the market's first row at or after +h (at most 1,900 s later, so the next
full frame always serves; the real lag is printed); `settle` the result. `mk+1 exit` is `mk+1` marked at the touch the
position would be closed into (no taker fee added). The unit is the UTC day (trade day for a horizon, close day for
`settle`); a step weighs min(contracts, --cap), for `join` min(contracts - the displayed queue, --cap). The verdict is
fixed in code (`join`, `mk+1`, `follow`, `fade`): nothing counts under 6 days, and a lead must also be positive held
to the result.

  python3 scripts/markout.py --brief [--min-steps 40]          # the scan: one line a series
  python3 scripts/markout.py                                   # every series, one block each
  python3 scripts/markout.py --series KXGOLDD,KXGOLDW --split spread
  python3 scripts/markout.py --by und --split ttc --h 120,300,1800 --mark 300 [--from 2026-12-30T00:05] [--json]

Caveats to quote with any number from it: one print a step at `last` (a step can hold several prints, on both sides;
`aggr` prices the whole step at the last one, which flatters the taker's counterparty when the step walked the book);
the queue of `join` is the size displayed up to 200 s before the trade (cancels and hidden joins are not seen);
a far step exists only since 2026-12-29 19Z; a horizon mark far from a close is the next recorded row, 2 to 32 minutes
later; the size a resting quote would really have been given is not modelled (see `backtest.py --mode fine --prints`).
"""
from __future__ import annotations

import argparse
import calendar
import json
import math
import pathlib
import statistics
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from engine import fees  # noqa: E402

MAX_GAP_S = 200.0            # the book before a step is at most this much older than the row that shows the step
MARK_WAIT_S = 1900.0         # a horizon mark is the first row at or after +h, at most this much later
SAME_TICK_S = 1.0            # two rows of one market this close in time are the same tick (a full and a fine frame)
HORIZONS = (120, 600, 1800)
MARK = 600                   # the horizon the verdict is read at
CAP = 100.0                  # a step weighs min(contracts, CAP): a quote of that size
MIN_DAYS = 6                 # under this many days nothing counts
MIN_SETTLE_DAYS = 3
T_FLOOR = 3.0                # the verdict's bar is never under this, whatever the number of looks
POS_SHARE = 0.8              # a lead is positive on at least this share of its days
EPS = 1e-9
BOOKS = ("aggr", "mk@touch", "join", "mk+1", "mk+1 exit", "follow", "fade")
JUDGED = ("join", "mk+1", "follow", "fade")
SPLITS = ("ttc", "band", "spread", "dir", "size")


# ------------------------------------------------------------------------------------------------------- the steps
def _f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _mid(yb, ya):
    return None if yb is None or ya is None else (yb + ya) / 2.0


def collect(frames, series=None, horizons=HORIZONS, max_gap_s=MAX_GAP_S, wait_s=MARK_WAIT_S):
    """(steps, drops) from frames in time order (`panel.frames(data, fine=True, steps=True)`).

    A step: {"id", "ts", "n", "p", "s", "yb0", "ya0", "yb", "ya", "tick", "fee", "series", "und", "event", "close",
    "far", "q0" (the size displayed at the touch the taker hit, None when unknown), "marks": {h: (lag_s, yb, ya)}}. `s` is +1 when a taker bought YES and -1 when it sold; `yb0`/`ya0` the
    book before, `yb`/`ya` the row's own. `drops` counts the volume steps that are not in `steps`, by reason.

    One market's interval at one tick is classified ONCE. A tick can show a market twice (the full frame, then the fine
    frame's volume-step row, same time): the first row that gives a step is the step, a second row that would give another
    is counted in `drops["duplicate"]` and not returned (2026-12-30: 89 of 7,668 steps on the 8 metals/energy/fuel daily
    ladders were such pairs, identical, far=False then far=True). A first row that was only a drop does not stop the
    second from classifying the interval: that drop is taken back and the later row's verdict (a step, or its own drop)
    stands, so a tick is never counted twice in `steps` or in `drops`."""
    series = set(series) if series else None
    prev, pend, steps, seen = {}, {}, [], {}
    drops = {"old_book": 0, "no_last": 0, "inside": 0, "one_sided": 0, "duplicate": 0}
    hs = tuple(sorted(float(h) for h in horizons))
    for fr in frames:
        ts = _f(fr.get("ts"))
        if ts is None:
            continue
        for m in fr.get("markets") or []:
            if not isinstance(m, dict) or m.get("id") is None or (series and m.get("series") not in series):
                continue
            mid_, yb, ya, vol = m["id"], _f(m.get("yb")), _f(m.get("ya")), _f(m.get("vol"))
            q = pend.get(mid_)
            if q:                                                # marks of the market's earlier steps
                keep = []
                for st, todo in q:
                    left = []
                    for h in todo:
                        if ts < st["ts"] + h - EPS:
                            left.append(h)
                        elif ts <= st["ts"] + h + wait_s and yb is not None and ya is not None:
                            st["marks"][h] = (ts - st["ts"], yb, ya)
                        # a row at or after +h with a one-sided book, or one too late: no mark for this horizon
                    if left:
                        keep.append((st, left))
                if keep:
                    pend[mid_] = keep
                else:
                    del pend[mid_]
            pv, far = m.get("pv"), False
            old = None
            if isinstance(pv, (list, tuple)) and len(pv) >= 4 and _f(pv[0]) is not None and _f(pv[1]) is not None:
                old, far = (_f(pv[0]), _f(pv[1]), _f(pv[2]), _f(pv[3]),
                            _f(pv[4]) if len(pv) > 4 else None, _f(pv[5]) if len(pv) > 5 else None), True
            elif mid_ in prev:
                old = prev[mid_]
            if old is not None and vol is not None and old[1] is not None and vol - old[1] > EPS:
                last = _f(m.get("last"))
                ts0, vol0, yb0, ya0, ybs0, yas0 = old
                s = 0
                if ts - ts0 > max_gap_s:
                    why = "old_book"
                elif last is None or not 0.0 < last < 1.0:
                    why = "no_last"
                else:
                    if yb0 is not None and last <= yb0 + EPS:
                        s = -1
                    elif ya0 is not None and last >= ya0 - EPS:
                        s = 1
                    why = None if s else ("inside" if yb0 is not None and ya0 is not None else "one_sided")
                was = seen.get(mid_)                             # this market's earlier row of the same tick, if any
                if was is not None and abs(ts - was[0]) < SAME_TICK_S:
                    if was[1] is None:                           # that row was already a step: the same interval again
                        if why is None:
                            drops["duplicate"] += 1
                        old = None                               # nothing more to classify on this row
                    else:                                        # that row was a drop: classify the interval once, by this
                        drops[was[1]] -= 1                       # row (a fine row's `pv` is the exact book before)
                if old is not None:
                    seen[mid_] = (ts, why)
                    if why is not None:
                        drops[why] += 1
                    else:
                        st = {"id": mid_, "ts": ts, "n": vol - vol0, "p": last, "s": s, "yb0": yb0, "ya0": ya0, "yb": yb,
                              "ya": ya, "tick": _f(m.get("tick")) or 0.01, "fee": m.get("fee"),
                              "series": m.get("series"), "und": m.get("und"), "event": m.get("event"),
                              "close": _f(m.get("close")), "far": far, "q0": ybs0 if s < 0 else yas0, "marks": {}}
                        steps.append(st)
                        if hs:
                            pend.setdefault(mid_, []).append((st, list(hs)))
            if vol is not None:
                prev[mid_] = (ts, vol, yb, ya, _f(m.get("ybs")), _f(m.get("yas")))
    return steps, drops


# ---------------------------------------------------------------------------------------------- the five books
def entries(st, cfg=None):
    """{book: (entry YES price, direction held, fee in dollars a contract)} for one step; a book that does not exist
    for this step (no 2-tick spread for `mk+1`, no quote to take for `follow`/`fade`) is absent. Direction +1 = long
    YES. `mk+1 exit` shares `mk+1`'s entry; `join` shares `mk@touch`'s and differs by its weight (`weight`)."""
    mk = {"fee": st.get("fee")}
    s, p, tick = st["s"], st["p"], st["tick"]

    def fee(px, maker):
        return fees.fee_per_contract(cfg, mk, px, maker=maker, lot=100)

    out = {"aggr": (p, s, fee(p, False))}
    yb0, ya0 = st.get("yb0"), st.get("ya0")
    touch = yb0 if s < 0 else ya0                                # the resting price the taker hit first
    if touch is not None and 0.0 < touch < 1.0:
        out["mk@touch"] = (touch, -s, fee(touch, True))
        out["join"] = out["mk@touch"]
    if yb0 is not None and ya0 is not None and ya0 - yb0 >= 2 * tick - EPS:
        q = yb0 + tick if s < 0 else ya0 - tick                 # the quote one tick inside the touch the taker hit
        if 0.0 < q < 1.0:
            out["mk+1"] = (q, -s, fee(q, True))
    yb, ya = st.get("yb"), st.get("ya")
    take = {1: ya, -1: yb}                                      # what a taker pays to go long (+1) or short (-1) YES
    if take[s] is not None and 0.0 < take[s] < 1.0:
        out["follow"] = (take[s], s, fee(take[s], False))
    if take[-s] is not None and 0.0 < take[-s] < 1.0:
        out["fade"] = (take[-s], -s, fee(take[-s], False))
    return out


def pnl(st, outcomes=None, cfg=None, horizons=HORIZONS):
    """{mark: {book: cents a contract}} for one step, plus {"lag": {mark: seconds}}. Marks: "+0", "+<h>", "settle"."""
    ent = entries(st, cfg)
    marks, lag = {}, {}
    if st.get("yb") is not None and st.get("ya") is not None:
        marks["+0"] = (st["yb"], st["ya"])
        lag["+0"] = 0.0
    for h in horizons:
        got = st["marks"].get(float(h))
        if got:
            marks[f"+{int(h)}"] = (got[1], got[2])
            lag[f"+{int(h)}"] = got[0]
    out = {}
    for k, (yb, ya) in marks.items():
        mid, row = (yb + ya) / 2.0, {}
        for b, (px, d, fee) in ent.items():
            row[b] = 100.0 * (d * (mid - px) - fee)
        if "mk+1" in ent:
            px, d, fee = ent["mk+1"]
            row["mk+1 exit"] = 100.0 * (d * ((yb if d > 0 else ya) - px) - fee)
        out[k] = row
    res = (outcomes or {}).get(st["id"])
    res = _f(res[0]) if isinstance(res, (list, tuple)) and res else None
    if res is not None:
        out["settle"] = {b: 100.0 * (d * (res - px) - fee) for b, (px, d, fee) in ent.items()}
    out["lag"] = lag
    return out


def weight(st, book, cap=CAP):
    """What a step weighs in a book: min(contracts, cap) (cap 0: every contract); for `join` only the contracts left
    after the size displayed at the old touch (0 when the step did not clear that queue or the queue is unknown)."""
    n = st["n"]
    if book == "join":
        q = st.get("q0")
        if q is None:
            return 0.0
        n = max(0.0, n - q)
    return min(n, cap) if cap and cap > 0 else n


# -------------------------------------------------------------------------------------------------- cells and t
def _day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def split_of(st, split):
    if split == "ttc":
        h = ((st.get("close") or st["ts"]) - st["ts"]) / 3600.0
        return "close in 0-3 h" if h <= 3 else "3-24 h" if h <= 24 else "1-7 d" if h <= 168 else "over 7 d"
    if split == "band":
        return "under 15c" if st["p"] < 0.15 else "15-85c" if st["p"] <= 0.85 else "over 85c"
    if split == "spread":
        if st.get("yb0") is None or st.get("ya0") is None:
            return "one-sided"
        k = round((st["ya0"] - st["yb0"]) / st["tick"])
        return "old spread 1 tick" if k <= 1 else "2 ticks" if k == 2 else "3+ ticks"
    if split == "dir":
        return "taker bought YES" if st["s"] > 0 else "taker sold YES"
    if split == "size":
        return "1-9 contracts" if st["n"] < 10 else "10-99" if st["n"] < 100 else "100+"
    return None


def tstat(xs):
    """(mean, t, n, positive) of a list of day means; t is None under 2 days or with no spread."""
    n = len(xs)
    if not n:
        return None, None, 0, 0
    mean = sum(xs) / n
    pos = sum(1 for x in xs if x > 0)
    if n < 2:
        return mean, None, n, pos
    sd = statistics.stdev(xs)
    return mean, (mean / (sd / math.sqrt(n)) if sd > EPS else None), n, pos


def cells(steps, outcomes=None, cfg=None, by="series", split=None, cap=CAP, horizons=HORIZONS):
    """{cell key: {"steps", "contracts", "weight", "days", "far", "marks": {mark: {book: {"mean", "t", "days", "pos",
    "pooled", "w"}}}, "lag": {mark: median s}}}. A cell key is (group, split value or None)."""
    acc = {}
    for st in steps:
        g = "all" if by == "all" else (st.get(by) or "?")
        key = (g, split_of(st, split) if split else None)
        c = acc.setdefault(key, {"steps": 0, "contracts": 0.0, "weight": 0.0, "far": 0, "dd": set(), "by": {}, "lag": {}})
        w = weight(st, "aggr", cap)
        c["steps"] += 1
        c["contracts"] += st["n"]
        c["weight"] += w
        c["far"] += 1 if st.get("far") else 0
        c["dd"].add(_day(st["ts"]))
        r = pnl(st, outcomes, cfg, horizons)
        for mk, lg in r.pop("lag").items():
            c["lag"].setdefault(mk, []).append(lg)
        for mk, row in r.items():
            day = _day(st["close"]) if mk == "settle" and st.get("close") else _day(st["ts"])
            for b, v in row.items():
                wb = w if b != "join" else weight(st, b, cap)
                if wb <= 0:
                    continue
                d = c["by"].setdefault(mk, {}).setdefault(b, {}).setdefault(day, [0.0, 0.0])
                d[0] += wb * v
                d[1] += wb
    out = {}
    for key, c in acc.items():
        marks = {}
        for mk, bs in c["by"].items():
            marks[mk] = {}
            for b, days in bs.items():
                xs = [a / w for a, w in days.values() if w > 0]
                mean, t, n, pos = tstat(xs)
                tw = sum(w for _, w in days.values())
                marks[mk][b] = {"mean": mean, "t": t, "days": n, "pos": pos, "w": tw,
                                "pooled": (sum(a for a, _ in days.values()) / tw) if tw > 0 else None}
        out[key] = {"steps": c["steps"], "contracts": c["contracts"], "weight": c["weight"], "far": c["far"],
                    "days": len(c["dd"]), "marks": marks,
                    "lag": {mk: statistics.median(v) for mk, v in c["lag"].items()}}
    return out


def bar(looks):
    """The |t| a book must reach: two-sided 5% over `looks` looks (Bonferroni), never under T_FLOOR."""
    looks = max(1, int(looks))
    return max(T_FLOOR, statistics.NormalDist().inv_cdf(1.0 - 0.025 / looks))


def verdict(cell, looks, mark=MARK, min_days=MIN_DAYS):
    """The cell's verdict line, fixed in code. `looks` = cells x judged books of the run."""
    mk = f"+{int(mark)}"
    row = (cell.get("marks") or {}).get(mk) or {}
    days = max([row[b]["days"] for b in JUDGED if b in row] or [0])
    if days < min_days:
        return f"TOO FEW DAYS ({days} of {min_days}): count nothing"
    need, parts = bar(looks), []
    for b in JUDGED:
        r = row.get(b)
        if not r or r["t"] is None or r["days"] < min_days:
            continue
        if r["t"] <= -need:
            parts.append(f"CLOSED {b}: {r['mean']:+.2f}c at {mk} (t {r['t']:.1f}, {r['days']} days)")
            continue
        if r["t"] < need or r["mean"] <= 0 or r["pos"] < POS_SHARE * r["days"]:
            continue
        x = ((cell.get("marks") or {}).get("settle") or {}).get(b)
        ok = bool(x and x["days"] >= MIN_SETTLE_DAYS and x["mean"] is not None and x["mean"] > 0)
        why = f"held to the result it is not positive on {MIN_SETTLE_DAYS}+ close days"
        if ok:
            parts.append(f"LEAD {b}: {r['mean']:+.2f}c at {mk} (t {r['t']:.1f}, positive on {r['pos']} of {r['days']} days), "
                         f"{x['mean']:+.2f}c held to the result ({x['days']} close days)"
                         + (" - needs the queue: replay it with backtest.py --mode fine --prints" if b == "join" else ""))
        else:
            parts.append(f"not a lead, {b}: {r['mean']:+.2f}c at {mk} (t {r['t']:.1f}) but {why}")
    tail = f" [{looks} looks, bar |t| {need:.2f}; a lead is a thing to replay and pre-register, not a seat]"
    return ("; ".join(parts) if parts else "not told apart from zero") + tail


# --------------------------------------------------------------------------------------------------------- output
def _cell(r, min_days=MIN_DAYS):
    """`mean (positive days/days[ t])`: the t is printed only from `min_days` days on."""
    if not r or r["mean"] is None:
        return "."
    t = "" if r["t"] is None or r["days"] < min_days else f" t{r['t']:+.1f}"
    return f"{r['mean']:+.2f} ({r['pos']}/{r['days']}{t})"


def render(cs, mark=MARK, horizons=HORIZONS, min_days=MIN_DAYS):
    """Lines for the cells, biggest weight first."""
    out = []
    looks = len(cs) * len(JUDGED)
    order = ["+0"] + [f"+{int(h)}" for h in horizons] + ["settle"]
    for key, c in sorted(cs.items(), key=lambda kv: -kv[1]["weight"]):
        name = key[0] + (f" | {key[1]}" if key[1] else "")
        out.append(f"== {name}: {c['steps']} steps ({c['far']} far from a close), {c['contracts']:,.0f} contracts, "
                   f"{c['days']} days")
        out.append("   " + "mark".ljust(15) + "".join(b.rjust(19) for b in BOOKS))
        for mk in order:
            row = c["marks"].get(mk)
            if not row:
                continue
            lag = c["lag"].get(mk)
            lab = mk + (f" ({lag:.0f} s)" if lag and mk not in ("+0", "settle") else "")
            out.append("   " + lab.ljust(15) + "".join(_cell(row.get(b), min_days).rjust(19) for b in BOOKS))
        out.append("   verdict: " + verdict(c, looks, mark, min_days))
    return out


def brief(cs, mark=MARK, min_days=MIN_DAYS):
    """One line a cell, biggest weight first: each judged book (and the upper bound `mk@touch`) at the verdict's
    horizon and held to the result, then the verdict's first words."""
    mk, looks = f"+{int(mark)}", len(cs) * len(JUDGED)
    cols = ("aggr", "mk@touch") + JUDGED
    out = ["cell".ljust(40) + "steps".rjust(6) + "contracts".rjust(11) + "  "
           + "".join(f"{b} {mk} / settle".center(34) for b in cols) + " verdict"]
    for key, c in sorted(cs.items(), key=lambda kv: -kv[1]["weight"]):
        name = (key[0] + (f" | {key[1]}" if key[1] else ""))[:39]
        ln = name.ljust(40) + f"{c['steps']:6d}{c['contracts']:11,.0f}  "
        for b in cols:
            ln += (_cell((c["marks"].get(mk) or {}).get(b), min_days).rjust(16) + " /"
                   + _cell((c["marks"].get("settle") or {}).get(b), min_days).rjust(16))
        v = verdict(c, looks, mark, min_days)
        out.append(ln + " " + v.split(" [")[0].split(": count")[0])
    out.append(f"[{looks} looks, bar |t| {bar(looks):.2f}, nothing counts under {min_days} days]")
    return out


def _ts(s):
    s = s.strip().rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return float(calendar.timegm(time.strptime(s, fmt)))
        except ValueError:
            continue
    raise SystemExit(f"cannot read the time {s!r} (use 2026-12-30T00:05)")


def run(data, series=None, by="series", split=None, horizons=HORIZONS, cap=CAP, start=None, end=None, cfg=None):
    """(cells, info) on the ledger under `data`."""
    from engine import fine, panel
    days = sorted(set(fine.raw_days(data)) | set(fine.filed_days(data)))
    info = {"fine_days": days, "start": start, "end": end}
    if not days:
        return {}, info
    first = float(calendar.timegm(time.strptime(days[0], "%Y-%m-%d")))
    start = max(start or first, first)
    steps, drops = collect(panel.frames(data, start=start, end=end, fine=True, steps=True), series=series,
                           horizons=horizons)
    info.update(drops=drops, steps=len(steps), far=sum(1 for s in steps if s["far"]), start=start,
                first=min((s["ts"] for s in steps), default=None), last=max((s["ts"] for s in steps), default=None),
                first_far=min((s["ts"] for s in steps if s["far"]), default=None))
    return cells(steps, panel.outcomes(data), cfg, by, split, cap, horizons), info


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--series", help="comma-separated series (default: every series)")
    ap.add_argument("--by", choices=("series", "und", "all"), default="series")
    ap.add_argument("--split", choices=SPLITS)
    ap.add_argument("--h", default=",".join(str(h) for h in HORIZONS), help="horizons in seconds")
    ap.add_argument("--mark", type=int, default=None, help="the horizon the verdict reads (default 600, or the middle one)")
    ap.add_argument("--cap", type=float, default=CAP, help="a step weighs min(contracts, cap); 0 = every contract")
    ap.add_argument("--days", type=float)
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to", dest="end")
    ap.add_argument("--min-steps", type=int, default=5, help="cells under this many steps are counted, not printed")
    ap.add_argument("--data", default=str(pathlib.Path(__file__).resolve().parents[1] / "data"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--brief", action="store_true", help="one line a cell (the scan to start from)")
    a = ap.parse_args(argv)
    hs = tuple(int(float(x)) for x in a.h.split(",") if x.strip())
    mark = a.mark if a.mark is not None else (MARK if MARK in hs else hs[len(hs) // 2])
    if mark not in hs:
        raise SystemExit(f"--mark {mark} is not one of --h {hs}")
    start = _ts(a.start) if a.start else (time.time() - a.days * 86400.0 if a.days else None)
    end = _ts(a.end) if a.end else None
    cfg = None
    try:
        cfg = json.loads((pathlib.Path(__file__).resolve().parents[1] / "config" / "fund.json").read_text())
    except (OSError, ValueError):
        pass
    series = [s.strip() for s in a.series.split(",") if s.strip()] if a.series else None
    cs, info = run(a.data, series, a.by, a.split, hs, a.cap, start, end, cfg)
    if not info.get("fine_days"):
        print("no near-close frames under", a.data, "- nothing to measure")
        return 0
    small = {k: c for k, c in cs.items() if c["steps"] < a.min_steps}
    shown = {k: c for k, c in cs.items() if c["steps"] >= a.min_steps}
    if a.json:
        looks = len(shown) * len(JUDGED)
        print(json.dumps({"info": info, "cells": [{"group": k[0], "split": k[1], **c,
                                                   "verdict": verdict(c, looks, mark)} for k, c in shown.items()]},
                         default=list))
        return 0
    iso = lambda t: "-" if t is None else time.strftime("%m-%d %H:%MZ", time.gmtime(t))  # noqa: E731
    d = info["drops"]
    print(f"markout: {info['steps']} classified volume steps, {iso(info['first'])} to {iso(info['last'])} "
          f"({info['far']} far from a close, the first {iso(info['first_far'])}); dropped: {d['inside']} inside the old "
          f"spread, {d['old_book']} with a book over {MAX_GAP_S:.0f} s old, {d['one_sided']} one-sided, {d['no_last']} "
          f"without a last price; not counted twice: {d['duplicate']} repeats of a step by a second row of the same tick")
    print(f"cents a contract net of each book's fee: mean of the UTC-day means (positive days/days, t from {MIN_DAYS} days); "
          f"a step weighs min(contracts, {a.cap:g}); a horizon's real median lag is in brackets; verdict at +{mark} s")
    print("aggr = the taker at `last`; mk@touch = a resting order at the old touch, first in line (upper bound); join = "
          "the same behind the displayed queue; mk+1 = one tick inside the old touch (old spread 2+ ticks); mk+1 exit = "
          "closed at the touch, no taker fee added; follow/fade = a taker at the row's own touch, with or against the print")
    for ln in (brief(shown, mark) if a.brief else render(shown, mark, hs)):
        print(ln)
    if small:
        print(f"not printed: {len(small)} cells under {a.min_steps} steps ({sum(c['steps'] for c in small.values())} steps)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
