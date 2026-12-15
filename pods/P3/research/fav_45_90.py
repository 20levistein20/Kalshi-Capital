"""Falsification of the one large cell in tail_calibration.out.txt (read-only). P3, 2026-12-13 23Z, PM Ilse Varga.

The cell. tau 45-90 min, |d| 0.5-1.0: 27 closes, 59 rungs, longshot wins 4 vs 13.4 Gaussian-implied; buying the
longshot as taker -16.8c (hour-clustered SE 2.99, 19 h). Read the other way it says the FAVOURITE side of a
near-the-money KXBTCD/KXETHD rung, bought 45-90 min out, is ~13c cheap. Nobody flagged it; 25 cells were tested.

What would make it fake (each is tested below, no look-ahead: every fit uses one snapshot's own quotes):
 1. One day / one move: list every close in the cell with its date, hour, realised z and wins; drop the
    biggest day.
 2. Unlisted or barely-quoted ladders: the 45-90 snapshot often catches the NEXT hour's ladder near listing. Report
    the fit's rung count, the median spread of the cell's rungs and the depth at the favourite's ask.
 3. Book drift, not mispricing: the same close's 20-45 min fit (if any) -- did the book itself move the rung away
    from the money before close (then the 20-45 cell is the fair test, and it is calibrated: 31 vs 32.7)?
 4. The z-test disagreement: at 45-90 the realised z sd is 1.02 (n 14). Show the cell's closes' z.
Favourite taker P&L per rung = (1 - pay) - fav_ask - taker fee, fav_ask = 1 - longshot bid.
Inputs never written: data/snaps, data/meta/settled.json. Usage (repo root): python3 pods/P3/research/fav_45_90.py
"""
import collections, csv, glob, gzip, json, math, os, statistics, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dvol_width_study import ROOT, hour_key, strike_of, settlement_intervals, probit_fit, outcome, N  # noqa: E402
sys.path.insert(0, ROOT)
from engine.fees import fee_per_contract  # noqa: E402

SER = {"KXBTCD": "BTC", "KXETHD": "ETH"}
BUCKETS = {"45-90": (45, 90), "20-45": (20, 45)}


