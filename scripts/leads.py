#!/usr/bin/env python3
"""The lead table: every cell of ONE declared grid, by close day, ranked by the date it could be proven.

  python3 scripts/leads.py [--top 20] [--data DIR] [--out research/leads] [--no-write]

`scripts/cell.py` answers one cell somebody thought of; `scripts/calibration.py` scans by event in five coarse
horizons. Neither says which cell a desk should build NEXT, and a shift with no idea ends "nothing built". This
runs the whole grid below once, with cell.py's own arithmetic, and ranks what survives by the calendar:

- The grid is fixed in code, so "how many cells were tried" is a number nobody chooses: every pool (each ladder
  series of config history.series alone, all DAILY ladders, all WEEKLY, all MONTHLY, ALL) x WINDOWS (hours before
  the settle instant, centre +/- 0.5 h) x BANDS (YES mid in cents) x both sides, spread at most MAX_SPREAD cents.
  A group row also says what is left of it WITHOUT its strongest series (the weakest leave-one-out reading): a
  group that holds only with one member is that member's cell. The pooled grids are printed whole (`The map`).
- A cell is cell.py's cell: one observation per rung at the newest frame in the window, net of the taker fee on
  a 100 lot, held to settlement; nested rungs of one event are one bet; events closing on one UTC day are one
  day; a pooled row is by close day. Only cells with MIN_DAYS close days are counted (m of them).
- The scan's own bar is the one-sided Bonferroni value for alpha 0.05 over m. A cell that `cell.verdict` reads
  "holds on candle quotes" AND clears that bar SURVIVES THE SCAN; one that holds under it is a LEAD UNDER THE
  SCAN'S BAR (expect most of those to be luck: m cells were looked at).
- Every positive cell gets the forward board's arithmetic: close days needed for t to reach the board's bar
  (scripts/forward.py, 20 days at least) if the in-sample mean and spread held, the same at HALF the mean, the
  cell's close days a week, and so the date by which the board could read it. A 2c favourite that needs 300
  close days and a 10c shoulder that needs 25 are different jobs; the table is sorted by that date.
- A side that LOSES over NULL_DAYS close days is a MEASURED NULL: do not build a taker on it.

What this is NOT: evidence. It reads the in-sample months only (engine.panel's default: closes from config
history.holdout_before on; the hold-out is never opened here), hourly CLOSING quotes of Kalshi's history with no
size, the ask assumed takeable. A row is a proposal for `cell.py` (mirror, horizons, recorded size), then the
forward board and the vault. The normal approximation flatters a short-tail book (wins 2 to 13c, loses 87 to
98c): read `losing days` before `t`.

Read-only on data/ (through engine.panel); writes only <out>/latest.md and <out>/latest.json.
"""
import argparse
import json
import math
import pathlib
import statistics
import time

from _common import DATA, ROOT
import cell
from engine import panel

WINDOWS = (1.0, 2.0, 3.0, 6.0, 12.0, 24.0, 48.0)              # hours before the settle instant (centre +/- 0.5)
BANDS = ((2, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 98))     # YES mid, cents, low inclusive
SIDES = ("no", "yes")
MAX_SPREAD = 5.0
MIN_DAYS = cell.MIN_DAYS
NULL_DAYS = 40
ALPHA = 0.05
BOARD_MIN_DAYS = 20
GROUPS = ("DAILY", "WEEKLY", "MONTHLY", "ALL")
DAY = 86400.0

SURVIVES = "SURVIVES THE SCAN"
LEAD = "LEAD UNDER THE SCAN'S BAR"
UNPROVEN = "UNPROVEN (no losing day)"
ONE_HALF = "ONE HALF ONLY"
LUCK = "NOT TOLD APART FROM LUCK"
NULL = "MEASURED NULL"
LOSES = "LOSES"
ORDER = {SURVIVES: 0, LEAD: 1, UNPROVEN: 2, ONE_HALF: 3, LUCK: 4, LOSES: 5, NULL: 6}


def wname(h):
    return f"{h:g}h"


def windows(hours=WINDOWS):
    return {wname(h): (h - 0.5, h + 0.5) for h in hours}


