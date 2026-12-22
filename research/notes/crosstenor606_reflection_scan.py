#!/usr/bin/env python3
"""CROSSTENOR-606 measurement: is a Dec-31 touch (running max/min) market priced coherently with the SAME-underlying
Dec-31 terminal ladder?  Read-only: reads data/snaps/*/*.json.gz and engine/fees.py, writes nothing under data/.

Usage: python3 research/notes/crosstenor606_reflection_scan.py > research/notes/crosstenor606_reflection_scan.out.txt

Pairs (Pyth continuous feeds, one underlying, one window end): GOLD  KXGOLDHIGHM/LOWM  vs KXGOLDMON
                                                               BRENT KXBRENTHIGHM/LOWM vs KXBRENTMON
                                                               COPPER KXCOPPERLOWM/HIGHM vs KXCOPPERMON
                                                               NATGAS KXNATGASHIGHM/LOWM vs KXNATGASMON
                                                               SILVER KXSILVERLOWM/HIGHM vs KXSILVERMON
Only events whose id contains 31DEC26 (HIGHM/LOWM) and 26DEC3117 (terminal MON) are used.

Method (no outcome, no perp, no external vol is used; the only inputs are ladder and touch quotes of the same frame):
 1. Terminal ladder P(S_T > K_i) = mid of the Dec-31 MON rungs (two-sided, spread <= 0.10, mid in [0.04,0.96]).
 2. (interpolation only: rungs on both sides of K, all within 8%.) Fit log-price S_T ~ N(ln S - v/2, v) (martingale lognormal): probit(P_i) = a - b ln K_i, b = 1/sqrt(v),
    ln S = a sqrt(v) + v/2, by least squares on the 3 rungs nearest the touch strike in ln K (needs b > 0, >=3 rungs).
 3. Reflection fair for the touch market from the same (S, v), driftless in the martingale sense:
      HIGH (hit H > S): P = N((ln(S/H) - v/2)/sqrt v) + (S/H) N((ln(S/H) + v/2)/sqrt v)
      LOW  (hit L < S): P = N((ln(L/S) + v/2)/sqrt v) + (S/L) N((ln(L/S) - v/2)/sqrt v)
    (the first term is the terminal probability; for far strikes the ratio P/P_T tends to 1 + S/H*..., i.e. about 2.)
 4. The fair is built only from the terminal ladder, so "edge at fill" = fair - price paid is an independent value
    (LESSONS: judge against an independent value, not a function of the price paid).
 5. Executable edge: buy YES at ya (fair - ya - fee) or buy NO at na ((1-fair) - na - fee); fee = engine.fees ceil rule at the lot.
 6. Same-strike package (exact strikes only): buy NO(touch) + 2 x YES(terminal)  (fair cost 1 under reflection);
    buy YES(touch) + 2 x NO(terminal) (fair cost 2).  Package edge = fair cost - ask cost - fees.  Model-free in K (no vol, no S).
 7. Mean reversion: next-frame (25-40 min later, same day) change in the touch mid against dev = mid - fair.
"""
import glob
import gzip
import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engine.fees import fee as kfee  # noqa: E402

PAIRS = {  # underlying -> (terminal series, [path series])
    "GOLD": ("KXGOLDMON", ["KXGOLDHIGHM", "KXGOLDLOWM"]),
    "BRENT": ("KXBRENTMON", ["KXBRENTHIGHM", "KXBRENTLOWM"]),
    "COPPER": ("KXCOPPERMON", ["KXCOPPERHIGHM", "KXCOPPERLOWM"]),
    "NATGAS": ("KXNATGASMON", ["KXNATGASHIGHM", "KXNATGASLOWM"]),
    "SILVER": ("KXSILVERMON", ["KXSILVERHIGHM", "KXSILVERLOWM"]),
}
PATH2U = {p: (u, t) for u, (t, ps) in PAIRS.items() for p in ps}


