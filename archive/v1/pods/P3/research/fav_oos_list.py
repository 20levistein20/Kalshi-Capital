"""List the out-of-sample closes the fav 45-90 rule needs, and the exact rungs to fetch (read-only).
P3, 2026-12-15 01Z, PM Ilse Varga.

The pre-registered rule (decisions.jsonl, 2026-12-13 23Z) needs >= 40 out-of-sample closes in the cell
tau 45-90 min, |d| 0.5-1.0 on KXBTCD/KXETHD. settled.json stops at 12-10, so OOS outcomes must be fetched with
the connector (get_market, public). This script uses the SAME pick and fit as fav_45_90.py (one snapshot's own
quotes, the latest 45-90 snapshot is replaced by the nearest-to-45 one), keeps closes that:
  - closed after the rule was registered (REG_TS) and at least 15 min before now (finalised),
  - are not already in settled.json or any pods/P3/research/*outcomes*.csv,
and prints each cell rung's market ticker. The fetch rows go to fav_oos_outcomes.csv as
  und,event,k_yes,k_no,source
where k_yes = the highest fetched threshold that settled YES (-inf if none) and k_no = the lowest that settled NO
(inf if none). outcome() in dvol_width_study.py only needs that interval for the fetched rungs.
Usage (repo root): python3 pods/P3/research/fav_oos_list.py [--tickers]
"""
import collections, csv, glob, gzip, json, math, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dvol_width_study import ROOT, hour_key, strike_of, settlement_intervals, probit_fit  # noqa: E402

SER = {"KXBTCD": "BTC", "KXETHD": "ETH"}
REG_TS = 1797202327          # decisions.jsonl ts of the fav 45-90 pre-registration (2026-12-13 ~23:32Z)


def known_closes():
    k = set()
    for f in glob.glob(os.path.join(HERE, "*outcomes*.csv")):
        for r in csv.DictReader(open(f)):
            if r.get("und") and r.get("event"):
                k.add((r["und"], r["event"]))
    return k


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
            close = float(mk[0]["close"])
            tau = close - ts
            if not (45 * 60 < tau <= 90 * 60):
                continue
            und, hk = hour_key(eid)
            if (und, hk) in pick and pick[(und, hk)][0] <= tau:
                continue
            pts, rungs = [], []
            for m in mk:
                yb, ya, st = m.get("yb"), m.get("ya"), strikes.get(m["id"])
                if not st or st[0] != "T":
                    continue
                rungs.append((m["id"], st))
                if yb is None or ya is None or yb <= 0 or ya >= 1 or ya - yb > 0.10 + 1e-9:
                    continue
                pts.append((st[1], (yb + ya) / 2))
            fit = probit_fit(pts, 0.03, 3)
            if fit:
                pick[(und, hk)] = (tau, ts, close, fit[0], fit[1], rungs)
    iv, _ = settlement_intervals(settled, strikes)
    known = known_closes() | {k for k, v in iv.items() if v[2] > 0}
    now = time.time()
    rows, skipped = [], collections.Counter()
    for (und, hk), (tau, ts, close, lnm, sig, rungs) in sorted(pick.items(), key=lambda x: x[1][2]):
        if close <= REG_TS:
            skipped["closed before registration"] += 1
            continue
        if close > now - 15 * 60:
            skipped["not finalised yet"] += 1
            continue
        if (und, hk) in known:
            skipped["outcome already on file"] += 1
            continue
        cell = [mid for mid, st in rungs if 0.5 <= abs((math.log(st[1]) - lnm) / sig) < 1.0]
        if not cell:
            skipped["no rung at |d| 0.5-1.0"] += 1
            continue
        rows.append((und, hk, close, ts, cell))
    print(f"OOS closes to fetch: {len(rows)}  rungs {sum(len(r[4]) for r in rows)}  skipped {dict(skipped)}")
    for und, hk, close, ts, cell in rows:
        tick = " ".join(m[2:] for m in cell)
        print(f"  {und} {hk}  close {time.strftime('%m-%d %H:%M', time.gmtime(close))}"
              f"  snap {time.strftime('%H:%M', time.gmtime(ts))}  {tick if '--tickers' in sys.argv else len(cell)}")


if __name__ == "__main__":
    main()
