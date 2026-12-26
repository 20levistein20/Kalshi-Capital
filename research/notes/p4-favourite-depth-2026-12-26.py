#!/usr/bin/env python3
"""P4 favourite-depth study, 2026-12-26 (paper only, read-only: data/ through engine.panel; prints to stdout).

PRE-DECLARED (written before the first run; nothing below is tuned after seeing a result):

Question. The reopen rule of PASSTHROUGH-412 was "recorded frames show depth at 95-99c". Nine favourite cells on
KXAAAGASD/W (and the diesel twins) pass the history screens with 0 losses, so the loss-rate upper bound sits above the
break-even. Is any of them a tradable edge for a taker that buys the YES ask at 95-99c, or the NO ask where the YES
quote is 1-5c (NO ask 95-99c), and holds to settlement, net of the taker fee 0.07 p (1-p) per contract?

Part A, depth. Source: `panel.frames` (recorded frames, with bid/ask SIZES). Series KXAAAGASD, KXAAAGASW, KXDIESELD,
KXDIESELW, 'greater' rungs of an open ladder (close > frame ts). A qualifying YES quote is a rung whose YES ask rounds
to 95..99c, size = `yas`. A qualifying NO quote is a rung whose NO ask (1 - YES bid) rounds to 95..99c, i.e. a YES bid
of 1..5c, size = `ybs`. Unit "ladder-frame" = one event in one frame. Per series and side and hours-to-close bucket
(0-0.5, 0.5-1.5, 1.5-2, 2-4, 4-8, 8-16, 16+): ladder-frames, ladder-frames with a qualifying quote, the share of
ladder-frames whose largest qualifying size is >= 10 / 50 / 200 (also conditional on a qualifying quote existing),
rung-quote count, median / p10 / p90 size. Per event and side: the same, over the event's whole life, plus the max.
Sizes repeated suspiciously often are listed (placeholder check). The depth is the DISPLAYED top-of-book size; the
paper engine fills half of it.

Part B, cells. The 16 cells (4 series x YES 95-99 / NO 1-5 x windows 0.5-1.5 and 2-4 h) are exactly the cell.py runs
(`--tried 16`). This script re-derives the same observations with `cell.collect` / the same filters (YES mid in
[lo, hi), spread <= 5c, newest frame inside the window, a binary result) on the hourly candle history (size unknown)
AND the recorded frames (separately flagged; an event in both is counted once, candle copy kept), and records every
rung that LOST (the favourite's side paid 0).

Part C, losses and bounds. Unit = UTC close day (events closing on one day are one bet; nested rungs of an event are one
bet): a day is LOST when at least one qualifying rung of the cell lost that day. Upper bound: Clopper-Pearson one-sided
95% (scipy beta quantile) and the rule of three (k = 0). Break-even loss rate L* = 1 - mean(price paid + taker fee):
one lost rung costs (price + fee), one won rung earns (1 - price - fee), so EV = 0 at L = 1 - p - f. A lost DAY is treated
as a full one-rung loss (conservative where nested rungs mostly win). Clean closes needed: the smallest n >= n_now with
CP_upper(k, n) <= L* if no further loss arrives. Accrual: close days per calendar day in the sample.

The earlier screens (PASSTHROUGH-412: 48 cells; -413: 80 cells; calibration.py --history: 652 tests) are NOT in
`--tried 16`; the real family is larger, said in the note.
"""
import collections
import statistics
import sys
import time

sys.path.insert(0, "/home/claude/kalshi-capital/scripts")
sys.path.insert(0, "/home/claude/kalshi-capital")

from scipy.stats import beta as _beta  # noqa: E402

import cell  # noqa: E402
from _common import DATA  # noqa: E402
from engine import panel  # noqa: E402

SERIES = ["KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"]
BUCKETS = [(0, 0.5), (0.5, 1.5), (1.5, 2), (2, 4), (4, 8), (8, 16), (16, 1e9)]
THRESH = (10, 50, 200)
WINDOWS = {"0.5-1.5": (0.5, 1.5), "2-4": (2.0, 4.0)}
CELLS = [("yes", (95.0, 99.0)), ("no", (1.0, 5.0))]
ALPHA = 0.05


def bname(b):
    return f"{b[0]:g}-{b[1]:g}h" if b[1] < 1e8 else f"{b[0]:g}h+"


def pct(x, n):
    return "  n/a" if not n else f"{100.0 * x / n:5.1f}"


