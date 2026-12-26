#!/usr/bin/env python3
"""P4-07 (AAA last-hour shoulder, NO on the first 10-25c 'above' rung) - does the edge depend on the price regime?

Read-only (data/ through engine.panel); writes nothing (stdout only; the .out.txt beside this file is a capture).
Run:  python3 -I research/notes/p4-shoulder-regime-2026-12-26.py > research/notes/p4-shoulder-regime-2026-12-26.out.txt

PRE-REGISTERED before any regime split was scored (the only things looked at first were the distribution of the
print changes, to choose the 'flat' rule, and the cell reproduction):
  cell    : KXAAAGASD + KXDIESELD, 'greater' rungs, YES mid 10 <= mid < 25c, spread <= 5c, buy NO at 1 - yb as taker,
            held to the result, fee = engine.fees.kalshi_fee on a 100 lot; ONE observation per rung at the NEWEST
            history frame whose time to the close is in [0.5, 1.5] h; nested rungs of an event = one bet (mean);
            events closing on one UTC day = one day (mean of the event means).  Same rules as scripts/cell.py,
            own code.  Hourly candle closes only (history frames), never mixed with recorded frames.
  regimes : computed from panel.prints of the SAME series as the event, using only prints whose settle time is
            strictly BEFORE the entry frame (asserted).  v1 = newest such print, v2 the one before, ... v6.
            (1) d1  = v1 - v2           -> up (> 0) / down (< 0) / flat (== 0 at the 4-decimal print)
            (2) sd5 = sample sd of the 5 changes v1-v2 ... v5-v6, split at the MEDIAN of sd5 over the scored
                events of that series (low: < median, high: >= median)
            (3) c5  = v1 - v6 (sum of the 5 changes)  -> up / down / flat as in (1)
            'flat' is fixed as an exact zero at the printed precision BEFORE looking at any P&L.
  no other cut.  One sensitivity (expanding median for cut 2, so the threshold also is knowable) is run and COUNTED.
"""
import math
import random
import statistics
import sys
import time
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

DATA = ROOT / "data"
SERIES = ("KXAAAGASD", "KXDIESELD")
BAND = (10.0, 25.0)
MAX_SPREAD = 5.0
WIN = (0.5, 1.5)
LOT = 100
FLAT_EPS = 5e-5                               # |change| below this = flat (exact zero at 4 decimals)
RNG_SEED = 20261226
N_PERM = 20000


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def fee_pc(px, mult):
    return kalshi_fee(px, LOT, mult) / LOT


# --------------------------------------------------------------------------------------------- the cell
def collect():
    results = {}
    for mid, v in panel.outcomes(DATA).items():
        if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0):
            results[mid] = float(v[0])
    pick = {}
    nframes = 0
    for fr in panel.history_frames(DATA):
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        nframes += 1
        ts = fr["ts"]
        per = defaultdict(list)
        for m in fr.get("markets") or []:
            if m.get("series") not in SERIES:
                continue
            close = m.get("close")
            if not close or close <= ts:
                continue
            if (m.get("strike") or {}).get("type") != "greater":
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            pay = results.get(m.get("id"))
            if pay is None:
                continue
            f = m.get("fee") or []
            mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
            per[(m["series"], m.get("event"), close)].append(
                {"id": m["id"], "yb": yb, "ya": ya, "pay": pay, "mult": mult})
        for (s, ev, close), rows in per.items():
            h = (close - ts) / 3600.0
            if WIN[0] <= h <= WIN[1]:
                cur = pick.get((s, ev))
                if cur is None or ts > cur["ts"]:
                    pick[(s, ev)] = {"ts": ts, "close": close, "h": h, "rows": rows}
    return pick, results, nframes


def events_of(pick):
    out = []
    for (s, ev), rec in pick.items():
        nets, mids, hits, ids = [], [], [], []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > MAX_SPREAD + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if not BAND[0] - 1e-9 <= mid < BAND[1] - 1e-9:
                continue
            px = 1.0 - r["yb"]
            nets.append(((1.0 - r["pay"]) - px - fee_pc(px, r["mult"])) * 100.0)
            mids.append(mid)
            hits.append(r["pay"])
            ids.append(r["id"])
        if nets:
            out.append({"series": s, "event": ev, "close": rec["close"], "ts": rec["ts"], "h": rec["h"],
                        "day": day_of(rec["close"]), "net": statistics.fmean(nets), "rungs": len(nets),
                        "hits": int(sum(hits)), "mid": statistics.fmean(mids), "ids": ids})
    return sorted(out, key=lambda e: (e["close"], e["series"]))


