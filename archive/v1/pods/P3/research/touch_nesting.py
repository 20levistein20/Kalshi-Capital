"""P3 read-only study: are Kalshi's BTC/ETH touch markets consistent with the nested touch and terminal markets
priced by OTHER crowds? Kalshi against Kalshi, every comparison inside ONE snapshot (no spot, no vol, no look-ahead).

Model-free relations (all lockable when violated at the touch):
  N) nested horizon, same strike: KXBTCMINY(K) ("below K before Jan 1 00:00 ET", strikes not yet hit) and
     KXBTCMINMON(K) ("below K through Dec 31 11:59 PM ET") resolve on the same remaining path (1 minute apart),
     so YES prices should be equal. Lock gross = bid(A) - ask(B).
  T) touch >= terminal: if BTC's Jan 1 00:00 60-s average is >= K, the BRTI was >= K in December, so
     MAXMON(K) >= P(S_T >= K) >= sum of KXBTCY bracket YES bids wholly above K (a subset is a valid lower bound
     AND a valid lock: buy MAXMON YES at its ask, buy NO on each of those brackets). Same below K for MINMON/MINY.
  D) touch >= earlier terminal: KXBTCD (daily close in December) P(> K) <= MAXMON(K); KXBTCPRICE-K-<date in Dec>
     ("below K on date") <= MINMON(K) and MINY(K).
Reported: violations of the bid-side bound, and the slack (touch ask - bound) distribution, per relation.
Usage: python3 pods/P3/research/touch_nesting.py     (reads data/snaps, writes nothing)
"""
import glob, gzip, json, re, statistics
from datetime import datetime, timezone

DEC31 = 1798779600.0                           # 2027-01-01 05:00Z (Jan 1 00:00 ET)


def fee(p):
    """Kalshi taker fee per contract at price p (0.07 p (1-p), rounded up to the cent), for a net-of-fee lock."""
    import math
    return math.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100 if p and 0 < p < 1 else 0.0


def load(f):
    d = json.load(gzip.open(f))
    out = {"ts": d["ts"], "miny": {}, "minmon": {}, "maxmon": {}, "y": {}, "d": {}, "px": {},
           "eminy": {}, "emaxmon": {}}
    for m in d["markets"]:
        s, i = m["series"], m["id"]
        if s == "KXBTCMINY" and (k := re.search(r"-(\d+)\.00$", i)):
            out["miny"][int(k.group(1))] = m
        elif s == "KXBTCMINMON" and (k := re.search(r"-(\d+)00$", i)):
            out["minmon"][int(k.group(1))] = m
        elif s == "KXBTCMAXMON" and (k := re.search(r"-(\d+)00$", i)):
            out["maxmon"][int(k.group(1))] = m
        elif s == "KXBTCY" and (k := re.search(r"-B(\d+)$", i)):
            out["y"][int(k.group(1))] = m                       # centre; bracket [c-2500, c+2500)
        elif s == "KXBTCD" and m.get("close") and m["close"] <= DEC31 and (k := re.search(r"-T(\d+)\.99$", i)):
            out["d"][(m["close"], int(k.group(1)) + 1)] = m     # "above K-0.01" == ">= K"
        elif s == "KXBTCPRICE" and m.get("close") and m["close"] <= DEC31 and (k := re.search(r"-(\d+)-", i)):
            out["px"][int(k.group(1))] = m
        elif s == "KXETHMINY":
            out["eminy"][i] = m
        elif s == "KXETHMAXMON":
            out["emaxmon"][i] = m
    return out


