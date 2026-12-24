#!/usr/bin/env python3
"""P8 quant, 2026-12-24 (bell B, claim quant:P8:2026122419): when did the 12-24 WTI ladders pin to the print?

Question: LADDERFAIR-104/106/107/108 take the WTI settle as 19:30Z (the weekly's `close`). 12-24 was a CME
early-close day (the energy perps closed 18:45Z). Does the ladder show the print was known before 19:30Z?

Read-only on data/snaps/2026-12-24/*.json.gz and data/meta/perp_tape.json. No connector, no result is used
here; the settle bracket (if any) is passed with --bracket LO,HI taken from a connector `get_market` result.

Usage: python3 -I research/notes/p8-wti-halfday-pin-2026-12-24.py [--bracket 80.00,80.99]
"""
import gzip, json, glob, sys, math, datetime, statistics
from statistics import NormalDist

ND = NormalDist()
D = "2026-12-24"
DAILY = "K:KXWTI-26DEC2418-T"
WEEK = "K:KXWTIW-26DEC2414-B"


def hh(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%H:%M:%S")


def mid(m):
    b, a = m.get("yb"), m.get("ya")
    if b is not None and a is not None:
        return (b + a) / 2
    return None


def frames():
    out = []
    for f in sorted(glob.glob(f"data/snaps/{D}/*.json.gz")):
        d = json.load(gzip.open(f))
        out.append((d["ts"], {m["id"]: m for m in d["markets"]}, d["perps"], f))
    return out


def probit_centre(rungs):
    """rungs: [(strike, p_yes_above)] with 0.05<=p<=0.95; OLS of z on strike -> (centre, sd, n)."""
    pts = [(k, ND.inv_cdf(p)) for k, p in rungs if 0.05 <= p <= 0.95]
    if len(pts) < 2:
        return None
    xs = [k for k, _ in pts]; zs = [z for _, z in pts]
    mx, mz = statistics.fmean(xs), statistics.fmean(zs)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    slope = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sxx
    if slope >= 0:
        return None
    # P(above k)=Phi((c-k)/s)  => z = (c-k)/s = -k/s + c/s
    s = -1 / slope
    c = (mz - slope * mx) * s
    return c, s, len(pts)


def main():
    br = None
    if "--bracket" in sys.argv:
        lo, hi = sys.argv[sys.argv.index("--bracket") + 1].split(",")
        br = (float(lo), float(hi))
    fs = [x for x in frames() if x[0] >= datetime.datetime(2026, 12, 24, 15, 0, tzinfo=datetime.timezone.utc).timestamp()]
    print("== trace of the 4 rungs nearest the print and the perp, 15:00Z onward ==")
    for ts, ms, perps, f in fs:
        pw = perps.get("P:KXWTIFUTURE", {})
        cells = []
        for k in ("79.99", "80.49", "80.99", "81.49"):
            m = ms.get(DAILY + k, {})
            cells.append(f"T{k} {m.get('yb')}/{m.get('ya')}")
        cells.append(f"B80.50 {ms.get(WEEK + '80.50', {}).get('yb')}/{ms.get(WEEK + '80.50', {}).get('ya')}")
        print(hh(ts), " | ".join(cells), f"| perp ref {pw.get('ref')} open {pw.get('open')}")

    # live rungs: two-sided daily rungs whose mid is strictly inside (0.05, 0.95); a rung with a missing side is
    # counted pinned (a one-sided book at 0.98/None or None/0.02 is a pinned book, not a live one)
    print("\n== live daily rungs (two-sided, mid in (0.05, 0.95)) per frame ==")
    for ts, ms, perps, f in fs:
        rs = [m for i, m in ms.items() if i.startswith(DAILY)]
        live = [m for m in rs if mid(m) is not None and 0.05 < mid(m) < 0.95]
        print(hh(ts), f"{len(live)} live of {len(rs)}", sorted(m["id"].split("-T")[-1] for m in live))

    # probit centre of the 18:17Z frame vs perp ref (13 min before the early-close settle) and tape at 18:30Z
    tape = json.load(open("data/meta/perp_tape.json"))["KXWTIFUTURE"]
    def tape_at(t):
        r = [x for x in tape if x[0] <= t]
        return r[-1] if r else None
    print("\n== centre vs perp ==")
    for ts, ms, perps, f in fs:
        t = hh(ts)
        if not ("18:00" <= t <= "18:30"):
            continue
        rungs = []
        for i, m in ms.items():
            if i.startswith(DAILY):
                p = mid(m)
                if p is not None and (m["ya"] - m["yb"]) <= 0.06:
                    rungs.append((float(i.split("-T")[-1]), p))
        c = probit_centre(rungs)
        ref = perps.get("P:KXWTIFUTURE", {}).get("ref")
        print(t, "rungs", sorted(rungs), "probit", c, "perp ref x100", ref and round(ref * 100, 3),
              "basis", c and ref and round(c[0] - ref * 100, 3))
    print("\n== WTI perp tape (price x100) around the early close ==")
    t0 = datetime.datetime(2026, 12, 24, 18, 0, tzinfo=datetime.timezone.utc).timestamp()
    t1 = datetime.datetime(2026, 12, 24, 18, 46, tzinfo=datetime.timezone.utc).timestamp()
    for r in tape:
        if t0 <= r[0] <= t1 and int(r[0]) % 600 < 130:
            print(hh(r[0]), "ref x100", round(r[4] * 100, 2), "mark/last", round(r[3] * 100, 2))
    r = tape_at(datetime.datetime(2026, 12, 24, 18, 30, tzinfo=datetime.timezone.utc).timestamp())
    print("tape at 18:30Z", hh(r[0]), "ref x100", round(r[4] * 100, 2))
    if br:
        ref1830 = r[4] * 100
        print(f"\nregistered bracket {br}: perp ref at 18:30Z {ref1830:.2f} inside: {br[0] <= ref1830 <= br[1] + 0.01}")


if __name__ == "__main__":
    main()