# --------------------------------------------------------------------------------------------- statistics
def by_day(events):
    d = defaultdict(list)
    for e in events:
        d[e["day"]].append(e["net"])
    return [(k, statistics.fmean(v)) for k, v in sorted(d.items())]


def stats(vals):
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "se": None, "t": None, "lost": 0, "worst": None}
    mean = statistics.fmean(vals)
    sd = statistics.stdev(vals) if n >= 2 else None
    se = sd / math.sqrt(n) if sd is not None else None
    t = mean / se if se else None
    return {"n": n, "mean": mean, "sd": sd, "se": se, "t": t, "lost": sum(1 for v in vals if v < 0),
            "worst": min(vals)}


def fmt(x, f="{:+.2f}"):
    return "n/a" if x is None else f.format(x)


def welch(a, b):
    sa, sb = stats(a), stats(b)
    if sa["n"] < 2 or sb["n"] < 2:
        return None, None
    se = math.sqrt(sa["se"] ** 2 + sb["se"] ** 2)
    return (sa["mean"] - sb["mean"]), ((sa["mean"] - sb["mean"]) / se if se else None)


def perm_p(a, b, rng):
    """Two-sided permutation p of the difference in means between two lists of day results."""
    if len(a) < 2 or len(b) < 2:
        return None
    obs = abs(statistics.fmean(a) - statistics.fmean(b))
    pool = list(a) + list(b)
    na = len(a)
    hit = 0
    for _ in range(N_PERM):
        rng.shuffle(pool)
        if abs(statistics.fmean(pool[:na]) - statistics.fmean(pool[na:])) >= obs - 1e-12:
            hit += 1
    return (hit + 1) / (N_PERM + 1)


def fisher_two_sided(l1, n1, l2, n2):
    """Two-sided Fisher exact p for loss counts l1 of n1 vs l2 of n2."""
    from math import comb
    tot_l, tot_n = l1 + l2, n1 + n2
    denom = comb(tot_n, tot_l)

    def pr(k):
        return comb(n1, k) * comb(n2, tot_l - k) / denom
    obs = pr(l1)
    lo, hi = max(0, tot_l - n2), min(n1, tot_l)
    return min(1.0, sum(pr(k) for k in range(lo, hi + 1) if pr(k) <= obs + 1e-12))


# --------------------------------------------------------------------------------------------- regimes
def label_sign(x):
    if abs(x) < FLAT_EPS:
        return "flat"
    return "up" if x > 0 else "down"


def attach_regimes(events):
    pr = panel.prints(DATA)
    per_series = {}
    for s in SERIES:
        per_series[s] = sorted(({"close": v["close"], "ts": v["ts"], "v": v["v"], "event": e}
                                for e, v in pr.items() if v.get("series") == s and v.get("v") is not None
                                and v.get("ts") is not None and v.get("close")), key=lambda r: r["close"])
    checks = {"nonconsec": 0, "newest_known_is_prev_event": 0, "n": 0, "min_lead_h": 1e9}
    for e in events:
        known = [r for r in per_series[e["series"]] if r["ts"] < e["ts"] and r["close"] < e["close"]]
        # no print of the event itself or of a later event can be in `known`: settle after its own close
        assert all(r["event"] != e["event"] for r in known)
        last6 = known[-6:]
        e["reg"] = None
        if known:
            checks["n"] += 1
            prev = [r for r in per_series[e["series"]] if r["close"] < e["close"]]
            if prev and prev[-1]["event"] == known[-1]["event"]:
                checks["newest_known_is_prev_event"] += 1
            checks["min_lead_h"] = min(checks["min_lead_h"], (e["ts"] - known[-1]["ts"]) / 3600.0)
        if len(known) >= 2:
            e["d1"] = known[-1]["v"] - known[-2]["v"]
            e["reg1"] = label_sign(e["d1"])
        else:
            e["d1"], e["reg1"] = None, None
        if len(last6) == 6:
            v = [r["v"] for r in last6]                     # oldest .. newest
            ch = [v[i + 1] - v[i] for i in range(5)]
            e["sd5"] = statistics.stdev(ch)
            e["c5"] = v[5] - v[0]
            e["reg3"] = label_sign(e["c5"])
            cl = [r["close"] for r in last6]
            if any(abs((cl[i + 1] - cl[i]) / 3600.0 - 24) > 1.5 for i in range(5)):
                checks["nonconsec"] += 1
        else:
            e["sd5"], e["c5"], e["reg3"] = None, None, None
    # cut 2: median split per series over the scored events that have a trailing sd
    meds = {}
    for s in SERIES:
        xs = [e["sd5"] for e in events if e["series"] == s and e["sd5"] is not None]
        meds[s] = statistics.median(xs) if xs else None
    for e in events:
        e["reg2"] = None if e["sd5"] is None else ("low" if e["sd5"] < meds[e["series"]] else "high")
    # sensitivity: expanding median (only earlier scored events of the same series), min 8 earlier events
    for s in SERIES:
        seen = []
        for e in [x for x in events if x["series"] == s]:
            if e["sd5"] is None:
                e["reg2x"] = None
                continue
            if len(seen) >= 8:
                e["reg2x"] = "low" if e["sd5"] < statistics.median(seen) else "high"
            else:
                e["reg2x"] = None
            seen.append(e["sd5"])
    return meds, checks