def N(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def Ninv(p):
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if N(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def two(m):
    return m.get("yb") is not None and m.get("ya") is not None


def mid(m):
    return (m["yb"] + m["ya"]) / 2


def fit_ladder(rungs, K):
    """rungs: [(K_i, p_i)]; returns (lnS, v) from 3 rungs nearest ln K, or None."""
    r = sorted(rungs, key=lambda x: abs(math.log(x[0] / K)))[:3]
    if len(r) < 3:
        return None
    # interpolation only: a rung on each side of K and none farther than 8% in price (an extrapolated or gap-spanning fit is noise)
    if not (any(k <= K for k, _ in r) and any(k >= K for k, _ in r)) or max(abs(math.log(k / K)) for k, _ in r) > 0.08:
        return None
    xs = [math.log(k) for k, _ in r]
    zs = [Ninv(p) for _, p in r]
    mx, mz = sum(xs) / 3, sum(zs) / 3
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    slope = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sxx  # = -b
    b = -slope
    if b <= 0:
        return None
    a = mz + b * mx
    v = 1.0 / (b * b)
    lnS = a * math.sqrt(v) + v / 2
    return lnS, v


def fair_touch(lnS, v, K, high):
    s = math.sqrt(v)
    S = math.exp(lnS)
    if high:
        if K <= S:
            return 1.0
        return N((lnS - math.log(K) - v / 2) / s) + (S / K) * N((lnS - math.log(K) + v / 2) / s)
    if K >= S:
        return 1.0
    return N((math.log(K / S) + v / 2) / s) + (S / K) * N((math.log(K / S) - v / 2) / s)


def term_p_gt(lnS, v, K):
    return N((lnS - math.log(K) - v / 2) / math.sqrt(v))


def feeof(m, px, q):
    return kfee({}, m, px, q)


def main():
    fs = sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz")))
    rows = []  # one per (frame, path market) with a fit
    pk = []  # exact-strike package rows
    nframes = 0
    for f in fs:
        d = json.load(gzip.open(f))
        ts = d["ts"]
        nframes += 1
        mk = d["markets"]
        for p in mk:
            if p["series"] not in PATH2U or "31DEC26" not in p["id"] or not p.get("strike"):
                continue
            und, tser = PATH2U[p["series"]]
            high = p["series"].endswith("HIGHM")
            K = p["strike"]["floor"] if high else p["strike"]["cap"]
            if K is None or not two(p):
                continue
            rungs, rmk = [], []
            for t in mk:
                if t["series"] == tser and "26DEC3117" in t["id"] and two(t) and t.get("strike") and t["strike"]["type"] == "greater":
                    sp = t["ya"] - t["yb"]
                    md = mid(t)
                    if sp <= 0.10 + 1e-9 and 0.04 <= md <= 0.96:
                        rungs.append((t["strike"]["floor"], md))
                        rmk.append(t)
            fit = fit_ladder(rungs, K)
            if not fit:
                continue
            lnS, v = fit
            S = math.exp(lnS)
            fair = fair_touch(lnS, v, K, high)
            if fair > 0.97:
                continue  # decided or nearly: not a coherence question
            fair_t = term_p_gt(lnS, v, K) if high else 1 - term_p_gt(lnS, v, K)
            bid, ask = p["yb"], p["ya"]
            q = 10
            ey = fair - ask - feeof(p, ask, q) / q
            en = (1 - fair) - (1 - bid) - feeof(p, 1 - bid, q) / q
            rows.append(dict(ts=ts, id=p["id"], und=und, high=high, K=K, S=S, vol=math.sqrt(v), bid=bid, ask=ask, mid=(bid + ask) / 2,
                             fair=fair, fair_t=fair_t, ey=ey, en=en, spr=ask - bid, ratio=fair / fair_t if fair_t > 0 else None))
            # exact-strike package: terminal rung within 0.1% of K
            for t in rmk:
                kk = t["strike"]["floor"]
                if abs(kk / K - 1) <= 0.0015:
                    # touch YES wins if hit; terminal 'greater' YES wins if S_T>kk. For LOW touch the terminal leg is NO(greater)
                    if high:
                        # A: buy NO(touch) + 2 YES(term)   fair cost 1;  B: buy YES(touch) + 2 NO(term)  fair cost 2
                        a_cost = (1 - bid) + 2 * t["ya"]
                        b_cost = ask + 2 * (1 - t["yb"])
                        a_fee = feeof(p, 1 - bid, 10) / 10 + feeof(t, t["ya"], 20) / 10
                        b_fee = feeof(p, ask, 10) / 10 + feeof(t, 1 - t["yb"], 20) / 10
                    else:
                        # LOW touch pays when min<=K ~ 2 P(S_T<K) = 2 (1 - P(>K)).  A: NO(touch)+2 NO(term); fair cost 1.  B: YES(touch)+2 YES(term); fair 2
                        a_cost = (1 - bid) + 2 * (1 - t["yb"])
                        b_cost = ask + 2 * t["ya"]
                        a_fee = feeof(p, 1 - bid, 10) / 10 + feeof(t, 1 - t["yb"], 20) / 10
                        b_fee = feeof(p, ask, 10) / 10 + feeof(t, t["ya"], 20) / 10
                    pk.append(dict(ts=ts, id=p["id"], tid=t["id"], A=1 - a_cost - a_fee, B=2 - b_cost - b_fee,
                                   A_gross=1 - a_cost, B_gross=2 - b_cost, tmid=mid(t), pmid=(bid + ask) / 2, high=high))
    print("frames read:", nframes, "| (frame, path-market) rows with a ladder fit:", len(rows), "| exact-strike package rows:", len(pk))
    byid = defaultdict(list)
    for r in rows:
        byid[r["id"]].append(r)
    print("\n== 1. touch mid vs reflection fair from the same-frame terminal ladder (dev = mid - fair, cents)")
    print("%-34s %4s %7s %7s %7s %7s %7s %6s %6s" % ("market", "n", "mid", "fair", "dev_med", "dev_p10", "dev_p90", "spr", "vol"))
    for k, v in sorted(byid.items()):
        dv = sorted(100 * (r["mid"] - r["fair"]) for r in v)
        q = lambda f: dv[min(len(dv) - 1, int(f * len(dv)))]
        print("%-34s %4d %7.3f %7.3f %7.1f %7.1f %7.1f %6.3f %6.3f" % (
            k[2:], len(v), st.mean(r["mid"] for r in v), st.mean(r["fair"] for r in v), q(0.5), q(0.1), q(0.9),
            st.median(r["spr"] for r in v), st.mean(r["vol"] for r in v)))
    print("\n== 2. executable edge of crossing the touch book (one side, model-free fair from ladder), per contract, 10 lots, taker fee")
    allr = rows
    for lab, key in (("buy YES at ask", "ey"), ("buy NO at na", "en")):
        e = [r[key] for r in allr]
        pos = [x for x in e if x > 0]
        pos1 = [x for x in e if x >= 0.01]
        pos3 = [x for x in e if x >= 0.03]
        print("%-16s n=%d  mean %+.3f  best %+.3f  frames>0: %d  >=1c: %d  >=3c: %d" % (lab, len(e), st.mean(e), max(e), len(pos), len(pos1), len(pos3)))
    best = sorted(allr, key=lambda r: -max(r["ey"], r["en"]))[:8]
    print("best 8 (frame ts, id, bid/ask, fair, ey, en):")
    for r in best:
        print("  %.0f %-34s %.3f/%.3f fair %.3f ey %+.3f en %+.3f" % (r["ts"], r["id"][2:], r["bid"], r["ask"], r["fair"], r["ey"], r["en"]))
    print("distinct (market) with any frame net>0:", sorted({r["id"] for r in allr if max(r["ey"], r["en"]) > 0}))
    print("\n== 3. same-strike two-leg package, model-free in vol and spot (A: NO touch + 2 same-side terminal, fair cost 1; B: YES touch + 2 opposite terminal, fair 2)")
    if pk:
        for lab, g, n in (("A gross", "A_gross", "A"), ("A net", "A", "A"), ("B gross", "B_gross", "B"), ("B net", "B", "B")):
            x = [r[g] for r in pk]
            print("%-8s n=%d mean %+.3f median %+.3f best %+.3f >0 in %d frames" % (lab, len(x), st.mean(x), st.median(x), max(x), sum(1 for y in x if y > 0)))
        by = defaultdict(list)
        for r in pk:
            by[(r["id"][2:], r["tid"][2:])].append(r)
        for k, v in sorted(by.items()):
            print("  %-70s n=%3d  A net mean %+.3f best %+.3f | B net mean %+.3f best %+.3f | touch mid %.3f term mid %.3f" % (
                k, len(v), st.mean(r["A"] for r in v), max(r["A"] for r in v), st.mean(r["B"] for r in v), max(r["B"] for r in v),
                st.mean(r["pmid"] for r in v), st.mean(r["tmid"] for r in v)))
    print("\n== 4. does the deviation mean-revert? next frame 25-40 min later: regress d(touch mid) on (fair - mid)")
    xs, ys, cnt = [], [], 0
    for k, v in byid.items():
        v = sorted(v, key=lambda r: r["ts"])
        for a, b in zip(v, v[1:]):
            gap = (b["ts"] - a["ts"]) / 60
            if 25 <= gap <= 40:
                xs.append(a["fair"] - a["mid"])
                ys.append(b["mid"] - a["mid"])
                cnt += 1
    if cnt > 5:
        mx, my = st.mean(xs), st.mean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        beta = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else float("nan")
        corr = st.correlation(xs, ys) if len(xs) > 2 else float("nan")
        # exclude pairs where the fair itself moved (a change of ladder drives dev): also regress on d(fair)
        print("pairs %d  beta (d mid per unit of (fair-mid)) %+.3f  corr %+.3f  mean |fair-mid| %.3f  mean |d mid| %.3f" % (
            cnt, beta, corr, st.mean(abs(x) for x in xs), st.mean(abs(y) for y in ys)))
        big = [(x, y) for x, y in zip(xs, ys) if abs(x) >= 0.05]
        if big:
            same = sum(1 for x, y in big if x * y > 0)
            print("pairs with |fair-mid| >= 5c: %d, of which next-frame mid moved toward the fair: %d (%.0f%%); mean move toward fair %+.3f" % (
                len(big), same, 100.0 * same / len(big), st.mean(math.copysign(1, x) * y for x, y in big)))
    print("\n== 5. ratio fair_touch / fair_terminal (reflection says about 2 far from the money, falling toward 1 as S -> K); market ratio = touch mid / ladder-interpolated P")
    rr = defaultdict(list)
    for r in rows:
        if r["fair_t"] > 0.02:
            rr[r["und"] + (" HIGH" if r["high"] else " LOW")].append(r["mid"] / r["fair_t"])
    for k, v in sorted(rr.items()):
        v.sort()
        print("%-12s n=%3d  market ratio median %.2f p25 %.2f p75 %.2f" % (k, len(v), v[len(v) // 2], v[len(v) // 4], v[3 * len(v) // 4]))


if __name__ == "__main__":
    main()
