#!/usr/bin/env python3
"""P6 flow markout on the metal ladders: implements research/notes/p6-flow-markout-prereg-2026-12-30.txt as written.
Paper only, read-only: the ledger is read ONLY through `from engine import panel`; no Kalshi tool, no perp account call.

Reproduce:  python3 research/notes/code/p6_flow_markout.py > research/notes/code/p6_flow_markout.out.txt

What is fixed by the pre-registration and implemented here (nothing was tuned after a number was seen):
  * rows: every market row carrying `pv` = [ts, vol, yb, ya, ybs, yas, last] (the tick BEFORE) in
    panel.frames(DATA, fine=True, steps=True) from 2026-12-29 19:00Z to the newest frame; universe = KXGOLDD, KXGOLDW,
    KXGOLDMON, KXGOLDDIRY, KXSILVERD, KXSILVERW, KXSILVERMON, KXSILVERDIRY.
  * unit = one such row with contracts = vol - pv[1] >= 1, last in [0.05, 0.95], pre-trade spread (pv ya - pv yb) <= 0.05.
    Aggressor s = +1 if last >= pv ya, -1 if last <= pv yb, else EXCLUDED.
  * mid0 = pv mid; mid1 = the row's own mid; mid2 = mid of the NEXT recorded row (any frame, not a pv pseudo-book) of the same
    market with ts >= row ts + 300 s, none within 3 h -> unit dropped.
  * impact = s*(mid1-mid0) [c]; markout = s*(mid2-mid1) [c] (negative = reversion, a fade pays).
  * wall (taker both legs) = half-spread(mid1 row) + half-spread(mid2 row) + fee(mid1) + fee(mid2), fee = 100*0.07*M*p*(1-p)
    cents a contract at p = mid1 / mid2 (M = the market's fee multiplier, 1.0 in every row of this study).
  * a fade is positive only if mean(-markout) > mean(wall) AND median(-markout) > median(wall) over units.
  * cluster = (event, UTC close day); t on cluster means (unweighted mean of the cluster means, sample sd, C-1 df).
  * splits: series, metal, aggressor side, impact tercile (equal-count ranks, ties by time), first/second half of the window.
  * placebos: shuffled s (random.Random(1), applied to the primary set's units), KXWTI, KXBRENTD (same rules).
  * PRIMARY SET = all units of the 8 series with impact >= 1.0 c. Variants run (3, the first three listed in the pre-reg):
    V1 impact >= 0.5 c; V2 mid2 horizon 600 s; V3 hold-to-settlement fade instead of mid2.
PERP: the previous frame's `ref` is used at the row's frame and at the mid2 row's frame, only to apply the pre-registered
  `stale_ref == 1` drop (perp row of the market's underlying; a missing previous frame or perp row is also dropped). The
  perp-implied-move adjustment needs the ladder's own normal fit "at that frame"; a step frame carries only the rungs that
  traded, so it is NOT available for the unit set and the pre-registered fallback applies: RAW markout only, for every unit.
  A diagnostic of the perp move over the interval is printed but is not an adjustment and not used in any verdict.
"""
from __future__ import annotations

import bisect
import collections
import datetime
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
UTC = datetime.timezone.utc
T0 = datetime.datetime(2026, 12, 29, 19, 0, tzinfo=UTC).timestamp()
UNIVERSE = ("KXGOLDD", "KXGOLDW", "KXGOLDMON", "KXGOLDDIRY", "KXSILVERD", "KXSILVERW", "KXSILVERMON", "KXSILVERDIRY")
PLACEBO = ("KXWTI", "KXBRENTD")
ALL = UNIVERSE + PLACEBO
H_MAIN, H_ALT, MAXWAIT = 300.0, 600.0, 3 * 3600.0
EPS = 1e-6
TAKER = 0.07
TS_CACHE = {}
ALLPV = [0]            # rows with pv in the window, every market of every series


def c(x):
    return None if x is None else round(x * 100.0, 6)


def iso(t):
    return datetime.datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M:%SZ")


def day(t):
    return datetime.datetime.fromtimestamp(t, UTC).date().isoformat()


def two(yb, ya):
    return yb is not None and ya is not None and ya > yb