def cadence(days):
    """DAILY / WEEKLY / MONTHLY from the median gap between a series' close days (ISO strings); None under 3."""
    ds = sorted({time.mktime(time.strptime(d, "%Y-%m-%d")) for d in days})
    if len(ds) < 3:
        return None
    gap = statistics.median(b - a for a, b in zip(ds, ds[1:])) / DAY
    return "DAILY" if gap <= 1.5 else "WEEKLY" if gap <= 8.0 else "MONTHLY"


def cadences_from(markets):
    """{series: cadence} from EVERY settled market on file (engine.panel.history_markets records), not only the
    ones quoted inside a window: a thinly quoted weekly has gaps of weeks between its quoted closes."""
    days = {}
    for ln in (markets or {}).values():
        m = (ln or {}).get("m") or {}
        if m.get("series") and m.get("close"):
            days.setdefault(m["series"], set()).add(cell.day_of(m["close"]))
    return {s: c for s, c in ((s, cadence(d)) for s, d in days.items()) if c}


def scan_bar(m, alpha=ALPHA):
    """One-sided normal critical value for alpha over m counted cells (Bonferroni)."""
    return statistics.NormalDist().inv_cdf(1.0 - alpha / max(1, m))


def need(n, t, bar, frac=1.0, floor=BOARD_MIN_DAYS):
    """Close days for the t of the daily mean to reach `bar` if the in-sample daily mean (x frac) and spread
    held: n x (bar / (t x frac))^2, never under the board's floor. None when the cell is not positive."""
    if n is None or t is None or t <= 0 or frac <= 0:
        return None
    return max(floor, int(math.ceil(n * (bar / (t * frac)) ** 2)))


def reading(st, bar):
    """The fixed reading of one counted cell (st: cell.pooled; bar: the scan's own)."""
    v = cell.verdict(st)
    if v.startswith("holds on candle quotes"):
        return SURVIVES if st["t"] >= bar else LEAD
    if v.startswith("unproven"):
        return UNPROVEN
    if v.startswith("one half only"):
        return ONE_HALF
    if v.startswith("positive"):
        return LUCK
    if v.startswith("LOSES"):
        return NULL if st["n"] >= NULL_DAYS else LOSES
    return v


def leave_one_out(events, min_days=MIN_DAYS):
    """A group cell without each of its series in turn: the WEAKEST reading, as {"drop", "n", "mean", "t"}.
    A group that holds only with one member is that member's cell, not a pooled finding. None when no
    leave-one-out pool keeps `min_days` close days."""
    worst = None
    for s in sorted({e["series"] for e in events}):
        st = cell.pooled([e for e in events if e["series"] != s])
        if st["n"] < min_days or st["t"] is None:
            continue
        if worst is None or st["t"] < worst["t"]:
            worst = {"drop": s, "n": st["n"], "mean": st["mean"], "t": st["t"]}
    return worst


def _span_days(days):
    ds = sorted(days)
    if not ds:
        return 0.0
    a, b = (time.mktime(time.strptime(d, "%Y-%m-%d")) for d in (ds[0], ds[-1]))
    return (b - a) / DAY + 1.0