def main():
    rows = {"N": [], "T_max": [], "T_min_mon": [], "T_min_y": [], "D_max": [], "D_min": []}
    files = sorted(glob.glob("data/snaps/*/*.json.gz"))
    for f in files:
        s = load(f)
        ts = s["ts"]
        # N) nested horizon
        for k in sorted(set(s["miny"]) & set(s["minmon"])):
            a, b = s["miny"][k], s["minmon"][k]
            if None in (a.get("yb"), a.get("ya"), b.get("yb"), b.get("ya")):
                continue
            g1 = a["yb"] - b["ya"]                              # sell MINY, buy MINMON
            g2 = b["yb"] - a["ya"]
            rows["N"].append((ts, k, max(g1, g2), (a["yb"] + a["ya"]) / 2 - (b["yb"] + b["ya"]) / 2,
                              max(g1 - fee(a["yb"]) - fee(b["ya"]), g2 - fee(b["yb"]) - fee(a["ya"]))))
        # T) touch >= terminal, from KXBTCY brackets wholly beyond K
        for k, m in s["maxmon"].items():
            legs = [y for c, y in s["y"].items() if c - 2500 >= k and y.get("yb") is not None]
            if m.get("ya") is not None and legs:
                bound = sum(y["yb"] for y in legs)
                net = bound - m["ya"] - fee(m["ya"]) - sum(fee(y["yb"]) for y in legs)
                rows["T_max"].append((ts, k, bound - m["ya"], m["ya"] - bound, net, len(legs)))
        for key, book in (("T_min_mon", s["minmon"]), ("T_min_y", s["miny"])):
            for k, m in book.items():
                legs = [y for c, y in s["y"].items() if c + 2500 <= k and y.get("yb") is not None]
                if m.get("ya") is not None and legs:
                    bound = sum(y["yb"] for y in legs)
                    net = bound - m["ya"] - fee(m["ya"]) - sum(fee(y["yb"]) for y in legs)
                    rows[key].append((ts, k, bound - m["ya"], m["ya"] - bound, net, len(legs)))
        # D) earlier terminal <= touch
        for (close, k), m in s["d"].items():
            t = s["maxmon"].get(k)
            if t is not None and t.get("ya") is not None and m.get("yb") is not None:
                rows["D_max"].append((ts, k, m["yb"] - t["ya"], t["ya"] - m["yb"], None, 1))
        for k, m in s["px"].items():
            for book in (s["minmon"], s["miny"]):
                t = book.get(k)
                if t is not None and t.get("ya") is not None and m.get("yb") is not None:
                    rows["D_min"].append((ts, k, m["yb"] - t["ya"], t["ya"] - m["yb"], None, 1))

    hm = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M")
    print(f"{len(files)} snapshots {hm(load(files[0])['ts'])} .. {hm(load(files[-1])['ts'])}\n")
    r = rows["N"]
    print("== N) KXBTCMINY(K) vs KXBTCMINMON(K), same strike, same remaining path")
    for k in sorted({x[1] for x in r}):
        rk = [x for x in r if x[1] == k]
        print(f"  K={k:>6}: {len(rk):>3} snaps  best lock gross max {max(x[2] for x in rk):+.3f}"
              f"  (>0 in {sum(x[2] > 1e-9 for x in rk)})  net-of-taker-fees max {max(x[4] for x in rk):+.3f}"
              f"  mid diff mean {statistics.mean(x[3] for x in rk):+.4f}"
              f" range [{min(x[3] for x in rk):+.3f}, {max(x[3] for x in rk):+.3f}]")
    for key, lab in (("T_max", "MAXMON(K) ask vs sum of KXBTCY bracket bids >= K"),
                     ("T_min_mon", "MINMON(K) ask vs sum of KXBTCY bracket bids < K"),
                     ("T_min_y", "MINY(K) ask vs sum of KXBTCY bracket bids < K"),
                     ("D_max", "MAXMON(K) ask vs KXBTCD (Dec daily) P(>=K) bid"),
                     ("D_min", "MINMON/MINY(K) ask vs KXBTCPRICE (Dec date) P(<K) bid")):
        r = rows[key]
        print(f"\n== {key}) {lab}")
        if not r:
            print("  no snapshot has both sides")
            continue
        for k in sorted({x[1] for x in r}):
            rk = [x for x in r if x[1] == k]
            sl = [x[3] for x in rk]
            nets = [x[4] for x in rk if x[4] is not None]
            print(f"  K={k:>6}: {len(rk):>4} obs  violations (bound > touch ask) {sum(x[2] > 1e-9 for x in rk):>3}"
                  f"  slack touch-bound mean {statistics.mean(sl):+.3f} min {min(sl):+.3f} max {max(sl):+.3f}"
                  + (f"  best net lock {max(nets):+.3f} (legs {rk[0][5]})" if nets else ""))


if __name__ == "__main__":
    main()
