#!/usr/bin/env python3
"""P8 ladders: what adverse selection does a post-only maker suffer on the recorded two-minute books?

MEASURE, NOT A BOT.  Read-only on data/ (panel.frames(data, fine=True, start=...)); writes only its own .md if asked.

Reproduce (from the repo root, after `bash scripts/sync_data.sh`):
    python3 research/notes/p8-ladder-printmarkout-2026-12-29.py --md research/notes/p8-ladder-printmarkout-2026-12-29.md

METHOD
  * A "step" = the cumulative `vol` of one market rises by n>0 between two CONSECUTIVE frames of that market that are
    <= 200 s apart (the two-minute near-close frames; a 30-minute full-frame gap hides too much and is only counted).
    Frames of one market less than 30 s apart (the 30-min full frame and the fine frame share a tick) are one frame.
  * Aggressor, from the top of book at t-1 (prev) -> t (cur), nothing else:
        ASK LIFTED  (buyer-initiated, a resting SELLER was filled at prev ask a0):
            cur ask gone, or cur ask > a0, or (cur ask == a0 and displayed ask size fell by >= n/2)
        BID HIT     (seller-initiated, a resting BUYER was filled at prev bid b0): mirror image.
    Both true, or neither -> AMBIGUOUS, dropped and counted.  A step needs a two-sided book at t-1 (else `onesided`).
    The frame's own `last` is NOT used to classify; it is only a diagnostic (agreement rate printed).
  * Maker markout (cents, maker's side, YES price space).  Maker hit on the bid is LONG at b0:
        markout_h = mid[t+h] - b0 ;  maker lifted on the ask is SHORT at a0:  markout_h = a0 - mid[t+h].
    t+h = the frame of the same market nearest to ts(t)+h*60 within 50 s and not after the market's close.  h in
    2, 6, 10, 20 minutes MEASURED FROM THE FRAME t THAT SHOWS THE PRINT (you cannot know earlier), so the markout contains
    the half-spread the maker earned plus the signed mid move since t-1.  Identity checked in code:
        markout_h = half_spread(t-1) + signed(mid[t+h] - mid[t-1]).      "move" = markout - half_spread = the adverse
    selection / drift part; net edge = markout - maker fee (the half-spread is already inside the markout: it is NOT added).
    post_t = signed(mid[t+h] - mid[t]) = the drift AFTER the frame that shows the print (mean over steps whose book at t is two-sided).
    A step with no usable two-sided mid at t+h (one-sided book, past the close) is CENSORED for that horizon and counted.
  * Maker fee: the market's own fee tuple ['k', M, maker01] through engine.fees (config/fund.json fees): charged only if
    maker01 = 1.  `fee_if` prints what it would be if charged (0.0175*M*P*(1-P)) for information only; not used in net.
  * Hold-to-settlement (reported separately, SECTION 2): long: payout - b0, short: a0 - payout, payout from
    panel.outcomes (binary only).  Not a signal; a different bet from the markout.
  * Clustering: event = nested rungs of one expiry = ONE bet.  x_e = mean over the event's steps in the cell.  close day =
    UTC date of the close; y_d = mean of x_e over that day's events.  t_evt = t of x_e across events, t_day = t of y_d
    across close days (n-1 dof; undefined for n<2).  net_evt = mean of x_e.  "n_day" is the count of independent close days.
  * looks = every (series x horizon x bucket) cell printed in section 1 (9 x 4 x 3 = 108, empty cells included) plus
    every (series x bucket) cell of section 2 (9 x 3 = 27).  No cell is hidden.  Verdict uses ONE pre-fixed cell per
    series (all buckets pooled, h = 10 min); it is POSITIVE / NEGATIVE only if |t_day| >= 3 on >= 10 independent close days.
"""
from __future__ import annotations

import argparse
import bisect
import calendar
import collections
import json
import math
import os
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO)
from engine import fees as ENG_FEES  # noqa: E402
from engine import panel  # noqa: E402

