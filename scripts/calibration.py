#!/usr/bin/env python3
"""Universe-wide calibration and hold-to-settlement edge scanner (read-only on data/).

  python3 scripts/calibration.py [--min-events 10] [--series KXWTI] [--data DIR] [--out DIR] [--no-write]

Joins every recorded quote frame (data/snaps/<day>/<HHMM>.json.gz while the day is kept, the permanent panel
data/meta/panel/quotes/<day>.jsonl.gz after that: engine/panel.py) with every known result (the panel's outcomes
with data/meta/settled.json on top), so the sample grows for as long as the fund runs. It reports, per
series x time-to-close bucket x price bucket, how the market's mid compared with what happened and what a taker
would have earned holding to settlement, net of the entry fee (settlement is free). All money is in cents per
contract.

No look-ahead: a frame counts only if ts < close AND ts < settle_ts. One observation per market per horizon
bucket (the two-sided frame nearest the bucket's target), so repeated frames do not inflate n. Errors are clustered by
event: nested ladder rungs of one event are ONE bet.
"""
import argparse
import itertools
import json
import math
import pathlib
import time

from _common import DATA, ROOT, wj
from engine import panel
from engine.fees import kalshi_fee

LOT = 100
ALPHA = 0.05
MIN_EVENTS = 10
MIN_COVERAGE = 0.8          # below this share of closed recorded markets with an outcome, the sample is selected
TOP = 40
# (label, upper bound in hours (exclusive), target hours)
HORIZONS = (("0-2h", 2.0, 1.0), ("2-6h", 6.0, 4.0), ("6-24h", 24.0, 12.0), ("24-72h", 72.0, 48.0),
            ("72h+", math.inf, 120.0))
# (label, upper bound of the mid in cents (exclusive; the last one includes 100))
PRICES = (("0-10", 10.0), ("10-25", 25.0), ("25-50", 50.0), ("50-75", 75.0), ("75-90", 90.0), ("90-100", math.inf))
ALL = "ALL"
STATS = ("cal", "yes_net", "no_net")

CAVEATS = (
    "Errors are clustered by event: nested ladder rungs of one event are ONE bet, not many.",
    "Events that share a day or an underlying (daily vs weekly, WTI vs Brent) are still correlated, so t-stats "
    "are optimistic.",
    "Binary payouts are skewed: a cell where no event has lost yet (or none has won) can show a huge t-stat from "
    "a handful of events. A side with no losing event ('!') is 'unproven', never 'candidate'.",
    "Buckets with no two-sided quote are dropped, and they are the most lopsided markets (no ask on rungs that "
    "resolved YES, no bid on rungs that resolved NO): the extreme price cells are a selected sample.",
    "The critical value is a normal one; with few events a Student-t value would be stricter.",
    "Only markets listed in settled.json are measured. If that list is not the whole recorded universe, the "
    "sample is selected and the cells are not representative.",
    "Fills are assumed at the recorded best ask for 100 contracts: no depth, latency or slippage.",
    "A candidate is a lead to test out of sample, not a proven edge.",
)