# ------------------------------------------------------------------ load
def load():
    frames_perp = []                      # per frame index: {und: (ref, stale)}
    frame_ts = []
    obs = collections.defaultdict(list)   # market id -> [(ts, frame_idx, yb, ya, has_pv)]
    rows = []                             # window rows with pv in ALL series
    last = None
    for fr in panel.frames(DATA, start=T0 - 3600.0, fine=True, steps=True):
        fi = len(frame_ts)
        t = fr["ts"]
        frame_ts.append(t)
        last = t
        frames_perp.append({p.get("und"): (p.get("ref"), p.get("stale_ref") == 1) for p in (fr.get("perps") or {}).values()})
        byev = collections.defaultdict(int)
        if t >= T0:
            ALLPV[0] += sum(1 for m in fr.get("markets", []) if m.get("pv"))
        ms = [m for m in fr.get("markets", []) if m.get("series") in ALL]
        for m in ms:
            if two(m.get("yb"), m.get("ya")):
                byev[m["event"]] += 1
        for m in ms:
            obs[m["id"]].append((t, fi, m.get("yb"), m.get("ya"), bool(m.get("pv"))))
            if m.get("pv") and t >= T0:
                rows.append(dict(t=t, fi=fi, m=m, nrung=byev[m["event"]]))
    return frame_ts, frames_perp, obs, rows, last


def stale_report(frame_ts, frames_perp):
    d = collections.defaultdict(list)
    for t, fp in zip(frame_ts, frames_perp):
        if t < T0:
            continue
        for und, (ref, stale) in fp.items():
            if stale:
                d[und].append(t)
    for und, ts in sorted(d.items(), key=lambda x: str(x[0])):
        print("  perp %s: stale_ref == 1 in %d frames, %s .. %s" % (und, len(ts), iso(ts[0]), iso(ts[-1])))
    if not d:
        print("  no perp row had stale_ref == 1")


# ------------------------------------------------------------------ pipeline
STEPS = ["rows with pv (all series)", "in the universe", "contracts >= 1", "price band 0.05..0.95", "spread band <= 0.05 (pre-book 2-sided)",
         "aggressor excluded (inside spread)", "no mid2 / mid1", "stale or missing ref", "impact < threshold"]


def fee_c(p, mult):
    return 100.0 * TAKER * mult * p * (1.0 - p)


