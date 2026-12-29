#!/usr/bin/env python3
"""Drill into ONE calibration cell before anybody builds on it.

`scripts/calibration.py` scans every (series, horizon, price) cell and names candidates. This asks the questions
that tell an edge from an artefact, for one cell, with the fund's rules built in:

  python3 scripts/cell.py --series KXNATGASD,KXBRENTD,KXGOLDD --band 10-25 --side no --h 0.5-1.5 \
      --placebo KXWTI --horizons 1,2,3,6 --out research/notes/<name>.md

- An observation is one rung of one event at ONE frame: the newest frame whose time to the market's close is
  inside `--h`. For a series that settles before its stated close (config fine.settle_offset_s: the KXWTI daily,
  ICE print 19:30Z, close 23:30Z since 2026-12-18) "the close" here is the SETTLE INSTANT (`st` on a record, else
  close minus the offset): a window counted to the stated close measured a ladder that was already decided. The hourly candle closes of Kalshi's history (size unknown) and the engine's recorded frames (real
  displayed size) are scored separately and never mixed.
- `--side no` buys NO at 1 - YES bid, `--side yes` buys YES at the YES ask; net is payout - price - taker fee per
  contract on a 100 lot, in cents, held to settlement (no exit fee).
- Nested rungs of one event are ONE bet (the event's mean). Events closing on one UTC day are ONE day. Per-series
  rows are by event; every pooled row is by close day.
- It prints the same pool at other horizons and on the MIRROR cell (the other side of the ladder), per series with
  both halves of the sample, placebo series apart, the recorded books with the size displayed at the quote taken,
  and a verdict line fixed in code. Quote the verdict whole.

Read-only (data/ through engine.panel); writes only --out.
"""
import argparse
import math
import pathlib
import statistics
import time

from _common import DATA, ROOT
from engine import fine, panel
from engine.fees import kalshi_fee

LOT = 100
MIN_DAYS = 20
T_BAR = 2.0


def fee_per_contract(px, mult=1.0):
    return kalshi_fee(px, LOT, mult) / LOT


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def binary(outcomes):
    out = {}
    for mid, v in (outcomes or {}).items():
        if isinstance(v, (list, tuple)) and len(v) >= 1 and v[0] in (0.0, 1.0):
            out[mid] = float(v[0])
    return out


