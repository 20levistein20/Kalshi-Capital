"""P5 research 2026-12-11: holiday-week dispersion of SA initial jobless claims vs the live KXJOBLESSCLAIMS ladder.

Read-only. Reads data/snaps (engine market snapshots) and the hand-transcribed DOL tables below. Writes nothing.
Run: python3 pods/P5/research/claims_holiday.py

DATA PROVENANCE (all values are SA initial claims, thousands, regular state programs):
Each year's row comes from ONE DOL weekly release published in late Jan / early Feb of the following year
(Section 6 "Seasonally Adjusted US Weekly UI Claims"). That vintage is BEFORE the spring annual revision of the
seasonal factors, so each value is the first print plus at most one weekly revision (checked: 2015 Dec 12 first
271 -> 272; 2015 Dec 19 267 -> 267; 2015 Dec 26 287 -> 287; 2025 Nov 29 191 -> 192; 2025 Dec 6 236 -> 237).
  2015: dol.gov/newsroom/releases/eta/20160204         (release Thu 2016-02-04)
  2016: dol.gov/newsroom/releases/eta/eta20170202      (release Thu 2017-02-02)
  2017: dol.gov/newsroom/releases/eta/eta20180201      (release Thu 2018-02-01)
  2018: dol.gov/newsroom/releases/eta/eta20190131      (release Thu 2019-01-31)
  2019: dol.gov/newsroom/releases/eta/eta20200130      (release Thu 2020-01-30)
  2022: dol.gov/newsroom/releases/eta/eta20230202      (release Thu 2023-02-02)
  2023: dol.gov/newsroom/releases/eta/eta20240201      (release Thu 2024-02-01)
  2024: dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20250170.pdf (release Thu 2025-02-06)
  2025: dol.gov/sites/dolgov/files/OPA/newsreleases/ui-claims/20260179.pdf (release Thu 2026-02-05)
  2026: dol.gov/ui/data.pdf?release=20261203 -> served the Thu 2026-12-10 release (current vintage)
2010-2014 are MISSING (no fetchable source in this session: FRED and oui.doleta.gov were blocked; the
2013/2014 DOL newsroom pages carry no Section 6 table). 2020-2021 excluded by design (pandemic).
Values were read through a fetch summariser, not a raw file: re-check any row by hand before relying on it.
"""
import glob
import gzip
import json
import math
import os
import statistics as st
from datetime import date, datetime, timedelta, timezone

