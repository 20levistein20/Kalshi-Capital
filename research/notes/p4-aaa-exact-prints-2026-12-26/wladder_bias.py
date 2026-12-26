#!/usr/bin/env python3
"""Weekly AAA ladder centre vs the exact print (KXAAAGASW gas, KXDIESELW diesel).  Research only; reads data/ never writes it.

PROCEDURE (declared before computing; nothing below was changed after seeing results)
 Data   : engine.panel.history_markets('data') -> the settled weekly rungs (series KXAAAGASW / KXDIESELW, strike type
          'greater' = 'above K'), grouped by event; engine.panel.history_frames('data') -> hourly candle frames
          (yb/ya = CLOSING bid/ask of the hour, one quote an hour, sizes 0). Truth = aaa_exact_prints.csv, the print
          of the event's Monday date (parsed from the event id, e.g. K:KXAAAGASW-26DEC14 -> 2026-12-14).
 Frame  : for lead L days (strict leads 7, 5, 3, 1) take the last frame with ts <= close - L*24h, close = the
          market's `close` field. A frame holds only the rungs that had a candle in that hour; those are the ladder.
          SUPPLEMENT (declared because the history's candles start about 6.6 days before close, so a strict 7-day
          frame cannot exist): L = 6.5 days (156h), labelled '6.5d*'. It is not a replacement for the 7d row.
 Rung   : two-sided = yb and ya both present with 0.01 <= yb <= ya <= 0.99 (0 / 1.00 / None = no real quote).
          mid_i = (yb+ya)/2 of rung 'above K_i'. Require >= 3 two-sided rungs, else the event-lead is unusable.
 Centre : sort rungs by K ascending; the centre is where the mid curve crosses 0.5 by linear interpolation between
          the FIRST adjacent pair (in K order, among two-sided rungs) with mid_i >= 0.5 > mid_{i+1}. No such pair
          -> skipped and counted. Non-monotone curves (any mid rising with K) are counted but still used.
          Centre in cents = 100 * K. Rung count = number of two-sided rungs used.
 Error  : e = 100*(print on event date - centre), cents.  Per fuel x lead: n, bias = mean e, se = sd/sqrt(n) (ddof 1),
          RMSE, t = bias/se.  Naive benchmarks use only prints dated before the frame's UTC date d:
          B1 = P(d-1);  B2 = P(d-1) + 0.5*(P(d-1) - P(d-8)).  RMSE of print-B in cents. Same events, same n.
 Trend  : x = 100*(P(d-1) - P(d-8)); OLS e = a + b*x per fuel x lead (one obs per event), classical se(b), n, plus
          z0 = b/se and z05 = (0.5-b)/se (can the sample tell b=0 from b=0.5). A 'both fuels' pooled row (cents) is
          shown as supplementary only. Events of the same Monday for gas and diesel are correlated, so pooled se is
          optimistic; the verdict uses per-fuel cells only.
 Cost   : wall ~2.3c per contract near the money; ~12 prob points per cent of centre, so a centre bias of 0.2c pays
          the wall, 0.5c+ needed to bet. Clusters needed to detect 0.5c at 2 SE: n = (2*sd/0.5)^2 = (4*sd)^2 with sd
          the measured error sd of the cell (weeks; gas+diesel the same week count as one cluster).
 Verdict: over the strict-lead per-fuel cells (7d has no frames, so 5d, 3d, 1d x gas, diesel; the 6.5d* cells are
          shown but do not enter): 'LADDER BIASED' if any cell has |bias| >= 0.5c and |t| >= 2 (8 cells -> multiple
          comparisons caveat stated); else 'LADDER UNBIASED WITHIN SE' if every cell with n >= 2 has
          |bias| + 2*se < 0.5c (0.5c ruled out); else 'UNDERPOWERED'. No edge or P&L claim.
"""
import csv
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
SERIES = {"KXAAAGASW": "gas", "KXDIESELW": "diesel"}
LEADS = [("7d", 168), ("6.5d*", 156), ("5d", 120), ("3d", 72), ("1d", 24)]
STRICT = ["5d", "3d", "1d"]
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def load_prints():
    out = {}
    with open(HERE / "aaa_exact_prints.csv") as f:
        for r in csv.DictReader(f):
            out[r["date"]] = {"gas": float(r["gas"]), "diesel": float(r["diesel"])}
    return out


def date_minus(d, k):
    t = time.mktime(time.strptime(d, "%Y-%m-%d")) if False else None  # placeholder, not used
    import datetime
    return (datetime.date.fromisoformat(d) - datetime.timedelta(days=k)).isoformat()


def event_date(eid):
    tail = eid.split("-")[-1]  # 26DEC14
    return "20%s-%02d-%s" % (tail[:2], MON[tail[2:5]], tail[5:])


def two_sided(yb, ya):
    return yb is not None and ya is not None and 0.01 <= yb <= ya <= 0.99