# ---------------------------------------------------------------------------------- pure functions
def inv_norm(p):
    """Inverse standard normal CDF (Acklam's rational approximation, relative error about 1e-9)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must be in (0, 1)")
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    lo = 0.02425
    if p < lo or p > 1.0 - lo:
        q = math.sqrt(-2.0 * math.log(min(p, 1.0 - p)))
        x = ((((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5])
             / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0))
        return x if p < lo else -x
    q = p - 0.5
    r = q * q
    return ((((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q
            / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0))


def threshold(m, alpha=ALPHA):
    """Two-sided Bonferroni normal critical value for m tests, never below 2.0."""
    return max(2.0, inv_norm(1.0 - alpha / (2.0 * max(1, m))))


def horizon_of(hours):
    """(label, target hours) of the time-to-close bucket."""
    for label, upper, target in HORIZONS:
        if hours < upper:
            return label, target
    raise ValueError(hours)


def price_of(mid_cents):
    mid_cents = round(mid_cents, 6)                     # (0.09 + 0.11) / 2 must land in 10-25
    for label, upper in PRICES:
        if mid_cents < upper:
            return label
    raise ValueError(mid_cents)


def fee_per_contract(px, mult=1.0):
    return kalshi_fee(px, LOT, mult) / LOT


def observe(market, payout):
    """The per-contract figures (cents) of one quoted market, or None without a two-sided YES quote."""
    yb, ya = market.get("yb"), market.get("ya")
    if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
        return None
    na = market.get("na")
    if na is None:
        na = 1.0 - yb
    f = market.get("fee") or []
    mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
    mid = (yb + ya) / 2.0
    return {"mid": mid * 100.0, "hit": payout, "spread": (ya - yb) * 100.0, "cal": (payout - mid) * 100.0,
            "yes_net": (payout - ya - fee_per_contract(ya, mult)) * 100.0,
            "no_net": ((1.0 - payout) - na - fee_per_contract(na, mult)) * 100.0}


def binary_outcomes(settled):
    """({market id: (payout, settle_ts)}, n excluded) keeping only payouts of exactly 0 or 1."""
    out, excluded = {}, 0
    for mid, v in (settled or {}).items():
        if isinstance(v, (list, tuple)) and len(v) >= 2 and v[0] in (0.0, 1.0) and v[1] is not None:
            out[mid] = (float(v[0]), float(v[1]))
        else:
            excluded += 1
    return out, excluded


def build_observations(data, series=None, history=False):
    """Read every frame once and return (observations, info). With `history` the hourly candle frames that
    engine/history.py filed from Kalshi's own history (the weeks before the engine's first frame) come first."""
    data = pathlib.Path(data)
    settled = panel.outcomes(data)              # the permanent panel's results with settled.json on top
    if not history:             # the default scan is the recorded sample only: leave the history's results out
        hist = panel.history_markets(data)
        settled = {k: v for k, v in settled.items() if k not in hist} if hist else settled
    outcomes, non_binary = binary_outcomes(settled)
    closes = {}                 # every recorded market's close, to say how much of the universe has an outcome
    best, seen, slots = {}, set(), set()      # best[(id, horizon)] = (distance to target, ts, market record)
    n_frames, n_bad, first, last = 0, 0, None, None
    n_panel = n_hist = 0
    source = panel.frames(data, with_source=True) if outcomes else ()
    if history and outcomes:
        source = itertools.chain(((f, "candles") for f in panel.history_frames(data)), source)
    # raw frames while snaps/ still holds the day, the permanent panel (data/meta/panel/quotes) for older days
    for frame, src in source:
        try:
            if not frame.get("ok"):
                n_bad += 1
                continue
            ts = float(frame["ts"])
        except (ValueError, KeyError, TypeError, AttributeError):
            n_bad += 1
            continue
        n_panel += src == "panel"
        n_hist += src == "candles"
        n_frames += 1
        first = ts if first is None else min(first, ts)
        last = ts if last is None else max(last, ts)
        for m in frame.get("markets") or []:
            mid = m.get("id")
            if m.get("close") and (not series or str(m.get("series") or "").startswith(series)):
                closes[mid] = m["close"]
            if mid not in outcomes or (series and not str(m.get("series") or "").startswith(series)):
                continue
            seen.add(mid)
            close = m.get("close")
            if close is None or ts >= close or ts >= outcomes[mid][1]:
                continue
            hours = (close - ts) / 3600.0
            label, target = horizon_of(hours)
            key, dist = (mid, label), abs(hours - target)
            slots.add(key)
            if observe(m, 0.0) is None:                 # one-sided: another frame of the bucket may be two-sided
                continue
            if key not in best or dist < best[key][0]:
                best[key] = (dist, ts, m)
    obs, one_sided = [], len(slots - set(best))
    for (mid, label), (_, ts, m) in sorted(best.items()):
        o = observe(m, outcomes[mid][0])
        o.update(id=mid, ts=ts, event=m.get("event") or mid, series=m.get("series") or "?", horizon=label,
                 price=price_of(o["mid"]), src="candles" if m.get("hist") else "recorded")
        obs.append(o)
    closed = {k for k, c in closes.items() if last is not None and c < last}
    info = {"closed_recorded_markets": len(closed),
            "outcome_coverage": (len(closed & set(outcomes)) / len(closed)) if closed else None,
            "frames_read": n_frames, "frames_from_panel": n_panel, "frames_from_history": n_hist,
            "history": bool(history), "observations_from_history": sum(1 for o in obs if o["src"] == "candles"), "first_ts": first, "last_ts": last,
            "settled_markets": len(outcomes),
            "observed_markets": len({o["id"] for o in obs}),
            "dropped": {"one_sided_or_missing_quote": one_sided, "non_binary_outcomes": non_binary,
                        "markets_without_pre_close_frame": len(seen - {k[0] for k in slots}),
                        "frames_not_ok_or_unreadable": n_bad}}
    return obs, info


def cluster_stats(pairs):
    """pairs: [(event, value)]. Returns (event-weighted mean, se, t, n_events, lowest event mean)."""
    by = {}
    for ev, v in pairs:
        by.setdefault(ev, []).append(v)
    means = [math.fsum(v) / len(v) for _, v in sorted(by.items())]
    n = len(means)
    mean = math.fsum(means) / n
    se = t = None
    if n >= 2:
        se = math.sqrt(math.fsum((x - mean) ** 2 for x in means) / (n - 1) / n)
        if se > 1e-9:                                   # identical event means: no t-stat, not an infinite one
            t = mean / se
        else:
            se = 0.0
    return mean, se, t, n, min(means)


def make_cell(series, horizon, price, rows):
    n = len(rows)
    cell = {"series": series, "horizon": horizon, "price": price, "n_obs": n}
    for k in ("mid", "hit", "cal", "spread", "yes_net", "no_net"):
        cell[k] = math.fsum(r[k] for r in rows) / n
    for k in STATS:
        mean, se, t, n_events, low = cluster_stats([(r["event"], r[k]) for r in rows])
        cell.update({k + "_ev": mean, k + "_se": se, k + "_t": t, "n_events": n_events})
        if k != "cal":
            cell[k.split("_")[0] + "_no_losing_event"] = low > 0.0
    return cell


def build_cells(obs):
    """All cells: series (and ALL) x horizon x price, plus one total row per series (and ALL)."""
    groups = {}
    for o in obs:
        for s in (o["series"], ALL):
            groups.setdefault((s, o["horizon"], o["price"]), []).append(o)
            groups.setdefault((s, ALL, ALL), []).append(o)
    h_order = {h[0]: i for i, h in enumerate(HORIZONS)}
    p_order = {p[0]: i for i, p in enumerate(PRICES)}
    keys = sorted(groups, key=lambda k: (k[0] != ALL, k[0], h_order.get(k[1], -1), p_order.get(k[2], -1)))
    return [make_cell(*k, groups[k]) for k in keys]


def add_verdicts(cells, min_events=MIN_EVENTS):
    """Sets verdict_yes / verdict_no on every cell; returns (m, threshold)."""
    m = 2 * sum(1 for c in cells if c["n_events"] >= min_events)
    z = threshold(m)
    for c in cells:
        for side in ("yes", "no"):
            mean, t = c[side + "_net_ev"], c[side + "_net_t"]
            if c["n_events"] < min_events:
                v = "insufficient"
            elif mean > 0 and t is not None and t >= z:
                # a cell where no event has lost yet proves nothing about a binary bet (12 wins of 12 at 95c
                # happens 54% of the time with no edge): it is a lead to keep recording, never a candidate
                v = "unproven" if c[side + "_no_losing_event"] else "candidate"
            else:
                v = "no edge"
            c["verdict_" + side] = v
    return m, z


def scan(data=DATA, min_events=MIN_EVENTS, series=None, history=False):
    obs, info = build_observations(data, series, history)
    cells = build_cells(obs)
    m, z = add_verdicts(cells, min_events)
    cov = info["outcome_coverage"]
    selected = cov is not None and cov < MIN_COVERAGE
    if selected:        # outcomes exist only for a chosen subset (e.g. the markets bots held): nothing is a candidate
        for c in cells:
            for side in ("yes", "no"):
                if c["verdict_" + side] == "candidate":
                    c["verdict_" + side] = "unproven"
    meta = {"generated_ts": time.time(), "selected_sample": selected, **info, "observations": len(obs),
            "events": len({o["event"] for o in obs}), "m": m, "threshold": z, "min_events": min_events,
            "series_prefix": series, "units": "cents per contract (hit is a 0-1 rate)"}
    return {"meta": meta, "cells": cells}


# ------------------------------------------------------------------------------------------ reports
def best_t(cell):
    return max((t for t in (cell["yes_net_t"], cell["no_net_t"]) if t is not None), default=-math.inf)


def _n(x, fmt="{:+.2f}"):
    return "-" if x is None else fmt.format(x)


def _day(ts):
    return "-" if ts is None else time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(ts))


def _table(cells):
    head = ("| series | horizon | price | obs | events | mid | hit | cal (t) | spread | YES net obs / event (t) "
            "| NO net obs / event (t) | YES | NO |")
    lines = [head, "|" + "---|" * 13]
    for c in cells:
        side = {s: c["verdict_" + s] + (" !" if c[s + "_no_losing_event"] else "") for s in ("yes", "no")}
        lines.append(
            f"| {c['series']} | {c['horizon']} | {c['price']} | {c['n_obs']} | {c['n_events']} | {c['mid']:.1f} "
            f"| {c['hit']:.2f} | {_n(c['cal'])} ({_n(c['cal_t'])}) | {c['spread']:.1f} "
            f"| {_n(c['yes_net'])} / {_n(c['yes_net_ev'])} ({_n(c['yes_net_t'])}) "
            f"| {_n(c['no_net'])} / {_n(c['no_net_ev'])} ({_n(c['no_net_t'])}) | {side['yes']} | {side['no']} |")
    return lines


def _coverage(meta):
    cov = meta.get("outcome_coverage")
    if cov is None:
        return "Outcome coverage: no closed recorded market yet."
    line = f"Outcome coverage: {cov:.0%} of {meta['closed_recorded_markets']} closed recorded markets have a result."
    if meta.get("selected_sample"):
        line += (f" BELOW {MIN_COVERAGE:.0%}: THE SAMPLE IS SELECTED (results exist mostly for markets bots held), "
                 "so no cell is a candidate; wait for the engine's outcome backfill.")
    return line


def markdown(res):
    meta, cells = res["meta"], res["cells"]
    d = meta["dropped"]
    grid = sorted((c for c in cells if c["horizon"] != ALL), key=lambda c: (-best_t(c), -c["n_events"]))
    totals = [c for c in cells if c["horizon"] == ALL]
    lines = ["# Calibration and hold-to-settlement edge scan", "",
             f"Generated {_day(meta['generated_ts'])}. Frames {meta['frames_read']} "
             f"[{meta.get('frames_from_panel', 0)} from the permanent panel"
             + (f", {meta.get('frames_from_history', 0)} hourly candle frames from Kalshi's history" if meta.get("history") else "")
             + "] "
             f"({_day(meta['first_ts'])} to {_day(meta['last_ts'])}). Settled markets {meta['settled_markets']} "
             f"({meta['observed_markets']} observed). Observations {meta['observations']}, events {meta['events']}.",
             "Dropped: " + ", ".join(f"{k} {v}" for k, v in d.items()) + ".",
             _coverage(meta),
             f"Multiple comparisons: m = {meta['m']} tests (cells with >= {meta['min_events']} events, totals and "
             f"ALL rows included, x 2 sides), t threshold {meta['threshold']:.2f} (Bonferroni, alpha {ALPHA}).",
             "Money is in cents per contract, net of the taker entry fee on a 100 lot; no exit fee.",
             "", "## Caveats", ""]
    lines += [f"- {c}" for c in CAVEATS]
    if meta.get("history"):
        lines.append(f"- {meta.get('observations_from_history', 0)} of {meta['observations']} observations are HOURLY "
                     "CANDLE CLOSES from Kalshi's history (the best bid and ask at the end of an hour, no size, no "
                     "depth, traded markets only): the ask was there, the size behind it is unknown. A cell that "
                     "passes here is a lead to test forward on recorded frames, never a seat on its own.")
    if not cells:
        return "\n".join(lines + ["", "No observations: nothing to report."]) + "\n"
    lines += ["", f"## Top {min(TOP, len(grid))} of {len(grid)} cells (by the larger YES/NO event-mean net t)", ""]
    lines += _table(grid[:TOP])
    lines += ["", "## Per-series totals (all horizons and prices)", ""]
    lines += _table(totals)
    return "\n".join(lines) + "\n"


def summary(res):
    meta, cells = res["meta"], res["cells"]
    if not meta["settled_markets"]:
        return "calibration: no settled markets yet; nothing to measure."
    d = meta["dropped"]
    out = [f"calibration: {meta['frames_read']} frames, {meta['settled_markets']} settled markets "
           f"({meta['observed_markets']} observed), {meta['observations']} observations, {meta['events']} events",
           "dropped: " + ", ".join(f"{k}={v}" for k, v in d.items()),
           f"cells {len(cells)}, m={meta['m']}, t threshold {meta['threshold']:.2f}, "
           f"min events {meta['min_events']}. Nested ladder rungs of one event are one bet."]
    out.append(_coverage(meta))
    for verdict in ("candidate", "unproven"):
        rows = [(c, s) for c in cells for s in ("yes", "no") if c["verdict_" + s] == verdict]
        out.append(f"{verdict}: {len(rows)}" + ("  (no losing event yet, or a selected sample)" if verdict == "unproven" else ""))
        for c, s in rows:
            out.append(f"  {s.upper()} {c['series']} {c['horizon']} {c['price']}: {c['n_events']} events, "
                       f"net {c[s + '_net_ev']:+.2f}c, t {c[s + '_net_t']:.2f}")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Calibration and hold-to-settlement edge scanner.")
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--out", default=str(ROOT / "research" / "calibration"))
    ap.add_argument("--min-events", type=int, default=MIN_EVENTS)
    ap.add_argument("--series", help="only series starting with this prefix")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--history", action="store_true",
                    help="add the hourly candle frames filed from Kalshi's own history (engine/history.py); "
                         "writes history.json and history.md instead of latest.*")
    a = ap.parse_args(argv)
    res = scan(a.data, a.min_events, a.series, a.history)
    print(summary(res))
    if not a.no_write:
        out = pathlib.Path(a.out)
        name = "history" if a.history else "latest"
        wj(out / f"{name}.json", res)
        (out / f"{name}.md").write_text(markdown(res), encoding="utf-8")
        print(f"wrote {out / (name + '.json')} and {name}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
