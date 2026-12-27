#!/usr/bin/env python3
"""What does a maker at the touch really earn on this perp?  (read-only: a markout, not a P&L)

    python3 scripts/perp_markout.py [--ticker KXGOLDPERP[,KX...]] [--h 1,5,15,30,60] [--data data] \
        [--out research/notes/<name>.md]

Every public print the engine recorded (engine/perpprints.py, read with engine.panel.perp_prints) is joined to the
perp quote tape (engine/perptape.py: the archive plus the live 24 h tape, `perptape.stitch`, one row per 2-minute tick
[ts, bid, ask, last, ref]) and scored, per ticker, at each horizon h (minutes):

  mid0     the LAST tape mid STRICTLY BEFORE the print's ts (a row stamped at the print's own ts is never used: no
           look-ahead), at most --max-age (600 s) old, else the print is excluded and counted;
  mid_h    the last tape mid AT OR BEFORE ts + h, at most --max-age old at that instant, and the tape must have
           reached ts + h (its newest row, usable or not, is stamped >= ts + h), else excluded and counted;
  taker markout (bps)   sign x (mid_h - mid0) / mid0 x 1e4, sign = +1 for a taker buy, -1 for a taker sell
           (the venue's `side` is the TAKER's direction; a print with side None is excluded and counted);
  maker edge, adverse-selection part   = - taker markout   (the maker is on the other side of the taker)
  half-spread captured (bps)   sign x (print price - mid0) / mid0 x 1e4: what the maker earned against the mid
           before the print (a maker sold at the price a taker bought at, hence the same sign convention);
  net of fee   minus the maker fee (config perps.fees.maker_bps, 5 bps of notional per fill).
Two net numbers are printed and they are different questions: "ex-spread" = - markout - fee (does the price keep
going against the maker by more than the fee: adverse selection only) and "all-in" = capture - markout - fee (what a
maker filled at the print price earns marked to mid_h, before any exit cost). The fixed verdict is on the first, as
briefed; the second gets the same rule on its own line.

Per ticker and horizon: prints used, distinct UTC days, distinct 30-minute slots, count- and size-weighted means, and a
t statistic of the mean of the 30-minute-slot means (prints inside one slot are not independent, so n = slots).
Flow (recorded prints and contracts per open hour), and the share of prints at a price strictly outside the prevailing
bid/ask. OPEN RULE: a tape row counts only if it has a bid AND an ask (> 0, ask >= bid) and its 30-minute slot's bar
(data/meta/perp_bars.json) is open and not stale by engine.perptape.bar_flags, exactly the rule of
perptape.PerpHistory.series(open_only=True) (a slot with no bar is kept, as there). Nothing else is invented.

VERDICT, fixed in code (`verdict`): "NOT TOLD APART FROM ZERO" unless slots >= 30 and |t| >= 3 on the net-of-fee
ex-spread maker edge at the 15 minute horizon, then "MAKER EDGE POSITIVE" or "MAKER EDGE NEGATIVE" by the sign of t.

Read-only: it reads data/ and config/, and writes only --out. Nothing in the engine reads this.
"""
from __future__ import annotations

import argparse
import bisect
import math
import pathlib
import statistics
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _common import DATA, ROOT, rj  # noqa: E402

from engine import panel  # noqa: E402
from engine import perptape  # noqa: E402

DEFAULT_H = (1, 5, 15, 30, 60)
SLOT_S = 1800.0             # the 30-minute slots of the t statistic (not the engine's bar width, which is read from config)
MAX_AGE_S = 600.0           # a mid older than this (before the print, and at +h) does not count
OPEN_CAP_S = 300.0          # a usable quote row stands for at most this many seconds of open time (flow per open hour)
MIN_SLOTS, MIN_T = 30, 3.0  # the verdict's bar
VERDICT_H = 15
NO_EDGE = "NOT TOLD APART FROM ZERO"
EPS = 1e-9
UNIT_WARN_BPS = 500.0       # median |print - mid| above this: the units of prints and tape probably differ