def main():
    settled = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    strikes, pick = {}, {}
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
            b = next((k for k, (lo, hi) in BUCKETS.items() if lo * 60 < tau <= hi * 60), None)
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
            pick[key] = (tau, ts, fit[0], fit[1], rungs, len(pts))
    iv, _ = settlement_intervals(settled, strikes)
    # Out-of-sample: Sunday 12-13 closes 07Z-20Z, outcomes fetched with the connector (sunday_outcomes.csv).
    # These hours were never in tail_calibration's sample (settled.json stops before them).
    # 2026-12-15: plus fav_oos_outcomes.csv (closes after the 12-13 23Z pre-registration; fav_oos_list.py lists them).
    oos = set()
    here = os.path.dirname(os.path.abspath(__file__))
    for r in (r for fn in ("sunday_outcomes.csv", "fav_oos_outcomes.csv")
              for r in csv.DictReader(open(os.path.join(here, fn)))):
        k = (r["und"], r["event"])
        if k not in iv:
            iv[k] = [float(r["k_yes"]), float(r["k_no"]), 1, True]
            oos.add(k)
    cfg = json.load(open(os.path.join(ROOT, "config", "fund.json")))

    def cell(b):
        out = collections.defaultdict(list)    # (und, hk) -> rung rows
        meta = {}
        for (und, hk, bb), (tau, ts, lnm, sig, rungs, npts) in pick.items():
            if bb != b or (und, hk) not in iv or not iv[(und, hk)][3]:
                continue
            lo, hi = iv[(und, hk)][0], iv[(und, hk)][1]
            z = None
            if math.isfinite(lo) and math.isfinite(hi) and math.log(hi / lo) <= sig / 2:
                z = (math.log((lo + hi) / 2) - lnm) / sig
            meta[(und, hk)] = (tau, ts, sig, npts, z, lnm)
            for mid, st, yb, ya, m in rungs:
                o = outcome(st, iv[(und, hk)])
                if o is None:
                    continue
                dd = (math.log(st[1]) - lnm) / sig
                if not (0.5 <= abs(dd) < 1.0):
                    continue
                if dd > 0:   # longshot YES; favourite NO: NO ask = 1 - yb
                    l_ask, l_bid, pay = ya, yb, o
                    f_ask, f_depth = (None if yb is None or yb <= 0 else 1 - yb), m.get("yb_sz")
                else:        # longshot NO; favourite YES at ya
                    l_ask = None if yb is None or yb <= 0 else 1 - yb
                    l_bid = None if ya is None or ya >= 1 else 1 - ya
                    pay = 1 - o
                    f_ask, f_depth = ya, m.get("ya_sz")
                fav = None
                if f_ask is not None and 0 < f_ask < 1:
                    fav = (1 - pay) - f_ask - fee_per_contract(cfg, m, f_ask)
                spr = (ya - yb) if (ya is not None and yb is not None) else None
                out[(und, hk)].append(dict(id=mid, d=dd, pay=pay, imp=N.cdf(-abs(dd)), fav=fav, f_ask=f_ask,
                                           spr=spr, depth=f_depth))
        return out, meta

    c45, m45 = cell("45-90")
    c20, m20 = cell("20-45")
    # 2026-12-15: settled.json is being written again, so a post-registration close can arrive through it too.
    # Every close after the pre-registration (REG_TS) is out of sample, whatever the outcome source.
    REG_TS = 1797202327
    oos |= {k for k, v in m45.items() if v[1] + v[0] > REG_TS}
    o45 = {k: v for k, v in c45.items() if k in oos}
    c45 = {k: v for k, v in c45.items() if k not in oos}
    c20 = {k: v for k, v in c20.items() if k not in oos}
    print("== tau 45-90, |d| 0.5-1.0: every close (und, close, snapshot UTC, tau min, ann. vol, fit pts, realised z,"
          " rungs, longshot wins, implied, favourite taker c/rung, median spread c)")
    per_close, per_day = {}, collections.defaultdict(list)
    for k in sorted(c45, key=lambda k: (k[1], k[0])):
        rows = c45[k]
        tau, ts, sig, npts, z, _ = m45[k]
        fv = [r["fav"] for r in rows if r["fav"] is not None]
        sp = [r["spr"] for r in rows if r["spr"] is not None]
        ann = sig / math.sqrt(tau / (365 * 86400))
        favm = statistics.fmean(fv) if fv else None
        if favm is not None:
            per_close[k] = favm
            per_day[time.strftime("%m-%d", time.gmtime(ts))].append((k, favm))
        print(f"  {k[0]} {k[1]}  snap {time.strftime('%m-%d %H:%M', time.gmtime(ts))}  tau {tau/60:3.0f}  vol {ann:4.0%}"
              f"  pts {npts:2d}  z {('%+.2f' % z) if z is not None else '  n/a'}  rungs {len(rows)}"
              f"  wins {sum(r['pay'] for r in rows)}  imp {sum(r['imp'] for r in rows):.1f}"
              f"  fav {('%+.1fc' % (100*favm)) if favm is not None else 'n/a'}"
              f"  spr {('%.0fc' % (100*statistics.median(sp))) if sp else 'n/a'}")
    print("\n== favourite taker by day (closes, mean c/rung-per-close)")
    for dday, xs in sorted(per_day.items()):
        print(f"  {dday}: closes {len(xs)}  mean {100*statistics.fmean(x for _, x in xs):+.1f}c")

    def summ(pc, lab):
        byh = collections.defaultdict(list)
        for (u, h), x in pc.items():
            byh[h].append(x)
        hv = [statistics.fmean(v) for v in byh.values()]
        if len(hv) < 2:
            print(f"  {lab}: n {len(hv)}")
            return
        print(f"  {lab}: closes {len(pc)}  hours {len(hv)}  favourite taker {100*statistics.fmean(hv):+.2f}c"
              f"  (hour-clustered SE {100*statistics.stdev(hv)/math.sqrt(len(hv)):.2f})")
    print("\n== favourite taker, hour-clustered")
    summ(per_close, "all")
    if per_day:
        big = max(per_day, key=lambda dd: len(per_day[dd]))
        summ({k: v for k, v in per_close.items() if all(k != kk for kk, _ in per_day[big])}, f"drop busiest day {big}")
    zs = [m45[k][4] for k in c45 if m45[k][4] is not None]
    if zs:
        print(f"\n== the cell's closes' realised z: n {len(zs)}  sd {statistics.pstdev(zs):.2f}  "
              f"|z|<0.5 {sum(abs(z) < 0.5 for z in zs)}/{len(zs)} (Gaussian 38%)")

    print("\n== same closes at 20-45 min: did the book move the rung away before close? (rung-level, both fits)")
    moved, n_both, fav20 = 0, 0, {}
    for k in c45:
        if k not in m20:
            continue
        lnm20, sig20 = m20[k][5], m20[k][2]
        for r in c45[k]:
            K = math.exp(m45[k][5] + r["d"] * m45[k][2])
            d20 = (math.log(K) - lnm20) / sig20
            n_both += 1
            moved += (abs(d20) > abs(r["d"])) and (d20 * r["d"] > 0)
        rows = c20.get(k) or []
        fv = [r["fav"] for r in rows if r["fav"] is not None]
        if fv:
            fav20[k] = statistics.fmean(fv)
    print(f"  rungs with both fits {n_both}; moved FURTHER from the money by 20-45 min: {moved}"
          f" ({(moved / n_both) if n_both else float('nan'):.0%})")
    summ(fav20, "same closes, 20-45 min |d| 0.5-1.0 favourite taker")
    allfav20 = {k: statistics.fmean([r["fav"] for r in v if r["fav"] is not None])
                for k, v in c20.items() if any(r["fav"] is not None for r in v)}
    summ(allfav20, "all closes, 20-45 min |d| 0.5-1.0 favourite taker")

    print("\n== OUT OF SAMPLE: Sunday 12-13 + post-registration closes (sunday/fav_oos_outcomes.csv), tau 45-90, |d| 0.5-1.0")
    pc = {}
    for k in sorted(o45, key=lambda k: (k[1], k[0])):
        rows = o45[k]
        fv = [r["fav"] for r in rows if r["fav"] is not None]
        tau, ts, sig, npts, z, _ = m45[k]
        if fv:
            pc[k] = statistics.fmean(fv)
        print(f"  {k[0]} {k[1]}  snap {time.strftime('%m-%d %H:%M', time.gmtime(ts))}  tau {tau/60:3.0f}  pts {npts:2d}"
              f"  rungs {len(rows)}  wins {sum(r['pay'] for r in rows)}  imp {sum(r['imp'] for r in rows):.1f}"
              f"  fav {('%+.1fc' % (100*pc[k])) if k in pc else 'n/a'}")
    nr = sum(len(v) for v in o45.values())
    print(f"  rungs {nr}  longshot wins {sum(r['pay'] for v in o45.values() for r in v)}"
          f"  implied {sum(r['imp'] for v in o45.values() for r in v):.1f}")
    summ(pc, "OOS favourite taker")


if __name__ == "__main__":
    main()