def build(rows, obs, frames_perp, series, horizon, thr, hold, outcomes, tag):
    """Sequential waterfall. Returns (units, waterfall counts, sub-reason counts)."""
    remain = collections.OrderedDict((s, 0) for s in STEPS)
    sub = collections.Counter()
    units = []
    remain[STEPS[0]] = ALLPV[0]
    for r in rows:
        m, t, fi = r["m"], r["t"], r["fi"]
        pv = m["pv"]
        if m["series"] not in series:
            continue
        remain[STEPS[1]] += 1
        dv = (m.get("vol") or 0.0) - (pv[1] or 0.0)
        if dv < 1.0 - EPS:
            continue
        remain[STEPS[2]] += 1
        last = c(m.get("last"))
        if last is None or last < 5.0 - EPS or last > 95.0 + EPS:
            continue
        remain[STEPS[3]] += 1
        pyb, pya = c(pv[2]), c(pv[3])
        if not two(pv[2], pv[3]):
            sub["spread band: pre-book one-sided/missing"] += 1
            continue
        if pya - pyb > 5.0 + EPS:
            sub["spread band: pre-spread > 5c"] += 1
            continue
        remain[STEPS[4]] += 1
        if last >= pya - EPS:
            s = 1
        elif last <= pyb + EPS:
            s = -1
        else:
            continue
        remain[STEPS[5]] += 1
        # mid1 = the row's own book, mid2 = next recorded row >= horizon later (not for hold-to-settlement)
        yb1, ya1 = c(m.get("yb")), c(m.get("ya"))
        if not two(m.get("yb"), m.get("ya")):
            sub["mid1: row's own book one-sided"] += 1
            continue
        mid1 = (yb1 + ya1) / 2.0
        mult = (m.get("fee") or ["k", 1.0])[1] if len(m.get("fee") or []) > 1 else 1.0
        mult = 1.0 if mult is None else mult
        t2 = fi2 = None
        if hold:
            oc = outcomes.get(m["id"])
            if oc is None or oc[0] not in (0, 0.0, 1, 1.0):
                sub["no outcome yet (not settled)"] += 1
                continue
            mid2 = 100.0 * oc[0]
            sp2 = 0.0
            fee2 = 0.0
            row2_pv = None
        else:
            lst = obs[m["id"]]
            ts_list = TS_CACHE.get(m["id"])
            if ts_list is None or len(ts_list) != len(lst):
                ts_list = TS_CACHE[m["id"]] = [x[0] for x in lst]
            j = bisect.bisect_left(ts_list, t + horizon)
            if j >= len(lst) or lst[j][0] - t > MAXWAIT:
                sub["mid2: no later row within 3 h"] += 1
                continue
            t2, fi2, yb2, ya2, row2_pv = lst[j]
            if not two(yb2, ya2):
                sub["mid2: later row one-sided"] += 1
                continue
            yb2, ya2 = c(yb2), c(ya2)
            mid2 = (yb2 + ya2) / 2.0
            sp2 = (ya2 - yb2) / 2.0
            fee2 = fee_c(mid2 / 100.0, mult)
        remain[STEPS[6]] += 1
        # perp ref of the PREVIOUS frame at the row's frame (and at the mid2 frame): only the stale_ref drop is used
        und = m.get("und")
        bad = None
        for idx in ([fi] if hold else [fi, fi2]):
            if idx - 1 < 0:
                bad = "no previous frame"
                break
            pr = frames_perp[idx - 1].get(und)
            if pr is None or pr[0] is None:
                bad = "previous frame has no perp ref for " + str(und)
                break
            if pr[1]:
                bad = "previous-frame perp row stale_ref == 1"
                break
        if bad:
            sub["ref: " + bad] += 1
            continue
        remain[STEPS[7]] += 1
        mid0 = (pyb + pya) / 2.0
        imp = s * (mid1 - mid0)
        if imp < thr - EPS:
            continue
        remain[STEPS[8]] += 1
        ref1 = frames_perp[fi - 1][und][0]
        ref2 = None if hold else frames_perp[fi2 - 1][und][0]
        u = dict(t=t, mid=m["id"], event=m["event"], series=m["series"], s=s, mid0=mid0, mid1=mid1, mid2=mid2, imp=imp,
                 mo=s * (mid2 - mid1), wall=(ya1 - yb1) / 2.0 + sp2 + fee_c(mid1 / 100.0, mult) + fee2, dv=dv,
                 clu=(m["event"], day(m["close"])), cday=day(m["close"]), rday=day(t), delay=None if hold else t2 - t,
                 pvage=t - pv[0], nrung=r["nrung"], row2_pv=row2_pv, ref_move_bp=None if (ref2 is None or not ref1) else
                 s * (ref2 - ref1) / ref1 * 1e4, mult=mult)
        units.append(u)
    # "impact < threshold" is the last drop: remain holds survivors; convert to survivors list as-is
    return units, remain, sub


def print_waterfall(title, remain, sub):
    print("  %-46s %8s %8s" % (title, "kept", "dropped"))
    prev = None
    for k, v in remain.items():
        if prev is None:
            print("  %-46s %8d %8s" % ("0 " + k, v, ""))
        else:
            print("  %-46s %8d %8d" % ("  -> after: " + k, v, prev - v))
        prev = v
    if sub:
        print("  sub-reasons (inside the steps above; rows outside the set are 'not in set'):")
        for k, v in sorted(sub.items()):
            if k != "not in set":
                print("    %-58s %d" % (k, v))


# ------------------------------------------------------------------ statistics
def quant(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(p * (len(xs) - 1)))))] if xs else float("nan")


def tcl(vals_by_cluster):
    cm = [sum(v) / len(v) for v in vals_by_cluster.values()]
    C = len(cm)
    if C < 2:
        return float("nan"), C
    sd = statistics.stdev(cm)
    m = sum(cm) / C
    return (m / (sd / math.sqrt(C)) if sd > 0 else float("nan")), C


def f2(x):
    return "%+.2f" % x if x == x else "  n/a"