SERIES = ["KXBRENTD", "KXWTI", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"]
HORIZONS = [2, 6, 10, 20]                     # minutes
BUCKETS = [("0-1h", 0.0, 1.0), ("1-3h", 1.0, 3.0), ("all<3h", 0.0, 3.0)]
PRIMARY_H = 10
PRIMARY_BUCKET = "all<3h"
MAX_GAP = 200.0       # s between consecutive frames of a market for a step to count
DEDUP = 30.0          # s: same frame seen twice (full + fine)
H_TOL = 50.0          # s tolerance when locating the frame at t+h
EPS = 1e-9
VOL_EPS = 0.005


def tstat(xs):
    n = len(xs)
    if n < 2:
        return float("nan")
    m = sum(xs) / n
    v = sum((x - m) ** 2 for x in xs) / (n - 1)
    if v <= 0:
        return float("nan") if m == 0 else math.copysign(float("inf"), m)
    return m / math.sqrt(v / n)


def fnum(x, w=7, d=2, sign=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "nan".rjust(w)
    return (f"{x:+{w}.{d}f}" if sign else f"{x:{w}.{d}f}")


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def load(data, start, end, series):
    """-> {market_id: [row, ...]} rows (ts, yb, ya, ybs, yas, last, vol, close, event, series, fee), time-sorted, de-duplicated."""
    seq = collections.defaultdict(list)
    want = set(series)
    nframes = 0
    kw = {"fine": True, "start": start}
    if end is not None:
        kw["end"] = end
    for f in panel.frames(data, **kw):
        nframes += 1
        ts = f["ts"]
        for m in f["markets"]:
            if m.get("series") not in want:
                continue
            lst = seq[m["id"]]
            if lst and ts - lst[-1][0] < DEDUP:
                continue
            lst.append((ts, m.get("yb"), m.get("ya"), m.get("ybs") or 0.0, m.get("yas") or 0.0, m.get("last"),
                        m.get("vol") or 0.0, m.get("close"), m.get("event"), m["series"], m.get("fee")))
    return seq, nframes


def classify(p, c, n):
    """p, c rows at t-1, t. -> 'buy' (ask lifted, maker sold), 'sell' (bid hit, maker bought), or None (ambiguous)."""
    a0, b0 = p[2], p[1]
    ask = False
    if a0 is not None:
        if c[2] is None or c[2] > a0 + EPS:
            ask = True
        elif abs(c[2] - a0) <= EPS and (p[4] - c[4]) >= 0.5 * n:
            ask = True
    bid = False
    if b0 is not None:
        if c[1] is None or c[1] < b0 - EPS:
            bid = True
        elif abs(c[1] - b0) <= EPS and (p[3] - c[3]) >= 0.5 * n:
            bid = True
    if ask and not bid:
        return "buy"
    if bid and not ask:
        return "sell"
    return None


def mid_at(rows, tss, target, close):
    """mid of the frame nearest `target` (within H_TOL, not after close), else None."""
    if target > close + EPS:
        return None
    i = bisect.bisect_left(tss, target)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(rows) and abs(rows[j][0] - target) <= H_TOL and rows[j][0] <= close + EPS:
            if best is None or abs(rows[j][0] - target) < abs(rows[best][0] - target):
                best = j
    if best is None:
        return None
    r = rows[best]
    if r[1] is None or r[2] is None:
        return None
    return 0.5 * (r[1] + r[2])


def maker_fee(cfg, row, px):
    mk = {"fee": row[10]}
    f = ENG_FEES.fee_per_contract(cfg, mk, px, maker=True, lot=100)
    flag = (row[10] or ["k", 1.0, 0])
    mult = flag[1] if len(flag) > 1 and flag[1] is not None else 1.0
    f_if = (cfg.get("fees", {}).get("kalshi", {}).get("maker", ENG_FEES.MAKER)) * mult * px * (1 - px)
    return 100.0 * f, 100.0 * f_if


def detect(seq, cfg, outcomes):
    """-> steps list of dicts and per-series counters."""
    steps = []
    cnt = collections.defaultdict(collections.Counter)
    for mid, rows in seq.items():
        if not rows:
            continue
        tss = [r[0] for r in rows]
        for k in range(1, len(rows)):
            p, c = rows[k - 1], rows[k]
            n = c[6] - p[6]
            if n <= VOL_EPS:
                continue
            s = c[9]
            cnt[s]["steps_all"] += 1
            if c[0] - p[0] > MAX_GAP:
                cnt[s]["gap_excl"] += 1
                continue
            close = c[7]
            htc = (close - c[0]) / 3600.0
            if htc < 0 or htc >= 3.0:
                cnt[s]["beyond3h_or_after_close"] += 1
                continue
            cnt[s]["steps_2min"] += 1
            if p[1] is None or p[2] is None:
                cnt[s]["onesided"] += 1
                continue
            side = classify(p, c, n)
            if side is None:
                cnt[s]["ambiguous"] += 1
                continue
            cnt[s]["buy_initiated" if side == "buy" else "sell_initiated"] += 1
            # diagnostic only: the frame's own last print
            lp = c[5]
            if lp is not None and p[2] > p[1] + EPS:
                if abs(lp - p[2]) <= EPS:
                    cnt[s]["last_agree" if side == "buy" else "last_conflict"] += 1
                elif abs(lp - p[1]) <= EPS:
                    cnt[s]["last_agree" if side == "sell" else "last_conflict"] += 1
                else:
                    cnt[s]["last_other"] += 1
            mid0 = 0.5 * (p[1] + p[2])
            hs = 100.0 * 0.5 * (p[2] - p[1])
            fill = p[2] if side == "buy" else p[1]
            sgn = -1.0 if side == "buy" else 1.0     # maker short after an ask lift
            fee_c, fee_if = maker_fee(cfg, p, fill)
            d = {"series": s, "mid": mid, "event": c[8], "close": close, "day": day_of(close), "htc": htc, "n": n,
                 "side": side, "hs": hs, "fee": fee_c, "fee_if": fee_if, "spread": 100.0 * (p[2] - p[1]), "mk": {}}
            for h in HORIZONS:
                m1 = mid_at(rows, tss, c[0] + 60.0 * h, close)
                if m1 is None:
                    d["mk"][h] = None
                    cnt[s][f"cens_h{h}"] += 1
                    continue
                mk = 100.0 * sgn * (m1 - fill)
                move = 100.0 * sgn * (m1 - mid0)
                assert abs(mk - (hs + move)) < 1e-6, (mk, hs, move)       # identity: markout = half-spread + signed mid move
                mt = None if (c[1] is None or c[2] is None) else 0.5 * (c[1] + c[2])
                post = None if mt is None else 100.0 * sgn * (m1 - mt)   # drift AFTER the frame that shows the print
                d["mk"][h] = (mk, move, post)
            res = outcomes.get(mid)
            if isinstance(res, (list, tuple)) and res and res[0] in (0.0, 1.0):
                pay = float(res[0])
                d["hold"] = 100.0 * sgn * (pay - fill)
            else:
                d["hold"] = None
            steps.append(d)
    return steps, cnt


def cluster(vals):
    """vals: list of (event, day, x) -> stats dict."""
    ev = collections.defaultdict(list)
    evday = {}
    for e, d, x in vals:
        ev[e].append(x)
        evday[e] = d
    xe = {e: sum(v) / len(v) for e, v in ev.items()}
    dy = collections.defaultdict(list)
    for e, x in xe.items():
        dy[evday[e]].append(x)
    yd = [sum(v) / len(v) for v in dy.values()]
    return {"n": len(vals), "n_evt": len(xe), "n_day": len(yd),
            "net_evt": (sum(xe.values()) / len(xe)) if xe else float("nan"),
            "t_evt": tstat(list(xe.values())), "t_day": tstat(yd),
            "mean_day": (sum(yd) / len(yd)) if yd else float("nan")}


def cell(steps, s, bucket, h):
    lo, hi = bucket[1], bucket[2]
    sel = [d for d in steps if d["series"] == s and lo <= d["htc"] < hi]
    ok = [d for d in sel if d["mk"][h] is not None]
    out = {"kept": len(sel), "n": len(ok), "cens": len(sel) - len(ok)}
    if not ok:
        out.update({"mk": float("nan"), "hs": float("nan"), "move": float("nan"), "fee": float("nan"),
                    "fee_if": float("nan"), "post": float("nan"), "net_step": float("nan"), "n_evt": 0, "n_day": 0, "net_evt": float("nan"),
                    "t_evt": float("nan"), "t_day": float("nan"), "nbuy": 0, "nsell": 0})
        return out
    k = len(ok)
    out["mk"] = sum(d["mk"][h][0] for d in ok) / k
    out["move"] = sum(d["mk"][h][1] for d in ok) / k
    out["hs"] = sum(d["hs"] for d in ok) / k
    pp = [d["mk"][h][2] for d in ok if d["mk"][h][2] is not None]
    out["post"] = (sum(pp) / len(pp)) if pp else float("nan")
    out["fee"] = sum(d["fee"] for d in ok) / k
    out["fee_if"] = sum(d["fee_if"] for d in ok) / k
    out["net_step"] = out["mk"] - out["fee"]
    cl = cluster([(d["event"], d["day"], d["mk"][h][0] - d["fee"]) for d in ok])
    out.update({"n_evt": cl["n_evt"], "n_day": cl["n_day"], "net_evt": cl["net_evt"], "t_evt": cl["t_evt"],
                "t_day": cl["t_day"], "mean_day": cl["mean_day"]})
    out["nbuy"] = sum(1 for d in ok if d["side"] == "buy")
    out["nsell"] = k - out["nbuy"]
    return out


def hold_cell(steps, s, bucket):
    lo, hi = bucket[1], bucket[2]
    sel = [d for d in steps if d["series"] == s and lo <= d["htc"] < hi]
    ok = [d for d in sel if d["hold"] is not None]
    out = {"kept": len(sel), "n": len(ok)}
    if not ok:
        out.update({"hold": float("nan"), "hold_net": float("nan"), "n_evt": 0, "n_day": 0, "net_evt": float("nan"),
                    "t_evt": float("nan"), "t_day": float("nan")})
        return out
    out["hold"] = sum(d["hold"] for d in ok) / len(ok)
    out["hold_net"] = out["hold"] - sum(d["fee"] for d in ok) / len(ok)
    cl = cluster([(d["event"], d["day"], d["hold"] - d["fee"]) for d in ok])
    out.update({"n_evt": cl["n_evt"], "n_day": cl["n_day"], "net_evt": cl["net_evt"], "t_evt": cl["t_evt"], "t_day": cl["t_day"]})
    return out


def verdict(c):
    nd, t, m = c["n_day"], c["t_day"], c["net_evt"]
    base = (f"primary cell h={PRIMARY_H} min, {PRIMARY_BUCKET}: net_evt {fnum(m, 0, 2).strip()} c, t_day "
            f"{fnum(t, 0, 2).strip()}, n_day={nd}, n_evt={c['n_evt']}, steps={c['n']}")
    if nd >= 10 and t == t and abs(t) >= 3:
        return ("MAKER EDGE POSITIVE" if m > 0 else "NEGATIVE"), base
    return "NOT TOLD APART FROM ZERO", base


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(REPO, "data"))
    ap.add_argument("--start", type=float, default=float(calendar.timegm((2026, 12, 28, 19, 0, 0))),
                    help="unix ts; default 2026-12-28 19:00Z (first commodity-ladder fine frames)")
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--series", nargs="*", default=SERIES)
    ap.add_argument("--md", default=None, help="also write this markdown file")
    a = ap.parse_args()

    cfg = json.load(open(os.path.join(REPO, "config", "fund.json")))
    seq, nframes = load(a.data, a.start, a.end, a.series)
    outcomes = panel.outcomes(a.data)
    steps, cnt = detect(seq, cfg, outcomes)
    L = []
    P = L.append
    first = min((r[0] for rows in seq.values() for r in rows), default=None)
    last = max((r[0] for rows in seq.values() for r in rows), default=None)
    P(f"P8 ladder print-markout  (frames {nframes}, {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(first)) if first else '-'}"
      f" .. {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(last)) if last else '-'}; markets {len(seq)})")
    P("markout = from the fill price (half-spread INCLUDED); move = markout - half-spread (signed mid drift since t-1: the "
      "adverse-selection part); net = markout - maker fee.  t_day: close-day clusters; t_evt: event clusters (rungs nested).")
    P("")

    P("=== SECTION 0: step census per series (vol steps -> usable) ===")
    hdr = ("series", "steps_all", "gap>200s", ">3h/post", "2min", "onesided", "ambig", "ambig%", "buy", "sell", "lastAgr", "lastCfl", "lastOth")
    P(" ".join(h.rjust(10) for h in hdr))
    tot = collections.Counter()
    for s in a.series:
        c = cnt[s]
        cls = c["buy_initiated"] + c["sell_initiated"] + c["ambiguous"]
        amb = 100.0 * c["ambiguous"] / cls if cls else float("nan")
        row = (s, c["steps_all"], c["gap_excl"], c["beyond3h_or_after_close"], c["steps_2min"], c["onesided"], c["ambiguous"],
               f"{amb:.1f}" if cls else "n/a", c["buy_initiated"], c["sell_initiated"], c["last_agree"], c["last_conflict"], c["last_other"])
        P(" ".join(str(x).rjust(10) for x in row))
        tot.update(c)
    cls = tot["buy_initiated"] + tot["sell_initiated"] + tot["ambiguous"]
    P(f"ALL: steps_all {tot['steps_all']}  2-min steps {tot['steps_2min']}  classified {tot['buy_initiated'] + tot['sell_initiated']}  "
      f"ambiguous {tot['ambiguous']} ({100.0 * tot['ambiguous'] / cls if cls else float('nan'):.1f}% of two-sided 2-min steps)  "
      f"onesided {tot['onesided']}  last-print agreement {tot['last_agree']}/{tot['last_agree'] + tot['last_conflict']} where last sat on a touch")
    P("")

    P("=== SECTION 1: maker markout per series x bucket x horizon (cents; per-contract; 1c = 0.01) ===")
    hdr = ("bucket", "h", "steps", "cens", "n_evt", "n_day", "markout", "half_sp", "move", "post_t", "fee", "fee_if", "net_step", "net_evt", "t_evt", "t_day")
    nonempty = 0
    looks = 0
    passing = []
    verdicts = {}
    cells = {}
    for s in a.series:
        P(f"-- {s}")
        P(" ".join(h.rjust(8) for h in hdr))
        for b in BUCKETS:
            for h in HORIZONS:
                c = cell(steps, s, b, h)
                cells[(s, b[0], h)] = c
                looks += 1
                nonempty += 1 if c["n"] else 0
                if c["n"] and c["n_day"] >= 10 and c["t_day"] == c["t_day"] and abs(c["t_day"]) >= 3:
                    passing.append((s, b[0], h, c["net_evt"], c["t_day"], c["n_day"]))
                row = [b[0], h, c["n"], c["cens"], c["n_evt"], c["n_day"], fnum(c["mk"], 8), fnum(c["hs"], 8, sign=False), fnum(c["move"], 8),
                       fnum(c["post"], 8), fnum(c["fee"], 8, sign=False), fnum(c["fee_if"], 8, sign=False), fnum(c["net_step"], 8), fnum(c["net_evt"], 8),
                       fnum(c["t_evt"], 8), fnum(c["t_day"], 8)]
                P(" ".join(str(x).rjust(8) for x in row))
        verdicts[s] = verdict(cells[(s, PRIMARY_BUCKET, PRIMARY_H)])
    P("")

    P("=== SECTION 2: hold-to-settlement outcome of the same fills (separate; settle result used, binary markets only) ===")
    P(" ".join(h.rjust(9) for h in ("series", "bucket", "steps", "n_evt", "n_day", "hold_c", "hold_net", "net_evt", "t_evt", "t_day")))
    looks_hold = 0
    for s in a.series:
        for b in BUCKETS:
            c = hold_cell(steps, s, b)
            looks_hold += 1
            P(" ".join(str(x).rjust(9) for x in (s, b[0], c["n"], c["n_evt"], c["n_day"], fnum(c["hold"], 9), fnum(c["hold_net"], 9),
                                                  fnum(c["net_evt"], 9), fnum(c["t_evt"], 9), fnum(c["t_day"], 9))))
    P("")

    ndays_all = len({d["day"] for d in steps})
    nev_all = len({d["event"] for d in steps})
    P(f"looks={looks + looks_hold}  (markout cells {looks} = {len(a.series)} series x {len(HORIZONS)} horizons x {len(BUCKETS)} buckets, "
      f"{nonempty} non-empty; hold-to-settle cells {looks_hold}).  Independent close days with any usable step: {ndays_all} "
      f"({', '.join(sorted({d['day'] for d in steps}))}); independent events: {nev_all}.")
    P(f"cells with |t_day| >= 3 on >= 10 close days: {len(passing)} of {looks}"
      + ("  " + "; ".join(f"{s} {b} h{h} net {m:+.2f}c t {t:+.2f} n_day {nd}" for s, b, h, m, t, nd in passing) if passing else ""))
    P("")

    P("=== VERDICTS (one fixed cell per series; rule: |t_day| >= 3 on >= 10 independent close days, else NOT TOLD APART FROM ZERO) ===")
    for s in a.series:
        v, base = verdicts[s]
        P(f"{s}: {v}  ({base})")
    P("")

    P("CAVEATS")
    cav = [
        "Frames are every ~2 minutes: a volume step may hide several prints, at different prices and sides, and the quote at t is already AFTER the print(s). "
        "The fill price (prev touch) and the aggressor are inferred, not observed; a size drop can be a cancel, a refill can hide a lift (ambiguous steps are dropped, so the kept steps are the clean ones).",
        "`vol` is cumulative contracts as recorded; a step is >0.005 contracts.  The step size n is ignored in the means (one step = one observation); the touch size shown is not the maker's queue.",
        "Coverage is 2-3 days (near-close frames from 2026-12-27, commodity ladders from 2026-12-28 19:00Z).  n_day counts independent close days; with n_day < 10 nothing can be called.  t on 2-3 clusters is not a test.",
        "A markout is NOT a P&L: no queue position (the maker is assumed to sit at the touch, first in line, and to be filled by every step), no inventory, no cancel/replace, no latency, no repeated fills of the same order.",
        "Horizons run from the frame that SHOWS the print; markout is censored when the market has no frame/two-sided mid at t+h before its close (typically deep ITM/OTM rungs go one-sided near settlement), so long horizons in the 0-1h bucket are a selected subsample.",
        "Weekly series (KXAAAGASW, KXDIESELW) and the daily AAA/diesel ladders close days later; they only have 30-minute frames outside their last 3 h, so they have no usable 2-minute steps until their closes enter the recorded window.",
        "Maker fee is the market's own fee tuple (maker01 = 0 on every series studied, as P8 notes say); if Kalshi charged it, `fee_if` (up to 0.44c at 50c) would come off every cell.",
        "Hold-to-settlement outcomes are dominated by the direction of one event per day and by nested rungs, not by spread capture; read them only as an outcome of holding, never as maker edge.",
        "Cells are correlated (same steps at four horizons, buckets overlap with the pooled one); the count `looks` is the number of cells looked at, not independent tests.",
    ]
    ag, cf = tot["last_agree"], tot["last_conflict"]
    cav.insert(0, f"Aggressor inference is checked only against the frame's own `last`: where last sat on a touch of the previous book it agreed on {ag} of {ag + cf} steps where last sat on a touch "
                  f"({100.0 * ag / (ag + cf) if ag + cf else float('nan'):.0f}%); a wrong side flips the sign of that step's markout.  "
                  f"{tot['ambiguous']} two-sided steps were ambiguous and dropped; {tot['onesided']} had a one-sided book at t-1 (no half-spread defined; "
                  f"KXWTI has {cnt['KXWTI']['onesided']} of its {cnt['KXWTI']['steps_2min']} 2-min steps there: its traded rung is deep in the money with no ask) and are excluded.")
    cav.insert(1, "BY CONSTRUCTION the h=2 `move` is biased against the maker: a step is classed as an ask lift / bid hit because the touch at t moved or shrank, which "
                  "itself moves the mid toward the aggressor.  `post_t` (drift after t) is free of that and is the part a quote placed after seeing the print would face; "
                  "the `move` column is what a resting quote at the touch actually experiences.")
    cav.insert(2, f"Every series has n_evt = 1 and n_day = 1 in the recorded window ({ndays_all} close days overall, {nev_all} events), so every cell is a single bet "
                  "per series: the steps within it are serially dependent and t_evt / t_day are undefined (nan), not zero.")
    for c_ in cav:
        P("- " + c_)

    txt = "\n".join(x for x in L if x is not None)
    print(txt)
    if a.md:
        with open(a.md, "w") as fh:
            fh.write("# P8 ladders: maker adverse selection on the two-minute books (print markout)\n\n")
            fh.write(f"Generated {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime())} by `research/notes/p8-ladder-printmarkout-2026-12-29.py` "
                     "(paper only, read-only on data/, a measurement, not a bot).\n\n")
            fh.write("Reproduce: `bash scripts/sync_data.sh && python3 research/notes/p8-ladder-printmarkout-2026-12-29.py "
                     "--md research/notes/p8-ladder-printmarkout-2026-12-29.md > research/notes/p8-ladder-printmarkout-2026-12-29.out.txt`\n\n")
            fh.write("```\n" + txt + "\n```\n")


if __name__ == "__main__":
    main()