LIMITS = [
    "Recorder: prints exist only from the recorder's first pass (the first pass looks back `first_s`, 3600 s); the cadence "
    "is every_s (300 s), so a print is recorded up to 5 minutes after it happened (its own ts is the venue's); a window "
    "with more than pages x 1000 prints loses some (`truncated` in the recorder's state); a print the parser could not "
    "read was never recorded. The venue row shape was checked on the live file 2026-12-27 (adapters/perps.py::parse_trade, gold and silver, "
    "2.2 h, 7,815 prints, no repeated id): prices are dollars per contract like the tape (median |print - mid| 0.14 bp gold, 1.4 bp silver), and "
    "the taker side agrees with print-vs-mid on 91% of prints (the rest is a quote up to 2 minutes old); other perps were shut then, so they are unchecked.",
    "Tape granularity is one row per 2-minute tick. mid0 can be up to 2 minutes (at most 10) older than the print and "
    "mid_h up to 2 minutes older than ts + h; at h = 1 minute most prints see the SAME row at both ends, so the 1-minute "
    "markout is mostly zero by construction (the share is printed). A print 'through the quote' may only be a quote that "
    "moved inside those 2 minutes.",
    "No queue position and no fill probability: the markout averages over EVERY recorded print, but a resting maker is "
    "filled only on some of them and, being filled when the market moves into its order, probably on the worse ones. "
    "This is a markout, not a P&L: marked to mid_h, no exit, no inventory cost, no funding, and the maker fee is charged "
    "on every print as if all of them were maker fills.",
    "Open-only filter: the engine's bar flags are known only at the END of a 30-minute slot (a slot is judged by its last "
    "tick), so a slot dropped as closed or stale is dropped whole, including its earlier ticks. That uses end-of-slot "
    "information to choose which quotes count (not their prices).",
    "The t statistic treats 30-minute slot means as independent. A horizon of 15 minutes or more makes neighbouring slots "
    "share part of the same price path, so t is overstated at h >= 15 and more at 30 and 60. The bar (30 slots, |t| >= 3) "
    "is applied per ticker; with several tickers examined the chance that at least one passes by luck is about 0.27% "
    "per ticker, so a lone pass among many tickers is a lead, not a seat.",
    "Markout is in bps of the mid before the print (the briefed formula), not of the print price; the two differ by "
    "the print's distance from the mid, which is second order.",
]


# ---------------------------------------------------------------------------------------------- pure functions

