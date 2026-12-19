"""LONGSHOT-011 capacity and power: how many contracts could a join-the-touch post-only NO on prop tail legs
plausibly get, and how many fills a test needs (read-only).

Input: pods/P1/audits/longshot011_legs.csv (from longshot011_supply.py) and data/snaps frames.
Pre-game volume per leg = lifetime `vol` at the last pre-pull observation minus `vol` at the first observation
inside the window [start - 26 h, start - 1.5 h] (0 if the leg first appears inside it; snaps keep only vol24 > 0,
so a leg's first sighting may be after its first trades: this is an upper bound on the window volume).
Fill bound under the engine's queue model (STRATEGY_GUIDE §3: prints at our price first consume the displayed
queue ahead, each print counts at 50%): fills <= max(0, 0.5 * V_at_our_price - Q_ahead), with V_at_our_price <=
pre-game volume (all of it, i.e. an upper bound; on a 1c book roughly half the prints are YES-taker lifts at the ask).
Usage: python3 pods/P1/audits/longshot011_capacity.py > pods/P1/audits/longshot011_capacity.out.txt
"""
import collections, csv, glob, gzip, json, math, statistics

PULL_H, WIN_H = 1.5, 26.0


def main():
    legs = {r["ticker"]: r for r in csv.DictReader(open("pods/P1/audits/longshot011_legs.csv"))}
    first, last = {}, {}
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        ts = d["ts"]
        for m in d["markets"]:
            t = m["id"][2:]
            if t not in legs:
                continue
            start = m["close"] - 48 * 3600
            if start - WIN_H * 3600 <= ts <= start - PULL_H * 3600:
                first.setdefault(t, (ts, m.get("vol") or 0, m.get("vol24") or 0))
                last[t] = (ts, m.get("vol") or 0, m.get("yas") or 0, m.get("ya"))
    rows = []
    for t, r in legs.items():
        if t not in first:
            continue
        v = max(0.0, last[t][1] - first[t][1])
        # if the leg's lifetime volume at first sighting is all inside the window (listed ~28 h before tip), count it
        v_alt = last[t][1]
        q = last[t][2]
        rows.append(dict(t=t, series=r["series"], game=r["game"], mid=float(r["mid"]), ya=float(r["ya"]), v=v,
                         v_life=v_alt, q=q, fill_ub=max(0.0, 0.5 * v_alt - q)))
    for lg in ("KXNBA", "KXNFL"):
        rs = [x for x in rows if x["series"].startswith(lg) and "FIRSTTD" not in x["series"] and not x["series"].endswith("PROT")]
        if not rs:
            continue
        games = sorted({x["game"] for x in rs})
        print(f"== {lg} threshold props, in-band pre-game legs: {len(rs)} on {len(games)} games ==")
        print(f"  window volume (vol delta) median {statistics.median(x['v'] for x in rs):.0f}, sum {sum(x['v'] for x in rs):,.0f}")
        print(f"  lifetime volume at pull median {statistics.median(x['v_life'] for x in rs):.0f}, sum {sum(x['v_life'] for x in rs):,.0f}")
        print(f"  NO-bid queue at pull median {statistics.median(x['q'] for x in rs):.0f}")
        nz = [x for x in rs if x["fill_ub"] > 0]
        fub = sum(x["fill_ub"] for x in rs)
        print(f"  legs where 0.5*lifetime volume exceeds the queue: {len(nz)}/{len(rs)}; fill upper bound sum "
              f"{fub:,.0f} contracts ({fub / len(games):,.0f}/game)")
        # cap at the per-market limit for a $5,000 bot at half allocation in a $100k-ish pod: worst loss <= $500 per market
        capped = sum(min(x["fill_ub"], 500 / (1 - x["ya"])) for x in rs)
        print(f"  same, capped at a $500 worst loss per market: {capped:,.0f} contracts ({capped / len(games):,.0f}/game)")
        top = sorted(rs, key=lambda x: -x["fill_ub"])[:6]
        print("  largest bounds:", [(x["t"], round(x["mid"], 3), round(x["v_life"]), round(x["q"]), round(x["fill_ub"])) for x in top])
        # edge needed / power
        y = statistics.mean(x["mid"] for x in rs)
        sd = math.sqrt(y * (1 - y))
        print(f"  mean YES mid {y:.3f}; per-contract SD of the NO payoff {sd * 100:.1f}c")
        for e in (0.005, 0.01, 0.02):
            n = (2 * sd / e) ** 2
            print(f"    independent fills to see +{e * 100:.1f}c at 2 SE: {n:,.0f}")
    print("\nNote: fills inside one player-game (one subject) and one game are correlated; the honest n is closer to "
          "the number of player-games than to contracts.")


if __name__ == "__main__":
    main()