def centre(rungs):
    """rungs: [(K, mid)] -> (centre dollars or None, monotone flag, max bracket gap)."""
    rungs = sorted(rungs)
    mono = all(rungs[i + 1][1] <= rungs[i][1] + 1e-12 for i in range(len(rungs) - 1))
    for i in range(len(rungs) - 1):
        (k0, m0), (k1, m1) = rungs[i], rungs[i + 1]
        if m0 >= 0.5 > m1:
            return k0 + (m0 - 0.5) / (m0 - m1) * (k1 - k0), mono, k1 - k0
    return None, mono, None


def mean(x):
    return sum(x) / len(x)


def sd(x):
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def rmse(x):
    return math.sqrt(sum(v * v for v in x) / len(x))


def ols(x, y):
    n = len(x)
    mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    if n < 3 or sxx == 0:
        return None
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    res = [c - a0 - b * a for a, c in zip(x, y)]
    s2 = sum(r * r for r in res) / (n - 2)
    return b, math.sqrt(s2 / sxx), n


def f(x, nd=2):
    return "n/a" if x is None else ("%.*f" % (nd, x))


def main():
    prints = load_prints()
    hm = panel.history_markets(DATA)
    ev = defaultdict(list)
    for r in hm.values():
        s = r["m"].get("series")
        if s in SERIES and r["m"]["strike"]["type"] == "greater":
            ev[r["m"]["event"]].append(r)
    close = {e: max(r["m"]["close"] for r in rs) for e, rs in ev.items()}
    ids = {r["id"]: e for e, rs in ev.items() for r in rs}
    fuel = {e: SERIES[rs[0]["m"]["series"]] for e, rs in ev.items()}
    print("W events with settled rungs: gas %d, diesel %d; rungs %d" % (
        sum(1 for e in ev if fuel[e] == "gas"), sum(1 for e in ev if fuel[e] == "diesel"), len(ids)))
    dv = []
    for e, rs in ev.items():
        d = event_date(e)
        for r in rs:
            dv.append(abs(r["v"] - prints[d][fuel[e]]))
    print("check: max |history v - csv print| over all W rungs = %.6f" % max(dv))

    frames = defaultdict(dict)  # event -> ts -> [(K, yb, ya)]
    nfr = 0
    for fr in panel.history_frames(DATA, start=min(close.values()) - 9 * 86400):
        nfr += 1
        for m in fr["markets"]:
            e = ids.get(m["id"])
            if e is not None:
                frames[e].setdefault(fr["ts"], []).append((m["strike"]["floor"], m.get("yb"), m.get("ya")))
    print("history frames scanned: %d; W events with any frame: gas %d, diesel %d" % (
        nfr, sum(1 for e in frames if fuel[e] == "gas"), sum(1 for e in frames if fuel[e] == "diesel")))
    print("earliest frame before close (h), per event: min %.1f max %.1f" % (
        min((close[e] - min(t)) / 3600 for e, t in frames.items()),
        max((close[e] - min(t)) / 3600 for e, t in frames.items())))

    rows = defaultdict(list)  # (fuel, lead) -> list of dicts
    skip = defaultdict(lambda: defaultdict(int))
    for lead, hrs in LEADS:
        for e in sorted(ev):
            fu = fuel[e]
            cut = close[e] - hrs * 3600
            tss = [t for t in frames.get(e, {}) if t <= cut]
            if not tss:
                skip[(fu, lead)]["no frame"] += 1
                continue
            t = max(tss)
            rg = [(k, (yb + ya) / 2, ya - yb) for k, yb, ya in frames[e][t] if two_sided(yb, ya)]
            if len(rg) < 3:
                skip[(fu, lead)]["<3 two-sided rungs"] += 1
                continue
            c, mono, gap = centre([(k, m) for k, m, _ in rg])
            if c is None:
                skip[(fu, lead)]["no 0.5 bracket"] += 1
                continue
            d = time.strftime("%Y-%m-%d", time.gmtime(t))
            p = prints[event_date(e)][fu]
            last, prev = prints[date_minus(d, 1)][fu], prints[date_minus(d, 8)][fu]
            rows[(fu, lead)].append({
                "e": e, "centre": 100 * c, "err": 100 * (p - c), "nr": len(rg), "nall": len(ev[e]),
                "b1": 100 * (p - last), "b2": 100 * (p - (last + 0.5 * (last - prev))), "x": 100 * (last - prev),
                "mono": mono, "gap": gap, "age": (cut - t) / 3600, "spr": sorted(s for _, _, s in rg)[len(rg) // 2]})

    print("\n== Usable events per lead (frame exists, >=3 two-sided rungs, 0.5 bracketed) ==")
    print("lead   fuel    usable  skipped(reason)")
    for lead, _ in LEADS:
        for fu in ("gas", "diesel"):
            sk = dict(skip[(fu, lead)])
            print("%-6s %-7s %4d    %s" % (lead, fu, len(rows[(fu, lead)]), sk if sk else "-"))

    print("\n== Per event (lead, fuel, event, centre c, print c, error c, rungs used/total, frame age past cut h, non-monotone, bracket gap c, median spread c) ==")
    for lead, _ in LEADS:
        for fu in ("gas", "diesel"):
            for r in rows[(fu, lead)]:
                print("%-6s %-6s %-22s centre %8.2f err %7.2f rungs %2d/%2d age %4.1f mono %-5s gap %4.1f spr %4.1f" % (
                    lead, fu, r["e"][2:], r["centre"], r["err"], r["nr"], r["nall"], r["age"], r["mono"],
                    100 * (r["gap"] or 0), 100 * r["spr"]))

    print("\n== Headline: error e = print - centre, cents ==")
    print("lead   fuel   n  rungs(med) bias    se    t     sd   RMSE | RMSE B1(last) RMSE B2(last+0.5 trend) | wall0.2c 0.5c | clusters for 0.5c@2se")
    cells = {}
    for lead, _ in LEADS:
        for fu in ("gas", "diesel", "both"):
            rs = rows[(fu, lead)] if fu != "both" else rows[("gas", lead)] + rows[("diesel", lead)]
            if not rs:
                print("%-6s %-6s %2d  (no usable events)" % (lead, fu, 0))
                continue
            es = [r["err"] for r in rs]
            n = len(es)
            b = mean(es)
            s = sd(es) if n > 1 else None
            se = s / math.sqrt(n) if s is not None else None
            t = b / se if se else None
            nr = sorted(r["nr"] for r in rs)[n // 2]
            need = math.ceil((4 * s) ** 2) if s is not None else None
            cells[(fu, lead)] = (n, b, se, t)
            print("%-6s %-6s %2d  %5d   %6s %5s %5s %5s %5.2f | %6.2f %6.2f | %s %s | %s" % (
                lead, fu + ("*" if fu == "both" else ""), n, nr, f(b), f(se), f(t), f(s), rmse(es),
                rmse([r["b1"] for r in rs]), rmse([r["b2"] for r in rs]),
                "|b|>=0.2" if abs(b) >= 0.2 else "|b|<0.2", "|b|>=0.5" if abs(b) >= 0.5 else "|b|<0.5", need))
    print("(* both = pooled gas+diesel supplementary, se optimistic: same-Monday events correlated)")

    print("\n== Trend test: e = a + b * (100*(P(d-1)-P(d-8))), one obs per event ==")
    print("lead   fuel   n  slope b   se(b)   z(b=0)  z(b=0.5)  sd(x) cents")
    for lead, _ in LEADS:
        for fu in ("gas", "diesel", "both"):
            rs = rows[(fu, lead)] if fu != "both" else rows[("gas", lead)] + rows[("diesel", lead)]
            if len(rs) < 3:
                print("%-6s %-6s %2d  (too few)" % (lead, fu, len(rs)))
                continue
            o = ols([r["x"] for r in rs], [r["err"] for r in rs])
            if o is None:
                print("%-6s %-6s %2d  (degenerate)" % (lead, fu, len(rs)))
                continue
            b, se, n = o
            print("%-6s %-6s %2d  %7.3f %7.3f  %6.2f  %7.2f   %6.2f" % (
                lead, fu + ("*" if fu == "both" else ""), n, b, se, b / se, (0.5 - b) / se, sd([r["x"] for r in rs])))

    print("\n== Verdict ==")
    sc = [(fu, ld) for ld in STRICT for fu in ("gas", "diesel") if (fu, ld) in cells]
    biased = [(c, cells[c]) for c in sc if abs(cells[c][1]) >= 0.5 and cells[c][3] is not None and abs(cells[c][3]) >= 2]
    ruled = all(cells[c][0] >= 2 and abs(cells[c][1]) + 2 * cells[c][2] < 0.5 for c in sc)
    desc = "; ".join("%s %s n=%d bias %+.2fc se %.2f t %.2f" % (c[0], c[1], v[0], v[1], v[2], v[3]) for c, v in ((c, cells[c]) for c in sc if cells[c][0] >= 2))
    if biased:
        print("LADDER BIASED (|bias| >= 0.5c and |t| >= 2 at a lead): " + "; ".join("%s %s" % c for c, _ in biased) + " | 8-cell multiple-comparison caveat | " + desc)
    elif ruled:
        print("LADDER UNBIASED WITHIN SE (every strict-lead cell has |bias|+2se < 0.5c) | " + desc)
    else:
        print("UNDERPOWERED (no cell has |bias|>=0.5c with |t|>=2, and 0.5c is not ruled out at 2 se in every cell) | " + desc)

    # Reporting aid ADDED AFTER the first run (the verdict rule above is unchanged): the |t| >= 2 rule ignores df.
    tc = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23}
    print("two-sided 5% t critical values (df=n-1): " + "; ".join(
        "%s %s n=%d t_crit %.2f |t| %.2f" % (c[0], c[1], cells[c][0], tc[cells[c][0] - 1], abs(cells[c][3]))
        for c in sc if 2 <= cells[c][0] <= 11))


if __name__ == "__main__":
    main()