def scan(frames, results, series, now, board_bar, hours=WINDOWS, bands=BANDS, sides=SIDES, max_spread=MAX_SPREAD,
         min_days=MIN_DAYS, owners=None, cadences=None):
    """Every cell of the grid, from ONE pass over `frames`. Pure. Returns {"cells": [counted cells, ranked], "m",
    "bar", "board_bar", "groups": {group: [series]}, "span": [first, last close day], "tried": cells looked at}."""
    wins = windows(hours)
    got = cell.collect(frames, results, series, wins, offs=None)
    seen_days = {}
    for picked in got.values():
        for (s, _), rec in picked.items():
            seen_days.setdefault(s, set()).add(cell.day_of(rec["close"]))
    groups = {g: [] for g in GROUPS}
    for s in sorted(seen_days):
        c = (cadences or {}).get(s) or cadence(seen_days[s])
        if c:
            groups[c].append(s)
        groups["ALL"].append(s)
    pools = [(s, "series", [s]) for s in sorted(seen_days)]
    pools += [(g, "group", groups[g]) for g in GROUPS if len(groups[g]) >= 2]
    cells, tried = [], 0
    for w, (lo, hi) in wins.items():
        picked = got[w]
        wdays = {}
        for (s, _), rec in picked.items():
            wdays.setdefault(s, set()).add(cell.day_of(rec["close"]))
        for band in bands:
            for side in sides:
                evs = {}
                for e in cell.events_of(picked, band, side, max_spread):
                    evs.setdefault(e["series"], []).append(e)
                for name, kind, members in pools:
                    own = [e for s in members for e in evs.get(s, ())]
                    tried += 1
                    if not own:
                        continue
                    st = cell.pooled(own)
                    if st["n"] < min_days:
                        continue
                    span = _span_days(set().union(*(wdays.get(s, set()) for s in members)))
                    per_week = st["n"] / span * 7.0 if span else None
                    c = {"pool": name, "kind": kind, "series": list(members), "window": w, "h": [lo, hi],
                         "band": list(band), "side": side, "n": st["n"], "events": st["events"],
                         "mean": st["mean"], "t": st["t"], "lost": st["lost"], "worst": st["worst"],
                         "h1": st["h1"], "h2": st["h2"], "per_week": per_week,
                         "desk": sorted({p for s in members for p in (owners or {}).get(s, ())}) if kind == "series" else []}
                    cells.append((c, st, own))
    m = len(cells)
    bar = scan_bar(m)
    out = []
    for c, st, own in cells:
        c["reading"] = reading(st, bar)
        c["without"] = leave_one_out(own, min_days) if c["kind"] == "group" and c["reading"] in (SURVIVES, LEAD) else None
        for key, frac in (("need", 1.0), ("need_half", 0.5)):
            k = need(c["n"], c["t"], board_bar, frac) if c["mean"] and c["mean"] > 0 else None
            c[key] = k
            c[key.replace("need", "by")] = (cell.day_of(now + k / c["per_week"] * 7.0 * DAY)
                                            if k and c["per_week"] else None)
        out.append(c)
    out.sort(key=lambda c: (ORDER.get(c["reading"], 9), c["need"] / c["per_week"] if c["need"] and c["per_week"] else 1e9,
                            -(c["t"] or 0.0), c["pool"], c["window"], c["band"][0], c["side"]))
    alld = sorted(d for v in seen_days.values() for d in v)
    return {"cells": out, "m": m, "bar": bar, "board_bar": board_bar, "tried": tried,
            "groups": {g: v for g, v in groups.items() if len(v) >= 2}, "span": [alld[0], alld[-1]] if alld else [None, None]}


def command(c, m):
    s = ",".join(c["series"])
    return (f"python3 scripts/cell.py --series {s} --band {c['band'][0]}-{c['band'][1]} --side {c['side']} "
            f"--h {c['h'][0]:g}-{c['h'][1]:g} --tried {m}")


def _f(x, fmt="{:+.2f}"):
    return "n/a" if x is None else fmt.format(x)


HEAD = ("| # | pool | desk | side, YES mid | h to settle | close days (a week) | net / day | t | losing days | worst | "
        "halves | days to the board's bar (at half the mean) | readable by (at half) | a group without its strongest "
        "series |\n|" + "---|" * 14)


def _without(c):
    w = c.get("without")
    if c["kind"] != "group":
        return "-"
    if not w:
        return "n/a"
    return f"{_f(w['mean'])}c, t {_f(w['t'])} on {w['n']} days (no {w['drop']})"