# week-ending Saturday -> SA initial claims (thousands); Aug/Sep..Jan/Feb of each holiday season
SA = {
    2015: {"2015-08-29": 281, "2015-09-05": 275, "2015-09-12": 264, "2015-09-19": 267, "2015-09-26": 276,
           "2015-10-03": 262, "2015-10-10": 256, "2015-10-17": 259, "2015-10-24": 260, "2015-10-31": 276,
           "2015-11-07": 276, "2015-11-14": 272, "2015-11-21": 260, "2015-11-28": 269, "2015-12-05": 282,
           "2015-12-12": 272, "2015-12-19": 267, "2015-12-26": 287, "2016-01-02": 277, "2016-01-09": 283,
           "2016-01-16": 294, "2016-01-23": 277, "2016-01-30": 285},
    2016: {"2016-08-27": 263, "2016-09-03": 259, "2016-09-10": 260, "2016-09-17": 251, "2016-09-24": 254,
           "2016-10-01": 246, "2016-10-08": 247, "2016-10-15": 261, "2016-10-22": 259, "2016-10-29": 266,
           "2016-11-05": 254, "2016-11-12": 233, "2016-11-19": 251, "2016-11-26": 268, "2016-12-03": 258,
           "2016-12-10": 254, "2016-12-17": 275, "2016-12-24": 267, "2016-12-31": 237, "2017-01-07": 249,
           "2017-01-14": 237, "2017-01-21": 260, "2017-01-28": 246},
    2017: {"2017-08-26": 236, "2017-09-02": 298, "2017-09-09": 281, "2017-09-16": 260, "2017-09-23": 269,
           "2017-09-30": 258, "2017-10-07": 244, "2017-10-14": 223, "2017-10-21": 234, "2017-10-28": 229,
           "2017-11-04": 239, "2017-11-11": 252, "2017-11-18": 240, "2017-11-25": 238, "2017-12-02": 236,
           "2017-12-09": 225, "2017-12-16": 245, "2017-12-23": 247, "2017-12-30": 250, "2018-01-06": 261,
           "2018-01-13": 216, "2018-01-20": 231, "2018-01-27": 230},
    2018: {"2018-08-25": 213, "2018-09-01": 205, "2018-09-08": 204, "2018-09-15": 202, "2018-09-22": 215,
           "2018-09-29": 207, "2018-10-06": 215, "2018-10-13": 210, "2018-10-20": 216, "2018-10-27": 215,
           "2018-11-03": 214, "2018-11-10": 221, "2018-11-17": 225, "2018-11-24": 235, "2018-12-01": 233,
           "2018-12-08": 206, "2018-12-15": 217, "2018-12-22": 221, "2018-12-29": 233, "2019-01-05": 216,
           "2019-01-12": 212, "2019-01-19": 200, "2019-01-26": 253},
    2019: {"2019-08-31": 219, "2019-09-07": 206, "2019-09-14": 210, "2019-09-21": 215, "2019-09-28": 220,
           "2019-10-05": 210, "2019-10-12": 218, "2019-10-19": 213, "2019-10-26": 219, "2019-11-02": 211,
           "2019-11-09": 227, "2019-11-16": 228, "2019-11-23": 213, "2019-11-30": 203, "2019-12-07": 252,
           "2019-12-14": 235, "2019-12-21": 224, "2019-12-28": 223, "2020-01-04": 214, "2020-01-11": 205,
           "2020-01-18": 223, "2020-01-25": 216},
    2022: {"2022-08-27": 228, "2022-09-03": 218, "2022-09-10": 208, "2022-09-17": 209, "2022-09-24": 190,
           "2022-10-01": 219, "2022-10-08": 226, "2022-10-15": 214, "2022-10-22": 218, "2022-10-29": 218,
           "2022-11-05": 226, "2022-11-12": 223, "2022-11-19": 241, "2022-11-26": 226, "2022-12-03": 231,
           "2022-12-10": 212, "2022-12-17": 216, "2022-12-24": 223, "2022-12-31": 206, "2023-01-07": 206,
           "2023-01-14": 192, "2023-01-21": 186, "2023-01-28": 183},
    2023: {"2023-08-26": 229, "2023-09-02": 217, "2023-09-09": 221, "2023-09-16": 202, "2023-09-23": 205,
           "2023-09-30": 209, "2023-10-07": 211, "2023-10-14": 200, "2023-10-21": 212, "2023-10-28": 220,
           "2023-11-04": 218, "2023-11-11": 233, "2023-11-18": 211, "2023-11-25": 219, "2023-12-02": 221,
           "2023-12-09": 203, "2023-12-16": 206, "2023-12-23": 220, "2023-12-30": 203, "2024-01-06": 203,
           "2024-01-13": 189, "2024-01-20": 215, "2024-01-27": 224},
    2024: {"2024-08-31": 228, "2024-09-07": 231, "2024-09-14": 222, "2024-09-21": 219, "2024-09-28": 225,
           "2024-10-05": 260, "2024-10-12": 242, "2024-10-19": 228, "2024-10-26": 218, "2024-11-02": 221,
           "2024-11-09": 219, "2024-11-16": 215, "2024-11-23": 215, "2024-11-30": 225, "2024-12-07": 242,
           "2024-12-14": 220, "2024-12-21": 220, "2024-12-28": 211, "2025-01-04": 203, "2025-01-11": 217,
           "2025-01-18": 223, "2025-01-25": 208, "2025-02-01": 219},
    2025: {"2025-08-30": 236, "2025-09-06": 264, "2025-09-13": 232, "2025-09-20": 219, "2025-09-27": 224,
           "2025-10-04": 235, "2025-10-11": 220, "2025-10-18": 232, "2025-10-25": 220, "2025-11-01": 229,
           "2025-11-08": 228, "2025-11-15": 222, "2025-11-22": 217, "2025-11-29": 192, "2025-12-06": 237,
           "2025-12-13": 224, "2025-12-20": 215, "2025-12-27": 200, "2026-01-03": 207, "2026-01-10": 199,
           "2026-01-17": 210, "2026-01-24": 209, "2026-01-31": 231},
}
# 2026 season, Dec 10 2026 release (current vintage; Nov 28 first print 181 unrevised; Dec 5 = advance 193)
SA2026 = {"2026-09-05": 207, "2026-09-12": 198, "2026-09-19": 198, "2026-09-26": 199, "2026-10-03": 198,
          "2026-10-10": 200, "2026-10-17": 195, "2026-10-24": 195, "2026-10-31": 191, "2026-11-07": 202,
          "2026-11-14": 202, "2026-11-21": 191, "2026-11-28": 181, "2026-12-05": 193}