def q(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    return s[int(round(p * (len(s) - 1)))]


def fmt(x):
    return "n/a" if x is None else f"{x:,.0f}"


def day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def cp_upper(k, n, alpha=ALPHA):
    if n <= 0 or k >= n:
        return 1.0
    return float(_beta.ppf(1 - alpha, k + 1, n - k))


def n_needed(k, lstar, n_now):
    """Smallest n >= n_now with CP_upper(k, n) <= lstar, assuming no further loss."""
    n = max(n_now, k + 1)
    while cp_upper(k, n) > lstar:
        n += 1
        if n > 100000:
            return None
    return n


# ----------------------------------------------------------------------------------------------------- Part A
def part_a():
    print("=" * 110)
    print("PART A: DISPLAYED SIZE at the 95-99c ask, recorded frames (panel.frames)")
    print("=" * 110)
    frames = [f for f in panel.frames(DATA) if f.get("ok", True) and f.get("ts") is not None]
    print(f"recorded frames: {len(frames)}  {time.strftime('%F %T', time.gmtime(frames[0]['ts']))}Z .. "
          f"{time.strftime('%F %T', time.gmtime(frames[-1]['ts']))}Z")
    gaps = [b["ts"] - a["ts"] for a, b in zip(frames, frames[1:])]
    print(f"frame spacing: median {statistics.median(gaps) / 60:.1f} min, p90 {q(gaps, 0.9) / 60:.1f} min, "
          f"max {max(gaps) / 3600:.1f} h")
    lf = collections.defaultdict(dict)       # (series, bucket) -> {(ts, event): True}
    lfq = {"yes": collections.defaultdict(dict), "no": collections.defaultdict(dict)}  # -> {(ts, ev): max size}
    rq = {"yes": collections.defaultdict(list), "no": collections.defaultdict(list)}
    ev_frames = collections.defaultdict(dict)   # (series, event) -> {ts: True}
    ev_close = {}
    ev_q = {"yes": collections.defaultdict(dict), "no": collections.defaultdict(dict)}  # (series,event) -> {ts: maxsize}
    sizes_all = {s: [] for s in SERIES}
    status = collections.Counter()
    for fr in frames:
        ts = fr["ts"]
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in SERIES:
                continue
            close = m.get("close")
            if not close or close <= ts or ((m.get("strike") or {}).get("type")) != "greater":
                continue
            ev = m.get("event")
            ev_close[(s, ev)] = close
            h = (close - ts) / 3600.0
            b = next(bb for bb in BUCKETS if bb[0] <= h < bb[1])
            lf[(s, b)][(ts, ev)] = True
            ev_frames[(s, ev)][ts] = True
            status[(s, m.get("status"))] += 1
            yb, ya = m.get("yb"), m.get("ya")
            if ya is not None and 95 <= round(ya * 100) <= 99:
                sz = m.get("yas") or 0.0
                rq["yes"][(s, b)].append(sz)
                sizes_all[s].append(sz)
                lfq["yes"][(s, b)][(ts, ev)] = max(lfq["yes"][(s, b)].get((ts, ev), -1), sz)
                ev_q["yes"][(s, ev)][ts] = max(ev_q["yes"][(s, ev)].get(ts, -1), sz)
            if yb is not None and yb > 0 and 95 <= round((1.0 - yb) * 100) <= 99:
                sz = m.get("ybs") or 0.0
                rq["no"][(s, b)].append(sz)
                sizes_all[s].append(sz)
                lfq["no"][(s, b)][(ts, ev)] = max(lfq["no"][(s, b)].get((ts, ev), -1), sz)
                ev_q["no"][(s, ev)][ts] = max(ev_q["no"][(s, ev)].get(ts, -1), sz)
    print("market-status counts in the studied rows:", dict(status))
    for side, label in (("yes", "YES ask 95-99c (size = yas)"), ("no", "NO ask 95-99c = YES bid 1-5c (size = ybs)")):
        print()
        print(f"--- {label}: by series and hours to close. LF = ladder-frames (one event in one frame); "
              f"qLF = LF holding a qualifying quote;")
        print("    '>=N/LF' = share of ALL ladder-frames whose largest qualifying size >= N; '>=N/qLF' = share of qLF.")
        print(f"{'series':10s} {'h to close':9s} {'LF':>5s} {'qLF':>5s} {'quotes':>6s} | "
              f"{'>=10/LF':>7s} {'>=50/LF':>7s} {'>=200/LF':>8s} | {'>=10/qLF':>8s} {'>=50/qLF':>8s} {'>=200/qLF':>9s} | "
              f"{'med':>7s} {'p10':>7s} {'p90':>7s}")
        for s in SERIES:
            for b in BUCKETS:
                nlf = len(lf[(s, b)])
                qd = lfq[side][(s, b)]
                nq = len(qd)
                sizes = rq[side][(s, b)]
                if not nlf:
                    continue
                c = [sum(1 for v in qd.values() if v >= t) for t in THRESH]
                print(f"{s:10s} {bname(b):9s} {nlf:5d} {nq:5d} {len(sizes):6d} | "
                      f"{pct(c[0], nlf):>7s} {pct(c[1], nlf):>7s} {pct(c[2], nlf):>8s} | "
                      f"{pct(c[0], nq):>8s} {pct(c[1], nq):>8s} {pct(c[2], nq):>9s} | "
                      f"{fmt(statistics.median(sizes) if sizes else None):>7s} {fmt(q(sizes, 0.1)):>7s} "
                      f"{fmt(q(sizes, 0.9)):>7s}")
        print("  pooled over buckets:")
        for s in SERIES:
            for name, bs in (("0.5-1.5h", [(0.5, 1.5)]), ("2-4h", [(2, 4)]),
                             ("0-4h", [(0, 0.5), (0.5, 1.5), (1.5, 2), (2, 4)]), ("all h", BUCKETS)):
                nlf = sum(len(lf[(s, b)]) for b in bs)
                qd = [v for b in bs for v in lfq[side][(s, b)].values()]
                sizes = [v for b in bs for v in rq[side][(s, b)]]
                if not nlf:
                    continue
                c = [sum(1 for v in qd if v >= t) for t in THRESH]
                print(f"  {s:10s} {name:9s} LF {nlf:5d} qLF {len(qd):5d} quotes {len(sizes):6d} | >=10/LF {pct(c[0], nlf)}% "
                      f">=50/LF {pct(c[1], nlf)}% >=200/LF {pct(c[2], nlf)}% | >=10/qLF {pct(c[0], len(qd))}% "
                      f">=50/qLF {pct(c[1], len(qd))}% >=200/qLF {pct(c[2], len(qd))}% | median "
                      f"{fmt(statistics.median(sizes) if sizes else None)} p10 {fmt(q(sizes, 0.1))} "
                      f"min {fmt(min(sizes) if sizes else None)}")
    print()
    print("--- per event and side (whole life of the ladder in recorded frames; shares are of qLF)")
    print(f"{'event':26s} {'side':4s} {'LF':>4s} {'qLF':>4s} {'h first..last q':>17s} {'median':>7s} {'min':>6s} "
          f"{'max':>7s} {'>=10':>6s} {'>=50':>6s} {'>=200':>6s}")
    for s in SERIES:
        for e in sorted(e for (ss, e) in ev_frames if ss == s):
            nl = len(ev_frames[(s, e)])
            for side in ("yes", "no"):
                d = ev_q[side].get((s, e), {})
                vals = list(d.values())
                if not vals:
                    print(f"{e:26s} {side:4s} {nl:4d} {0:4d} {'-':>17s}")
                    continue
                close = ev_close[(s, e)]
                hs = [(close - t) / 3600.0 for t in d]
                c = [sum(1 for v in vals if v >= t) for t in THRESH]
                print(f"{e:26s} {side:4s} {nl:4d} {len(vals):4d} {max(hs):7.1f}..{min(hs):<7.1f}  "
                      f"{fmt(statistics.median(vals)):>7s} {fmt(min(vals)):>6s} {fmt(max(vals)):>7s} "
                      f"{pct(c[0], len(vals)):>6s} {pct(c[1], len(vals)):>6s} {pct(c[2], len(vals)):>6s}")
    print()
    print("--- placeholder check: the 5 most repeated qualifying sizes per series")
    for s in SERIES:
        cnt = collections.Counter(round(v, 2) for v in sizes_all[s])
        print(f"{s}: total {len(sizes_all[s])}; " + "; ".join(f"{v:,.2f} x{c}" for v, c in cnt.most_common(5)))
    print()
    print("--- context: 200 contracts at 97c = $194 at risk; the locked per-market loss cap is 0.5% of pod capital = $500 on a "
          "$100,000 desk (FUND.md s.5), about 515 contracts at 97c; the paper engine fills half of what is displayed, so about "
          "1,030 displayed would be needed to reach that cap.")
    return frames


# ----------------------------------------------------------------------------------------------------- Part B/C
def rung_rows(picked, band, side, max_spread=5.0):
    """Like cell.events_of but keeps rung rows: {(series, event): {"close", "ts", "rungs": [dict]}}."""
    lo, hi = band
    out = {}
    for (s, ev), rec in picked.items():
        rows = []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > max_spread + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if not lo - 1e-9 <= mid < hi - 1e-9:
                continue
            net, size, px = cell.score(r, side)
            fee = cell.fee_per_contract(px, r["mult"])
            lost = (side == "no" and r["pay"] == 1.0) or (side == "yes" and r["pay"] == 0.0)
            rows.append({"id": r["id"], "px": px, "fee": fee, "net": net, "size": size, "lost": lost, "pay": r["pay"]})
        if rows:
            out[(s, ev)] = {"close": rec["close"], "ts": rec["ts"], "rungs": rows}
    return out


def build_cells():
    results = cell.binary(panel.outcomes(DATA))
    hist = cell.collect(panel.history_frames(DATA), results, SERIES, dict(WINDOWS))
    rec = cell.collect(panel.frames(DATA), results, SERIES, dict(WINDOWS))
    cells = {}
    for s in SERIES:
        for side, band in CELLS:
            for wn in WINDOWS:
                hrows = {k: v for k, v in rung_rows(hist[wn], band, side).items() if k[0] == s}
                rrows = {k: v for k, v in rung_rows(rec[wn], band, side).items() if k[0] == s}
                merged = {k: dict(v, src="hist") for k, v in hrows.items()}
                for k, v in rrows.items():
                    if k not in merged:
                        merged[k] = dict(v, src="rec")
                cells[(s, side, wn)] = {"hist": hrows, "rec": rrows, "all": merged,
                                        "overlap": sorted(set(hrows) & set(rrows))}
    return cells


def cell_stats(rows):
    days = collections.defaultdict(list)
    for (s, ev), rec in rows.items():
        days[day(rec["close"])].append((s, ev, rec))
    lost_days, lost_events, lost_rungs, n_rungs = [], [], 0, 0
    pxf = []
    for d, lst in sorted(days.items()):
        dl = False
        for s, ev, rec in lst:
            el = [r for r in rec["rungs"] if r["lost"]]
            n_rungs += len(rec["rungs"])
            lost_rungs += len(el)
            pxf += [r["px"] + r["fee"] for r in rec["rungs"]]
            if el:
                dl = True
                lost_events.append((ev, d, [(r["id"], round(r["px"] * 100, 1), r["pay"]) for r in el], rec["ts"]))
        if dl:
            lost_days.append(d)
    return {"days": len(days), "events": len(rows), "rungs": n_rungs, "lost_days": lost_days,
            "lost_events": lost_events, "lost_rungs": lost_rungs, "pxf": statistics.fmean(pxf) if pxf else None}


def lstar_of(pxf):
    return None if pxf is None else 1.0 - pxf


def bound_line(k, n, lstar):
    ub = cp_upper(k, n)
    r3 = f", rule of three {3.0 / n * 100:.1f}%" if k == 0 else ""
    return (f"{k} lost of {n} days; CP 95% upper {ub * 100:.1f}%{r3}; break-even {lstar * 100:.2f}%; "
            f"{'ABOVE' if ub > lstar else 'below'} break-even")


def part_bc(cells):
    print()
    print("=" * 110)
    print("PART B: the 16 cells re-derived (candle history + recorded frames; same filters as scripts/cell.py)")
    print("=" * 110)
    print("Cross-check against cell.py: its 'events' per cell are the HIST column (candle closes) below.")
    print(f"{'series':10s} {'side':4s} {'h':8s} | {'hist ev':>7s} {'hist rungs':>10s} {'hist lost days':>14s} | {'rec ev':>6s} "
          f"{'rec rungs':>9s} {'rec lost':>8s} | {'both':>4s} | {'union days':>10s} {'lost':>4s} {'mean px+fee':>11s} {'L*':>6s}")
    stat_all = {}
    for key, c in cells.items():
        s, side, wn = key
        sh, sr, sa = cell_stats(c["hist"]), cell_stats(c["rec"]), cell_stats(c["all"])
        stat_all[key] = sa
        print(f"{s:10s} {side:4s} {wn:8s} | {sh['events']:7d} {sh['rungs']:10d} {len(sh['lost_days']):14d} | {sr['events']:6d} "
              f"{sr['rungs']:9d} {len(sr['lost_days']):8d} | {len(c['overlap']):4d} | {sa['days']:10d} "
              f"{len(sa['lost_days']):4d} {(sa['pxf'] or 0) * 100:11.2f} {(lstar_of(sa['pxf']) or 0) * 100:5.2f}%")
    print()
    print("--- every lost favourite rung (the favourite's side paid 0), all cells")
    any_loss = False
    for key, sa in stat_all.items():
        for ev, d, rungs, ts in sa["lost_events"]:
            any_loss = True
            print(f"{key[0]:10s} {key[1]:3s} {key[2]:8s} event {ev} closes {d}: lost rungs {rungs} "
                  f"(frame {time.strftime('%F %H:%MZ', time.gmtime(ts))}, source {cells[key]['all'][(key[0], ev)].get('src')})")
    if not any_loss:
        print("none")

    print()
    print("=" * 110)
    print("PART C: losses and bounds (unit = UTC close day; a day is lost when any qualifying rung of the pool lost)")
    print("=" * 110)

    def pooled(keys, label):
        days = {}
        lostd = set()
        pxf = []
        uniq = {}                  # (rung id, side) -> first-seen rung (windows overlap: one bet per rung)
        daynet = collections.defaultdict(list)
        events = set()
        nrungs = lost_rungs = 0
        printdays = set()
        lost_printdays = set()
        for k in keys:
            fam = "gas" if k[0].startswith("KXAAAGAS") else "diesel"
            for (s, ev), rec in cells[k]["all"].items():
                d = day(rec["close"])
                days.setdefault(d, set()).add(k)
                events.add((s, ev))
                printdays.add((fam, d))
                daynet[d].append(statistics.fmean(r["net"] for r in rec["rungs"]))
                for r in rec["rungs"]:
                    pxf.append(r["px"] + r["fee"])
                    uniq.setdefault((r["id"], k[1]), r)
                    nrungs += 1
                    if r["lost"]:
                        lostd.add(d)
                        lost_printdays.add((fam, d))
                        lost_rungs += 1
        n, k_ = len(days), len(lostd)
        pm = statistics.fmean(pxf) if pxf else None
        ls = lstar_of(pm)
        exp = sum(1 - r["px"] for r in uniq.values())
        ulost = sum(1 for r in uniq.values() if r["lost"])
        dn = [statistics.fmean(v) for _, v in sorted(daynet.items())]
        st = cell.stats(dn)
        print(f"[{label}] close days {n}, events {len(events)}, rung-observations {nrungs} ({len(uniq)} distinct rungs), lost "
              f"rungs {ulost} distinct, lost days {k_} {sorted(lostd)}; mean price+fee {(pm or 0) * 100:.2f}c")
        if n:
            print(f"    realised net by close day (event means, cell.py convention): mean {st['mean']:+.2f}c, t "
                  f"{'n/a' if st['t'] is None else round(st['t'], 2)}, losing days {st['lost']}, worst {st['worst']:+.1f}c; "
                  f"observed day loss rate {100.0 * k_ / n:.2f}% vs break-even {ls * 100:.2f}%")
            print(f"    {bound_line(k_, n, ls)}")
            print(f"    if every distinct rung were priced fair, expected lost rungs {exp:.1f} (sum of 1 - price); observed {ulost}")
            nn = n_needed(k_, ls, n)
            nn1 = n_needed(k_ + 1, ls, n)
            print(f"    clean close days needed for CP upper <= break-even: total {nn} if no further loss "
                  f"(additional {None if nn is None else nn - n}); if ONE more loss arrives, total {nn1} "
                  f"(additional {None if nn1 is None else nn1 - n})")
            pn = len(printdays)
            print(f"    same pool by PRINT-day (gas and diesel are different AAA prints; D and W of one print on one day are one): "
                  f"{len(lost_printdays)} lost of {pn}; CP 95% upper {cp_upper(len(lost_printdays), pn) * 100:.1f}%")
        return {"n": n, "k": k_, "ls": ls, "days": set(days), "lostd": lostd, "pxf": pm, "events": len(events)}

    out = {}
    print()
    print("--- per cell (union of candle and recorded observations)")
    for key in cells:
        out[key] = pooled([key], "/".join(key))
    print()
    print("--- per series (both sides, both windows)")
    for s in SERIES:
        out[s] = pooled([k for k in cells if k[0] == s], s)
    print()
    print("--- per side across the four series")
    for side in ("yes", "no"):
        out[side] = pooled([k for k in cells if k[1] == side], f"all series, {side}")
    print()
    print("--- groups")
    out["gas"] = pooled([k for k in cells if k[0].startswith("KXAAAGAS")], "gas D+W")
    out["diesel"] = pooled([k for k in cells if k[0].startswith("KXDIESEL")], "diesel D+W")
    out["dailies"] = pooled([k for k in cells if k[0].endswith("D")], "D series only (gas+diesel)")
    out["all"] = pooled(list(cells), "ALL 16 cells pooled")

    print()
    print("=" * 110)
    print("ACCRUAL: close days per calendar day in the sample")
    print("=" * 110)
    for name in ("all", "gas", "diesel", "KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"):
        ds = sorted(out[name]["days"])
        t0 = time.mktime(time.strptime(ds[0], "%Y-%m-%d"))
        t1 = time.mktime(time.strptime(ds[-1], "%Y-%m-%d"))
        span = (t1 - t0) / 86400.0 + 1
        recent = [d for d in ds if d >= "2026-11-26"]
        print(f"{name:10s} {len(ds):3d} close days between {ds[0]} and {ds[-1]} = {len(ds) / span:.2f} per calendar day "
              f"(span {span:.0f} d); last 30 d (>= 2026-11-26): {len(recent)} = {len(recent) / 30.0:.2f} per day; "
              f"since 12-19 (recorded): {len([d for d in ds if d >= '2026-12-19'])}")
    return out


def projection(out):
    print()
    print("=" * 110)
    print("EARLIEST DATE: when could the loss-rate bound clear break-even at the current accrual of close days?")
    print("=" * 110)
    today = time.mktime(time.strptime("2026-12-26", "%Y-%m-%d"))
    for name in ("all", "gas", "KXAAAGASD", "diesel", "KXDIESELD"):
        o = out[name]
        n, k, ls = o["n"], o["k"], o["ls"]
        ds = sorted(o["days"])
        rate30 = len([d for d in ds if d >= "2026-11-26"]) / 30.0
        span = (time.mktime(time.strptime(ds[-1], "%Y-%m-%d")) - time.mktime(time.strptime(ds[0], "%Y-%m-%d"))) / 86400.0 + 1
        rate_all = len(ds) / span
        for kk, lab in ((k, "no further loss"), (k + 1, "one further loss")):
            nn = n_needed(kk, ls, n)
            add = nn - n
            for rr, rl in ((rate30, "last-30-day rate"), (rate_all, "whole-sample rate")):
                d = add / rr
                dt = time.strftime("%Y-%m-%d", time.gmtime(today + d * 86400))
                print(f"{name:10s} k_now {k}, n_now {n}, L* {ls * 100:.2f}%: {lab}: need {nn} days total (+{add}); at {rr:.2f}/day "
                      f"({rl}) = {d:.0f} calendar days -> {dt}")
    print()
    print("--- per cell (cells with >= 20 close days), at the cell's own accrual = its close days / calendar span of those days")
    for key, o in out.items():
        if not isinstance(key, tuple) or o["n"] < 20:
            continue
        n, k, ls = o["n"], o["k"], o["ls"]
        ds = sorted(o["days"])
        span = (time.mktime(time.strptime(ds[-1], "%Y-%m-%d")) - time.mktime(time.strptime(ds[0], "%Y-%m-%d"))) / 86400.0 + 1
        rate = n / span
        for kk, lab in ((k, "no further loss"), (k + 1, "one further loss")):
            nn = n_needed(kk, ls, n)
            d = (nn - n) / rate
            dt = time.strftime("%Y-%m-%d", time.gmtime(today + d * 86400))
            print(f"{'/'.join(key):24s} k_now {k} n_now {n} L* {ls * 100:.2f}% rate {rate:.2f}/day: {lab}: total {nn} (+{nn - n}) "
                  f"= {d:.0f} calendar days -> {dt}")
    print()
    print("Code gate (scripts/calibration.py add_verdicts, roles/QUANT.md): a cell with no losing event is 'unproven', never "
          "'candidate'; 'candidate' needs mean > 0 AND t >= the Bonferroni threshold (3.95 on 652 tests) with a loss in the sample.")


def main():
    part_a()
    cells = build_cells()
    out = part_bc(cells)
    projection(out)


if __name__ == "__main__":
    main()