def grid_map(cells, pool):
    """One pool's whole grid: a row a band, a column a window, each entry `NO net (t) / YES net (t)` by close day."""
    at = {(c["window"], tuple(c["band"]), c["side"]): c for c in cells if c["pool"] == pool}
    if not at:
        return []
    ws = [wname(h) for h in WINDOWS]
    L = [f"**{pool}** (cents a contract by close day, t in brackets; `.` = under {MIN_DAYS} close days)", "",
         "| YES mid | " + " | ".join(f"{w} NO / YES" for w in ws) + " |", "|---|" + "---|" * len(ws)]
    for b in BANDS:
        ent = []
        for w in ws:
            one = []
            for side in SIDES:
                c = at.get((w, tuple(b), side))
                one.append("." if c is None else f"{c['mean']:+.1f} ({_f(c['t'], '{:+.1f}')})")
            ent.append(" / ".join(one))
        L.append(f"| {b[0]}-{b[1]}c | " + " | ".join(ent) + " |")
    return L + [""]


def both_lose(cells):
    """(pool, window, band) where BOTH sides are a MEASURED NULL: the spread and the fee are larger than any bias
    there, so no taker pays on either side. [(no cell, yes cell)], the largest samples first."""
    at = {}
    for c in cells:
        if c["reading"] == NULL:
            at.setdefault((c["pool"], c["window"], tuple(c["band"])), {})[c["side"]] = c
    pairs = [(v["no"], v["yes"]) for v in at.values() if len(v) == 2]
    return sorted(pairs, key=lambda p: (-min(p[0]["n"], p[1]["n"]), p[0]["pool"], p[0]["window"], p[0]["band"][0]))


def _row(i, c):
    return (f"| {i} | {c['pool']} | {','.join(c['desk']) or '-'} | {c['side'].upper()} {c['band'][0]}-{c['band'][1]}c | "
            f"{c['window']} | {c['n']} ({_f(c['per_week'], '{:.1f}')}) | {_f(c['mean'])}c | {_f(c['t'])} | {c['lost']} | "
            f"{_f(c['worst'], '{:+.1f}')}c | {_f(c['h1'])} / {_f(c['h2'])} | {c['need'] or 'n/a'} ({c['need_half'] or 'n/a'}) | "
            f"{c['by'] or 'n/a'} ({c['by_half'] or 'n/a'}) | {_without(c)} |")


def markdown(res, now, top=20):
    cells, m = res["cells"], res["m"]
    by = {}
    for c in cells:
        by.setdefault(c["reading"], []).append(c)
    L = ["# The lead table: one declared grid, by close day, ranked by when the board could read it", "",
         f"Generated {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(now))} by `scripts/leads.py`. In-sample history only "
         f"(close days {res['span'][0]} to {res['span'][1]}; the hold-out is not opened). Grid: {len(WINDOWS)} windows x "
         f"{len(BANDS)} bands x 2 sides x every pool = {res['tried']} cells looked at, **{m} with {MIN_DAYS}+ close days "
         f"counted**. The scan's own bar: t {res['bar']:.2f} (one-sided 0.05 over {m}). The forward board's bar: t "
         f"{res['board_bar']:.2f}, {BOARD_MIN_DAYS} close days at least.", "",
         "**This is a list of proposals, not evidence.** Hourly closing quotes, no size, the ask assumed takeable, "
         f"{m} cells looked at. A row's next step is `cell.py` with `--tried {m}` (mirror, horizons, recorded size), "
         "then `forward.py register` for a gated file and a hold-out registration only for a cell you would seat with "
         "size. A short-tail book (wins a few cents, loses 90) flatters t: read `losing days` first. `readable by` "
         "assumes the in-sample mean and spread hold forward; the figure in brackets assumes half the mean.", "",
         "Counts: " + ", ".join(f"{k} {len(by.get(k, []))}" for k in ORDER) + ".", ""]
    for title, key, note in (
            (f"## {SURVIVES} (holds by close day, both halves positive, a losing day seen, t over the scan's bar)", SURVIVES,
             "None: no cell of the grid clears a bar that pays for the whole scan."),
            (f"## {LEAD} (holds at t 2, not at the scan's bar: most of these are what {m} looks produce by luck)", LEAD,
             "None.")):
        rows = by.get(key, [])
        L += [title, ""]
        if not rows:
            L += [note, ""]
            continue
        L += [HEAD] + [_row(i, c) for i, c in enumerate(rows[:top], 1)]
        if len(rows) > top:
            L.append(f"\n{len(rows) - top} more in `latest.json`.")
        L += ["", "Next command for each row (paste, add `--out research/notes/<name>.md`):", ""]
        L += [f"{i}. `{command(c, m)}`" for i, c in enumerate(rows[:top], 1)] + [""]
    L += ["## The map: the pooled grids whole (what the rows above were picked from)", ""]
    for g in ("DAILY", "WEEKLY", "MONTHLY"):
        L += grid_map(cells, g)
    pairs = both_lose(cells)
    L += [f"## {NULL} on both sides: no taker pays there ({len(pairs)} of the grid's places; {len(by.get(NULL, []))} "
          f"cells lose over {NULL_DAYS}+ close days in all). The {min(top, len(pairs))} largest samples", "",
          "| pool | YES mid | h to settle | NO: days, net / day (t) | YES: days, net / day (t) |", "|---|---|---|---|---|"]
    L += [f"| {n['pool']} | {n['band'][0]}-{n['band'][1]}c | {n['window']} | {n['n']}, {_f(n['mean'])}c ({_f(n['t'])}) | "
          f"{y['n']}, {_f(y['mean'])}c ({_f(y['t'])}) |" for n, y in pairs[:top]]
    L += ["", "## Pools", ""] + [f"- **{g}** ({len(v)}): {', '.join(v)}" for g, v in res["groups"].items()]
    L += ["", f"Unproven cells (no losing day yet): {len(by.get(UNPROVEN, []))}; one half only: {len(by.get(ONE_HALF, []))}; "
          f"positive, not told apart from luck: {len(by.get(LUCK, []))}. All counted cells: `latest.json`.", ""]
    return "\n".join(L)