# 2025 season as it stands in the Dec 10 2026 release (after the spring-2026 factor revision): revision check
SA2025_NOW = {"2025-11-29": 216, "2025-12-06": 235, "2025-12-13": 224, "2025-12-20": 215, "2025-12-27": 203,
              "2026-01-03": 207, "2026-01-10": 201}
FIRST_PRINT = {  # (week, first print, value in the pre-annual vintage above, source)
    "2015-12-12": (271, 272, "eta20151224: revised up by 1,000 from 271,000 to 272,000"),
    "2015-12-19": (267, 267, "eta20151224 advance 267,000; eta20151231 'unrevised level of 267,000'"),
    "2015-12-26": (287, 287, "eta20151231 advance 287,000"),
    "2025-11-29": (191, 192, "seekingalpha 4530473: 192K revised from 191K"),
    "2025-12-06": (236, 237, "seekingalpha 4530473: 236K"),
    "2020-01-18": (211, 223, "eta20200130 (2020-01-18): revised up by 12,000 from 211,000 to 223,000"),
}


def thanksgiving(y):
    d = date(y, 11, 1)
    first_thu = d + timedelta(days=(3 - d.weekday()) % 7)
    return first_thu + timedelta(days=21)


def w0(y):
    return thanksgiving(y) + timedelta(days=2)   # Saturday ending Thanksgiving week


def series(y):
    return {date.fromisoformat(k): v for k, v in SA[y].items()}


def holiday_changes():
    out = {}
    for y in sorted(SA):
        s = series(y)
        base = w0(y)
        row = {}
        for k in range(0, 6):
            a, b = base + timedelta(weeks=k - 1), base + timedelta(weeks=k)
            if a in s and b in s:
                row[k] = s[b] - s[a]
        row["lvl"] = {k: s.get(base + timedelta(weeks=k)) for k in range(-1, 6)}
        out[y] = row
    return out


def calendar_changes(lo_md, hi_md):
    """WoW changes for weeks ending between month-day bounds (inclusive), e.g. ((12, 9), (12, 15))."""
    out = {}
    for y in sorted(SA):
        s = series(y)
        for d in sorted(s):
            if lo_md <= (d.month, d.day) <= hi_md and d - timedelta(weeks=1) in s:
                out[y] = s[d] - s[d - timedelta(weeks=1)]
    return out


def nonholiday_changes(exclude=()):
    xs = []
    for y in sorted(SA):
        s = series(y)
        for d in sorted(s):
            if (d.month == 9 and d.day >= 7) or d.month == 10:
                if d - timedelta(weeks=1) in s and (y, d.isoformat()) not in exclude:
                    xs.append(s[d] - s[d - timedelta(weeks=1)])
    return xs


def stats(xs):
    n = len(xs)
    m = st.mean(xs)
    sd = st.stdev(xs) if n > 1 else float("nan")
    return dict(n=n, mean=m, sd=sd, ge15=sum(abs(x) >= 15 for x in xs) / n, ge25=sum(abs(x) >= 25 for x in xs) / n,
                neg=sum(x < 0 for x in xs) / n, lo=min(xs), hi=max(xs))


def ncdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def nppf(p):
    lo, hi = -10.0, 10.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if ncdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def p_ge(K, mu, sd):
    """P(published value >= K) when the unrounded value ~ N(mu, sd) (thousands); DOL rounds to the thousand."""
    return 1 - ncdf((K - 0.5 - mu) / sd)