def settle_offsets():
    """config/fund.json fine.settle_offset_s (+ since), as engine.fine.offsets reads it; {} when absent."""
    try:
        import json
        return fine.offsets(json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8")))
    except Exception:
        return {}


def collect(frames, results, series, windows, offs=None):
    """One pass over `frames`. For each window name -> (h_lo, h_hi) keep, per (series, event), the rows of the
    NEWEST frame whose time to the close is inside the window. A row is a two-sided `greater` rung with a binary
    result. Returns {window: {(series, event): {"ts", "close", "rows": [...]}}}."""
    series = set(series)
    offs = settle_offsets() if offs is None else offs
    got = {w: {} for w in windows}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") not in series:
                continue
            close = m.get("close")
            settle = fine.settle_of(m, offs)
            if not close or settle <= ts:
                continue
            if ((m.get("strike") or {}).get("type")) != "greater":
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            pay = results.get(m.get("id"))
            if pay is None:
                continue
            f = m.get("fee") or []
            per.setdefault((m["series"], m.get("event"), close, settle), []).append(
                {"id": m["id"], "yb": yb, "ya": ya, "pay": pay, "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0,
                 "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0})
        for (s, ev, close, settle), rows in per.items():
            h = (settle - ts) / 3600.0
            for w, (lo, hi) in windows.items():
                if lo <= h <= hi:
                    cur = got[w].get((s, ev))
                    if cur is None or ts > cur["ts"]:
                        got[w][(s, ev)] = {"ts": ts, "close": close, "rows": rows}
    return got


def score(row, side):
    """(net cents per contract, displayed size at the quote taken, price paid) for buying `side` on one rung."""
    if side == "no":
        px, win, size = 1.0 - row["yb"], 1.0 - row["pay"], row["ybs"]
    else:
        px, win, size = row["ya"], row["pay"], row["yas"]
    return (win - px - fee_per_contract(px, row["mult"])) * 100.0, size, px


def events_of(picked, band, side, max_spread, mirror=False):
    """Per-event results of the cell. `picked` is one window of collect(). With `mirror` the band is reflected
    through 50c and the side flipped (the same distance from the centre, on the other side of the ladder)."""
    lo, hi = band
    side = side if not mirror else ("yes" if side == "no" else "no")
    out = []
    for (s, ev), rec in picked.items():
        nets, sizes, mids, hits = [], [], [], []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > max_spread + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            key = 100.0 - mid if mirror else mid
            if not lo - 1e-9 <= key < hi - 1e-9:
                continue
            net, size, _ = score(r, side)
            nets.append(net)
            sizes.append(size)
            mids.append(mid)
            hits.append(r["pay"])
        if nets:
            out.append({"series": s, "event": ev, "close": rec["close"], "day": day_of(rec["close"]),
                        "net": statistics.fmean(nets), "rungs": len(nets), "sizes": sizes,
                        "mid": statistics.fmean(mids), "hit": statistics.fmean(hits)})
    return sorted(out, key=lambda e: (e["close"], e["series"]))


def stats(values):
    """n, mean, t of the mean (None under 3 values or with no spread), count at or below zero... of a list."""
    n = len(values)
    if not n:
        return {"n": 0, "mean": None, "t": None, "lost": 0, "worst": None}
    mean = statistics.fmean(values)
    t = None
    if n >= 3:
        sd = statistics.stdev(values)
        if sd > 0:
            t = mean / (sd / math.sqrt(n))
    return {"n": n, "mean": mean, "t": t, "lost": sum(1 for v in values if v < 0), "worst": min(values)}


def by_day(events):
    """[(day, mean of that day's event means)] in date order: events sharing a close day are one bet."""
    days = {}
    for e in events:
        days.setdefault(e["day"], []).append(e["net"])
    return [(d, statistics.fmean(v)) for d, v in sorted(days.items())]


def halves(values):
    """(mean of the first half, mean of the second half) of values in time order; None where a half is empty."""
    k = len(values) // 2
    a, b = values[:k], values[k:]
    return (statistics.fmean(a) if a else None, statistics.fmean(b) if b else None)


def pooled(events):
    days = [v for _, v in by_day(events)]
    st = stats(days)
    st["h1"], st["h2"] = halves(days)
    st["events"] = len(events)
    return st


def verdict(st):
    """The fixed reading of a pool by close day (see the module docstring)."""
    if st["n"] < MIN_DAYS:
        return f"not evidence yet: {st['n']} close days, {MIN_DAYS} needed"
    if st["mean"] <= 0:
        return f"LOSES: {st['mean']:+.2f}c a contract over {st['n']} close days"
    if st["lost"] == 0:
        return f"unproven: no losing day in {st['n']} (a short-tail book has shown nothing until it has lost)"
    if st["t"] is None or st["t"] < T_BAR:
        return (f"positive but not told apart from luck: {st['mean']:+.2f}c over {st['n']} close days, "
                f"t {st['t'] if st['t'] is None else round(st['t'], 2)} (bar {T_BAR})")
    if st["h1"] is None or st["h2"] is None or st["h1"] <= 0 or st["h2"] <= 0:
        return (f"one half only: first half {_c(st['h1'])}, second half {_c(st['h2'])}; "
                f"{st['mean']:+.2f}c, t {st['t']:.2f} over {st['n']} close days")
    return (f"holds on candle quotes: {st['mean']:+.2f}c a contract, t {st['t']:.2f}, {st['lost']} losing of "
            f"{st['n']} close days, worst {st['worst']:+.1f}c, halves {st['h1']:+.2f}c / {st['h2']:+.2f}c. "
            f"A lead to confirm on recorded books, not a seat on its own")


def _c(x, fmt="{:+.2f}c"):
    return "n/a" if x is None else fmt.format(x)


def _t(x):
    return "n/a" if x is None else f"{x:.2f}"


def _pool_row(label, st):
    return (f"| {label} | {st['n']} | {st['events']} | {_c(st['mean'])} | {_t(st['t'])} | {st['lost']} | "
            f"{_c(st['worst'], '{:+.1f}c')} | {_c(st['h1'])} | {_c(st['h2'])} |")


POOL_HEAD = ("| pool | close days | events | net / day | t | losing days | worst day | first half | second half |\n"
             "|---|---|---|---|---|---|---|---|---|")


def study(data, series, band, side, window, max_spread=5.0, horizons=(1.0, 2.0, 3.0, 6.0), placebo=(), tried=1):
    """Everything the report needs, as a dict (pure given the data directory)."""
    results = binary(panel.outcomes(data))
    names = list(series) + [p for p in placebo if p not in series]
    windows = {"main": tuple(window)}
    for c in horizons:
        windows[f"h{c:g}"] = (c - 0.5, c + 0.5)
    hist = collect(panel.history_frames(data), results, names, windows)
    rec = collect(panel.frames(data), results, names, windows)
    main = events_of(hist["main"], band, side, max_spread)
    own = [e for e in main if e["series"] in series]
    out = {"series": list(series), "placebo": list(placebo), "band": list(band), "side": side,
           "window": list(window), "max_spread": max_spread, "tried": tried, "per_series": [], "placebo_rows": []}
    for s in names:
        ev = [e for e in main if e["series"] == s]
        nets = [e["net"] for e in ev]
        st = stats(nets)
        st["h1"], st["h2"] = halves(nets)
        st.update(series=s, rungs=sum(e["rungs"] for e in ev),
                  mid=statistics.fmean([e["mid"] for e in ev]) if ev else None,
                  hit=(sum(e["hit"] * e["rungs"] for e in ev) / sum(e["rungs"] for e in ev)) if ev else None)
        (out["per_series"] if s in series else out["placebo_rows"]).append(st)
    out["pool"] = pooled(own)
    out["verdict"] = verdict(out["pool"])
    out["horizons"] = []
    for c in horizons:
        w = hist[f"h{c:g}"]
        cell = [e for e in events_of(w, band, side, max_spread) if e["series"] in series]
        mir = [e for e in events_of(w, band, side, max_spread, mirror=True) if e["series"] in series]
        out["horizons"].append({"h": c, "cell": pooled(cell), "mirror": pooled(mir)})
    out["mirror_main"] = pooled([e for e in events_of(hist["main"], band, side, max_spread, mirror=True)
                                 if e["series"] in series])
    r_ev = [e for e in events_of(rec["main"], band, side, max_spread) if e["series"] in series]
    sizes = sorted(x for e in r_ev for x in e["sizes"])
    out["recorded"] = pooled(r_ev)
    out["recorded"].update(rungs=len(sizes), size_median=statistics.median(sizes) if sizes else None,
                           size_p10=sizes[int(0.1 * (len(sizes) - 1))] if sizes else None,
                           list=[(e["event"], round(e["net"], 2), e["rungs"]) for e in r_ev])
    out["entry_times"] = entry_times(data, results, series, band, side, max_spread)
    return out


ENTRY_MARKS = (120, 90, 75, 60, 45, 30, 20, 10)     # minutes before the close
ENTRY_TOL = 5.0                                     # each mark is the newest frame within +-5 minutes of it


def entry_times(data, results, series, band, side, max_spread, marks=ENTRY_MARKS, tol=ENTRY_TOL):
    """The cell on the engine's own books at fixed minutes before the close: full frames merged with the near-close
    frames of engine/fine.py (every live tick, about two minutes apart, real displayed size). One row per mark:
    close days, net a day, losing days, rungs in the band, their mean YES mid and displayed size. It answers WHEN the
    quote exists and what it costs; with days, not months, of frames it never says whether the cell pays."""
    wins = {f"m{c:g}": ((c - tol) / 60.0, (c + tol) / 60.0) for c in marks}
    got = collect(panel.frames(data, fine=True), results, list(series), wins)
    rows = []
    for c in marks:
        ev = [e for e in events_of(got[f"m{c:g}"], band, side, max_spread) if e["series"] in series]
        sizes = sorted(x for e in ev for x in e["sizes"])
        st = pooled(ev)
        st.update(minutes=c, rungs=len(sizes), mid=statistics.fmean([e["mid"] for e in ev]) if ev else None,
                  size_median=statistics.median(sizes) if sizes else None,
                  size_p10=sizes[int(0.1 * (len(sizes) - 1))] if sizes else None)
        rows.append(st)
    return rows


def markdown(res):
    lo, hi = res["band"]
    side = res["side"].upper()
    mside = "YES" if side == "NO" else "NO"
    L = [f"# Cell drill-down: buy {side} on rungs with a YES mid of {lo:g}-{hi:g}c, "
         f"{res['window'][0]:g}-{res['window'][1]:g} h before the close",
         "",
         f"Generated {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime())} by `scripts/cell.py`. Series: "
         f"{', '.join(res['series'])}" + (f"; placebo (never pooled): {', '.join(res['placebo'])}" if res["placebo"] else "")
         + f". Spread at most {res['max_spread']:g}c. Cells the caller says were tried before this one: {res['tried']}.",
         "",
         "Money is cents per contract, net of the taker entry fee on a 100 lot, held to settlement. One observation "
         "per rung at the newest frame inside the window; nested rungs of an event are one bet; events closing on "
         "one UTC day are one day. The first tables are HOURLY CANDLE CLOSES from Kalshi's history (the quote was "
         "there, the size behind it is unknown).",
         "",
         f"**Verdict (pool by close day): {res['verdict']}.**",
         "",
         "## Per series, by event (candle closes)",
         "",
         "| series | events | rungs | mean mid | YES hit | net / event | t | losing events | worst event | first half | second half |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for st in res["per_series"] + res["placebo_rows"]:
        tag = " (placebo)" if st["series"] in res["placebo"] and st["series"] not in res["series"] else ""
        L.append(f"| {st['series']}{tag} | {st['n']} | {st['rungs']} | {_c(st['mid'], '{:.1f}c')} | "
                 f"{'n/a' if st['hit'] is None else format(st['hit'], '.2f')} | {_c(st['mean'])} | {_t(st['t'])} | "
                 f"{st['lost']} | {_c(st['worst'], '{:+.1f}c')} | {_c(st['h1'])} | {_c(st['h2'])} |")
    L += ["", "## The pool by close day, and the other side of the ladder", "", POOL_HEAD,
          _pool_row(f"this cell ({side} {lo:g}-{hi:g}c)", res["pool"]),
          _pool_row(f"mirror ({mside} {100 - hi:g}-{100 - lo:g}c)", res["mirror_main"]),
          "",
          "A width error (the ladder too wide for the move that is left) pays on both rows. A one-sided result is a "
          "centre bias or a longshot premium on one side, and a different claim.",
          "", "## The same pool at other horizons (window = centre +/- 0.5 h)", "",
          "| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |",
          "|---|---|---|---|---|---|---|"]
    for h in res["horizons"]:
        c, m = h["cell"], h["mirror"]
        L.append(f"| {h['h']:g} | {c['n']} | {_c(c['mean'])} | {_t(c['t'])} | {m['n']} | {_c(m['mean'])} | {_t(m['t'])} |")
    r = res["recorded"]
    L += ["", "## Recorded books (the engine's own frames: real quotes with displayed size)", "",
          f"{r['events']} events on {r['n']} close days, {r.get('rungs', 0)} rungs: net {_c(r['mean'])} a day, "
          f"{r['lost']} losing days, worst {_c(r['worst'], '{:+.1f}c')}. Displayed size at the quote taken: median "
          f"{_c(r.get('size_median'), '{:.0f}')}, 10th percentile {_c(r.get('size_p10'), '{:.0f}')} contracts "
          f"(the paper engine fills half of what is displayed; history mode assumes 20).",
          "This sample is days, not months: it says whether the quote and its size exist, never whether the cell pays.",
          ""]
    if r.get("list"):
        L.append("Events: " + "; ".join(f"{ev} {net:+.1f}c x{n}" for ev, net, n in r["list"]) + ".")
        L.append("")
    et = res.get("entry_times") or []
    L += ["## Entry time on recorded books (full frames plus the near-close frames, one every two minutes)", "",
          f"The same cell at fixed minutes before the close (the newest frame within {ENTRY_TOL:g} minutes of each "
          "mark). A row with no days means no frame fell there: near-close frames exist only from 2026-12-26 on.",
          "It shows when the quote is in the band, what it costs and how much is displayed, not whether it pays.", "",
          "| min to close | days | net/day | lost | rungs | mean YES mid | size median | size p10 |",
          "|---|---|---|---|---|---|---|---|"]
    for x in et:
        L.append(f"| {x['minutes']:g} | {x['n']} | {_c(x['mean'])} | {x['lost']} | {x['rungs']} | "
                 f"{_c(x['mid'], '{:.1f}c')} | {_c(x['size_median'], '{:.0f}')} | {_c(x['size_p10'], '{:.0f}')} |")
    L.append("")
    return "\n".join(L)


def _pair(s, sep="-"):
    a, b = s.split(sep, 1)
    return float(a), float(b)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Drill into one calibration cell: horizons, the other side, "
                                             "other series, recorded books, by close day.")
    ap.add_argument("--series", required=True, help="comma-separated exact series names (pooled by close day)")
    ap.add_argument("--band", required=True, help="YES mid in cents, low-high (low inclusive), e.g. 10-25")
    ap.add_argument("--side", required=True, choices=["yes", "no"])
    ap.add_argument("--h", default="0.5-1.5", help="hours before the close, low-high (default 0.5-1.5)")
    ap.add_argument("--max-spread", type=float, default=5.0, help="cents (default 5)")
    ap.add_argument("--horizons", default="1,2,3,6", help="window centres in hours for the horizon table")
    ap.add_argument("--placebo", default="", help="comma-separated series reported apart, never pooled")
    ap.add_argument("--tried", type=int, default=1, help="how many cells or variants you looked at before this one")
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--out", default=None, help="markdown file to write (relative to the repo root)")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    band = _pair(a.band)
    if not 0 <= band[0] < band[1] <= 100:
        ap.error("--band must be low-high inside 0-100")
    if band[0] < 50 < band[1]:
        ap.error("--band straddles 50c: its mirror is itself; split it into two cells")
    res = study(a.data, [s for s in a.series.split(",") if s], band, a.side, _pair(a.h), a.max_spread,
                tuple(float(x) for x in a.horizons.split(",") if x), [s for s in a.placebo.split(",") if s], a.tried)
    md = markdown(res)
    print(md)
    if a.out and not a.no_write:
        p = pathlib.Path(a.out)
        p = p if p.is_absolute() else ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md + "\n", encoding="utf-8")
    return res


if __name__ == "__main__":
    main()
