#!/usr/bin/env python3
"""P5 path split of the pooled daily shoulder cell (HO-FUND-005), in sample only. 2027-01-02.

Pre-registered in research/notes/p5-shoulder-path-split-2027-01-02.md before the first run. Five looks, no more:
baseline, A Retraced, A Flat, B Touched, B Untouched. Read-only: engine.panel readers with their default (in-sample)
window, scripts/cell.py's own collect/score/stats, nothing is written (the output is this script's stdout).

    python3 research/notes/code/p5_shoulder_path_split_2027_01_02.py > research/notes/p5-shoulder-path-split-2027-01-02.out.txt
"""
import bisect
import pathlib
import random
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import cell                      # scripts/cell.py: collect, score, stats, halves, study  # noqa: E402
from _common import DATA         # noqa: E402
from engine import panel         # noqa: E402

SERIES = ["KXAAAGASD", "KXBRENTD", "KXCOPPERD", "KXDIESELD", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXTTFD", "KXWTI"]
BAND = (10.0, 25.0)
WINDOW = (0.5, 1.5)
MAX_SPREAD = 5.0
DAY = 86400.0
RETRACE_X = 1.5            # fixed in the pre-registration
MIN_EARLIER = 2
B_MIN_CANDLES = 6          # fixed in the pre-registration
BOOT_N = 2000
BOOT_SEED = 20270102
T_BAR = 3.12
MIN_DAYS = 20
# ladder series -> (perp ticker, contract size); None = no usable unit mapping (AAA retail prices)
PERP = {"KXWTI": ("KXWTIFUTURE", 0.01), "KXBRENTD": ("KXBRENTFUTURE", 0.01), "KXGOLDD": ("KXGOLDPERP", 0.001),
        "KXSILVERD": ("KXSILVERPERP", 0.1), "KXCOPPERD": ("KXCOPPERPERP", 1.0), "KXNATGASD": ("KXHHGASFUTURE", 0.1),
        "KXTTFD": ("KXTTFFUTURE", 0.01), "KXAAAGASD": None, "KXDIESELD": None}


def c2(x):
    return "n/a" if x is None else f"{x:+.2f}c"


def t2(x):
    return "n/a" if x is None else f"{x:.2f}"


def build_rungs(picked):
    """One record per in-band rung of each (series, event) at its observation frame: exactly the filters of
    cell.events_of (spread, YES mid band [lo, hi)), buying NO, net cents a contract."""
    lo, hi = BAND
    out = []
    for (s, ev), rec in sorted(picked.items(), key=lambda kv: (kv[1]["close"], kv[0][0], str(kv[0][1]))):
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > MAX_SPREAD + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if not lo - 1e-9 <= mid < hi - 1e-9:
                continue
            net, _, _ = cell.score(r, "no")
            out.append({"series": s, "event": ev, "close": rec["close"], "day": cell.day_of(rec["close"]),
                        "ts": rec["ts"], "id": r["id"], "net": net, "m0": (r["yb"] + r["ya"]) / 2.0})
    return out


def by_day_values(rungs):
    """{day: value}: the mean of the day's event nets, an event's net the mean of its rungs in `rungs`."""
    ev = {}
    for r in rungs:
        ev.setdefault((r["series"], r["event"], r["day"]), []).append(r["net"])
    days = {}
    for (_, _, d), nets in ev.items():
        days.setdefault(d, []).append(statistics.fmean(nets))
    return {d: statistics.fmean(v) for d, v in days.items()}, len(ev)


def row_stats(rungs):
    dv, n_events = by_day_values(rungs)
    vals = [dv[d] for d in sorted(dv)]
    st = cell.stats(vals)
    st["h1"], st["h2"] = cell.halves(vals)
    st["events"], st["rungs"], st["dv"] = n_events, len(rungs), dv
    k = len(vals) // 2
    st["n1"], st["n2"] = k, len(vals) - k
    return st


def bootstrap_diff(dv1, dv2):
    """Mean(class 1) - mean(class 2) per close day, bootstrap over close days (union of the two classes' days)."""
    days = sorted(set(dv1) | set(dv2))
    rng = random.Random(BOOT_SEED)
    diffs, skipped = [], 0
    for _ in range(BOOT_N):
        samp = [days[rng.randrange(len(days))] for _ in days]
        a = [dv1[d] for d in samp if d in dv1]
        b = [dv2[d] for d in samp if d in dv2]
        if not a or not b:
            skipped += 1
            continue
        diffs.append(statistics.fmean(a) - statistics.fmean(b))
    diffs.sort()
    n = len(diffs)
    point = (statistics.fmean(list(dv1.values())) - statistics.fmean(list(dv2.values()))) if dv1 and dv2 else None
    return {"point": point, "lo": diffs[int(0.025 * n)] if n else None, "hi": diffs[min(n - 1, int(0.975 * n))] if n else None,
            "n": n, "skipped": skipped, "days": len(days)}


def print_row(label, st):
    print(f"| {label} | {st['n']} | {st['events']} | {st['rungs']} | {c2(st['mean'])} | {t2(st['t'])} | {st['lost']} | "
          f"{c2(st['worst'])} | {c2(st['h1'])} ({st['n1']} d) | {c2(st['h2'])} ({st['n2']} d) |")


HEAD = ("| row | close days | events | rungs | mean / close day | t | losing days | worst day | first half | second half |\n"
        "|---|---|---|---|---|---|---|---|---|---|")


def lead_reading(st, diff, first):
    """The fixed bar: t >= 3.12 on >= 20 close days, positive mean, and the bootstrap interval of the difference
    (this row minus the other; sign flipped for the second row) excludes 0 in this row's favour."""
    if st["n"] < MIN_DAYS:
        return f"no: {st['n']} close days, {MIN_DAYS} needed"
    if st["t"] is None or st["t"] < T_BAR or st["mean"] <= 0:
        return f"no: t {t2(st['t'])} below the bar {T_BAR} (or mean not positive)"
    lo, hi = diff["lo"], diff["hi"]
    ok = (lo > 0) if first else (hi < 0)
    return "LEAD" if ok else "no: the difference between the two halves of the feature includes 0"


def main():
    results = cell.binary(panel.outcomes(DATA))
    hist = cell.collect(panel.history_frames(DATA), results, SERIES, {"main": WINDOW})
    picked = hist["main"]
    rungs = build_rungs(picked)
    ids = {r["id"] for r in rungs}

    print("# P5 path split of the pooled daily shoulder cell, in sample (window: markets closing on or after "
          f"{panel.holdout_before()} by the readers' default)")
    print(f"cell: NO, YES mid {BAND[0]:g}-{BAND[1]:g}c, {WINDOW[0]:g}-{WINDOW[1]:g} h before the settle, spread <= {MAX_SPREAD:g}c, "
          f"series {','.join(SERIES)}")
    print(f"observations: {len(picked)} (series, event) frames, {len(rungs)} in-band rungs, {len(ids)} distinct markets")
    print()

    # ---- 1. baseline: my own event builder against cell.study's pool
    base = row_stats(rungs)
    ref = cell.study(str(DATA), SERIES, BAND, "no", WINDOW, MAX_SPREAD, (1.0,), (), 798)["pool"]
    print("## Baseline (look 1)")
    print(HEAD)
    print_row("baseline (this script's builder)", base)
    print(f"cell.py pooled row (cell.study): {ref['n']} close days, {ref['events']} events, mean {c2(ref['mean'])}, "
          f"t {t2(ref['t'])}, {ref['lost']} losing, worst {c2(ref['worst'])}, halves {c2(ref['h1'])} / {c2(ref['h2'])}")
    match = (ref["n"] == base["n"] and ref["events"] == base["events"] and ref["lost"] == base["lost"]
             and abs(ref["mean"] - base["mean"]) < 1e-9 and abs(ref["t"] - base["t"]) < 1e-9
             and abs(ref["h1"] - base["h1"]) < 1e-9 and abs(ref["h2"] - base["h2"]) < 1e-9)
    print(f"baseline matches cell.py: {'YES' if match else 'NO'}")
    print(f"cell.py verdict line: {cell.verdict(ref)}")
    if not match:
        print(f"MISMATCH: mean {base['mean'] - ref['mean']:+.6f}c, t {base['t'] - ref['t']:+.6f}, days {base['n']} vs {ref['n']}; "
              "study stopped here as pre-registered")
        return
    print()

    # ---- one more pass over the in-sample hourly frames: YES mids of the needed markets, strikes
    midhist, strike = {}, {}
    for fr in panel.history_frames(DATA):
        ts = fr["ts"]
        for m in fr.get("markets") or []:
            mid_id = m.get("id")
            if mid_id not in ids:
                continue
            st = m.get("strike") or {}
            if mid_id not in strike and st.get("type") == "greater":
                strike[mid_id] = st.get("floor")
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            midhist.setdefault(mid_id, []).append((ts, (yb + ya) / 2.0))

    # ---- Feature A
    a_max = None
    n_lt2 = 0
    for r in rungs:
        ts = r["ts"]
        earlier = [(t, m) for t, m in midhist.get(r["id"], []) if ts - DAY <= t < ts]
        if earlier:
            lat = max(t for t, _ in earlier) - ts
            a_max = lat if a_max is None else max(a_max, lat)
        r["n_earlier"] = len(earlier)
        r["peak"] = max((m for _, m in earlier), default=None)
        r["A"] = len(earlier) >= MIN_EARLIER and r["peak"] >= RETRACE_X * r["m0"] - 1e-12
        if len(earlier) < MIN_EARLIER:
            n_lt2 += 1

    # ---- Feature B
    pc = panel.perp_candles(DATA)
    idx = {}
    for s, spec in PERP.items():
        if spec and spec[0] in pc:
            rows = pc[spec[0]]
            idx[s] = (spec[1], [x[0] for x in rows], rows)
    b_max = None
    reasons = {}
    for r in rungs:
        ts, s = r["ts"], r["series"]
        r["B"] = None
        why = None
        if PERP.get(s) is None:
            why = "no usable unit mapping (AAA retail)"
        elif s not in idx:
            why = "no perp candles held"
        elif strike.get(r["id"]) is None:
            why = "no strike on the record"
        else:
            cs, tss, rows = idx[s]
            lo_i = bisect.bisect_right(tss, ts - DAY)          # ts_end > ts - 24h
            hi_i = bisect.bisect_left(tss, ts)                 # ts_end < ts (strictly before the frame)
            win = rows[lo_i:hi_i]
            if tss[0] > ts - DAY:
                why = "perp history starts inside the 24 h window"
            elif len(win) < B_MIN_CANDLES:
                why = f"fewer than {B_MIN_CANDLES} candles in the window"
            else:
                last = max(x[0] for x in win) - ts
                b_max = last if b_max is None else max(b_max, last)
                high = max(x[2] for x in win if x[2] is not None)
                r["B"] = round(high / cs, 6) >= strike[r["id"]]
        if why:
            reasons[(s, why)] = reasons.get((s, why), 0) + 1

    print("## Leak check (every feature timestamp minus its observation's ts, seconds; must be <= 0)")
    print(f"A: max over all rungs of (latest earlier-frame ts - observation ts) = {a_max}")
    print(f"B: max over all classified rungs of (latest candle ts_end - observation ts) = {b_max}")
    assert a_max is None or a_max <= 0, "A uses a frame after the observation"
    assert b_max is None or b_max <= 0, "B uses a candle after the observation"
    print("leak check passed")
    print()

    # ---- descriptive counts (read against no bar)
    print("## Counts (descriptive)")
    ra = sum(1 for r in rungs if r["A"])
    print(f"A: {len(rungs)} rungs: Retraced {ra}, Flat {len(rungs) - ra} (of Flat, {n_lt2} have fewer than {MIN_EARLIER} earlier frames, "
          f"{len(rungs) - ra - n_lt2} have {MIN_EARLIER}+ and a peak under {RETRACE_X}x)")
    print("A by series (rungs: retraced / flat):")
    for s in SERIES:
        sr = [r for r in rungs if r["series"] == s]
        print(f"  {s}: {sum(1 for r in sr if r['A'])} / {sum(1 for r in sr if not r['A'])}")
    cls = [r for r in rungs if r["B"] is not None]
    print(f"B: {len(cls)} of {len(rungs)} rungs classified: Touched {sum(1 for r in cls if r['B'])}, "
          f"Untouched {sum(1 for r in cls if not r['B'])}")
    print("B by series (rungs: touched / untouched):")
    for s in SERIES:
        sr = [r for r in cls if r["series"] == s]
        print(f"  {s}: {sum(1 for r in sr if r['B'])} / {sum(1 for r in sr if not r['B'])}")
    print("B left out, by series and reason (rungs):")
    for (s, why), n in sorted(reasons.items()):
        print(f"  {s}: {why}: {n}")
    print()

    # ---- the four rows
    sA1 = row_stats([r for r in rungs if r["A"]])
    sA2 = row_stats([r for r in rungs if not r["A"]])
    dA = bootstrap_diff(sA1["dv"], sA2["dv"])
    sB1 = row_stats([r for r in cls if r["B"]])
    sB2 = row_stats([r for r in cls if not r["B"]])
    dB = bootstrap_diff(sB1["dv"], sB2["dv"])
    sBall = row_stats(cls)

    print("## Looks 2-5 (mean per close day, net cents a contract after the taker fee)")
    print(HEAD)
    print_row("baseline (all rungs)", base)
    print_row("A Retraced (peak mid >= 1.5x, 2+ earlier frames)", sA1)
    print_row("A Flat", sA2)
    print_row("B Touched (perp high reached K)", sB1)
    print_row("B Untouched", sB2)
    print()
    print("Denominator for B (descriptive, not a look, no bar): the cell restricted to the B-classified rungs")
    print(HEAD)
    print_row("B-classified rungs, both classes", sBall)
    print()

    print("## Bootstrap of the difference in means per close day "
          f"({BOOT_N} resamples of close days, seed {BOOT_SEED}, 95% percentile interval)")
    for name, d, a, b in (("A: Retraced - Flat", dA, sA1, sA2), ("B: Touched - Untouched", dB, sB1, sB2)):
        print(f"{name}: point {c2(d['point'])}, interval [{c2(d['lo'])}, {c2(d['hi'])}], {d['n']} resamples used "
              f"({d['skipped']} skipped for an empty class), {d['days']} close days in the union; "
              f"interval excludes 0: {'YES' if d['lo'] is not None and (d['lo'] > 0 or d['hi'] < 0) else 'NO'}")
    print()

    print("## Reading against the fixed bar (t >= 3.12 on >= 20 close days, positive mean, difference interval excludes 0 in favour)")
    verdicts = []
    for label, st, d, first in (("A Retraced", sA1, dA, True), ("A Flat", sA2, dA, False),
                                ("B Touched", sB1, dB, True), ("B Untouched", sB2, dB, False)):
        v = lead_reading(st, d, first)
        verdicts.append(v)
        print(f"{label}: {v}")
    print()
    if all(v != "LEAD" for v in verdicts):
        print("VERDICT: not told apart from the pooled cell (no half clears t 3.12 with a difference interval that excludes 0).")
    else:
        print("VERDICT: at least one half clears the bar: " + "; ".join(
            f"{n}" for n, v in zip(("A Retraced", "A Flat", "B Touched", "B Untouched"), verdicts) if v == "LEAD"))


if __name__ == "__main__":
    main()
