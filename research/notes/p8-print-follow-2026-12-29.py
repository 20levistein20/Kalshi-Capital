#!/usr/bin/env python3
"""P8 flow: does the market CONTINUE in the direction of a taker print enough to pay a TAKER who follows it?

MEASURE, NOT A BOT.  Paper only.  Read-only on data/ (panel.frames, panel.outcomes); writes only the .md it is asked for.

Reproduce (repo root, after `bash scripts/sync_data.sh`; pass the same --end to get the same bytes later):
    python3 research/notes/p8-print-follow-2026-12-29.py --md research/notes/p8-print-follow-2026-12-29.md \
        > research/notes/p8-print-follow-2026-12-29.out.txt
    python3 research/notes/p8-print-follow-2026-12-29.py --selftest        # synthetic checks of the arithmetic

Credit: the step definition and the aggressor rule (`classify`, the 200 s gap, the 30 s frame de-duplication, the 50 s
tolerance for the frame at t+h, the volume epsilon) are copied from the sibling maker study
research/notes/p8-ladder-printmarkout-2026-12-29.py (P8, same day), unchanged.  What is new here: the taker's side of the
trade (entry at the ask, exit at the bid, taker fee both ways), keying on the SETTLE instant `st` (KXWTI), one observation
per event and side, the cluster bootstrap and two placebos.

THE DESIGN IS FIXED IN THE `DESIGN` TEXT BELOW AND WAS WRITTEN BEFORE ANY P&L WAS LOOKED AT.  Only counts and field layouts
of the data (series present, close days, row keys) were inspected first.  Nothing in it is tuned: horizons, entry rule, fee,
selection rule, bootstrap size, seed, placebo draws and the survival screen are constants below.
"""
from __future__ import annotations

import argparse
import bisect
import calendar
import collections
import json
import math
import os
import random
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO)
from engine import fees as ENG_FEES  # noqa: E402
from engine import fine as ENG_FINE  # noqa: E402
from engine import panel  # noqa: E402

