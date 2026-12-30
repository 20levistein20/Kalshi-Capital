#!/usr/bin/env python3
"""P4 Quant 2026-12-30: does the AAA monthly average, which is KNOWN when the CPI gasoline ladder trades, forecast the
BLS 'Gasoline (all types), US city average' index (KXUSGASCPI) better than the ladder's own centre?

Paper only, read-only (engine.panel). No look-ahead: the forecast for CPI month m uses only AAA prints of month m
(complete on the last day of m, 10-14 days BEFORE the release that settles the ladder) and the CPI print of m-1
(released ~30 days before). Rules fixed BEFORE the numbers were read (2 variants, both reported):
  V1: f_m = CPI_{m-1} * AAAavg_m / AAAavg_{m-1}          (the ratio k = CPI/AAAavg is a random walk)
  V2: f_m = mean(k_{m-1}, k_{m-2}) * AAAavg_m            (k smoothed over two months)
Benchmarks: N0 f_m = CPI_{m-1} (no change); the LADDER centre (0.5 crossing of rung mids) at the first hourly candle
of each lead 8 d, 6 d, 4 d, 2 d, 1 d before the release.
Unit: the monthly event (9 prints, 8 with a previous month). Everything is a lead, nothing is a seat.
Usage: python3 research/notes/p4-cpi-gas-bridge-2026-12-30.py
"""
import collections
import datetime as dt
import math
import re
import statistics
import sys

sys.path.insert(0, ".")
from engine import panel  # noqa: E402

DATA = "data"
UTC = dt.timezone.utc
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def evdate(ev):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", ev)
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))


