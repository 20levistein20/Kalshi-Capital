"""Does Kalshi's hourly crypto book price the weekend? (read-only). P3, 2026-12-13 21Z, PM Ilse Varga.

Question. Crypto realised vol drops at weekends. If the BTC/ETH hourly threshold book kept weekday width on a
Sunday, the far rungs P3-06's mechanism sells would be overpriced (z sd << 1); if the book over-tightens, the
tails are cheap (z sd >> 1). Sunday 2026-12-13 is the first weekend day the engine recorded (06:00Z onward).

Method (no look-ahead; fits use one snapshot's quotes, outcomes only score):
- Fit: dvol_width_study.probit_fit of each KXBTCD/KXETHD ladder (two-sided rungs, spread <= 10c, mids 3-97c,
  >= 3 rungs) at the latest snapshot in tau buckets 20-45 and 45-90 min -> (ln m, sigma). Book vol =
  sigma / sqrt(tau in years).
- Settlement (z at the interval midpoint when log(hi/lo) < sigma; the uniform grid variance w^2/12 is
  reported and subtracted from mean z^2): Sunday closes 07Z-20Z (26DEC1302..1315) from sunday_outcomes.csv (connector get_market, every
  close fetched, so coverage is complete); weekday closes from data/meta/settled.json via settlement_intervals
  (the 12-09/12-10 sample tail_calibration.py used).
- Realised: hourly log change of the settlement midpoint between consecutive Sunday closes, annualised, vs the
  median book vol of the same closes.
Usage (from the repo root): python3 pods/P3/research/sunday_width.py
"""
import collections, csv, glob, gzip, json, math, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dvol_width_study import ROOT, hour_key, strike_of, settlement_intervals, probit_fit, N  # noqa: E402

SER = {"KXBTCD": "BTC", "KXETHD": "ETH"}
TAU_B = ((20, 45), (45, 90))
YEAR = 365.0 * 86400.0
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    sun = {}
    for r in csv.DictReader(open(os.path.join(HERE, "sunday_outcomes.csv"))):
        sun[(r["und"], r["event"])] = (float(r["k_yes"]), float(r["k_no"]))
    settled = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    strikes, pick = {}, {}
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        d = json.load(gzip.open(f))
        ts = float(d["ts"])
        ev = collections.defaultdict(list)
        for m in d.get("markets") or []:
            if m.get("series") in SER:
                st = strike_of(m["id"], m.get("strike") or {})
                if st:
                    strikes[m["id"]] = st
                ev[m["event"]].append(m)
        for eid, mk in ev.items():
            tau = float(mk[0]["close"]) - ts
            b = next((x for x in TAU_B if x[0] * 60 < tau <= x[1] * 60), None)
            if not b:
                continue
            und, hk = hour_key(eid)
            if (und, hk, b) in pick and pick[(und, hk, b)][0] <= tau:
                continue
            pts = []
            for m in mk:
                yb, ya, st = m.get("yb"), m.get("ya"), strikes.get(m["id"])
                if not st or st[0] != "T" or yb is None or ya is None or yb <= 0 or ya >= 1 or ya - yb > 0.10 + 1e-9:
                    continue
                pts.append((st[1], (yb + ya) / 2))
            fit = probit_fit(pts, 0.03, 3)
            if fit:
                pick[(und, hk, b)] = (tau, fit[0], fit[1])
    iv, _ = settlement_intervals(settled, strikes)

    def interval(und, hk):
        if (und, hk) in sun:
            return sun[(und, hk)]
        v = iv.get((und, hk))
        if v and v[3] and math.isfinite(v[0]) and math.isfinite(v[1]):
            return v[0], v[1]
        return None

    for b in TAU_B:
        rows = {"weekday": [], "sunday": []}
        for (und, hk, bb), (tau, lnm, sig) in pick.items():
            if bb != b:
                continue
            ivl = interval(und, hk)
            if not ivl or math.log(ivl[1] / ivl[0]) > sig:   # $100/$5 grid is ~0.75 sigma on Sunday; grid var subtracted below
                continue
            grp = "sunday" if hk.startswith("26DEC13") and (und, hk) in sun else ("weekday" if not hk.startswith("26DEC1[23]") and hk[:7] in ("26DEC08", "26DEC09", "26DEC10", "26DEC11") else None)
            if not grp:
                continue
            z = (math.log((ivl[0] + ivl[1]) / 2) - lnm) / sig
            rows[grp].append((und, hk, z, sig / math.sqrt(tau / YEAR), tau, (math.log(ivl[1] / ivl[0]) / sig) ** 2 / 12))
        print(f"\n== tau {b[0]}-{b[1]} min")
        for grp, rs in rows.items():
            if len(rs) < 3:
                print(f"  {grp}: n {len(rs)} (too few)")
                continue
            zs = [r[2] for r in rs]
            vols = {u: statistics.median([r[3] for r in rs if r[0] == u] or [float('nan')]) for u in ("BTC", "ETH")}
            hours = len({r[1] for r in rs})
            sd = math.sqrt(statistics.fmean([z * z for z in zs]))
            print(f"  {grp}: n {len(zs)} closes ({hours} hours)  rms z {sd:.2f}  sd {statistics.pstdev(zs):.2f}  mean {statistics.fmean(zs):+.2f} "
                  f"|z|>1 {sum(abs(z) > 1 for z in zs)}/{len(zs)} (Gaussian {0.317*len(zs):.1f})  |z|>2 {sum(abs(z) > 2 for z in zs)} "
                  f"({0.046*len(zs):.1f})  book vol median BTC {vols['BTC']:.0%} ETH {vols['ETH']:.0%}")
            # rms-z SE by hour cluster: z^2 averaged per hour key, then delta method
            byh = collections.defaultdict(list)
            for r in rs:
                byh[r[1]].append(r[2] ** 2)
            hm = [statistics.fmean(v) for v in byh.values()]
            if len(hm) > 1:
                se_ms = statistics.stdev(hm) / math.sqrt(len(hm))
                gv = statistics.fmean([r[5] for r in rs])
                print(f"     mean z^2 {statistics.fmean(hm):.2f} (hour-clustered SE {se_ms:.2f}; Gaussian 1.00); "
                      f"minus grid variance {gv:.2f} -> {statistics.fmean(hm) - gv:.2f}")
            if grp == "sunday":
                for r in sorted(rs, key=lambda r: (r[1], r[0])):
                    print(f"     {r[0]} {r[1]} tau {r[4]/60:4.0f}m z {r[2]:+.2f} book vol {r[3]:.0%}")

    print("\n== Sunday realised hourly vol (settlement midpoint chain, 07Z-20Z) vs book vol (median of both buckets)")
    for und in ("BTC", "ETH"):
        ks = sorted(k for (u, k) in sun if u == und)
        mids = [math.log(sum(sun[(und, k)]) / 2) for k in ks]
        rets = [b - a for a, b in zip(mids, mids[1:])]
        rv = math.sqrt(statistics.fmean([r * r for r in rets]) * YEAR / 3600.0)
        bv = statistics.median([math.sqrt(1) * s / math.sqrt(t / YEAR) for (u, hk, bb), (t, l, s) in pick.items()
                                if u == und and (u, hk) in sun])
        print(f"  {und}: {len(rets)} hourly returns, realised {rv:.0%} annualised; book {bv:.0%}; ratio book/realised {bv/rv:.2f}"
              f"  (grid floor: one rung = {100*math.log(sun[(und, ks[0])][1]/sun[(und, ks[0])][0]):.2f}% of price)")


if __name__ == "__main__":
    main()