def cell_table(events, key, labels, title, lines, rng, contrast=None):
    sub = {}
    lines.append(f"\n### {title}")
    lines.append("| regime | close days | events | net c/day | sd of days | t | losing days | worst day | "
                 "MDE@t2 (own sd) | MDE@t2 (pooled-cell sd) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    base = stats([v for _, v in by_day([e for e in events if e[key] is not None])])
    for lab in labels:
        ev = [e for e in events if e[key] == lab]
        dv = [v for _, v in by_day(ev)]
        st = stats(dv)
        sub[lab] = dv
        mde_own = 2 * st["se"] if st["se"] else None
        mde_pool = 2 * base["sd"] / math.sqrt(st["n"]) if st["n"] else None
        lines.append(f"| {lab} | {st['n']} | {len(ev)} | {fmt(st['mean'])} | {fmt(st['sd'], '{:.2f}')} | "
                     f"{fmt(st['t'], '{:.2f}')} | {st['lost']} | {fmt(st['worst'], '{:+.1f}')} | "
                     f"{fmt(mde_own, '{:.1f}')} | {fmt(mde_pool, '{:.1f}')} |")
    lines.append(f"| all labelled | {base['n']} | {sum(1 for e in events if e[key] is not None)} | "
                 f"{fmt(base['mean'])} | {fmt(base['sd'], '{:.2f}')} | {fmt(base['t'], '{:.2f}')} | {base['lost']} | "
                 f"{fmt(base['worst'], '{:+.1f}')} | {fmt(2 * base['se'], '{:.1f}')} | {fmt(2 * base['se'], '{:.1f}')} |")
    if contrast:
        a, b = contrast
        d, tw = welch(sub[a], sub[b])
        p = perm_p(sub[a], sub[b], rng)
        la, na = sum(1 for v in sub[a] if v < 0), len(sub[a])
        lb, nb = sum(1 for v in sub[b] if v < 0), len(sub[b])
        fp = fisher_two_sided(la, na, lb, nb) if na and nb else None
        mdd = None
        if na >= 2 and nb >= 2:
            mdd = 2 * base["sd"] * math.sqrt(1.0 / na + 1.0 / nb)
        lines.append(f"Contrast {a} - {b}: diff {fmt(d)}c/day, Welch t {fmt(tw, '{:.2f}')}, permutation p "
                     f"{fmt(p, '{:.3f}')} ({N_PERM} shuffles of days), losing days {la}/{na} vs {lb}/{nb} "
                     f"(Fisher p {fmt(fp, '{:.3f}')}); smallest difference detectable at t 2 with the pooled-cell sd: "
                     f"{fmt(mdd, '{:.1f}')}c/day.")
    lines.append("Days that sit in more than one label of this cut (gas and diesel closed the same day in different "
                 "regimes): " + str(straddle(events, key)) + ".")
    return sub


def straddle(events, key):
    d = defaultdict(set)
    for e in events:
        if e[key] is not None:
            d[e["day"]].add(e[key])
    return sum(1 for v in d.values() if len(v) > 1)


# --------------------------------------------------------------------------------------------- main
def main():
    L = []
    P = L.append
    rng = random.Random(RNG_SEED)
    pick, results, nframes = collect()
    events = events_of(pick)
    days = by_day(events)
    dv = [v for _, v in days]
    st = stats(dv)
    P("# p4-shoulder-regime-2026-12-26: regime split of the P4-07 cell (own code, engine.panel, history frames only)")
    P(f"history frames read: {nframes}; results binary: {len(results)}; scored event windows: {len(pick)}")

    # ---------------------------------------------------------------- 1. reproduction
    P("\n## 1. Reproduction of the pooled cell (cell.py: KXAAAGASD,KXDIESELD  band 10-25  side no  h 0.5-1.5  spread<=5c)")
    P(f"events {len(events)} (gas {sum(1 for e in events if e['series']=='KXAAAGASD')}, "
      f"diesel {sum(1 for e in events if e['series']=='KXDIESELD')}); rungs {sum(e['rungs'] for e in events)}; "
      f"close days {st['n']}; net {st['mean']:+.2f}c/day; sd {st['sd']:.2f}; t {st['t']:.2f}; losing days {st['lost']}; "
      f"worst day {st['worst']:+.1f}c")
    k = len(dv) // 2
    P(f"halves (days in time order): {statistics.fmean(dv[:k]):+.2f}c / {statistics.fmean(dv[k:]):+.2f}c; "
      f"first close day {days[0][0]}, last {days[-1][0]}")
    P("cell.py reference (PASSTHROUGH-420): +8.45c, t 2.79, 3 losing of 55 close days, worst -86.8c, halves +10.15c / +6.80c")
    for s in SERIES:
        ev = [e for e in events if e["series"] == s]
        nets = [e["net"] for e in ev]
        ss = stats(nets)
        P(f"  {s}: events {ss['n']} rungs {sum(e['rungs'] for e in ev)} mean mid {statistics.fmean(e['mid'] for e in ev):.1f}c "
          f"YES hit {sum(e['hits'] for e in ev)}/{sum(e['rungs'] for e in ev)} net/event {ss['mean']:+.2f}c t {ss['t']:.2f} "
          f"losing {ss['lost']} worst {ss['worst']:+.1f}c")
    # cross-check of results against the history file
    hm = panel.history_markets(DATA)
    mism = 0
    nchk = 0
    for e in events:
        for i in e["ids"]:
            if i in hm:
                nchk += 1
                if hm[i].get("res") != results.get(i):
                    mism += 1
    P(f"cross-check: {nchk} band rungs found in panel.history_markets, results disagreeing with panel.outcomes: {mism}")
    P(f"entry frame: hours to close min {min(e['h'] for e in events):.2f} max {max(e['h'] for e in events):.2f} "
      f"(candle ending ~23:00 ET)")
    P("losing days: " + "; ".join(f"{d} {v:+.1f}c" for d, v in days if v < 0))
    P("losing events: " + "; ".join(f"{e['series']} {e['day']} {e['net']:+.1f}c (rungs {e['rungs']}, hit {e['hits']})"
                                    for e in events if e["net"] < 0))
    P(f"rungs with a YES hit (pooled cell): {sum(e['hits'] for e in events)} of {sum(e['rungs'] for e in events)} band rungs; "
      f"events with a hit: {sum(1 for e in events if e['hits'])} of {len(events)}")

    # ---------------------------------------------------------------- 2. months
    P("\n## 2. Pooled cell by close month (days of a month pooled; not a cut of the regime study)")
    P("| month | close days | events | rungs | rungs with YES hit | net c/day | t | losing days | worst day |")
    P("|---|---|---|---|---|---|---|---|---|")
    for mon in ("2026-08", "2026-09", "2026-10", "2026-11", "2026-12"):
        ev = [e for e in events if e["day"].startswith(mon)]
        sm = stats([v for _, v in by_day(ev)])
        P(f"| {mon} | {sm['n']} | {len(ev)} | {sum(e['rungs'] for e in ev)} | {sum(e['hits'] for e in ev)} | "
          f"{fmt(sm['mean'])} | {fmt(sm['t'], '{:.2f}')} | {sm['lost']} | {fmt(sm['worst'], '{:+.1f}')} |")
    ev = [e for e in events if e["day"] >= "2026-10-01"]
    sm = stats([v for _, v in by_day(ev)])
    P(f"Oct-Dec together: {sm['n']} days, {fmt(sm['mean'])}c/day, t {fmt(sm['t'], '{:.2f}')}, losing {sm['lost']} "
      f"(the blind check quoted +4.78c, t 0.97)")

    # ---------------------------------------------------------------- 3. regimes
    meds, chk = attach_regimes(events)
    P("\n## 3. Regime labels (all from panel.prints of the event's own series, settle time strictly before the entry frame)")
    P(f"label checks: events with >=1 knowable print {chk['n']}; newest knowable print IS the previous day's event for "
      f"{chk['newest_known_is_prev_event']}; smallest gap between that print's settle time and the entry frame "
      f"{chk['min_lead_h']:.1f} h (must be > 0); 6-print windows that are not 24h-consecutive: {chk['nonconsec']}")
    P("median of the trailing 5-day sd of print changes, per series (cut 2 threshold, over scored events with 6 prints): "
      + ", ".join(f"{s} {meds[s]:.4f}" for s in SERIES))
    for key, name in (("reg1", "cut 1"), ("reg2", "cut 2"), ("reg3", "cut 3")):
        lab = [e for e in events if e[key] is not None]
        P(f"{name}: events labelled {len(lab)} of {len(events)}, close days labelled {len(by_day(lab))} of {len(days)}")
    P("Pooled cell on the days the 6-print cuts can label (cuts 2 and 3 lose the first days of the sample): "
      + str(fmt(stats([v for _, v in by_day([e for e in events if e['reg2'] is not None])])['mean'])) + "c/day over "
      + str(len(by_day([e for e in events if e['reg2'] is not None]))) + " days")

    sub1 = cell_table(events, "reg1", ("up", "down", "flat"),
                      "Cut 1: sign of the previous settled daily print change (v1 - v2)", L, rng, contrast=("up", "down"))
    sub2 = cell_table(events, "reg2", ("low", "high"),
                      "Cut 2: trailing 5-day sd of print changes, split at the per-series median", L, rng,
                      contrast=("high", "low"))
    sub3 = cell_table(events, "reg3", ("up", "down", "flat"),
                      "Cut 3: sign of the 5-day cumulative print change (v1 - v6)", L, rng, contrast=("up", "down"))

    P("\n(The three cut tables were printed above; MDE columns: smallest true net c/day a cell's mean could show at t 2, "
      "= 2 x sd/sqrt(days). 'own sd' uses the cell's sample sd, which collapses to a few cents in a cell with no "
      "losing day; 'pooled-cell sd' uses the pooled cell's sd, which contains the losses, and is the honest one for a "
      "book whose risk is a rare -85c day. 80% power needs about 1.4x either figure.)")

    # ---------------------------------------------------------------- 4. sensitivity (counted as tried)
    P("\n## 4. Sensitivity: cut 2 with an expanding median (threshold knowable too; first 8 events of a series unlabelled)")
    cell_table(events, "reg2x", ("low", "high"), "Cut 2 (expanding median), COUNTED AS TRIED", L, rng,
               contrast=("high", "low"))

    # ---------------------------------------------------------------- 5. loss-day diagnosis
    P("\n## 5. The losing days against their labels (descriptive)")
    P("| day | series | net | rungs | hit | d1 (c) | reg1 | sd5 (c) | reg2 | c5 (c) | reg3 |")
    P("|---|---|---|---|---|---|---|---|---|---|---|")
    for e in events:
        if e["net"] < 0:
            P(f"| {e['day']} | {e['series']} | {e['net']:+.1f} | {e['rungs']} | {e['hits']} | "
              f"{fmt(None if e['d1'] is None else e['d1'] * 100, '{:+.2f}')} | {e['reg1']} | "
              f"{fmt(None if e['sd5'] is None else e['sd5'] * 100, '{:.2f}')} | {e['reg2']} | "
              f"{fmt(None if e['c5'] is None else e['c5'] * 100, '{:+.2f}')} | {e['reg3']} |")
    ups = sum(1 for e in events if e["reg1"] == "up")
    P(f"Share of scored events whose previous print change was up: {ups}/{sum(1 for e in events if e['reg1'])}")

    # ---------------------------------------------------------------- 6. power for the loss rate
    P("\n## 6. What the day counts can say about the LOSS rate (the book's real risk)")
    nloss, ndays = st["lost"], st["n"]
    P(f"pooled: {nloss} losing days of {ndays} = {nloss / ndays:.3f}; exact 95% interval (Clopper-Pearson) "
      f"{cp(nloss, ndays)}")
    for key, labs in (("reg1", ("up", "down")), ("reg2", ("low", "high")), ("reg3", ("up", "down"))):
        for lab in labs:
            dvs = [v for _, v in by_day([e for e in events if e[key] == lab])]
            nl = sum(1 for v in dvs if v < 0)
            P(f"  {key} {lab}: {nl} losing of {len(dvs)} days; 95% interval {cp(nl, len(dvs))}; "
              f"P(no losing day in {len(dvs)} days | pooled loss rate) = {(1 - nloss / ndays) ** len(dvs):.2f}")

    # ---------------------------------------------------------------- 6b. confounding with calendar time (counted)
    P("\n## 6b. Is a regime label just the calendar? Period x label (descriptive, COUNTED AS TRIED)")
    P("Aug-Sep = close days before 2026-10-01 (22 days, no YES hit), Oct-Dec = 2026-10-01 on.")
    P("| cut | label | period | close days | net c/day | losing days |")
    P("|---|---|---|---|---|---|")
    for key, labs in (("reg1", ("up", "down")), ("reg2", ("low", "high")), ("reg3", ("up", "down"))):
        for lab in labs:
            for per, f in (("Aug-Sep", lambda e: e["day"] < "2026-10-01"), ("Oct-Dec", lambda e: e["day"] >= "2026-10-01")):
                dvs = [v for _, v in by_day([e for e in events if e[key] == lab and f(e)])]
                sx = stats(dvs)
                P(f"| {key} | {lab} | {per} | {sx['n']} | {fmt(sx['mean'])} | {sx['lost']} |")
    for per, f in (("Aug-Sep", lambda e: e["day"] < "2026-10-01"), ("Oct-Dec", lambda e: e["day"] >= "2026-10-01")):
        a = [v for _, v in by_day([e for e in events if f(e)])]
        sa = stats(a)
        P(f"period {per}: {sa['n']} days, {fmt(sa['mean'])}c/day, t {fmt(sa['t'], '{:.2f}')}, losing {sa['lost']}")
    a = [v for _, v in by_day([e for e in events if e["day"] < "2026-10-01"])]
    b = [v for _, v in by_day([e for e in events if e["day"] >= "2026-10-01"])]
    d, tw = welch(a, b)
    P(f"Aug-Sep minus Oct-Dec: {fmt(d)}c/day, Welch t {fmt(tw, '{:.2f}')}, permutation p {fmt(perm_p(a, b, rng), '{:.3f}')}")

    # ---------------------------------------------------------------- 6c. retire rule
    P("\n## 6c. The retire rule against the measured loss frequency")
    seq = [e["net"] < 0 for e in events]                       # events in close order
    idx = [i for i, x in enumerate(seq) if x]
    P(f"events in time order: {len(seq)}; losing events at positions {[i + 1 for i in idx]} "
      f"(gaps {[idx[i + 1] - idx[i] for i in range(len(idx) - 1)]} events)")
    for (k, w) in ((2, 10), (3, 10)):
        hit = [i for i in range(len(seq)) if sum(seq[max(0, i - w + 1):i + 1]) >= k]
        P(f"rule {k} losses in any {w} consecutive settled events: fires on the real sequence at event "
          f"{hit[0] + 1 if hit else 'never'}")
    hit2 = [i for i in range(len(seq)) if sum(seq[max(0, i - 9):i + 1]) >= 2]
    if hit2:
        cum = sum(e["net"] for e in events[:hit2[0] + 1])
        P(f"at that event ({events[hit2[0]]['day']}) the book had made {cum:+.0f}c per contract summed over "
          f"{hit2[0] + 1} events ({cum / (hit2[0] + 1):+.1f}c per event); the {len(events) - hit2[0] - 1} later events "
          f"made {sum(e['net'] for e in events[hit2[0] + 1:]):+.0f}c with {sum(seq[hit2[0] + 1:])} losses")
    wins = [e["net"] for e in events if e["net"] >= 0]
    loss = [e["net"] for e in events if e["net"] < 0]
    W, Lq = statistics.fmean(wins), -statistics.fmean(loss)
    P(f"mean win {W:+.2f}c ({len(wins)} events), mean loss {-Lq:+.2f}c ({len(loss)} events); break-even loss rate "
      f"W/(W+L) = {W / (W + Lq):.3f}; measured {len(loss)}/{len(events)} = {len(loss) / len(events):.3f} "
      f"(day basis {st['lost']}/{st['n']} = {st['lost'] / st['n']:.3f})")
    dol = []
    for e in events:
        for r in pick[(e["series"], e["event"])]["rows"]:
            if r["id"] in e["ids"]:
                px = 1.0 - r["yb"]
                q = int(100.0 / (px + fee_pc(px, r["mult"])))
                dol.append((e["net"] * q / 100.0 / e["rungs"], q))
                break
    P(f"at the $100 event cap (qty = floor(100 / (NO ask + fee)), first band rung of each event): mean qty "
      f"{statistics.fmean(q for _, q in dol):.0f}; average win ${statistics.fmean(d for d, _ in dol if d >= 0):+.1f}, "
      f"average loss ${statistics.fmean(d for d, _ in dol if d < 0):+.1f}; two average losses plus eight average wins "
      f"= ${2 * statistics.fmean(d for d, _ in dol if d < 0) + 8 * statistics.fmean(d for d, _ in dol if d >= 0):+.0f}")
    P(f"events per calendar day in the sample: {len(events) / ((events[-1]['close'] - events[0]['close']) / 86400.0):.2f} "
      f"-> 10 settled events take about {10 / (len(events) / ((events[-1]['close'] - events[0]['close']) / 86400.0)):.0f} calendar days")
    sim = random.Random(RNG_SEED + 1)
    P("Monte Carlo, i.i.d. event losses with probability p, 100000 paths: share of paths retired by event N")
    P("| p (loss per event) | rule | N=10 | N=20 | N=40 | N=66 |")
    P("|---|---|---|---|---|---|")
    for p in (0.045, 0.08, 0.15, 0.20):
        for (k, w) in ((2, 10), (3, 10), (3, 20)):
            first = []
            for _ in range(100000):
                recent, f = [], None
                for n in range(1, 67):
                    recent.append(sim.random() < p)
                    if len(recent) > w:
                        recent.pop(0)
                    if sum(recent) >= k:
                        f = n
                        break
                first.append(f)
            row = [sum(1 for f in first if f is not None and f <= N) / len(first) for N in (10, 20, 40, 66)]
            P(f"| {p:.3f} | {k} in {w} | " + " | ".join(f"{x:.2f}" for x in row) + " |")

    # ---------------------------------------------------------------- 7. tried
    P("\n## 7. Tried in this note")
    P("3 pre-registered cuts (7 sub-cells: cut 1 up/down/flat, cut 2 low/high, cut 3 up/down/flat) + 3 contrasts; "
      "1 month table (5 months + Oct-Dec); 1 sensitivity (cut 2 expanding median); 1 period x label cross-tab "
      "(Aug-Sep vs Oct-Dec, 6 cells); the retire-rule simulation is a policy calculation, not a cell. Count of looks = 3 cuts + 1 "
      "sensitivity + 1 month split + 1 cross-tab = 6 on top of the pooled cell, which is itself one of at least ~170 cells (about "
      "500 counting PASSTHROUGH-416) tried on these ladders before, per research/notes/p4-aaa-shoulder-mechanism-2026-12-26.md.")
    print("\n".join(L))


def cp(k, n):
    """Clopper-Pearson 95% interval for k of n, as text (bisection on the binomial tail)."""
    if n == 0:
        return "n/a"

    def tail_lo(p):          # P(X >= k | p)
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))

    def tail_hi(p):          # P(X <= k | p)
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))
    lo = 0.0
    if k > 0:
        a, b = 0.0, 1.0
        for _ in range(60):
            mid = (a + b) / 2
            if tail_lo(mid) < 0.025:
                a = mid
            else:
                b = mid
        lo = (a + b) / 2
    hi = 1.0
    if k < n:
        a, b = 0.0, 1.0
        for _ in range(60):
            mid = (a + b) / 2
            if tail_hi(mid) > 0.025:
                a = mid
            else:
                b = mid
        hi = (a + b) / 2
    return f"[{lo:.3f}, {hi:.3f}]"


if __name__ == "__main__":
    main()