FULL = (SURVIVES, LEAD, UNPROVEN, ONE_HALF)
KEEP = ("pool", "kind", "window", "band", "side", "n", "events", "mean", "t", "lost", "worst", "h1", "h2", "per_week",
        "desk", "reading", "need", "need_half", "by", "by_half", "without")


def write_json(path, res, now):
    """latest.json: the cells a desk can act on in full, every other counted cell as one short row
    [pool, window, band low, band high, side, close days, net / day, t, reading] (one cell a line: small diffs)."""
    head = {"ts": int(now), "m": res["m"], "bar": round(res["bar"], 4), "board_bar": round(res["board_bar"], 4),
            "tried": res["tried"], "span": res["span"], "groups": res["groups"]}
    full = [{k: _r(c[k]) for k in KEEP} for c in res["cells"] if c["reading"] in FULL]
    rest = [[c["pool"], c["window"], c["band"][0], c["band"][1], c["side"], c["n"], _r(c["mean"]), _r(c["t"]), c["reading"]]
            for c in res["cells"] if c["reading"] not in FULL]
    L = ["{", ",\n".join(f' {json.dumps(k)}: {json.dumps(v)}' for k, v in head.items()) + ",", ' "cells": [']
    L.append(",\n".join("  " + json.dumps(c) for c in full))
    L += [" ],", ' "rest": [', ",\n".join("  " + json.dumps(r) for r in rest), " ]", "}"]
    pathlib.Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def _r(v):
    if isinstance(v, float):
        return round(v, 3)
    return {k: _r(x) for k, x in v.items()} if isinstance(v, dict) else v


def owners_of(cfg):
    out = {}
    for pod, names in (((cfg or {}).get("universe") or {}).get("series_by_pod") or {}).items():
        for s in names or []:
            out.setdefault(s, []).append(pod)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--out", default=str(ROOT / "research" / "leads"))
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)
    import forward
    cfg = json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8"))
    data = pathlib.Path(a.data)
    series = list((cfg.get("history") or {}).get("series") or [])
    now = time.time()
    res = scan(panel.history_frames(data), cell.binary(panel.outcomes(data)), series, now, forward.bar(cfg),
               owners=owners_of(cfg), cadences=cadences_from(panel.history_markets(data)))
    md = markdown(res, now, a.top)
    if not a.no_write:
        out = pathlib.Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "latest.md").write_text(md, encoding="utf-8")
        write_json(out / "latest.json", res, now)
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