def usable_quotes(rows, bars=None, bar_s=1800.0):
    """[(ts, bid, ask, mid)] oldest first from a ticker's tape rows [ts, bid, ask, last, ref]: only rows with a bid AND an
    ask (> 0, ask >= bid) whose slot bar (rows of perp_bars.json: [slot_ts, mid, ref, spread, open]) is open and not stale
    by perptape.bar_flags. A slot with no bar is kept, as in PerpHistory.series(open_only=True)."""
    slot = {}
    if bars:
        slot = {r[0]: f for r, f in zip(bars, perptape.bar_flags(bars))}
    out = []
    for r in sorted((x for x in (rows or []) if x and x[0] is not None), key=lambda x: x[0]):
        ts, b, a = r[0], (r[1] if len(r) > 1 else None), (r[2] if len(r) > 2 else None)
        if not b or not a or b <= 0 or a <= 0 or a < b:
            continue
        st = slot.get(int(ts // bar_s) * bar_s) if slot else None
        if st is not None and (not st[0] or st[1]):
            continue
        out.append((float(ts), float(b), float(a), (float(b) + float(a)) / 2.0))
    return out


def slot_stats(items):
    """items [(ts, value, weight)] -> {n, days, slots, mean_cw, mean_sw, slot_mean, t}. t is the t statistic of the mean
    of the 30-minute-slot means with n = number of slots (None below 2 slots or with zero spread between slots)."""
    if not items:
        return {"n": 0, "days": 0, "slots": 0, "mean_cw": None, "mean_sw": None, "slot_mean": None, "t": None}
    by_slot = {}
    for ts, v, w in items:
        by_slot.setdefault(int(ts // SLOT_S), []).append(v)
    means = [sum(v) / len(v) for v in by_slot.values()]
    n = len(means)
    t = None
    if n >= 2:
        sd = statistics.stdev(means)
        if sd > 0:
            t = (sum(means) / n) / (sd / math.sqrt(n))
    wsum = sum(w for _, _, w in items)
    return {"n": len(items), "days": len({int(ts // 86400) for ts, _, _ in items}), "slots": n,
            "mean_cw": sum(v for _, v, _ in items) / len(items),
            "mean_sw": (sum(v * w for _, v, w in items) / wsum) if wsum > 0 else None,
            "slot_mean": sum(means) / n, "t": t}


def verdict(slots, t):
    """The fixed rule: NOT TOLD APART FROM ZERO unless slots >= 30 and |t| >= 3, then the sign of t."""
    if slots is None or t is None or slots < MIN_SLOTS or abs(t) < MIN_T:
        return NO_EDGE
    return "MAKER EDGE POSITIVE" if t > 0 else "MAKER EDGE NEGATIVE"


def analyse(prints, rows, bars=None, horizons=DEFAULT_H, maker_bps=5.0, bar_s=1800.0, max_age=MAX_AGE_S, window=None):
    """Score one ticker. prints: [{"ts","px","n","side"}], rows: its tape rows [ts, bid, ask, last, ref] (archive plus live),
    bars: its perp_bars rows (open flags), horizons in minutes. window (start, end) epoch s for the flow rates; default
    first print to newest tape row. Pure: no file is read."""
    q = usable_quotes(rows, bars, bar_s)
    qts = [x[0] for x in q]
    tape_end = max((r[0] for r in (rows or []) if r and r[0] is not None), default=None)
    prints = sorted((p for p in prints if p.get("ts") is not None), key=lambda p: p["ts"])
    res = {"n_prints": len(prints), "contracts": 0.0, "malformed": 0, "side_none": 0, "no_mid_before": 0,
           "tape_rows": len(rows or []), "usable_rows": len(q), "tape_end": tape_end, "maker_bps": maker_bps,
           "horizons": {}, "through": {"n": 0, "out": 0, "share": None}, "px_vs_mid_median_bps": None, "flow": {}}
    good = []
    for p in prints:
        if not (p.get("px") and p["px"] > 0 and p.get("n") and p["n"] > 0):
            res["malformed"] += 1
            continue
        good.append(p)
        res["contracts"] += p["n"]
    # (d) share outside the prevailing quote, and the unit check: every well-formed print with a quote before it
    sc = []                                            # (print, i) for prints with a fresh two-sided open quote before them
    dist = []
    for p in good:
        i = bisect.bisect_left(qts, p["ts"]) - 1       # strictly before the print
        if i < 0 or p["ts"] - qts[i] > max_age:
            continue
        sc.append((p, i))
        _, b, a, m = q[i]
        res["through"]["n"] += 1
        if p["px"] > a + EPS or p["px"] < b - EPS:
            res["through"]["out"] += 1
        dist.append(abs(p["px"] - m) / m * 1e4)
    if res["through"]["n"]:
        res["through"]["share"] = res["through"]["out"] / res["through"]["n"]
        res["px_vs_mid_median_bps"] = statistics.median(dist)
    # (a)(b) markouts
    signed = []
    for p, i in sc:
        if p.get("side") not in ("buy", "sell"):
            continue
        signed.append((p, i))
    res["side_none"] = sum(1 for p in good if p.get("side") not in ("buy", "sell"))
    res["no_mid_before"] = sum(1 for p in good if p.get("side") in ("buy", "sell")) - len(signed)
    res["signed"] = len(signed)
    for h in horizons:
        rec = {"tape_not_reached": 0, "no_fresh_mid_at_h": 0}
        items = []                                     # (ts, adverse, ex-spread net, capture, all-in net, weight, taker, same, hs)
        for p, i in signed:
            target = p["ts"] + 60.0 * h
            if tape_end is None or tape_end < target:
                rec["tape_not_reached"] += 1
                continue
            j = bisect.bisect_right(qts, target) - 1
            if j < 0 or target - qts[j] > max_age:
                rec["no_fresh_mid_at_h"] += 1
                continue
            m0, mh = q[i][3], q[j][3]
            sg = 1.0 if p["side"] == "buy" else -1.0
            taker = sg * (mh - m0) / m0 * 1e4
            cap = sg * (p["px"] - m0) / m0 * 1e4
            adv = -taker
            items.append((p["ts"], adv, adv - maker_bps, cap, adv + cap - maker_bps, p["n"], taker, j == i,
                          (q[i][2] - q[i][1]) / 2.0 / m0 * 1e4))
        w = lambda k: [(x[0], x[k], x[5]) for x in items]   # noqa: E731
        rec.update({"taker": slot_stats(w(6)), "adverse": slot_stats(w(1)), "net_ex": slot_stats(w(2)),
                    "capture": slot_stats(w(3)), "net_all": slot_stats(w(4)),
                    "same_quote_share": (sum(1 for x in items if x[7]) / len(items)) if items else None,
                    "quoted_half_spread": (sum(x[8] for x in items) / len(items)) if items else None})
        res["horizons"][h] = rec
    # (c) flow per hour over the window (recorded prints of every kind) and per OPEN hour (usable quote rows)
    ws = window[0] if window and window[0] is not None else (good[0]["ts"] if good else None)
    we = window[1] if window and window[1] is not None else (tape_end if tape_end is not None else (good[-1]["ts"] if good else None))
    if ws is not None and we is not None and we > ws:
        inw = [p for p in good if ws <= p["ts"] <= we]
        open_s = 0.0
        for a_, b_ in zip(q, q[1:]):
            if a_[0] >= ws and b_[0] <= we:
                open_s += min(b_[0] - a_[0], OPEN_CAP_S)
        el_h, op_h = (we - ws) / 3600.0, open_s / 3600.0
        c = sum(p["n"] for p in inw)
        res["flow"] = {"start": ws, "end": we, "elapsed_h": el_h, "open_h": op_h, "prints": len(inw), "contracts": c,
                       "prints_per_h": len(inw) / el_h, "contracts_per_h": c / el_h,
                       "prints_per_open_h": (len(inw) / op_h) if op_h > 0 else None,
                       "contracts_per_open_h": (c / op_h) if op_h > 0 else None}
    h15 = res["horizons"].get(VERDICT_H)
    if h15:
        res["verdict"] = verdict(h15["net_ex"]["slots"], h15["net_ex"]["t"])
        res["verdict_all_in"] = verdict(h15["net_all"]["slots"], h15["net_all"]["t"])
    else:
        res["verdict"] = res["verdict_all_in"] = NO_EDGE + f" ({VERDICT_H} minute horizon not requested)"
    return res


def empty_message(recorder_start=None):
    """The message for a tape with no prints at all."""
    if recorder_start is None:
        when = "unknown: no recorder files in this data"
    elif isinstance(recorder_start, str):
        when = recorder_start
    else:
        when = utc(recorder_start)
    return f"no prints recorded yet (recorder started {when})"


# ---------------------------------------------------------------------------------------------- formatting

def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(ts)) if ts is not None else "n/a"


def f(x, d=2, sign=False):
    if x is None:
        return "n/a"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def render_ticker(tk, r):
    L = [f"### {tk}", ""]
    if not r["n_prints"]:
        return L + [f"no prints recorded for {tk}.", ""]
    L.append(f"prints recorded {r['n_prints']} ({r['contracts']:.0f} contracts); excluded: side None {r['side_none']}, "
             f"no tape mid within {int(MAX_AGE_S // 60)} min before the print {r['no_mid_before']}, malformed {r['malformed']}; "
             f"scored with a side and a mid before: {r['signed']}. Tape rows {r['tape_rows']} (usable open two-sided "
             f"{r['usable_rows']}), newest {utc(r['tape_end'])}.")
    L.append("")
    L.append("| h (min) | prints | days | slots | taker markout bps (count / size wtd) | maker edge ex-spread, net of "
             f"{r['maker_bps']:g} bp fee (count / size wtd) | t (slots) | half-spread captured bps (count / size wtd) | "
             "all-in net of fee (count / size wtd) | t (slots) | same row both ends | excluded: tape not reached / no fresh mid at +h |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for h, k in r["horizons"].items():
        ne, na, tk_, cp = k["net_ex"], k["net_all"], k["taker"], k["capture"]
        L.append(f"| {h:g} | {ne['n']} | {ne['days']} | {ne['slots']} | {f(tk_['mean_cw'], 2, 1)} / {f(tk_['mean_sw'], 2, 1)} | "
                 f"{f(ne['mean_cw'], 2, 1)} / {f(ne['mean_sw'], 2, 1)} | {f(ne['t'], 2, 1)} | "
                 f"{f(cp['mean_cw'], 2, 1)} / {f(cp['mean_sw'], 2, 1)} | {f(na['mean_cw'], 2, 1)} / {f(na['mean_sw'], 2, 1)} | "
                 f"{f(na['t'], 2, 1)} | {f(k['same_quote_share'] * 100 if k['same_quote_share'] is not None else None, 0)}% | "
                 f"{k['tape_not_reached']} / {k['no_fresh_mid_at_h']} |")
    L.append("")
    L.append("Maker edge before fee = minus the taker markout; ex-spread net = minus markout minus fee; all-in net = "
             "half-spread captured minus markout minus fee. t is the t of the mean of the 30-minute-slot means "
             "(n = slots), and its sign follows that mean (equal weight per slot, which is not the count-weighted mean shown).")
    hs = next((k["quoted_half_spread"] for k in r["horizons"].values() if k["quoted_half_spread"] is not None), None)
    if hs is not None:
        L.append(f"Quoted half-spread at the prints (bps of mid, mean): {hs:.2f}.")
    fl = r["flow"]
    if fl:
        L.append("")
        L.append(f"Flow, {utc(fl['start'])} to {utc(fl['end'])} ({fl['elapsed_h']:.1f} h elapsed, {fl['open_h']:.1f} h of open "
                 f"two-sided quotes): {fl['prints']} prints, {fl['contracts']:.0f} contracts; per elapsed hour "
                 f"{fl['prints_per_h']:.2f} prints, {fl['contracts_per_h']:.1f} contracts; per open hour "
                 f"{f(fl['prints_per_open_h'])} prints, {f(fl['contracts_per_open_h'], 1)} contracts.")
    th = r["through"]
    if th["n"]:
        L.append(f"Through the quote (price strictly outside the prevailing open bid/ask, the tape row before the print): "
                 f"{th['out']} of {th['n']} prints = {th['share'] * 100:.1f}% (any side, including side None).")
    else:
        L.append("Through the quote: no print has an open two-sided quote before it.")
    if r["px_vs_mid_median_bps"] is not None and r["px_vs_mid_median_bps"] > UNIT_WARN_BPS:
        L.append(f"WARNING: the median |print - mid| is {r['px_vs_mid_median_bps']:.0f} bps: the prints and the tape may not "
                 f"share units; do not read the table until that is settled.")
    L.append("")
    L.append(f"All-in ({VERDICT_H} min, capture included): {r['verdict_all_in']}")
    L.append(f"VERDICT {tk} ({VERDICT_H} min, net of fee, ex-spread; slots >= {MIN_SLOTS} and |t| >= {MIN_T:g}): {r['verdict']}")
    L.append("")
    return L


def render(results, meta):
    L = ["# Perp maker markout: what a maker at the touch earns after a print", ""]
    if meta.get("empty"):
        return "\n".join(L + [meta["empty"], "", "Nothing to score yet; the tool is ready and proven on synthetic data "
                              "(tests/test_perp_markout.py)."])
    L.append(f"Prints from {utc(meta['first_print'])}; tape to {utc(meta['last_tape'])}; horizons {', '.join(f'{h:g}' for h in meta['horizons'])} "
             f"min; maker fee {meta['maker_bps']:g} bps of notional per fill; tickers examined: {len(results)}.")
    L.append("")
    L.append("Rule used for quotes: " + meta["rule"])
    L.append("")
    for tk, r in results.items():
        L += render_ticker(tk, r)
    if len(results) > 1:
        p = 1 - (1 - 0.0027) ** len(results)
        L.append(f"{len(results)} tickers were examined: the chance that at least one passes |t| >= 3 by luck alone is about "
                 f"{p * 100:.1f}% (normal approximation, tickers taken as independent, which gold and silver are not).")
        L.append("")
    L.append("## Honest limits")
    L += [f"- {x}" for x in LIMITS]
    L.append(f"- Recorder: first recorded print {utc(meta['first_print'])}; cadence {meta['every_s']:g} s; tape granularity 120 s.")
    L.append("")
    for tk, r in results.items():
        L.append(f"VERDICT {tk}: {r['verdict']}")
    return "\n".join(L)


# ---------------------------------------------------------------------------------------------- the study

RULE = ("a tape row is used only if it has a bid and an ask (both > 0, ask >= bid) and its 30-minute slot's bar is open "
        "and not stale by engine.perptape.bar_flags (the rule of PerpHistory.series(open_only=True); a slot with no bar is "
        "kept); the mid is (bid + ask) / 2; mid0 is the last such row strictly before the print, at most 10 minutes old; mid_h "
        "the last such row at or before ts + h, at most 10 minutes old, with the tape reaching ts + h.")


def recorder_start(data, prints):
    """Best proxy for the recorder's start: the first print recorded; with none, the oldest recorder file's modified time
    (after a sync that is the checkout time, so it is labelled as such); with no recorder directory, None."""
    if prints:
        return min(p["ts"] for p in prints)
    d = pathlib.Path(data).joinpath("meta", "panel", "perp_prints")
    try:
        ts = [x.stat().st_mtime for x in d.iterdir()]
    except OSError:
        return None
    return f"{utc(min(ts))} (oldest recorder file's modified time)" if ts else None


def study(data, tickers=None, horizons=DEFAULT_H, max_age=MAX_AGE_S):
    data = pathlib.Path(data)
    cfg = rj(ROOT / "config" / "fund.json", {}) or {}
    pc = cfg.get("perps") or {}
    maker = float(((pc.get("fees") or {}).get("maker_bps", 5.0)))
    bar_s = float(pc.get("bar_minutes", 30)) * 60.0
    every_s = float(((pc.get("print_record") or {}).get("every_s", 300)))
    prints = panel.perp_prints(data)
    if not prints:
        return {"meta": {"empty": empty_message(recorder_start(data, prints))}, "results": {}}
    first = min(p["ts"] for p in prints)
    want = list(tickers) if tickers else sorted(set(pc.get("tickers") or {}) | {p["t"] for p in prints})
    tape = perptape.stitch(data, start=first - 3600.0, tickers=set(want))
    bars = rj(data / "meta" / "perp_bars.json", {}) or {}
    last = max((r[0] for t in want for r in tape.get(t, [])), default=first)
    results = {}
    for tk in want:
        mine = [p for p in prints if p["t"] == tk]
        results[tk] = analyse(mine, tape.get(tk, []), bars.get(tk), horizons, maker, bar_s, max_age, window=(first, max(last, first)))
    return {"meta": {"first_print": first, "last_tape": last, "horizons": list(horizons), "maker_bps": maker,
                     "every_s": every_s, "rule": RULE}, "results": results}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Taker-signed markout of every recorded perp print: what a maker at the touch "
                                             "earns, adverse selection and spread capture apart. A markout, not a P&L.")
    ap.add_argument("--ticker", default="", help="comma-separated perp tickers (default: every traded perp)")
    ap.add_argument("--h", default=",".join(str(h) for h in DEFAULT_H), help="horizons in minutes (default 1,5,15,30,60)")
    ap.add_argument("--max-age", type=float, default=MAX_AGE_S, help="seconds a tape mid may be old (default 600)")
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--out", default=None, help="markdown file to write, e.g. research/notes/<name>.md")
    a = ap.parse_args(argv)
    try:
        hs = tuple(float(x) if "." in x else int(x) for x in a.h.split(",") if x.strip())
    except ValueError:
        ap.error("--h must be comma-separated minutes, e.g. 1,5,15,30,60")
    if not hs or any(h <= 0 for h in hs):
        ap.error("--h needs positive minutes")
    st = study(a.data, [t for t in a.ticker.split(",") if t.strip()], hs, a.max_age)
    md = render(st["results"], st["meta"])
    print(md)
    if a.out:
        if st["meta"].get("empty"):
            print("\n(--out not written: there is nothing to record yet)")
        else:
            p = pathlib.Path(a.out)
            p = p if p.is_absolute() else ROOT / p
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(md + "\n", encoding="utf-8")
    return st


if __name__ == "__main__":
    main()