def ladder_stats(rows):
    """rows: [(K thousands, P(X>=K) mid)], sorted by K. Returns median/p10/p90 by linear interpolation of the
    survival curve, and a probit least-squares normal fit on mids strictly inside (0.03, 0.97)."""
    rows = sorted(rows)

    def q(target):
        for (k1, s1), (k2, s2) in zip(rows, rows[1:]):
            if s1 >= target >= s2 and s1 != s2:
                return k1 + (k2 - k1) * (s1 - target) / (s1 - s2) - 0.5
        return float("nan")

    pts = [(k - 0.5, nppf(1 - s)) for k, s in rows if 0.03 < s < 0.97]
    n = len(pts)
    mx = sum(p[0] for p in pts) / n
    mz = sum(p[1] for p in pts) / n
    b = sum((p[0] - mx) * (p[1] - mz) for p in pts) / sum((p[0] - mx) ** 2 for p in pts)
    a = mz - b * mx
    return dict(median=q(0.5), p10=q(0.9), p90=q(0.1), probit_mu=-a / b, probit_sd=1 / b, n_fit=n)


def snaps(repo):
    files = sorted(glob.glob(os.path.join(repo, "data/snaps/*/*.json.gz")))
    out = []
    for f in files:
        d = json.load(gzip.open(f))
        ms = [m for m in d["markets"] if m.get("series") == "KXJOBLESSCLAIMS"]
        out.append((d["ts"], ms))
    return files, out