SERIES = ["KXBRENTD", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXWTI", "KXCOPPERD", "KXAAAGASD", "KXDIESELD"]
HORIZONS = [2, 6, 10, 20]               # minutes after the ENTRY frame
HOLD = "close"                          # the fifth horizon: hold to the settle instant, settlement outcome
HKEYS = HORIZONS + [HOLD]
VARIANTS = (0, 1)                       # 0: entry at the ask of frame t (the frame that shows the print); 1: ask of the next frame
VNAME = {0: "entry t", 1: "entry t+1"}
PRIMARY = (0, 10)                       # the one cell per series the verdict line names (entry t, 10 min); hold-to-close is shown beside it
WINDOW_H = 3.0
MAX_GAP = 200.0                          # sibling
DEDUP = 30.0                             # sibling
H_TOL = 50.0                             # sibling
EPS = 1e-9
VOL_EPS = 0.005                          # sibling
LOT = 100                                # fee rounding lot (engine.fees.fee_per_contract default use, as the sibling)
SMALL = 10.0                             # displayed contracts at the entry ask below which the print is "thin"
DRAWS = 200                              # random-side placebo draws
SEED = 20261229
BOOT = 2000                              # cluster-bootstrap resamples of close days
BOOT_SEED = 20261230
MIN_DAYS_CI = 5                          # fewer close days: interval is `n/a: too few days`, no t is printed
P_CLEAR = 0.05                           # share of random-side draws at least as good as the real cell
CUT = float(calendar.timegm((2026, 12, 29, 19, 0, 0)))     # `pv` rows began
START = float(calendar.timegm((2026, 12, 26, 0, 0, 0)))    # before the near-close recorder (13:30Z 12-26): earlier frames hold no 2-minute steps

# row layout
TS, YB, YA, YBS, YAS, LAST, VOL, CLOSE, EVENT, SER, FEE, SETTLE, MID = range(13)

DESIGN = """\
DESIGN (fixed before any P&L was seen; nothing below is tuned)
 Question  Does a TAKER who buys what the aggressor of a volume step bought, after the print, net anything after crossing the
           spread and paying the Kalshi taker fee?  (The maker studies say the mid moves toward the aggressor; nobody priced the follower.)
 Data      panel.frames(DATA, fine=True, steps=True) from 2026-12-26 00:00Z; panel.outcomes(DATA).  Series: {series}.
 Rows a bot can see: markets within 3 h of their SETTLE instant (`st` where the record carries it, else close minus the config
           offset, else close: engine.fine.settle_of; KXWTI settles 4 h before its stated close).  Rows that carry `pv` (markets
           OUTSIDE the horizon that traded since the tick before) are NOT visible to a bot: they are excluded from every headline
           cell and shown only on one labelled line (SECTION 4).
 Signal    A volume step = `vol` of one market rises by more than {veps} between two consecutive frames of that market <= {gap:.0f} s
           apart (frames < {dedup:.0f} s apart are one frame); the aggressor is classified by the sibling's rule from the book at t-1
           and t (ask lifted -> buyer; bid hit -> seller); AMBIGUOUS steps, one-sided books at t-1, and crossed/locked books are
           dropped and counted.
 Entry     The taker buys YES at the ASK (aggressor bought YES) or buys NO at the NO ask = 1 - best YES bid (aggressor sold YES), of the
           frame t that SHOWS the step.  Variant `entry t+1`: the same, at the ask of the next frame of that market (<= {gap:.0f} s later,
           not after the settle instant).  No ask -> no entry (counted).
 Exit      Marked at the best bid of the SAME token (YES: yb; NO: 1 - ya; an empty bid is worth 0) in the frame nearest to
           entry_ts + h minutes (h = 2, 6, 10, 20; within {htol:.0f} s; not after the settle instant; none -> censored, counted), minus a
           taker fee on the sale; and the fifth horizon `close`: hold to settlement, payout from panel.outcomes (binary only), no exit fee.
           Horizons run from the ENTRY frame in both variants.
 Fee       engine.fees.fee_per_contract(cfg, market, price, lot={lot}) x 100 = cents per contract, the market's own fee tuple (taker
           0.07 x M x P x (1-P), rounded up to the cent over a lot of {lot}); charged on the entry, and on a sale at the mark.
 Net       mark exit: 100 x bid_exit - 100 x ask_entry - fee_entry - fee_exit;  hold: 100 x payout - 100 x ask_entry - fee_entry.
 Unit      ONE observation per (event, aggressor side, horizon, entry variant): among that event's valid steps on that side, the rung
           whose mean |mid(t-1) - 0.5| is smallest (nearest the money; ties: more contracts, then id), and on that rung its LARGEST step
           (ties: earliest).  Nested rungs of an event are one bet.  The step is chosen per horizon among steps with a valid entry and
           a valid exit (so a censored step does not hide the event); this conditions the choice on the book still being quoted at t+h.
 Clusters  close day = UTC date of the market's close; the mean is the plain mean over observations; the interval is a cluster
           bootstrap over close days ({boot} resamples of whole days, seed {bseed}, 2.5%/97.5% order statistics).  With fewer than
           {mind} close days the interval is printed `n/a: too few days` and no t statistic is printed anywhere.
 Capacity  Share of classified steps whose displayed size at the entry ask is below {small:.0f} contracts (entry t and entry t+1).
 Placebo 1 Random aggressor side: every classified step gets a fair-coin side ({draws} draws, seed {seed}); the whole pipeline (selection,
           entry, exit, fee) is rerun; p_rand = share of draws whose cell mean is >= the real cell mean.
 Placebo 2 Cross-series signal: the step keeps its own market, times and prices, but the aggressor side is taken from the largest
           classified step of a DIFFERENT series at the same frame timestamp; no such step -> the step is dropped from this placebo.
 Verdict   one fixed cell per series: entry t, h = 10 min (hold-to-close printed beside it).  n_day < {mind}: UNPROVEN (no interval).
           n_day >= {mind}: LEAD only if the interval excludes 0 on the positive side AND both placebos are cleared (p_rand <= {pclear},
           real mean > cross-series mean); interval entirely negative: MEASURED NEGATIVE; n_day >= 10, interval spanning 0 with half-width
           <= 2c: MEASURED NULL; anything else UNPROVEN.
 Survival  a (unit, horizon) pair SURVIVES the placebo screen only if: n_day(entry t) >= 2 and >= 2 close days have a positive day-mean;
           mean(entry t) > 0 and mean(entry t+1) > 0; p_rand(entry t) <= {pclear}; and the cross-series mean (entry t) is below the real mean.
 Looks     {looks_real} real P&L cells ({nunits} units [8 series + pool] x {nh} horizons x 2 entry variants) + {looks_pv} cells of the labelled pv line
           = {looks_tot} P&L cells printed; each real cell also carries two placebo comparisons ({looks_pl} placebo cells).  Every one is printed;
           none is hidden.  The cells are NOT independent (the same steps at five horizons, the pool contains the series).
"""


# ------------------------------------------------------------------ small helpers
def fnum(x, w=7, d=2, sign=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "nan".rjust(w)
    return f"{x:+{w}.{d}f}" if sign else f"{x:{w}.{d}f}"


def cstr(x, d=2):
    return "n/a" if (x is None or x != x) else f"{x:+.{d}f}c"


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def hhmm(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def classify(p, c, n):
    """COPIED from p8-ladder-printmarkout-2026-12-29.py (P8 sibling), unchanged.  p, c rows at t-1, t.
    -> 'buy' (ask lifted: buyer-initiated), 'sell' (bid hit: seller-initiated), or None (ambiguous)."""
    a0, b0 = p[YA], p[YB]
    ask = False
    if a0 is not None:
        if c[YA] is None or c[YA] > a0 + EPS:
            ask = True
        elif abs(c[YA] - a0) <= EPS and (p[YAS] - c[YAS]) >= 0.5 * n:
            ask = True
    bid = False
    if b0 is not None:
        if c[YB] is None or c[YB] < b0 - EPS:
            bid = True
        elif abs(c[YB] - b0) <= EPS and (p[YBS] - c[YBS]) >= 0.5 * n:
            bid = True
    if ask and not bid:
        return "buy"
    if bid and not ask:
        return "sell"
    return None


def fee_cents(cfg, fee_tuple, px):
    """Taker fee in cents per contract at price px (engine.fees, lot of LOT)."""
    if px is None or px <= 0.0 or px >= 1.0:
        return 0.0
    return 100.0 * ENG_FEES.fee_per_contract(cfg, {"fee": fee_tuple}, px, maker=False, lot=LOT)


# ------------------------------------------------------------------ loading
def mkrow(ts, m, offs):
    yb, ya = m.get("yb"), m.get("ya")
    settle = ENG_FINE.settle_of(m, offs)
    mid = 0.5 * (yb + ya) if (yb is not None and ya is not None) else None
    return (ts, yb, ya, m.get("ybs") or 0.0, m.get("yas") or 0.0, m.get("last"), m.get("vol") or 0.0, m.get("close"),
            m.get("event"), m["series"], m.get("fee"), settle, mid)


def pvrow(m, pv, offs):
    """The row of the tick BEFORE, from a `pv` = [ts, vol, yb, ya, ybs, yas, last]."""
    ts, vol, yb, ya, ybs, yas, last = pv
    settle = ENG_FINE.settle_of(m, offs)
    mid = 0.5 * (yb + ya) if (yb is not None and ya is not None) else None
    return (ts, yb, ya, ybs or 0.0, yas or 0.0, last, vol or 0.0, m.get("close"), m.get("event"), m["series"], m.get("fee"), settle, mid)


def load(data, start, end, series, offs, cap=None):
    """-> near {market: rows} (rows a bot sees, pv rows excluded), allq {market: rows} (adds the pv rows' own books, for the pv line's marks),
    pvs [(prev_row, row)] of the pv rows, counters."""
    near = collections.defaultdict(list)
    allq = collections.defaultdict(list)
    pvs = []
    want = set(series)
    meta = collections.Counter()
    first = last = None
    kw = {"fine": True, "steps": True, "start": start, "with_source": True}
    if end is not None:
        kw["end"] = end
    for fr, src in panel.frames(data, **kw):
        ts = fr["ts"]
        meta["frames"] += 1
        first = ts if first is None else first
        last = ts
        if src == "fine":
            nn = sum(1 for m in fr["markets"] if "pv" not in m)
            dk = day_of(ts)
            meta[("ticks", dk)] += 1
            meta[("maxrows", dk)] = max(meta[("maxrows", dk)], nn)
            if cap and nn >= cap:
                meta[("capped", dk)] += 1
        for m in fr["markets"]:
            if m.get("series") not in want:
                continue
            row = mkrow(ts, m, offs)
            if "pv" in m:
                meta["pv_rows"] += 1
                pvs.append((pvrow(m, m["pv"], offs), row, m["id"]))
                lst = allq[m["id"]]
                if not (lst and ts - lst[-1][TS] < DEDUP):
                    lst.append(row)
                continue
            if m.get("yb") is not None and m.get("ya") is not None and m["yb"] >= m["ya"] - EPS:
                meta["crossed_or_locked_rows"] += 1
            lst = near[m["id"]]
            if not (lst and ts - lst[-1][TS] < DEDUP):
                lst.append(row)
            lst = allq[m["id"]]
            if not (lst and ts - lst[-1][TS] < DEDUP):
                lst.append(row)
    return near, allq, pvs, meta, first, last


# ------------------------------------------------------------------ the trade
def tok_entry(row, tok):
    """-> (price, displayed size) of the ask of token `tok` in `row`, or None."""
    if tok == "Y":
        return None if row[YA] is None else (row[YA], row[YAS])
    return None if row[YB] is None else (1.0 - row[YB], row[YBS])


def tok_bid(row, tok):
    """Best bid of the token in the row (0.0 when the side has no bid)."""
    if tok == "Y":
        return 0.0 if row[YB] is None else row[YB]
    return 0.0 if row[YA] is None else 1.0 - row[YA]


def frame_at(rows, tss, target, settle):
    """The frame of this market nearest `target` within H_TOL and not after the settle instant (sibling `mid_at`'s frame rule)."""
    if settle is None or target > settle + EPS:
        return None
    i = bisect.bisect_left(tss, target)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(rows) and abs(rows[j][TS] - target) <= H_TOL and rows[j][TS] <= settle + EPS:
            if best is None or abs(rows[j][TS] - target) < abs(rows[best][TS] - target):
                best = j
    return best


def trade_cells(cfg, rows, tss, k, settle, fee_t, outcome, hmins, variants=VARIANTS):
    """All (variant, token) entries and their net per horizon for a step shown by rows[k].
    -> {v: {tok: {'px','size','ts','net': {h: (net, gross, fee) or None}}}} (None when no entry)."""
    out = {}
    for v in variants:
        e = k if v == 0 else k + 1
        out[v] = {}
        if e >= len(rows):
            out[v] = {"Y": None, "N": None}
            continue
        er = rows[e]
        if v == 1 and (er[TS] - rows[k][TS] > MAX_GAP or er[TS] > settle + EPS):
            out[v] = {"Y": None, "N": None}
            continue
        for tok in ("Y", "N"):
            ent = tok_entry(er, tok)
            if ent is None:
                out[v][tok] = None
                continue
            px, sz = ent
            f_in = fee_cents(cfg, fee_t, px)
            cell = {"px": px, "size": sz, "ts": er[TS], "spread": 100.0 * (er[YA] - er[YB]) if (er[YA] is not None and er[YB] is not None) else None, "net": {}}
            for h in hmins:
                if h == HOLD:
                    if outcome is None:
                        cell["net"][h] = None
                    else:
                        pay = outcome if tok == "Y" else 1.0 - outcome
                        gross = 100.0 * (pay - px)
                        cell["net"][h] = (gross - f_in, gross, f_in)
                    continue
                j = frame_at(rows, tss, er[TS] + 60.0 * h, settle)
                if j is None or j <= e:
                    cell["net"][h] = None
                    continue
                bid = tok_bid(rows[j], tok)
                f_out = fee_cents(cfg, fee_t, bid)
                gross = 100.0 * (bid - px)
                cell["net"][h] = (gross - f_in - f_out, gross, f_in + f_out)
            out[v][tok] = cell
    return out


def binary_outcome(outcomes, mid):
    r = outcomes.get(mid)
    if isinstance(r, (list, tuple)) and r and r[0] in (0.0, 1.0):
        return float(r[0])
    return None


# ------------------------------------------------------------------ steps
def detect_near(near, cfg, outcomes, census):
    """Volume steps of markets inside their last 3 h (rows a bot sees).  -> list of step dicts (classified only)."""
    steps = []
    for mid in sorted(near):
        rows = near[mid]
        if len(rows) < 2:
            continue
        tss = [r[TS] for r in rows]
        outc = binary_outcome(outcomes, mid)
        for k in range(1, len(rows)):
            p, c = rows[k - 1], rows[k]
            n = c[VOL] - p[VOL]
            s = c[SER]
            if n < -VOL_EPS:
                census[s]["vol_down"] += 1
            if n <= VOL_EPS:
                continue
            census[s]["steps_all"] += 1
            if c[TS] - p[TS] > MAX_GAP:
                census[s]["gap_excl"] += 1
                continue
            settle = c[SETTLE]
            if settle is None:
                census[s]["no_settle"] += 1
                continue
            htc = (settle - c[TS]) / 3600.0
            if htc < 0 or htc >= WINDOW_H:
                census[s]["outside_3h_or_after_settle"] += 1
                continue
            census[s]["steps_win"] += 1
            if p[YB] is None or p[YA] is None:
                census[s]["onesided"] += 1
                continue
            if p[YB] >= p[YA] - EPS or (c[YB] is not None and c[YA] is not None and c[YB] >= c[YA] - EPS):
                census[s]["bad_book"] += 1
                continue
            side = classify(p, c, n)
            if side is None:
                census[s]["ambiguous"] += 1
                continue
            census[s]["buy" if side == "buy" else "sell"] += 1
            lp = c[LAST]
            if lp is not None and p[YA] > p[YB] + EPS:
                if abs(lp - p[YA]) <= EPS:
                    census[s]["last_agree" if side == "buy" else "last_conflict"] += 1
                elif abs(lp - p[YB]) <= EPS:
                    census[s]["last_agree" if side == "sell" else "last_conflict"] += 1
                else:
                    census[s]["last_other"] += 1
            if c[TS] >= CUT:
                census[s]["classified_after_19Z"] += 1
            tc = trade_cells(cfg, rows, tss, k, settle, c[FEE], outc, HKEYS)
            post = {}
            for h in HORIZONS:
                j = frame_at(rows, tss, c[TS] + 60.0 * h, settle)
                m1 = rows[j][MID] if j is not None else None
                post[h] = None if (m1 is None or c[MID] is None) else 100.0 * (1.0 if side == "buy" else -1.0) * (m1 - c[MID])
            for v in VARIANTS:
                for tok in ("Y", "N"):
                    if tc[v][tok] is None:
                        census[s][f"noentry_v{v}_{tok}"] += 1
            steps.append({"series": s, "mid": mid, "event": c[EVENT], "close": c[CLOSE], "day": day_of(c[CLOSE]), "ts": c[TS], "htc": htc, "n": n,
                          "side": side, "mid_prev": p[MID], "tc": tc, "outcome": outc, "post": post})
    steps.sort(key=lambda d: (d["ts"], d["mid"]))
    return steps


def detect_pv(pvs, cfg, census):
    """The pv line: steps of markets OUTSIDE their last 3 h, from the book of the tick before.  -> [(prev_row, row, n, side, market_id)]."""
    steps = []
    for prev, c, mid in pvs:
        s = c[SER]
        census[s]["pv_rows"] += 1
        n = c[VOL] - prev[VOL]
        if n <= VOL_EPS:
            census[s]["pv_no_step"] += 1
            continue
        if c[TS] - prev[TS] > MAX_GAP:
            census[s]["pv_gap_excl"] += 1
            continue
        settle = c[SETTLE]
        hleft = None if settle is None else (settle - c[TS]) / 3600.0
        if hleft is not None and hleft < 0.0:
            census[s]["pv_after_settle"] += 1          # a decided market (e.g. the KXWTI ladder after 19:30Z): not a step to follow
            continue
        inside = hleft is not None and hleft < WINDOW_H
        if inside:
            census[s]["pv_inside3h_rows"] += 1
        if prev[YB] is None or prev[YA] is None:
            census[s]["pv_onesided"] += 1
            continue
        if prev[YB] >= prev[YA] - EPS or (c[YB] is not None and c[YA] is not None and c[YB] >= c[YA] - EPS):
            census[s]["pv_bad_book"] += 1
            continue
        side = classify(prev, c, n)
        if side is None:
            census[s]["pv_ambiguous"] += 1
            continue
        if inside:
            census[s]["pv_inside3h_classified"] += 1     # a market INSIDE its last 3 h that the recorder's row cap left out of the near-close frame
            continue
        census[s]["pv_buy" if side == "buy" else "pv_sell"] += 1
        steps.append((prev, c, n, side, mid))
    return steps


# ------------------------------------------------------------------ selection and statistics
def select(steps, labels, v, h):
    """One observation per (event, label): the rung nearest the money, on it the largest step.  `labels` is parallel to `steps`
    (None = step not used).  -> list of obs dicts."""
    groups = collections.defaultdict(list)
    for st, lab in zip(steps, labels):
        if lab is None:
            continue
        tok = "Y" if lab == "buy" else "N"
        cell = st["tc"][v][tok]
        if cell is None:
            continue
        r = cell["net"].get(h)
        if r is None:
            continue
        groups[(st["event"], lab)].append((st, cell, r))
    obs = []
    for key in sorted(groups):
        by = collections.defaultdict(list)
        for it in groups[key]:
            by[it[0]["mid"]].append(it)

        def rkey(mid):
            lst = by[mid]
            return (sum(abs(x[0]["mid_prev"] - 0.5) for x in lst) / len(lst), -sum(x[0]["n"] for x in lst), mid)

        best = min(by, key=rkey)
        st, cell, r = min(by[best], key=lambda x: (-x[0]["n"], x[0]["ts"]))
        obs.append({"series": st["series"], "event": st["event"], "day": st["day"], "side": key[1], "ts": st["ts"], "net": r[0], "gross": r[1],
                    "fee": r[2], "px": cell["px"], "mid": st["mid"]})
    return obs


def count_groups(steps, labels, v):
    """(event, label) groups that have at least one step with a valid entry, by series."""
    seen = set()
    for st, lab in zip(steps, labels):
        if lab is None:
            continue
        tok = "Y" if lab == "buy" else "N"
        if st["tc"][v][tok] is not None:
            seen.add((st["series"], st["event"], lab))
    cnt = collections.Counter()
    for s, _e, _l in seen:
        cnt[s] += 1
    return cnt


def unit_obs(obs, unit):
    return obs if unit == "POOL" else [o for o in obs if o["series"] == unit]


def summarize(obs):
    d = {"n_obs": len(obs), "n_evt": len({o["event"] for o in obs}), "n_day": len({o["day"] for o in obs}),
         "mean": mean([o["net"] for o in obs]), "gross": mean([o["gross"] for o in obs]), "fee": mean([o["fee"] for o in obs]),
         "n_aft": sum(1 for o in obs if o["ts"] >= CUT)}
    days = collections.defaultdict(list)
    for o in obs:
        days[o["day"]].append(o["net"])
    d["daymeans"] = {k: (mean(v), len(v)) for k, v in sorted(days.items())}
    d["days_pos"] = sum(1 for k, (m, _n) in d["daymeans"].items() if m > 0)
    return d


def boot_ci(obs):
    """Cluster bootstrap over close days of the mean over observations; None when fewer than MIN_DAYS_CI days."""
    byday = collections.defaultdict(list)
    for o in obs:
        byday[o["day"]].append(o["net"])
    days = sorted(byday)
    if len(days) < MIN_DAYS_CI:
        return None
    sums = [sum(byday[d]) for d in days]
    cnts = [len(byday[d]) for d in days]
    rng = random.Random(BOOT_SEED)
    k = len(days)
    res = []
    for _ in range(BOOT):
        idx = [rng.randrange(k) for _ in range(k)]
        res.append(sum(sums[i] for i in idx) / sum(cnts[i] for i in idx))
    res.sort()
    return res[int(0.025 * BOOT)], res[int(0.975 * BOOT) - 1]


def ci_text(ci):
    return "n/a: too few days" if ci is None else f"[{ci[0]:+.2f},{ci[1]:+.2f}]"


def cross_labels(steps, order):
    """Label from a different series' largest classified step at the same frame timestamp (None when there is none)."""
    byts = collections.defaultdict(list)
    for st in steps:
        byts[st["ts"]].append((-st["n"], order[st["series"]], st["mid"], st["side"], st["series"]))
    out = []
    for st in steps:
        cand = sorted(x for x in byts[st["ts"]] if x[4] != st["series"])
        out.append(cand[0][3] if cand else None)
    return out


def sweep(steps, labels):
    """-> {(v, h): obs list} for one labelling."""
    return {(v, h): select(steps, labels, v, h) for v in VARIANTS for h in HKEYS}


def sibling():
    """The sibling maker study, imported unchanged, for the plumbing cross-check of SECTION 6."""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p8-ladder-printmarkout-2026-12-29.py")
    spec = importlib.util.spec_from_file_location("p8_sibling_printmarkout", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ report
def build(a):
    cfg = json.load(open(os.path.join(REPO, "config", "fund.json")))
    offs = ENG_FINE.offsets(cfg)
    near, allq, pvs, meta, first, last = load(a.data, START, a.end, a.series, offs, cap=int(cfg["fine"].get("max_rows") or 0))
    outcomes = panel.outcomes(a.data)
    census = collections.defaultdict(collections.Counter)
    steps = detect_near(near, cfg, outcomes, census)
    units = list(a.series) + ["POOL"]
    order = {s: i for i, s in enumerate(a.series)}
    L = []
    P = L.append

    nunits = len(units)
    looks_real = nunits * len(HKEYS) * len(VARIANTS)
    looks_pv = len(HORIZONS)
    looks_pl = 2 * looks_real
    P(f"P8 print-follow: does a taker who buys what the aggressor bought net anything?  "
      f"(frames {meta['frames']}, {hhmm(first)} .. {hhmm(last)}; last frame ts {last!r}: pass it as --end to reproduce these bytes)")
    P("")
    P(DESIGN.format(series=", ".join(a.series), veps=VOL_EPS, gap=MAX_GAP, dedup=DEDUP, htol=H_TOL, lot=LOT, boot=BOOT, bseed=BOOT_SEED, mind=MIN_DAYS_CI,
                    small=SMALL, draws=DRAWS, seed=SEED, pclear=P_CLEAR, looks_real=looks_real, nunits=nunits, nh=len(HKEYS), looks_pv=looks_pv,
                    looks_tot=looks_real + looks_pv, looks_pl=looks_pl))
    P("AMENDMENT (written after the first full run of this script, which printed the headline cells now in SECTION 1 unchanged): nothing in the DESIGN above was changed and no cell was added to the headline.  "
      "Two data-quality items were added because the first run showed them: (a) SECTION 3's recorder-cap lines and the `in3h_*` columns of SECTION 4 (pv rows can belong to a market INSIDE its last 3 h, "
      "contrary to the data note that says outside); (b) SECTION 6, a drift diagnostic and a cross-check of this script's steps against the sibling study run unchanged, added because the question "
      "assumes the sibling's `post_t` is signed toward the aggressor and the sibling's code signs it for the maker.  Full runs of this script before the final one: 2 (the first, and a second after adding (a) and (b); SECTION 1 was identical in both), plus one that failed on a name clash before printing anything.")
    P("")

    # ---------- section 0: census
    P("=== SECTION 0: census (volume steps of markets inside their last 3 h to the SETTLE instant) ===")
    hdr = ("series", "steps_all", "gap>200s", "out3h/post", "win_2min", "onesided", "bad_book", "ambig", "ambig%", "buy", "sell", "classif",
           "events", "closeDays", "after19Z", "noEntT_Y", "noEntT_N", "noEntT1_Y", "noEntT1_N", "vol_down")
    P(" ".join(h.rjust(10) for h in hdr))
    tot = collections.Counter()
    for s in a.series:
        c = census[s]
        cl = c["buy"] + c["sell"]
        two = cl + c["ambiguous"]
        evs = {st["event"] for st in steps if st["series"] == s}
        dys = {st["day"] for st in steps if st["series"] == s}
        row = (s, c["steps_all"], c["gap_excl"], c["outside_3h_or_after_settle"], c["steps_win"], c["onesided"], c["bad_book"], c["ambiguous"],
               f"{100.0 * c['ambiguous'] / two:.1f}" if two else "n/a", c["buy"], c["sell"], cl, len(evs), len(dys), c["classified_after_19Z"],
               c["noentry_v0_Y"], c["noentry_v0_N"], c["noentry_v1_Y"], c["noentry_v1_N"], c["vol_down"])
        P(" ".join(str(x).rjust(10) for x in row))
        tot.update(c)
    two = tot["buy"] + tot["sell"] + tot["ambiguous"]
    P(f"ALL: steps_all {tot['steps_all']}  inside 3 h {tot['steps_win']}  classified {tot['buy'] + tot['sell']}  ambiguous {tot['ambiguous']} "
      f"({100.0 * tot['ambiguous'] / two if two else float('nan'):.1f}% of two-sided in-window steps)  onesided-at-t-1 {tot['onesided']}  "
      f"crossed/locked-book steps {tot['bad_book']}  crossed/locked rows seen {meta['crossed_or_locked_rows']}  volume decreases {tot['vol_down']}")
    aaa = [s for s in a.series if s.startswith("KXAAA") or s.startswith("KXDIESEL")]
    P("AAA/diesel daily series (mostly outside the last 3 h): " + "; ".join(
        f"{s}: {census[s]['steps_all']} vol steps in all, {census[s]['steps_win']} inside 3 h, {census[s]['buy'] + census[s]['sell']} classified" for s in aaa))
    P("Close days with any classified step: " + ", ".join(sorted({st['day'] for st in steps})) + f"   (events {len({st['event'] for st in steps})})")
    la, lc = tot["last_agree"], tot["last_conflict"]
    P(f"Aggressor check against the frame's own `last` (diagnostic only, never used to classify): where `last` sat on a touch of the book at t-1 it agreed with the classified side on {la} of {la + lc} steps "
      f"({100.0 * la / (la + lc) if la + lc else float('nan'):.0f}%); `last` elsewhere on {tot['last_other']}.")
    P("Classified steps by close day x series (n):")
    dd = collections.Counter((st["day"], st["series"]) for st in steps)
    for d in sorted({k[0] for k in dd}):
        P(f"  {d}: " + "  ".join(f"{s}={dd[(d, s)]}" for s in a.series if dd[(d, s)]))
    P("Close instants (UTC) of events with a classified step: " + "; ".join(
        f"{s}: " + ",".join(sorted({hhmm(st['close']) for st in steps if st['series'] == s})) for s in a.series if any(st['series'] == s for st in steps)))
    P(f"KXWTI keyed on the settle instant: {census['KXWTI']['steps_win']} in-window steps, {census['KXWTI']['outside_3h_or_after_settle']} volume steps fell after the "
      f"settle instant or outside 3 h (frames recorded after the WTI settle instant are a decided ladder and are excluded, not measured).")
    P("")

    # ---------- real, placebos
    real_lab = [st["side"] for st in steps]
    real = sweep(steps, real_lab)
    xlab = cross_labels(steps, order)
    cross = sweep(steps, xlab)
    n_x = sum(1 for x in xlab if x is not None)
    rng = random.Random(SEED)
    draws = collections.defaultdict(list)       # (unit, v, h) -> [means]
    for _ in range(DRAWS):
        lab = ["buy" if rng.random() < 0.5 else "sell" for _ in steps]
        sw = sweep(steps, lab)
        for (v, h), obs in sw.items():
            for u in units:
                uo = unit_obs(obs, u)
                draws[(u, v, h)].append(mean([o["net"] for o in uo]) if uo else float("nan"))

    P("=== SECTION 1: headline, entry at the ask, exit at the bid, taker fee both ways (cents per contract) ===")
    P(f"Cross-series placebo: {n_x} of {len(steps)} classified steps found a different series' step at the same frame timestamp.")
    P("n_obs: one per (event, side); n_evt events; n_day close days; n_aft: observations whose step is at or after 2026-12-29 19:00Z; grp = (event,side) groups with a "
      "valid entry, censored = grp - n_obs; gross = mean (exit - entry) before fees; fee = mean total fee; mean = mean net; CI = cluster bootstrap over close days; "
      "dpos = close days with a positive day-mean; pl_rand = mean over 200 random-side draws, p_rand = share of draws >= real; x_ser = cross-series placebo mean (n_obs).")
    hdr = ("entry", "h", "n_obs", "n_evt", "n_day", "n_aft", "censored", "gross", "fee", "mean", "CI95(days)", "dpos", "pl_rand", "p_rand", "x_ser", "x_n")
    cells = {}
    for u in units:
        P(f"-- {u}")
        P(" ".join(x.rjust(10) for x in hdr))
        for v in VARIANTS:
            grp = count_groups(steps, real_lab, v)
            ng = sum(grp.values()) if u == "POOL" else grp[u]
            for h in HKEYS:
                uo = unit_obs(real[(v, h)], u)
                sm = summarize(uo)
                ci = boot_ci(uo)
                dr = [x for x in draws[(u, v, h)] if x == x]
                if sm["n_obs"] and dr:
                    p_rand = sum(1 for x in dr if x >= sm["mean"] - 1e-12) / len(dr)
                    pl = mean(dr)
                else:
                    p_rand = pl = float("nan")
                xo = unit_obs(cross[(v, h)], u)
                xm = mean([o["net"] for o in xo]) if xo else float("nan")
                cells[(u, v, h)] = {"sum": sm, "ci": ci, "p_rand": p_rand, "pl": pl, "xm": xm, "xn": len(xo), "grp": ng}
                row = (VNAME[v], h, sm["n_obs"], sm["n_evt"], sm["n_day"], sm["n_aft"], ng - sm["n_obs"], fnum(sm["gross"], 10), fnum(sm["fee"], 10, sign=False),
                       fnum(sm["mean"], 10), ci_text(ci), f"{sm['days_pos']}/{sm['n_day']}", fnum(pl, 10), fnum(p_rand, 10, 3, sign=False),
                       fnum(xm, 10), len(xo))
                P(" ".join(str(x).rjust(10) for x in row))
    P("")
    P("Pool by close day (mean net cents, n obs):")
    for v in VARIANTS:
        for h in HKEYS:
            dm = cells[("POOL", v, h)]["sum"]["daymeans"]
            P(f"  {VNAME[v]:9s} h={str(h):5s} " + "  ".join(f"{d[5:]}: {m:+.2f} (n={n})" for d, (m, n) in dm.items()))
    P("")

    # ---------- capacity
    P("=== SECTION 2: capacity: displayed size at the entry ask, and the spread paid (classified steps with an entry) ===")
    P(" ".join(x.rjust(11) for x in ("series", "entry", "steps", f"size<{int(SMALL)}", "share<10", "median_sz", "mean_sprd_c")))
    for u in units:
        for v in VARIANTS:
            sz, sp = [], []
            for st in steps:
                if u != "POOL" and st["series"] != u:
                    continue
                tok = "Y" if st["side"] == "buy" else "N"
                cell = st["tc"][v][tok]
                if cell is None:
                    continue
                sz.append(cell["size"])
                if cell["spread"] is not None:
                    sp.append(cell["spread"])
            sz.sort()
            med = (sz[len(sz) // 2] if len(sz) % 2 else 0.5 * (sz[len(sz) // 2 - 1] + sz[len(sz) // 2])) if sz else float("nan")
            small = sum(1 for x in sz if x < SMALL)
            P(" ".join(str(x).rjust(11) for x in (u, VNAME[v], len(sz), small, f"{100.0 * small / len(sz):.1f}%" if sz else "n/a", fnum(med, 11, 1, sign=False),
                                                   fnum(mean(sp), 11, 2, sign=False))))
    P("")

    # ---------- sample after 19Z
    P("=== SECTION 3: which part of the sample lies after 2026-12-29 19:00Z (when `pv` rows began) ===")
    aft = [st for st in steps if st["ts"] >= CUT]
    P(f"Classified in-window steps: {len(steps)}, of which at or after 19:00Z on 12-29: {len(aft)} ({100.0 * len(aft) / len(steps) if steps else float('nan'):.1f}%).")
    for s in a.series:
        n_all = sum(1 for st in steps if st["series"] == s)
        n_aft = sum(1 for st in aft if st["series"] == s)
        dys = sorted({st["day"] for st in steps if st["series"] == s})
        dys_aft = sorted({st["day"] for st in aft if st["series"] == s})
        P(f"  {s:10s} {n_all:5d} classified steps, {n_aft:5d} at/after 19:00Z; close days {','.join(d[5:] for d in dys) or '-'}; "
          f"of them with steps after 19:00Z: {','.join(d[5:] for d in dys_aft) or '-'}")
    P("The in-window frames themselves are the same kind before and after 19:00Z (the `pv` change only ADDED rows for markets outside their last 3 h, which no headline cell uses); "
      "the per-series counts above say which closes those are.")
    P("")

    P("Recorder cap on the near-close frames (fine.max_rows = %d rows a tick, nearest settle first): per UTC day, fine ticks / most near-close rows in one tick / ticks at the cap:" % int(cfg["fine"].get("max_rows") or 0))
    for dk in sorted({k[1] for k in meta if isinstance(k, tuple) and k[0] == "ticks"}):
        P(f"  {dk}: {meta[('ticks', dk)]} ticks, max {meta[('maxrows', dk)]} rows, {meta[('capped', dk)]} ticks at the cap")
    P("On a capped tick the farthest-from-settle markets of the window are left out of the frame, so the gap rule drops their steps from the headline (counted in `gap>200s`, which also holds every 30-minute step outside the window); the engine writes them as pv rows "
      "(SECTION 4, `in3h_*`).  This thins the headline sample on the capped ticks; it does not add a bias on the side of the print, but whichever busy ticks fall at the cap are over-represented in what is missing.")
    nooc = sorted({(st["series"], st["event"]) for st in steps if st["outcome"] is None})
    P("Events with a classified step whose market has no binary result in panel.outcomes yet (hold-to-close is censored for them): " + (", ".join(f"{s_} {e_}" for s_, e_ in nooc) or "none"))
    P("")

    # ---------- pv line
    P("=== SECTION 4: LABELLED LINE, NOT VISIBLE TO A BOT: steps of markets OUTSIDE their last 3 h (rows with `pv`, 2026-12-29 19:05Z on) ===")
    P("`in3h_rows`: pv rows of a market that is INSIDE its last 3 h to the settle instant (the recorder's near-close frame is capped at fine.max_rows and drops the farthest-to-close markets on busy ticks; "
      "the engine then writes the step as a pv row).  They are not in the headline (rule: pv rows are excluded), and not in `buy`/`sell` here; `in3h_clsf` counts those that classify cleanly = the in-window steps the headline sample misses; `aftSettle` = pv rows of a market already past its settle instant (decided), dropped.")
    P("The row is the book after the trades, `pv` the book before; marks come only from a frame that happens to exist at entry + h (the 30-minute full frames and other pv rows), "
      "so most steps have no exit mark and the ones that do are those where the market traded again: a selected subsample.  Entry t only.  No hold-to-close (closes are > 3 h away).")
    pvsteps = detect_pv(pvs, cfg, census)
    hdr = ("series", "pv_rows", "no_step", "gap>200s", "onesided", "bad_book", "ambig", "buy", "sell", "in3h_rows", "in3h_clsf", "aftSettle")
    P(" ".join(x.rjust(10) for x in hdr))
    for s in a.series:
        c = census[s]
        P(" ".join(str(x).rjust(10) for x in (s, c["pv_rows"], c["pv_no_step"], c["pv_gap_excl"], c["pv_onesided"], c["pv_bad_book"], c["pv_ambiguous"], c["pv_buy"], c["pv_sell"],
                                              c["pv_inside3h_rows"], c["pv_inside3h_classified"], c["pv_after_settle"])))
    pv_steps = []
    for prev, c, n, side, mid in pvsteps:
        rows = allq[mid]
        tss = [r[TS] for r in rows]
        k = bisect.bisect_left(tss, c[TS] - DEDUP)
        while k < len(rows) and rows[k][TS] < c[TS] - DEDUP:
            k += 1
        if k >= len(rows) or abs(rows[k][TS] - c[TS]) > DEDUP:
            census[c[SER]]["pv_row_not_in_seq"] += 1
            continue
        settle = c[SETTLE] if c[SETTLE] is not None else c[CLOSE]
        tc = trade_cells(cfg, rows, tss, k, settle, c[FEE], None, HORIZONS, variants=(0,))
        pv_steps.append({"series": c[SER], "mid": mid, "event": c[EVENT], "close": c[CLOSE], "day": day_of(c[CLOSE]), "ts": c[TS], "htc": (settle - c[TS]) / 3600.0,
                         "n": n, "side": side, "mid_prev": prev[MID], "tc": tc, "outcome": None})
    pv_steps.sort(key=lambda d: (d["ts"], d["mid"]))
    pv_lab = [st["side"] for st in pv_steps]
    P(f"pv steps classified: {len(pv_steps)}; with an exit mark at h = " + ", ".join(
        f"{h}: {sum(1 for st in pv_steps for tok in ('Y' if st['side'] == 'buy' else 'N',) if st['tc'][0][tok] is not None and st['tc'][0][tok]['net'].get(h) is not None)}"
        for h in HORIZONS))
    hdr = ("entry", "h", "n_obs", "n_evt", "n_day", "gross", "fee", "mean", "CI95(days)")
    P(" ".join(x.rjust(10) for x in hdr))
    pv_cells = {}
    for h in HORIZONS:
        obs = select(pv_steps, pv_lab, 0, h)
        sm = summarize(obs)
        ci = boot_ci(obs)
        pv_cells[h] = (sm, ci)
        P(" ".join(str(x).rjust(10) for x in ("entry t", h, sm["n_obs"], sm["n_evt"], sm["n_day"], fnum(sm["gross"], 10), fnum(sm["fee"], 10, sign=False), fnum(sm["mean"], 10), ci_text(ci))))
    P("")

    # ---------- survival screen and verdicts
    P("=== SECTION 5: placebo screen and verdicts ===")
    surv = []
    for u in units:
        for h in HKEYS:
            c0, c1 = cells[(u, 0, h)], cells[(u, 1, h)]
            s0, s1 = c0["sum"], c1["sum"]
            ok = (s0["n_day"] >= 2 and s0["days_pos"] >= 2 and s0["n_obs"] > 0 and s0["mean"] > 0 and s1["n_obs"] > 0 and s1["mean"] > 0
                  and c0["p_rand"] == c0["p_rand"] and c0["p_rand"] <= P_CLEAR and c0["xn"] > 0 and c0["xm"] < s0["mean"])
            if ok:
                surv.append((u, h, s0["mean"], s1["mean"], s0["n_obs"], s0["n_day"], s0["days_pos"], c0["p_rand"], c0["xm"]))
    npos = sum(1 for u in units for v in VARIANTS for h in HKEYS if cells[(u, v, h)]["sum"]["n_obs"] and cells[(u, v, h)]["sum"]["mean"] > 0)
    nreal = sum(1 for u in units for v in VARIANTS for h in HKEYS if cells[(u, v, h)]["sum"]["n_obs"])
    nclear = sum(1 for u in units for v in VARIANTS for h in HKEYS if cells[(u, v, h)]["sum"]["n_obs"] and cells[(u, v, h)]["p_rand"] == cells[(u, v, h)]["p_rand"]
                 and cells[(u, v, h)]["p_rand"] <= P_CLEAR)
    P(f"Real cells with observations: {nreal} of {looks_real}.  Cells with a POSITIVE mean net: {npos}.  Cells with p_rand <= {P_CLEAR} (random-side placebo cleared, any sign of mean): {nclear}.")
    posl = [(u, v, h) for u in units for v in VARIANTS for h in HKEYS if cells[(u, v, h)]["sum"]["n_obs"] and cells[(u, v, h)]["sum"]["mean"] > 0]
    P("Cells with a positive mean net: " + ("; ".join(
        f"{u} {VNAME[v]} h={h} {cells[(u, v, h)]['sum']['mean']:+.2f}c (n_obs {cells[(u, v, h)]['sum']['n_obs']}, n_day {cells[(u, v, h)]['sum']['n_day']}, p_rand {cells[(u, v, h)]['p_rand']:.3f})"
        for u, v, h in posl) or "none"))
    pool_means = [cells[("POOL", v, h)]["sum"]["mean"] for v in VARIANTS for h in HKEYS if cells[("POOL", v, h)]["sum"]["n_obs"]]
    P(f"Pool, all {len(pool_means)} cells: mean net from {min(pool_means):+.2f}c to {max(pool_means):+.2f}c; every pool cell is below zero: {all(x < 0 for x in pool_means)}.")
    P(f"(unit, horizon) pairs that SURVIVE the placebo screen as defined in the design: {len(surv)} of {nunits * len(HKEYS)}.")
    for u, h, m0, m1, n, nd, dp, pr, xm in surv:
        P(f"  SURVIVOR {u} h={h}: entry t {m0:+.2f}c, entry t+1 {m1:+.2f}c, n_obs {n}, n_day {nd}, days positive {dp}, p_rand {pr:.3f}, cross-series mean {xm:+.2f}c")
    P("")
    P("VERDICT per series (cell: entry t, h = 10 min; hold-to-close and the t+1 entry beside it):")
    verdicts = {}
    for u in units:
        c0 = cells[(u, PRIMARY[0], PRIMARY[1])]
        ch = cells[(u, 0, HOLD)]
        c1 = cells[(u, 1, PRIMARY[1])]
        sm, ci = c0["sum"], c0["ci"]
        if sm["n_obs"] == 0:
            vtxt = "NO DATA: no observation in the primary cell"
        elif sm["n_day"] < MIN_DAYS_CI:
            vtxt = f"UNPROVEN ({'point estimate positive' if sm['mean'] > 0 else 'point estimate NOT positive'}; interval n/a: too few days)"
        else:
            cleared = c0["p_rand"] <= P_CLEAR and c0["xm"] < sm["mean"]
            if ci[0] > 0 and cleared:
                vtxt = "LEAD"
            elif ci[1] < 0:
                vtxt = "MEASURED NEGATIVE"
            elif sm["n_day"] >= 10 and ci[0] <= 0 <= ci[1] and (ci[1] - ci[0]) / 2.0 <= 2.0:
                vtxt = "MEASURED NULL"
            else:
                vtxt = "UNPROVEN"
        line = (f"{u}: {vtxt}.  n_obs {sm['n_obs']}, n_evt {sm['n_evt']}, n_day {sm['n_day']}; entry t h=10 mean {sm['mean']:+.2f}c "
                f"(gross {sm['gross']:+.2f}, fees {sm['fee']:.2f}), CI {ci_text(ci)}, p_rand {c0['p_rand']:.3f}, cross-series {c0['xm']:+.2f}c (n {c0['xn']}); "
                f"entry t+1 h=10 {c1['sum']['mean']:+.2f}c; hold-to-close entry t {cstr(ch['sum']['mean'])} (n_obs {ch['sum']['n_obs']}, n_day {ch['sum']['n_day']}, p_rand {fnum(ch['p_rand'], 0, 3, sign=False).strip()})"
                if sm["n_obs"] else f"{u}: {vtxt}.")
        verdicts[u] = (vtxt, line)
        P(line)
    P("")
    nd_pool = cells[("POOL", 0, PRIMARY[1])]["sum"]["n_day"]
    if surv:
        plain = (f"{len(surv)} (unit, horizon) pair(s) survive the placebo screen on 2+ close days (listed above), against about {0.05 * nunits * len(HKEYS):.1f} expected by chance "
                 f"alone at the {P_CLEAR} level among {nunits * len(HKEYS)} pairs; with {nd_pool} close days in the pool and no interval available, every one is a LEAD CANDIDATE to confirm on new days, not an edge.")
    else:
        plain = (f"No (unit, horizon) pair survives the placebo screen.  With {nd_pool} independent close days in the pool no cell has an interval, so nothing here is a lead; "
                 f"the cells are UNPROVEN, and none is a measured null (that needs 10+ close days).")
    P("PLAIN STATEMENT: " + plain)
    P("")

    # ---------- plumbing and drift diagnostic
    P("=== SECTION 6: PLUMBING CHECK AND DRIFT DIAGNOSTIC (added after the first full run; see AMENDMENT; step-level, NOT clustered, not a test) ===")
    P("drift_toward = mean over classified steps of sign(aggressor) x (mid[t+h] - mid[t]) in cents (+ = the mid kept moving the way the aggressor pushed it, - = it came back), measured from frame t "
      "(the frame that shows the print), steps whose book at t and at t+h is two-sided.  sib_post = the SAME quantity as the sibling maker study prints, `post_t`, run unchanged on the same frames; "
      "the sibling signs it for the MAKER (maker short after an ask lift: + = mid fell after a buy = it came back), so the identity is drift_toward = - sib_post on the same steps.")
    sib = sibling()
    sseq, _nf = sib.load(a.data, START, a.end, a.series)
    ssteps, _scnt = sib.detect(sseq, cfg, outcomes)
    P(" ".join(x.rjust(11) for x in ("series", "h", "n_mine", "drift_toward", "n_sib", "sib_post", "mine+sib")))
    worst = 0.0
    for u in units:
        for h in HORIZONS:
            mine = [st["post"][h] for st in steps if (u == "POOL" or st["series"] == u) and st["post"][h] is not None]
            sb = [d["mk"][h][2] for d in ssteps if (u == "POOL" or d["series"] == u) and 0.0 <= d["htc"] < WINDOW_H and d["mk"][h] is not None and d["mk"][h][2] is not None]
            mm, sm_ = mean(mine), mean(sb)
            chk = mm + sm_ if (mine and sb) else float("nan")
            if u not in ("KXWTI", "POOL") and chk == chk:
                worst = max(worst, abs(chk))
            P(" ".join(str(x).rjust(11) for x in (u, h, len(mine), fnum(mm, 11), len(sb), fnum(sm_, 11), fnum(chk, 11))))
    pm = {h: mean([st["post"][h] for st in steps if st["post"][h] is not None]) for h in HORIZONS}
    P("SIGN NOTE: " + "; ".join(f"pool h={h}: drift_toward {pm[h]:+.2f}c" for h in HORIZONS) + ".  The sibling's `post_t` is signed for the MAKER, so a POSITIVE post_t (its natgas and gold cells) means the mid came back "
      "AGAINST the aggressor after the print: good for a maker, bad for a follower (whose gross is that drift toward the aggressor minus the spread paid in and out).  "
      "A step's own move from t-1 to t is toward the aggressor by construction (that is how the step is classified), and a follower enters after it.")
    P(f"Largest |drift_toward + sib_post| over the series other than KXWTI (whose window the sibling keys on the stated close, mine on the settle instant) and the pool: {worst:.6f} cents "
      "(0 = the same steps, the same classification and the same marks).")
    P("")

    # ---------- looks and caveats
    looks_diag = nunits * len(HORIZONS)
    P(f"looks = {looks_real + looks_pv + looks_diag} cells printed in all: {looks_real + looks_pv} P&L cells ({looks_real} real: {nunits} units x {len(HKEYS)} horizons x 2 entry variants; {looks_pv} on the pv line), "
      f"each real cell with two placebo comparisons ({looks_pl}); plus {looks_diag} drift-diagnostic cells in SECTION 6 (no test run on them); {nunits * len(HKEYS)} (unit, horizon) pairs screened for survival.")
    P(f"MULTIPLE COMPARISONS: with {looks_real} real cells at the {P_CLEAR} placebo level, about {P_CLEAR * looks_real:.1f} cells clear the random-side placebo by chance alone "
      f"(observed: {nclear} of {nreal} non-empty cells, counting both signs).  The cells share steps (five horizons, two entry variants, pool = sum of series) so they are far from independent "
      f"and the number of independent tests is smaller than {looks_real}: a single clearing cell is what chance gives, not evidence.  Nothing was tuned: horizons, entry rule, fee, "
      f"selection rule, seeds and the screen are the constants in the design.")
    P("")
    P("CAVEATS")
    la, lc = tot["last_agree"], tot["last_conflict"]
    f50 = fee_cents(cfg, ["k", 1.0, 0], 0.5)
    f1 = 100.0 * ENG_FEES.kalshi_fee(0.5, 1)
    cav = [
        f"Close days in the pool: {nd_pool} (UTC close dates: {', '.join(sorted({st['day'] for st in steps}))}).  No series has more.  An interval needs {MIN_DAYS_CI} close days; none is available, "
        "so every cell is a point estimate on a handful of events.",
        f"Frames are every ~2 minutes: a volume step can hide several prints on both sides; the quote at t is already AFTER the print, so `entry t` buys at the post-print ask (the one a bot acting on that tick could "
        f"hit), and the aggressor is inferred, not observed (agreement with the frame's own `last`: {la} of {la + lc} where `last` sat on a touch).  A wrong side flips that step's sign.",
        "Fills are assumed at the displayed ask in full: no queue, no size limit (see SECTION 2: the displayed size at the entry ask is often small), no latency beyond the one-tick variant, and no price impact of the "
        "taker's own order.  The exit is the displayed best bid, also assumed to take the whole size.",
        "Marks are conditioned on a frame existing at entry + h (the step is chosen per horizon among steps still quoted then); an empty bid counts as 0.",
        "The step is chosen with knowledge of the event's whole set of steps on that side (nearest the money, largest): a bot acting tick by tick would not know the largest step in advance, so this selection flatters the "
        "headline relative to a rule that must act on every step.",
        "Hold-to-close is the same bet carried to the settle instant: it is dominated by which way one event settled, not by flow information; read it as an outcome, not a signal.",
        f"The fee is the engine's per-{LOT}-lot rounded average ({f50:.2f}c a side at 50c on a 1.0 multiplier series); a 1-lot order rounds up to {f1:.0f}c a side at 50c.",
    ]
    for c_ in cav:
        P("- " + c_)
    return "\n".join(L), verdicts, cells, surv, steps, pv_cells, census, nd_pool, plain


def selftest():
    cfg = json.load(open(os.path.join(REPO, "config", "fund.json")))
    assert abs(fee_cents(cfg, ["k", 1.0, 0], 0.5) - 1.75) < 1e-9
    assert fee_cents(cfg, ["k", 1.0, 0], 0.0) == 0.0 and fee_cents(cfg, ["k", 1.0, 0], 1.0) == 0.0
    # a market with a 40/44 book, then a buyer lifts the 44 ask: new book 44/46, 10 contracts traded
    def r(ts, yb, ya, ybs, yas, vol):
        return (ts, yb, ya, ybs, yas, None, vol, 1000.0, "E", "KXTEST", ["k", 1.0, 0], 1000.0, None if yb is None or ya is None else 0.5 * (yb + ya))
    rows = [r(0, 0.40, 0.44, 50, 30, 100), r(120, 0.44, 0.46, 20, 25, 110), r(240, 0.45, 0.47, 20, 25, 111), r(360, 0.46, 0.48, 20, 25, 111),
            r(720, 0.30, 0.32, 20, 25, 112), r(1000, 0.99, None, 20, 0, 113)]
    assert classify(rows[0], rows[1], 10) == "buy"
    tss = [x[TS] for x in rows]
    tc = trade_cells(cfg, rows, tss, 1, 1000.0, ["k", 1.0, 0], 1.0, HKEYS)
    # entry t: buy YES at 0.46; mark at +2 min (ts 240) bid 0.45 -> gross -1c, fee_in at .46 and fee_out at .45
    y = tc[0]["Y"]
    assert abs(y["px"] - 0.46) < 1e-12 and y["size"] == 25
    f_in, f_out = fee_cents(cfg, ["k", 1.0, 0], 0.46), fee_cents(cfg, ["k", 1.0, 0], 0.45)
    net, gross, fee = y["net"][2]
    assert abs(gross + 1.0) < 1e-9 and abs(net - (-1.0 - f_in - f_out)) < 1e-9, (net, gross)
    # hold: YES pays 1 -> 100 - 46 - fee_in
    net, gross, fee = y["net"][HOLD]
    assert abs(gross - 54.0) < 1e-9 and abs(net - (54.0 - f_in)) < 1e-9
    # NO token: ask 1 - yb(t) = 0.56, bid at +2 min = 1 - ya(240) = 0.53; hold pays 1 - 1 = 0
    nn = tc[0]["N"]
    assert abs(nn["px"] - 0.56) < 1e-12 and nn["size"] == 20
    assert abs(nn["net"][2][1] - (-3.0)) < 1e-9 and abs(nn["net"][HOLD][1] + 56.0) < 1e-9
    # entry t+1 uses the next frame's ask (0.47) and exits h minutes after THAT frame
    y1 = tc[1]["Y"]
    assert abs(y1["px"] - 0.47) < 1e-12 and y1["ts"] == 240
    # exit beyond the settle instant is censored
    assert tc[0]["Y"]["net"][20] is None
    # bootstrap: <5 days -> None; 5+ days -> an interval that contains the mean of a constant sample
    assert boot_ci([{"day": f"d{i}", "net": 1.0} for i in range(4)]) is None
    ci = boot_ci([{"day": f"d{i}", "net": float(i)} for i in range(6)] * 2)
    assert ci is not None and ci[0] <= 2.5 <= ci[1], ci
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(REPO, "data"))
    ap.add_argument("--end", type=float, default=None, help="unix ts of the last frame to read (pin it to reproduce bytes later)")
    ap.add_argument("--series", nargs="*", default=SERIES)
    ap.add_argument("--md", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    txt, verdicts, cells, surv, steps, pv_cells, census, nd_pool, plain = build(a)
    print(txt)
    if a.md:
        write_md(a, txt, verdicts, cells, surv, steps, pv_cells, census, nd_pool, plain)


def write_md(a, txt, verdicts, cells, surv, steps, pv_cells, census, nd_pool, plain):
    """One-page summary, generated from the same numbers as the raw output (nothing typed by hand)."""
    units = list(a.series) + ["POOL"]
    L = []
    P = L.append
    first = min(st["ts"] for st in steps) if steps else None
    last = max(st["ts"] for st in steps) if steps else None
    P("# P8 flow: does the market continue in the direction of a taker print enough to pay a taker who follows it?")
    P("")
    P("Paper only, read-only on data/, a measurement and not a bot.  Every number below is printed in "
      "`research/notes/p8-print-follow-2026-12-29.out.txt` (the raw output of `research/notes/p8-print-follow-2026-12-29.py`); this page is generated by the same run.")
    P("")
    P("Reproduce: `bash scripts/sync_data.sh && python3 research/notes/p8-print-follow-2026-12-29.py --end <last frame ts> --md research/notes/p8-print-follow-2026-12-29.md "
      "> research/notes/p8-print-follow-2026-12-29.out.txt` (the value is `last frame ts` on the first line of the raw output).")
    P("")
    P("## Question and fixed design (written before any P&L was seen)")
    P("A volume step on a commodity ladder, aggressor side classified by the sibling maker study's rule.  A taker buys what the aggressor bought (YES, or NO if the aggressor sold YES) at the "
      "ASK of the frame that shows the step (`entry t`) or of the next frame (`entry t+1`), and exits at the same token's best BID 2, 6, 10 and 20 minutes later (taker fee on the sale) or holds to the settle "
      "instant.  Taker fee on the entry.  Only markets inside their last 3 h to the settle instant (KXWTI keyed on `st`).  One observation per (event, side, horizon): the rung nearest the money, its largest step.  "
      f"Close days are the clusters; an interval needs {MIN_DAYS_CI} close days.  Placebos: {DRAWS} random-aggressor draws, and the side taken from another series' step at the same timestamp.")
    P("")
    P("## Sample")
    days = sorted({st["day"] for st in steps})
    P(f"{len(steps)} classified steps in {len({st['event'] for st in steps})} events on **{nd_pool} close days** ({', '.join(days)}); "
      f"steps from {hhmm(first) if first else '-'} to {hhmm(last) if last else '-'}.")
    aft = [st for st in steps if st["ts"] >= CUT]
    P(f"After 2026-12-29 19:00Z (when `pv` rows began): {len(aft)} of the {len(steps)} classified steps ({100.0 * len(aft) / len(steps) if steps else float('nan'):.1f}%), "
      f"in {len({st['event'] for st in aft})} events.  The headline uses none of the `pv` rows; they are the labelled line below.")
    P("")
    P("## Headline")
    for ln in txt.split("\n"):
        if ln.startswith(("Pool, all", "Cells with a positive mean net:", "Real cells with observations")):
            P("- " + ln)
    P("")
    P("## Verdict per series (cell fixed in advance: entry t, 10 minutes; hold-to-close beside it)")
    for u in units:
        P(f"- {verdicts[u][1]}")
    P("")
    P("## The pool: mean net cents per contract (n_obs; interval)")
    P("| entry | " + " | ".join(f"h={h}" for h in HKEYS) + " |")
    P("|---|" + "---|" * len(HKEYS))
    for v in VARIANTS:
        P(f"| {VNAME[v]} | " + " | ".join(
            f"{cells[('POOL', v, h)]['sum']['mean']:+.2f} (n={cells[('POOL', v, h)]['sum']['n_obs']}; {ci_text(cells[('POOL', v, h)]['ci'])})" for h in HKEYS) + " |")
    P("")
    P("Gross move (exit minus ask, before fees) and the fee, pool:")
    P("| entry | " + " | ".join(f"h={h}" for h in HKEYS) + " |")
    P("|---|" + "---|" * len(HKEYS))
    for v in VARIANTS:
        P(f"| {VNAME[v]} | " + " | ".join(
            f"{cells[('POOL', v, h)]['sum']['gross']:+.2f} / fee {cells[('POOL', v, h)]['sum']['fee']:.2f}" for h in HKEYS) + " |")
    P("")
    P("## Placebo (pool, entry t)")
    P("| h | real mean | random-side mean (200 draws) | p_rand | cross-series mean (n_obs) |")
    P("|---|---|---|---|---|")
    for h in HKEYS:
        c = cells[("POOL", 0, h)]
        P(f"| {h} | {c['sum']['mean']:+.2f} | {c['pl']:+.2f} | {c['p_rand']:.3f} | {c['xm']:+.2f} ({c['xn']}) |")
    P("")
    P("## Survival screen")
    if surv:
        P(f"{len(surv)} (unit, horizon) pair(s) pass the screen fixed in advance (positive at both entries, p_rand <= {P_CLEAR}, above the cross-series placebo, positive on 2+ close days):")
        for u, h, m0, m1, n, nd, dp, pr, xm in surv:
            P(f"- {u} h={h}: entry t {m0:+.2f}c, entry t+1 {m1:+.2f}c, n_obs {n}, n_day {nd}, positive days {dp}, p_rand {pr:.3f}, cross-series {xm:+.2f}c")
    else:
        P("No (unit, horizon) pair passes it.")
    P("")
    P("## Plain statement")
    P(plain)
    P("")
    P("## The labelled `pv` line (NOT visible to a bot: markets outside their last 3 h)")
    for h in HORIZONS:
        sm, ci = pv_cells[h]
        P(f"- h={h}: n_obs {sm['n_obs']}, n_evt {sm['n_evt']}, n_day {sm['n_day']}, mean net {sm['mean']:+.2f}c, interval {ci_text(ci)}")
    P("")
    P("## Things in the data and in the premise that you should know")
    keep = ("SIGN NOTE", "Largest |drift_toward", "Recorder cap", "On a capped tick", "Events with a classified step whose market has no binary", "Aggressor check")
    for ln in txt.split("\n"):
        if ln.startswith(keep) or (ln.startswith("  2026-12-") and "ticks" in ln):
            P("- " + ln.strip())
    P("- pv rows of a market INSIDE its last 3 h exist (see the `in3h_rows` / `in3h_clsf` columns of SECTION 4 in the raw output), so the `pv` note in roles/_COMMON.md (rows of markets OUTSIDE the horizon) is not the whole story; they are excluded from the headline.")
    P("")
    P("## Looks and multiple comparisons")
    last_lines = [ln for ln in txt.split("\n") if ln.startswith("looks =") or ln.startswith("MULTIPLE COMPARISONS")]
    for ln in last_lines:
        P(ln)
        P("")
    P("## Capacity")
    for ln in txt.split("\n"):
        if ln.strip().startswith("POOL") and "entry" in ln and "%" in ln:
            P("    " + ln.strip())
    P("")
    with open(a.md, "w") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