def stats(us, label, signed=None):
    """One line. `signed` overrides the aggressor sign per unit (shuffled placebo) -> recomputes impact/markout."""
    if not us:
        return dict(n=0, line="%-34s units 0" % label)
    if signed is not None:
        imp = [sg * (u["mid1"] - u["mid0"]) for u, sg in zip(us, signed)]
        mo = [sg * (u["mid2"] - u["mid1"]) for u, sg in zip(us, signed)]
    else:
        imp = [u["imp"] for u in us]
        mo = [u["mo"] for u in us]
    wall = [u["wall"] for u in us]
    net = [-m - w for m, w in zip(mo, wall)]
    cl_net, cl_mo = collections.defaultdict(list), collections.defaultdict(list)
    for u, n_, m_ in zip(us, net, mo):
        cl_net[u["clu"]].append(n_)
        cl_mo[u["clu"]].append(m_)
    t_net, C = tcl(cl_net)
    t_mo, _ = tcl(cl_mo)
    days = len({u["rday"] for u in us})
    mean = lambda x: sum(x) / len(x)
    pos = mean([-m for m in mo]) > mean(wall) and statistics.median([-m for m in mo]) > statistics.median(wall)
    d = dict(n=len(us), C=C, days=days, imp_mean=mean(imp), imp_med=statistics.median(imp), mo_mean=mean(mo), mo_med=statistics.median(mo),
             wall_mean=mean(wall), wall_med=statistics.median(wall), net_mean=mean(net), net_med=statistics.median(net),
             t_net=t_net, t_mo=t_mo, pos=pos, fade_mean=mean([-m for m in mo]), fade_med=statistics.median([-m for m in mo]),
             pos_mean=mean([-m for m in mo]) > mean(wall))
    d["line"] = ("%-34s units %4d clus %2d days %d | impact mean %s med %s | markout mean %s med %s | wall mean %.2f med %.2f | "
                 "net(-mo-wall) mean %s med %s | t_net %s t_mo %s | fade>wall mean&median: %s") % (
        label, d["n"], C, days, f2(d["imp_mean"]), f2(d["imp_med"]), f2(d["mo_mean"]), f2(d["mo_med"]), d["wall_mean"], d["wall_med"],
        f2(d["net_mean"]), f2(d["net_med"]), f2(t_net), f2(t_mo), "YES" if pos else "no")
    return d


def verdict(d, placebos_show):
    """The pre-registration's rules, in its order. Returns (verdict line, informational line)."""
    if d["n"] == 0:
        return "VERDICT: NO UNITS", ""
    info = ("rule 2/3 status on the primary set: mean(-markout) %.2f vs mean wall %.2f -> %s; median(-markout) %.2f vs median wall %.2f; "
            "placebos that also show it: %s") % (
        d["fade_mean"], d["wall_mean"], "KILLED (no fade after the fee)" if d["fade_mean"] <= d["wall_mean"] else "mean above wall",
        d["fade_med"], d["wall_med"], ", ".join(placebos_show) if placebos_show else "none")
    if d["C"] < 20:
        return "VERDICT: LEAD ONLY, NOT EVIDENCE (clusters %d < 20; no bot, no seat; sign: %s)" % (
            d["C"], "fade above the wall" if d["pos"] else "no fade above the wall"), info
    if d["fade_mean"] <= d["wall_mean"]:
        return "VERDICT: KILLED (mean(-markout) %.2f <= wall %.2f: no fade after the fee)" % (d["fade_mean"], d["wall_mean"]), info
    if placebos_show:
        return "VERDICT: ARTEFACT (placebo also shows it: %s)" % ", ".join(placebos_show), info
    return "VERDICT: LEAD, re-run after 5 days with clusters >= 20 on plain and 1-tick-lagged perp; no seat before that", info