def snap_ladders(repo):
    files, frames = snaps(repo)
    by_ev = {}
    for ts, ms in frames:
        for m in ms:
            if m.get("yb") is None or m.get("ya") is None:
                continue
            by_ev.setdefault(m["event"], {}).setdefault(ts, []).append(
                (int(m["strike"]["floor"] // 1000), (m["yb"] + m["ya"]) / 2, m["yb"], m["ya"]))
    return files, by_ev


def fee(p):
    return 0.07 * p * (1 - p)


def main():
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    hc = holiday_changes()
    print("== Thanksgiving-aligned weeks (W0 = week ending the Saturday after Thanksgiving) ==")
    for y in sorted(hc):
        lv = hc[y]["lvl"]
        print(y, "TG", thanksgiving(y), "W0", w0(y), "levels W-1..W+5", [lv[k] for k in range(-1, 6)],
              "chg W0..W+5", [hc[y].get(k) for k in range(6)])
    print("\nweek  n  mean   sd    neg%  |d|>=15  |d|>=25  min  max")
    per = {}
    for k in range(6):
        xs = [hc[y][k] for y in sorted(hc) if k in hc[y]]
        s = stats(xs)
        per[k] = s
        print(f"W+{k}  {s['n']}  {s['mean']:+6.1f} {s['sd']:5.1f}  {s['neg']:4.0%}  {s['ge15']:5.0%}   {s['ge25']:5.0%}  "
              f"{s['lo']:+d} {s['hi']:+d}")
    nh = nonholiday_changes()
    s = stats(nh)
    print(f"Sep7-Oct31 non-holiday weeks, all  n={s['n']} mean {s['mean']:+.1f} sd {s['sd']:.1f} "
          f"|d|>=15 {s['ge15']:.0%} |d|>=25 {s['ge25']:.0%}")
    excl = {(2017, "2017-09-09"), (2017, "2017-09-16"), (2017, "2017-09-23"), (2017, "2017-09-30"),
            (2017, "2017-10-07"), (2017, "2017-10-14"), (2024, "2024-10-05"), (2024, "2024-10-12"),
            (2024, "2024-10-19"), (2025, "2025-09-13")}
    s2 = stats(nonholiday_changes(excl))
    print(f"Sep7-Oct31 ex hurricane/strike/fraud weeks n={s2['n']} mean {s2['mean']:+.1f} sd {s2['sd']:.1f} "
          f"|d|>=15 {s2['ge15']:.0%} |d|>=25 {s2['ge25']:.0%}")
    cal = calendar_changes((12, 9), (12, 15))
    sc = stats(list(cal.values()))
    print(f"calendar-aligned: weeks ending Dec 9-15: {cal}  mean {sc['mean']:+.1f} sd {sc['sd']:.1f}")

    # ---- leave-one-out check of three pre-registrable W+2 predictors
    print("\n== W+2 predictors, leave-one-out errors (thousands) ==")
    ys = sorted(hc)
    lv = {y: hc[y]["lvl"] for y in ys}
    preds = {
        "A: W+1 + mean dW+2": lambda y, tr: lv[y][1] + st.mean(lv[t][2] - lv[t][1] for t in tr),
        "A%: W+1 x (1 + mean pct dW+2)": lambda y, tr: lv[y][1] * (1 + st.mean((lv[t][2] - lv[t][1]) / lv[t][1] for t in tr)),
        "B: W-1 + mean(W+2 - W-1)": lambda y, tr: lv[y][-1] + st.mean(lv[t][2] - lv[t][-1] for t in tr),
        "C: avg(W0,W+1) + mean": lambda y, tr: (lv[y][0] + lv[y][1]) / 2 + st.mean(lv[t][2] - (lv[t][0] + lv[t][1]) / 2 for t in tr),
        "N: naive W+1": lambda y, tr: lv[y][1],
    }
    for name, f in preds.items():
        errs = [lv[y][2] - f(y, [t for t in ys if t != y]) for y in ys]
        rmse = math.sqrt(sum(e * e for e in errs) / len(errs))
        print(f"{name:34s} LOO errors {[round(e, 1) for e in errs]}  RMSE {rmse:.1f}  mean err {st.mean(errs):+.1f}")

    # ---- 2026 mapping
    print("\n== 2026 mapping (Thanksgiving", thanksgiving(2026), ") ==")
    rel = {2: "Thu 2026-12-17", 3: "Thu 2026-12-24", 4: "Thu 2026-12-31", 5: "Thu 2027-01-07"}
    for k in range(0, 6):
        print(f"W+{k}: week ending {w0(2026) + timedelta(weeks=k)} -> release {rel.get(k, '(already out)')}")

    # ---- pre-registered fair for Dec 17 (W+2)
    last = 193
    sA = per[2]
    predsd = sA["sd"] * math.sqrt(1 + 1 / sA["n"])
    muA = last + sA["mean"]
    pct = [(lv[t][2] - lv[t][1]) / lv[t][1] for t in ys]
    muP = last * (1 + st.mean(pct))
    sdP = last * st.stdev(pct) * math.sqrt(1 + 1 / len(pct))
    muB = 191 + st.mean(lv[t][2] - lv[t][-1] for t in ys)
    sdB = st.stdev([lv[t][2] - lv[t][-1] for t in ys]) * math.sqrt(1 + 1 / len(ys))
    emp = [last + (lv[t][2] - lv[t][1]) for t in ys]
    print(f"\nFair A (last + mean change): mu {muA:.1f}k sd {predsd:.1f}k (sample sd {sA['sd']:.1f}, n {sA['n']})")
    print(f"Fair A% (pct-scaled):        mu {muP:.1f}k sd {sdP:.1f}k")
    print(f"Fair B (pre-holiday anchor 191 + mean(W+2-W-1)): mu {muB:.1f}k sd {sdB:.1f}k")
    print(f"Empirical A outcomes (193 + each year's dW+2): {sorted(emp)}")

    # live ladder read 2026-12-11 08:51:45Z via get_event_odds KXJOBLESSCLAIMS-26DEC17 (bid, ask, bid size, ask size)
    live = {170: (0.89, 0.99, 59, 101), 175: (0.89, 0.99, 62, 101), 180: (0.79, 0.87, 5, 102),
            185: (0.69, 0.73, 76, 17), 190: (0.49, 0.56, 97, 459), 195: (0.34, 0.35, 105, 50),
            200: (0.14, 0.18, 15, 25), 205: (0.01, 0.08, 100, 322), 210: (0.01, 0.06, 100, 442),
            215: (0.01, 0.04, 100, 338), 220: (0.01, 0.04, 100, 153)}
    L = ladder_stats([(k, (b + a) / 2) for k, (b, a, _, _) in live.items()])
    print(f"\nLive ladder (mids): median {L['median']:.1f}k p10 {L['p10']:.1f}k p90 {L['p90']:.1f}k "
          f"implied sd (p90-p10)/2.563 {(L['p90'] - L['p10']) / 2.563:.1f}k; probit fit mu {L['probit_mu']:.1f} "
          f"sd {L['probit_sd']:.1f} on {L['n_fit']} strikes")
    print("\nK    bid  ask   mid   fairA  fairA% fairB  emp   | YES-taker edge (fairA-ask-fee)  NO-taker edge ((1-fairA)-(1-bid)-fee)  maker YES@bid / NO@1-ask (fairA)")
    for k in sorted(live):
        b, a, bs, as_ = live[k]
        fa = p_ge(k, muA, predsd)
        fp = p_ge(k, muP, sdP)
        fb = p_ge(k, muB, sdB)
        fe = sum(x >= k for x in emp) / len(emp)
        ey = fa - a - fee(a)
        en = (1 - fa) - (1 - b) - fee(1 - b)
        my = fa - b
        mn = (1 - fa) - (1 - a)
        print(f"{k}  {b:.2f} {a:.2f}  {(a + b) / 2:.3f}  {fa:.3f}  {fp:.3f}  {fb:.3f}  {fe:.2f}  | {ey * 100:+6.1f}c"
              f"                         {en * 100:+6.1f}c                                {my * 100:+6.1f}c / {mn * 100:+6.1f}c")

    # ---- revision check
    print("\n== revision check ==")
    for k, (fp_, pv, src) in FIRST_PRINT.items():
        print(f"{k}: first {fp_} vs pre-annual vintage {pv} ({pv - fp_:+d})  [{src}]")
    for k, v in SA2025_NOW.items():
        old = SA[2025].get(k)
        print(f"2025 season {k}: Feb-2026 vintage {old} -> Dec-2026 vintage {v} ({v - old:+d})")

    # ---- ledger: snapshot coverage
    files, by_ev = snap_ladders(repo)
    print(f"\n== ledger snapshots: {len(files)} files {os.path.basename(os.path.dirname(files[0]))}/"
          f"{os.path.basename(files[0])} .. {os.path.basename(os.path.dirname(files[-1]))}/{os.path.basename(files[-1])} ==")
    actual = {"K:KXJOBLESSCLAIMS-26DEC10": 193}
    release_ts = {"K:KXJOBLESSCLAIMS-26DEC10": datetime(2026, 12, 10, 13, 30, tzinfo=timezone.utc).timestamp(),
                  "K:KXJOBLESSCLAIMS-26DEC17": datetime(2026, 12, 17, 13, 30, tzinfo=timezone.utc).timestamp()}
    for ev, frames in sorted(by_ev.items()):
        tss = sorted(frames)
        print(f"{ev}: {len(tss)} frames with two-sided quotes, "
              f"{datetime.fromtimestamp(tss[0], timezone.utc):%m-%d %H:%MZ} .. {datetime.fromtimestamp(tss[-1], timezone.utc):%m-%d %H:%MZ}")
        rt = release_ts[ev]
        for label, target in (("T-24h", rt - 86400), ("T-6h", rt - 6 * 3600), ("T-1h", rt - 3600), ("last", rt)):
            cand = [t for t in tss if t <= target]
            if not cand or (label != "last" and target > tss[-1]):
                continue                       # that horizon is still in the future
            t = cand[-1]
            rows = sorted((k, mid) for k, mid, _, _ in frames[t])
            try:
                Ls = ladder_stats(rows)
            except ZeroDivisionError:
                continue
            print(f"   {label:5s} frame {datetime.fromtimestamp(t, timezone.utc):%m-%d %H:%MZ}: strikes {[k for k, _ in rows]} "
                  f"median {Ls['median']:.1f}k probit mu {Ls['probit_mu']:.1f} sd {Ls['probit_sd']:.1f}"
                  + (f"  actual {actual[ev]}k" if ev in actual else ""))


if __name__ == "__main__":
    main()