def main():
    pr = panel.prints(DATA)
    # ---- AAA daily series: daily prints where they exist, else Monday weekly + month-end, linear in between
    pts = {}
    for ev, v in pr.items():
        s = v.get("series")
        if s in ("KXAAAGASW", "KXAAAGASM"):
            pts[evdate(ev)] = float(v["v"])
    daily = {}
    for ev, v in pr.items():
        if v.get("series") == "KXAAAGASD":
            daily[evdate(ev)] = float(v["v"])
    pts.update(daily)
    days = sorted(pts)
    d0, d1 = days[0], days[-1]
    full, interp = {}, set()
    d = d0
    while d <= d1:
        if d in pts:
            full[d] = pts[d]
        else:
            lo = max(x for x in days if x < d)
            hi = min(x for x in days if x > d)
            full[d] = pts[lo] + (pts[hi] - pts[lo]) * (d - lo).days / (hi - lo).days
            interp.add(d)
        d += dt.timedelta(days=1)
    first_daily = min(daily)
    avg, nint = {}, {}
    for (y, m) in sorted({(x.year, x.month) for x in full}):
        ds = [x for x in full if (x.year, x.month) == (y, m)]
        nd = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.date(y, m, 1)).days
        if len(ds) < nd:   # partial month at either end: only the complete ones are used, December is handled apart
            continue
        avg[(y, m)] = statistics.mean(full[x] for x in ds)
        nint[(y, m)] = sum(1 for x in ds if x in interp)
    print(f"AAA series {d0}..{d1}, daily prints from {first_daily}, {len(daily)} daily, {len(interp)} interpolated days")
    # ---- CPI prints per reference month
    hm = panel.history_markets(DATA)
    ref = {}
    for k, v in hm.items():
        if k.startswith("K:KXUSGASCPI"):
            t = v["m"]["title"]
            mm = re.search(r"for ([A-Z][a-z]+) (\d{4})", t)
            ev = v["m"]["event"]
            if mm and ev in pr:
                mo = dt.datetime.strptime(mm.group(1), "%B").month
                ref[(int(mm.group(2)), mo)] = (ev, pr[ev]["v"], pr[ev]["close"])
    months = sorted(ref)
    print("\nmonth   CPI      AAAavg  k=CPI/AAAavg  interpolated days")
    k = {}
    for ym in months:
        a = avg.get(ym)
        if a:
            k[ym] = ref[ym][1] / a
        print(f"{ym[0]}-{ym[1]:02d}  {ref[ym][1]:8.3f}  {a if a else float('nan'):6.4f}  {k.get(ym, float('nan')):8.3f}   {nint.get(ym, '-')}")
    ks = [k[m] for m in months if m in k]
    print(f"k mean {statistics.mean(ks):.2f} sd {statistics.pstdev(ks):.2f} ({100*statistics.pstdev(ks)/statistics.mean(ks):.1f}% of mean)")
    # ---- forecasts
    rows = []
    for i, ym in enumerate(months):
        if i == 0 or months[i - 1] not in k or ym not in avg:
            continue
        p1 = months[i - 1]
        f1 = ref[p1][1] * avg[ym] / avg[p1]
        f2 = None
        if i >= 2 and months[i - 2] in k:
            f2 = statistics.mean([k[p1], k[months[i - 2]]]) * avg[ym]
        rows.append((ym, ref[ym][1], f1, f2, ref[p1][1]))
    print("\nbridge forecasts (points of the index; rung spacing is 2 points)")
    print("month    print    V1      err1   V2      err2   N0(prev)  errN0")
    e1, e2, e0 = [], [], []
    for ym, p, f1, f2, pv in rows:
        e1.append(p - f1)
        e0.append(p - pv)
        if f2 is not None:
            e2.append(p - f2)
        print(f"{ym[0]}-{ym[1]:02d}  {p:7.2f}  {f1:7.2f} {p-f1:6.2f}  " +
              (f"{f2:7.2f} {p-f2:6.2f}" if f2 is not None else "     -       -") + f"  {pv:7.2f} {p-pv:6.2f}")
    rm = lambda e: math.sqrt(sum(x * x for x in e) / len(e)) if e else float("nan")
    print(f"RMSE  V1 {rm(e1):.2f} (n {len(e1)})   V2 {rm(e2):.2f} (n {len(e2)})   N0 {rm(e0):.2f} (n {len(e0)})")
    print(f"mean err V1 {statistics.mean(e1):+.2f}  worst |err| V1 {max(abs(x) for x in e1):.2f}")
    # ---- ladder centre at leads
    wanted = {ref[m][0]: m for m in months}
    leads = [8, 6, 4, 2, 1]
    cent = collections.defaultdict(dict)
    snaps = collections.defaultdict(lambda: collections.defaultdict(dict))   # ev -> ts -> strike -> mid
    for fr in panel.history_frames(DATA):
        for r in fr["markets"]:
            if r.get("series") != "KXUSGASCPI":
                continue
            yb, ya = r.get("yb"), r.get("ya")
            if yb is None and ya is None:
                continue
            mid = (yb + ya) / 2 if (yb is not None and ya is not None) else (yb if ya is None else ya)
            snaps[r["event"]][fr["ts"]][r["strike"]["floor"]] = (mid, yb, ya)

    def centre(book):
        ks_ = sorted(book)
        pts_ = [(s, book[s][0]) for s in ks_]
        for (s0, p0), (s1, p1) in zip(pts_, pts_[1:]):
            if p0 >= 0.5 >= p1 and p0 > p1:
                return s0 + (s1 - s0) * (p0 - 0.5) / (p0 - p1)
        return None

    print("\nladder centre (0.5 crossing of rung mids, hourly candle closes) vs print; |err| in index points")
    print("month   print   " + "  ".join(f"T-{h}d ctr  err" for h in leads))
    ce = collections.defaultdict(list)
    for ym in months:
        ev, p, close = ref[ym]
        if ev not in snaps:
            continue
        line = f"{ym[0]}-{ym[1]:02d}  {p:7.2f} "
        for h in leads:
            cand = [t for t in snaps[ev] if t <= close - h * 86400]
            if not cand:
                line += "      -      -  "
                continue
            t = max(cand)
            c = centre(snaps[ev][t])
            if c is None:
                line += "      -      -  "
                continue
            ce[h].append((ym, p - c))
            line += f"{c:8.2f} {p-c:6.2f}  "
        print(line)
    print("ladder centre RMSE by lead: " + "  ".join(f"T-{h}d {rm([e for _, e in ce[h]]):.2f} (n {len(ce[h])})" for h in leads))
    # bridge vs ladder on the same events
    br = {ym: p - f1 for ym, p, f1, f2, pv in rows}
    print("\nbridge V1 vs ladder centre on the SAME events (T-8d and T-4d): RMSE bridge / RMSE ladder; who is closer")
    for h in (8, 4, 2):
        same = [(ym, br[ym], e) for ym, e in ce[h] if ym in br]
        if same:
            print(f"  T-{h}d n {len(same)}: bridge {rm([a for _, a, _ in same]):.2f}  ladder {rm([b for _, _, b in same]):.2f}  bridge closer in "
                  f"{sum(1 for _, a, b in same if abs(a) < abs(b))} of {len(same)}")
    # ---- December (live): frozen forecast
    last_d = max(daily)
    dec = [x for x in full if x.year == 2026 and x.month == 12]
    dec_known = statistics.mean(full[x] for x in dec)
    dec_avg = (sum(full[x] for x in dec) + full[max(dec)] * (31 - len(dec))) / 31
    nov = (2026, 11)
    f1 = ref[nov][1] * dec_avg / avg[nov]
    f2 = statistics.mean([k[nov], k[(2026, 10)]]) * dec_avg
    print(f"\nDECEMBER (live, FROZEN {dt.datetime.now(UTC):%Y-%m-%d %H:%MZ}): AAA Dec days known {len(dec)} through {max(dec)}; mean so far {dec_known:.4f}; "
          f"31-day mean if the last print holds {dec_avg:.4f}; Nov mean {avg[nov]:.4f}")
    print(f"  CPI Nov print {ref[nov][1]:.3f};  V1 forecast {f1:.2f} ({100*(f1/ref[nov][1]-1):+.2f}% m/m);  V2 forecast {f2:.2f}")
    print(f"  leave-one-out bridge V1 RMSE {rm(e1):.2f} points; each AAA cent on the last day moves the forecast {ref[nov][1]/avg[nov]/31*0.01:.3f} points")
    return dict(f1=f1, f2=f2, rmse=rm(e1))


if __name__ == "__main__":
    main()