# ------------------------------------------------------------------ report
def main():
    frame_ts, frames_perp, obs, rows, last = load()
    outcomes = panel.outcomes(DATA)
    mid_window = T0 + (last - T0) / 2.0
    print("P6 FLOW MARKOUT (pre-registration p6-flow-markout-prereg-2026-12-30.txt)  paper only, read-only, raw markout (see PERP below)")
    print("window: %s .. newest frame %s  (%.2f h = %.2f days)  frames read %d  rows with pv in the window (every market) %d, in the 8+2 series studied %d" % (
        iso(T0), iso(last), (last - T0) / 3600.0, (last - T0) / 86400.0, len(frame_ts), ALLPV[0], len(rows)))
    print("pairing: a perp ref is the PREVIOUS frame's, never the frame's own; used here only for the stale_ref == 1 drop.")
    print("looks: primary set + 3 variants (V1 impact>=0.5c, V2 horizon 600 s, V3 hold-to-settlement) + 3 placebos; the 2.0c variant of the")
    print("       pre-registration was NOT run (it would be a 4th variant; at most 3 were allowed; the three run are the first three listed).")

    # ---- primary
    print("\n=== 1. PRIMARY SET: 8 series, mid2 >= 300 s, impact >= 1.0 c ===")
    prim, rem, sub = build(rows, obs, frames_perp, UNIVERSE, H_MAIN, 1.0, False, outcomes, "primary")
    print_waterfall("counts at every drop step", rem, sub)
    # the pre-registration orders 'impact<1c' last; also print the set before that step for the splits' context
    pre_imp, rem0, sub0 = build(rows, obs, frames_perp, UNIVERSE, H_MAIN, -1e9, False, outcomes, "pre-impact")
    print("  units after stale ref and before the impact rule: %d ; impact distribution (cents) of those: %s" % (
        len(pre_imp), dict(sorted(collections.Counter(round(u["imp"], 1) for u in pre_imp).items()))))
    print("\n  PRIMARY TABLE")
    P = stats(prim, "PRIMARY (8 series, imp>=1.0c)")
    print("  " + P["line"])
    if prim:
        print("  mean impact %.3f c, median %.3f ; mean markout %.3f c, median %.3f (raw) ; wall mean %.3f median %.3f ; mean(-markout) - wall = %.3f (median %.3f)" % (
            P["imp_mean"], P["imp_med"], P["mo_mean"], P["mo_med"], P["wall_mean"], P["wall_med"], P["net_mean"], P["fade_med"] - P["wall_med"]))
        cl = collections.Counter(u["clu"] for u in prim)
        print("  clusters (event, UTC close day) and units: %s" % sorted(cl.items()))
        print("  row days (UTC): %s ; close days: %s" % (sorted(collections.Counter(u["rday"] for u in prim).items()),
                                                          sorted(collections.Counter(u["cday"] for u in prim).items())))
        print("  contracts per unit: median %.1f, p90 %.1f, max %.1f ; total %.0f" % (
            statistics.median(u["dv"] for u in prim), quant([u["dv"] for u in prim], .9), max(u["dv"] for u in prim), sum(u["dv"] for u in prim)))

    # ---- placebos (needed by the verdict)
    print("\n=== 2. PLACEBOS (same statistics) ===")
    rng = random.Random(1)
    sg = [u["s"] for u in prim]
    rng.shuffle(sg)
    PS = stats(prim, "SHUFFLED SIGN (seed 1, primary units)", signed=sg)
    print("  " + PS["line"])
    plc = {}
    for ser in PLACEBO:
        us, remp, subp = build(rows, obs, frames_perp, (ser,), H_MAIN, 1.0, False, outcomes, ser)
        print_waterfall("%s waterfall" % ser, remp, subp)
        plc[ser] = stats(us, "PLACEBO " + ser)
        print("  " + plc[ser]["line"])
    shows = []
    if PS["n"] and PS["pos_mean"]:
        shows.append("shuffled sign")
    for ser, d in plc.items():
        if d["n"] and d["pos_mean"]:
            shows.append(ser)
    print("  placebos with mean(-markout) > mean wall: %s" % (shows or "none"))

    # ---- verdict
    print("\n=== 3. VERDICT (pre-registered rules, in order) ===")
    v, info = verdict(P, shows)
    print(v)
    print(info)
    if prim:
        by_ser = collections.defaultdict(list)
        by_cd = collections.defaultdict(list)
        for u in prim:
            by_ser[u["series"]].append(u["wall"] + u["mo"])      # wall + markout: > 0 means the fade did NOT pay
            by_cd[u["cday"]].append(u["wall"] + u["mo"])
        pay_s = [k for k, vv in by_ser.items() if sum(vv) / len(vv) < 0]
        pay_d = [k for k, vv in by_cd.items() if sum(vv) / len(vv) < 0]
        print("concentration: series where mean(-markout) > mean wall: %s of %s ; close days where it is: %s of %s" % (
            sorted(pay_s), sorted(by_ser), sorted(pay_d), sorted(by_cd)))

    # ---- splits
    print("\n=== 4. SPLITS of the primary set (raw markout) ===")
    if prim:
        for ser in UNIVERSE:
            us = [u for u in prim if u["series"] == ser]
            if us:
                print("  " + stats(us, "series " + ser)["line"])
        for nm, pre in (("gold", "KXGOLD"), ("silver", "KXSILVER")):
            us = [u for u in prim if u["series"].startswith(pre)]
            if us:
                print("  " + stats(us, "metal " + nm)["line"])
        for nm, sv in (("buyer lifted ask (s=+1)", 1), ("seller hit bid (s=-1)", -1)):
            us = [u for u in prim if u["s"] == sv]
            if us:
                print("  " + stats(us, "side " + nm)["line"])
        order = sorted(prim, key=lambda u: (u["imp"], u["t"], u["mid"]))
        n = len(order)
        for i, nm in enumerate(("impact tercile 1 (smallest)", "impact tercile 2", "impact tercile 3 (largest)")):
            us = order[i * n // 3:(i + 1) * n // 3]
            if us:
                print("  " + stats(us, nm)["line"] + "  [impact %.1f..%.1f]" % (us[0]["imp"], us[-1]["imp"]))
        for nm, us in (("first half (to %s)" % iso(mid_window), [u for u in prim if u["t"] < mid_window]),
                       ("second half", [u for u in prim if u["t"] >= mid_window])):
            if us:
                print("  " + stats(us, "window " + nm)["line"])

    # ---- variants
    print("\n=== 5. VARIANTS (all three that were run, reported whatever they show) ===")
    variants = [("V1 impact >= 0.5 c", H_MAIN, 0.5, False), ("V2 mid2 horizon 600 s", H_ALT, 1.0, False),
                ("V3 hold-to-settlement (impact>=1c)", H_MAIN, 1.0, True)]
    for nm, hz, th, hold in variants:
        us, remv, subv = build(rows, obs, frames_perp, UNIVERSE, hz, th, hold, outcomes, nm)
        print(" %s" % nm)
        print_waterfall(nm + " waterfall", remv, subv)
        d = stats(us, nm)
        print("  " + d["line"])
        if hold:
            print("  (V3: markout = s*(settlement payout - mid1) ; wall = entry half-spread + entry fee only, no exit leg, no settlement fee;"
                  " stale-ref test at the row's frame only; only markets already settled in the ledger can enter)")

    # ---- diagnostics
    print("\n=== 6. DIAGNOSTICS (descriptive, not used in any verdict) ===")
    if prim:
        pa = [u["pvage"] for u in prim]
        dl = [u["delay"] for u in prim]
        print("  age of the pre-book (row ts - pv ts) s: p10 %.0f p50 %.0f p90 %.0f max %.0f" % (
            quant(pa, .1), quant(pa, .5), quant(pa, .9), max(pa)))
        print("  realised mid2 delay (mid2 row ts - row ts) s: p10 %.0f p50 %.0f p90 %.0f max %.0f ; target 300" % (
            quant(dl, .1), quant(dl, .5), quant(dl, .9), max(dl)))
        for nm, flag in (("mid2 row is itself a trade (pv) row", True), ("mid2 row is a full/near-close frame row without pv", False)):
            us = [u for u in prim if u["row2_pv"] == flag]
            if us:
                print("  %-52s n %4d mean markout %s mean wall %.2f" % (nm, len(us), f2(sum(u["mo"] for u in us) / len(us)),
                                                                       sum(u["wall"] for u in us) / len(us)))
        n3 = sum(1 for u in prim if u["nrung"] >= 3)
        print("  perp-implied adjustment: rows of the primary set whose own frame holds >= 3 two-sided rungs of the event (a normal fit needs"
              " >= 3): %d of %d (%.0f%%) ; rungs in the frame: %s" % (
                  n3, len(prim), 100.0 * n3 / len(prim), dict(sorted(collections.Counter(min(u["nrung"], 6) for u in prim).items()))))
        print("  -> the frame does not carry the ladder: adjustment NOT available; RAW markout is the pre-registered fallback for ALL units.")
        rm = [u["ref_move_bp"] for u in prim if u["ref_move_bp"] is not None]
        print("  perp index move over the interval, aggressor-signed, previous-frame refs (bp; NOT an adjustment): mean %s median %s n %d" % (
            f2(sum(rm) / len(rm)) if rm else "n/a", f2(statistics.median(rm)) if rm else "n/a", len(rm)))
        stale_report(frame_ts, frames_perp)
        print("  fee multipliers seen: %s" % sorted({u["mult"] for u in prim}))
    print("\nEND")


if __name__ == "__main__":
    main()
