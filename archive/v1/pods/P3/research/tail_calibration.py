"""Tail calibration of the crypto threshold ladders (read-only). P3, 2026-12-11, PM Ilse Varga.

Question. macro_hour_width.py found realised z (at the last fit 30-75 min out, 26 closes) with sd 1.29 and
|z| > 2 in 15% vs 4.6% Gaussian: the book's CORE width under-covers moves. Does that survive more closes and other
horizons, and -- the only part that matters for money -- do the quoted far rungs (the longshot side of every
KXBTCD/KXETHD threshold) pay more or less than they cost? P3-06 sells exactly that longshot side on the bracket
ladder (tail NO maker), so a fat-tail finding is a risk to it, and a thin-tail finding is its edge.

Method (no look-ahead: every fit uses one snapshot's own quotes; outcomes only score).
- Per snapshot and KXBTCD/KXETHD event: probit fit of the threshold ladder exactly as macro_hour_width.py
  (two-sided rungs, spread <= 10c, mids 3-97c, >= 3 rungs) -> (ln m, sigma).
- Horizon buckets by tau = close - snapshot ts: 5-20, 20-45, 45-90, 90-180 min. Per underlying-close and bucket
  ONE snapshot (the latest in the bucket), so each close counts once per bucket.
- Settlement S: the sibling-inferred interval [lo, hi] (dvol_width_study.settlement_intervals; KXBTC and KXBTCD
  of a close settle on the same 60-s BRTI average). z uses the interval midpoint, only when log(hi/lo) < sigma/2.
- Rung test: every threshold rung of that snapshot with a known outcome (from the interval) and a quote on the
  longshot side. d = (ln K - ln m) / sigma. Longshot token = YES if d > 0 else NO. Bucketed by |d|.
  taker: buy the longshot at its ask, pay the taker fee (engine/fees.py, 100-lot), payout 1/0.
  mid:   payout - longshot mid (two-sided rungs only): the maker-side yardstick, no fee (series maker fee 0).
  Unit = underlying-close (rungs of one close are one draw); BTC and ETH of the same hour are ~one draw too,
  so the SE is also shown clustered by hour key.
Inputs never written: data/snaps, data/meta/settled.json. Usage: python3 pods/P3/research/tail_calibration.py
"""
import collections, glob, gzip, json, math, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dvol_width_study import ROOT, hour_key, strike_of, settlement_intervals, probit_fit, outcome, N  # noqa: E402
sys.path.insert(0, ROOT)
from engine.fees import fee_per_contract  # noqa: E402

SER = {"KXBTCD": "BTC", "KXETHD": "ETH"}
TAU_B = ((5, 20), (20, 45), (45, 90), (90, 180), (180, 480), (480, 1440))
D_B = ((0.5, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 3.0), (3.0, 99.0))


def tb(tau):
    for lo, hi in TAU_B:
        if lo * 60 < tau <= hi * 60:
            return (lo, hi)
    return None


def mse(xs):
    if not xs:
        return float("nan"), float("nan")
    m = statistics.fmean(xs)
    return m, (statistics.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else float("nan"))


