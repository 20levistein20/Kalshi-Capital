"""Scheduled-macro hours on crypto hourly ladders (read-only). Does the Kalshi book widen for an hour that
contains a scheduled US macro release (FOMC statement Wed 2026-12-09 19:00Z = 14:00 ET; CPI Thu 2026-12-10
13:30Z = 08:30 ET), and did the settled move land outside the book's own distribution?

Method: for every snapshot and KXBTCD/KXETHD hourly event, probit-fit the threshold ladder (dvol_width_study's
probit_fit: two-sided rungs, spread <= 10c, 3-97c, >= 3 rungs) -> (ln m, sigma). Annualise: iv = sigma /
sqrt(tau / 365 d). Event hours: close 26DEC0915 (15:00 ET, holds the FOMC statement and press conference) and
26DEC1009 (09:00 ET, holds CPI). Compare each with the same tau bucket in every other hour and with the same
clock hour on the other day. Realised: z = (ln S - ln m) / sigma with S the midpoint of the settled interval
(sibling-inferred, as in dvol_width_study), only when that interval is narrower than sigma/2 in log terms.
Inputs never written: data/snaps, data/meta/settled.json. Usage: python3 pods/P3/research/macro_hour_width.py
"""
import collections, glob, gzip, json, math, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dvol_width_study import ROOT, YEAR, hour_key, strike_of, settlement_intervals, probit_fit, hm  # noqa: E402

EVENT_HOURS = {"26DEC0915": "FOMC 19:00Z", "26DEC1009": "CPI 13:30Z"}
SER = {"KXBTCD": "BTC", "KXETHD": "ETH"}


def main():
    settled = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    strikes, fits = {}, []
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
            if not (0 < tau <= 75 * 60):
                continue
            pts = []
            for m in mk:
                yb, ya, st = m.get("yb"), m.get("ya"), strikes.get(m["id"])
                if yb is None or ya is None or not st or st[0] != "T" or yb <= 0 or ya >= 1 or ya - yb > 0.10 + 1e-9:
                    continue
                pts.append((st[1], (yb + ya) / 2))
            fit = probit_fit(pts, 0.03, 3)
            if not fit:
                continue
            lnm, sig, n = fit
            und, hk = hour_key(eid)
            fits.append(dict(und=und, hk=hk, ts=ts, tau=tau, lnm=lnm, sig=sig, iv=sig / math.sqrt(tau / YEAR), n=n))
    iv, _ = settlement_intervals(settled, strikes)
    print(f"fits: {len(fits)} (tau <= 75 min) over {len({(f['und'], f['hk']) for f in fits})} underlying-closes, "
          f"{hm(min(f['ts'] for f in fits))}..{hm(max(f['ts'] for f in fits))} UTC")
    for b_lo, b_hi in ((5, 30), (30, 75)):
        print(f"\n== tau {b_lo}-{b_hi} min: book-implied annualised vol (probit sigma / sqrt(tau))")
        for und in ("BTC", "ETH"):
            rows = [f for f in fits if f["und"] == und and b_lo * 60 < f["tau"] <= b_hi * 60]
            base = [f["iv"] for f in rows if f["hk"] not in EVENT_HOURS]
            if len(base) < 4:
                continue
            q = statistics.quantiles(base, n=10)
            print(f"  {und} other hours: n {len(base)} median {statistics.median(base):.0%} p10 {q[0]:.0%} p90 {q[-1]:.0%}")
            for hk, lab in EVENT_HOURS.items():
                ev = [f for f in rows if f["hk"] == hk]
                same = [f["iv"] for f in rows if f["hk"][-2:] == hk[-2:] and f["hk"] != hk]
                for f in ev:
                    rank = sum(x <= f["iv"] for x in base) / len(base)
                    print(f"  {und} {hk} ({lab}) snap {hm(f['ts'])} tau {f['tau']/60:.0f}m iv {f['iv']:.0%} "
                          f"pct-rank {rank:.0%} | same clock hour other day {', '.join(f'{x:.0%}' for x in same) or '-'}")
    print("\n== realised: z = (ln S - ln m)/sigma at the last fit 30-75 min before close (settled, narrow interval)")
    zs = collections.defaultdict(list)
    for key in sorted({(f["und"], f["hk"]) for f in fits}):
        if key not in iv or not iv[key][3]:
            continue
        lo, hi = iv[key][0], iv[key][1]
        cand = [f for f in fits if (f["und"], f["hk"]) == key and 30 * 60 < f["tau"] <= 75 * 60]
        if not cand or not (math.isfinite(lo) and math.isfinite(hi)):
            continue
        f = min(cand, key=lambda r: r["tau"])
        if math.log(hi / lo) > f["sig"] / 2:
            continue
        z = (math.log((lo + hi) / 2) - f["lnm"]) / f["sig"]
        tag = EVENT_HOURS.get(key[1])
        zs["event" if tag else "other"].append(z)
        if tag:
            print(f"  {key[0]} {key[1]} ({tag}) z {z:+.2f} (S in [{lo:.0f}, {hi:.0f}], iv {f['iv']:.0%})")
    o = zs["other"]
    if o:
        print(f"  other hours: n {len(o)} mean |z| {statistics.fmean(abs(z) for z in o):.2f} (Gaussian 0.80), "
              f"share |z|>2 {sum(abs(z) > 2 for z in o)/len(o):.1%} (Gaussian 4.6%), sd {statistics.pstdev(o):.2f}")
    print("\n== P3-04 buys held to settlement, by close (fills x settled.json; locks included)")
    agg = collections.defaultdict(lambda: [0, 0.0])
    for fn in sorted(glob.glob(os.path.join(ROOT, "data", "fills", "*.jsonl"))):
        for line in open(fn):
            d = json.loads(line)
            if d.get("bot") != "P3-04" or d.get("side") != "buy" or d["inst"][:-2] not in settled:
                continue
            r = settled[d["inst"][:-2]][0]
            pay = r if d["inst"][-1] == "Y" else 1 - r
            a = agg[d["inst"].split("-")[1]]
            a[0] += d["qty"]; a[1] += d["qty"] * (pay - d["px"]) - (d.get("fee") or 0)
    blk = {"FOMC block 26DEC0913-0915 (18-20Z)": ("26DEC0913", "26DEC0914", "26DEC0915")}
    for lab, hks in blk.items():
        inb = sum(agg[h][1] for h in hks if h in agg)
        rest = [v[1] for h, v in agg.items() if h not in hks]
        print(f"  {lab}: {inb:+.2f} | other {len(rest)} closes: {sum(rest):+.2f} "
              f"(mean {statistics.fmean(rest):+.2f}, sd {statistics.pstdev(rest):.2f})")
    for h in sorted(agg):
        print(f"  {h} qty {agg[h][0]:.0f} pnl {agg[h][1]:+.2f}{'  <- ' + EVENT_HOURS[h] if h in EVENT_HOURS else ''}")


if __name__ == "__main__":
    main()