def main():
    settled = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    strikes = {}
    pick = {}          # (und, hk, taubucket) -> (tau, ts, lnm, sig, rungs)
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        d = json.load(gzip.open(f))
        ts = float(d["ts"])
        ev = collections.defaultdict(list)
        for m in d.get("markets") or []:
            if m.get("series") in ("KXBTC", "KXBTCD", "KXETH", "KXETHD"):
                st = strike_of(m["id"], m.get("strike") or {})
                if st:
                    strikes[m["id"]] = st
            if m.get("series") in SER:
                ev[m["event"]].append(m)
        for eid, mk in ev.items():
            tau = float(mk[0]["close"]) - ts
            b = tb(tau)
            if not b:
                continue
            und, hk = hour_key(eid)
            key = (und, hk, b)
            if key in pick and pick[key][0] <= tau:
                continue
            pts, rungs = [], []
            for m in mk:
                yb, ya, st = m.get("yb"), m.get("ya"), strikes.get(m["id"])
                if not st or st[0] != "T":
                    continue
                rungs.append((m["id"], st, yb, ya, m))
                if yb is None or ya is None or yb <= 0 or ya >= 1 or ya - yb > 0.10 + 1e-9:
                    continue
                pts.append((st[1], (yb + ya) / 2))
            fit = probit_fit(pts, 0.03, 3)
            if not fit:
                continue
            pick[key] = (tau, ts, fit[0], fit[1], rungs)
    iv, _ = settlement_intervals(settled, strikes)
    cfg = json.load(open(os.path.join(ROOT, "config", "fund.json")))

    print(f"picked fits: {len(pick)} over {len({k[:2] for k in pick})} underlying-closes")
    for b in TAU_B:
        zs = []
        for (und, hk, bb), (tau, ts, lnm, sig, _r) in pick.items():
            if bb != b or (und, hk) not in iv or not iv[(und, hk)][3]:
                continue
            lo, hi = iv[(und, hk)][0], iv[(und, hk)][1]
            if not (math.isfinite(lo) and math.isfinite(hi)) or math.log(hi / lo) > sig / 2:
                continue
            zs.append((math.log((lo + hi) / 2) - lnm) / sig)
        if len(zs) < 5:
            print(f"\n== tau {b[0]}-{b[1]} min: n {len(zs)} (too few)")
            continue
        print(f"\n== tau {b[0]}-{b[1]} min: realised z at the latest fit, n {len(zs)} closes "
              f"(~{len(zs)//2} independent hours)")
        print(f"  mean {statistics.fmean(zs):+.2f}  sd {statistics.pstdev(zs):.2f} (Gaussian 1.00)  "
              f"|z|>1 {sum(abs(z) > 1 for z in zs)/len(zs):.1%} (31.7%)  |z|>2 {sum(abs(z) > 2 for z in zs)/len(zs):.1%} (4.6%)"
              f"  |z|>3 {sum(abs(z) > 3 for z in zs)}")
        pit = [N.cdf(z) for z in zs]
        print("  PIT deciles: " + " ".join(f"{sum(int(min(p, 0.999)*10) == i for p in pit)}" for i in range(10)))

    wins = []
    print("\n== rung test: buy the LONGSHOT side of each threshold rung (YES if K above the book median, else NO)")
    print("   per close: mean over its rungs; then mean +- SE over closes (and clustered by hour key)")
    for b in TAU_B:
        cells = collections.defaultdict(lambda: collections.defaultdict(lambda: {"tk": [], "md": [], "imp": [], "won": []}))
        for (und, hk, bb), (tau, ts, lnm, sig, rungs) in pick.items():
            if bb != b or (und, hk) not in iv or not iv[(und, hk)][3]:
                continue
            for mid, st, yb, ya, m in rungs:
                o = outcome(st, iv[(und, hk)])
                if o is None:
                    continue
                dd = (math.log(st[1]) - lnm) / sig
                db = next((x for x in D_B if x[0] <= abs(dd) < x[1]), None)
                if not db:
                    continue
                if dd > 0:      # longshot = YES
                    ask, bid, pay = ya, yb, o
                else:           # longshot = NO: NO ask = 1 - yb, NO bid = 1 - ya
                    ask = None if yb is None or yb <= 0 else 1 - yb
                    bid = None if ya is None or ya >= 1 else 1 - ya
                    pay = 1 - o
                c = cells[db][(und, hk)]
                if pay and abs(dd) >= 2:
                    wins.append((b, und, hk, round(dd, 2), mid, ask, round(tau / 60)))
                c["won"].append(pay)
                c["imp"].append(N.cdf(-abs(dd)))
                if ask is not None and 0 < ask < 1:
                    c["tk"].append(pay - ask - fee_per_contract(cfg, m, ask))
                if ask is not None and bid is not None and 0 < bid < ask < 1:
                    c["md"].append(pay - (ask + bid) / 2)
        print(f"\n -- tau {b[0]}-{b[1]} min")
        for db in D_B:
            per = cells.get(db) or {}
            if not per:
                continue
            nr = sum(len(v["won"]) for v in per.values())
            won = sum(sum(v["won"]) for v in per.values())
            imp = sum(sum(v["imp"]) for v in per.values())
            line = f"  |d| {db[0]:.1f}-{db[1]:.1f}: closes {len(per)} rungs {nr} longshot wins {won} (Gaussian-implied {imp:.1f})"
            for lab, k in (("taker", "tk"), ("mid", "md")):
                pc = {key: statistics.fmean(v[k]) for key, v in per.items() if v[k]}
                m_, se = mse(list(pc.values()))
                byh = collections.defaultdict(list)
                for (u, h), x in pc.items():
                    byh[h].append(x)
                _, se_h = mse([statistics.fmean(v) for v in byh.values()])
                line += f" | {lab} {100*m_:+.2f}c se {100*se:.2f} (hour-clustered {100*se_h:.2f}, {len(byh)} h)"
            print(line)
    print("\n== every longshot win at |d| >= 2 (which closes carry the tail): bucket, und, close, d, rung, ask, tau min")
    for w in sorted(wins, key=lambda r: (r[0], r[2], r[1])):
        print(f"  {w[0][0]}-{w[0][1]}m {w[1]} {w[2]} d {w[3]:+.2f} {w[4]} ask {w[5]} tau {w[6]}")


if __name__ == "__main__":
    main()
