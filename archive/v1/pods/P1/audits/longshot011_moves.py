"""LONGSHOT-011 exposure check (LESSONS P3-01 / P1-01): how far do prop tail prices jump between slow ticks before
tip, and when? (read-only)

For every prop leg that sits in the 3-20c YES-mid band at the earlier of two consecutive frames, both frames before
the scheduled start (close - 48 h), two-sided and at most 5c wide at both frames (the
LP leaves the prop books for ~1.5 h around 08:40-10:10Z, a liquidity gap, not news), record the change in the YES ask (the price at which a YES taker
lifts a resting NO bid) and in the mid, bucketed by hours before start. A YES-ask rise of k cents across a step is
what a resting join-the-touch NO bid would have been filled into, marked k cents against it.
Usage: python3 pods/P1/audits/longshot011_moves.py > pods/P1/audits/longshot011_moves.out.txt
"""
import collections, glob, gzip, json, re, statistics

PROP = re.compile(r"^KX(NBA(PTS|REB|AST|3PT)|NFL(TD|PASSYDS|RSHYDS|RECYDS|REC))$")
BUCKETS = ((12, 999), (6, 12), (3, 6), (1.5, 3), (0, 1.5))


def main():
    prev = {}
    steps = collections.defaultdict(list)   # (league, bucket) -> [(d_ask, d_mid, gap_min, ticker)]
    vol = collections.Counter()              # (league, bucket) -> contracts traded on in-band legs (any book)
    wide = collections.Counter()             # (league, bucket) -> in-band informative book that went > 5c wide
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        d = json.load(gzip.open(f))
        ts = d["ts"]
        cur = {}
        for m in d["markets"]:
            if not PROP.match(m["series"]) or m.get("yb") is None or m.get("ya") is None or not m["yb"]:
                continue
            cur[m["id"]] = (ts, m)
        for t, (ts1, m1) in cur.items():
            if t not in prev:
                continue
            ts0, m0 = prev[t]
            start = m1["close"] - 48 * 3600
            if ts1 >= start or ts1 - ts0 > 45 * 60:
                continue
            mid0 = (m0["yb"] + m0["ya"]) / 2
            h = (start - ts1) / 3600
            b = next(bk for bk in BUCKETS if bk[0] <= h < bk[1])
            lg = "NBA" if m1["series"].startswith("KXNBA") else "NFL"
            if 0.03 <= mid0 <= 0.20:
                vol[(lg, b)] += max(0.0, (m1.get("vol") or 0) - (m0.get("vol") or 0))
                if m0["ya"] - m0["yb"] <= 0.05 < m1["ya"] - m1["yb"]:
                    wide[(lg, b)] += 1
            if not 0.03 <= mid0 <= 0.20 or max(m0["ya"] - m0["yb"], m1["ya"] - m1["yb"]) > 0.05:   # informative books only (a listing
                continue                                                    # template repricing is not news)
            steps[(lg, b)].append((m1["ya"] - m0["ya"], (m1["yb"] + m1["ya"]) / 2 - mid0, (ts1 - ts0) / 60, t[2:]))
        prev = cur
    print("30-min steps of in-band (3-20c) prop legs before the scheduled start; d_ask = change in YES ask (cents)")
    print(f"{'lg':4s} {'h before start':14s} {'steps':>6s} {'gap min':>7s} {'sd d_mid':>8s} {'ask +2c':>8s} {'ask +5c':>8s} "
          f"{'ask +10c':>8s} {'mean rise|>=2c':>14s}")
    for lg in ("NBA", "NFL"):
        for b in BUCKETS:
            s = steps.get((lg, b), [])
            if len(s) < 2:
                print(f"{lg:4s} {str(b):14s} {len(s):6d}")
                continue
            up2 = [x[0] for x in s if x[0] >= 0.0199]
            print(f"{lg:4s} {str(b):14s} {len(s):6d} {statistics.median(x[2] for x in s):7.0f} "
                  f"{statistics.pstdev(x[1] for x in s) * 100:8.2f} {len(up2) / len(s):8.1%} "
                  f"{sum(x[0] >= 0.0499 for x in s) / len(s):8.1%} {sum(x[0] >= 0.0999 for x in s) / len(s):8.1%} "
                  f"{(statistics.mean(up2) * 100 if up2 else 0):14.1f}")
    print("\nvolume traded on in-band legs (lifetime vol deltas between consecutive frames) and informative books that")
    print("went >5c wide (LP pulled or widened) by hours before start:")
    for lg in ("NBA", "NFL"):
        tot = sum(v for k, v in vol.items() if k[0] == lg) or 1
        print(f"  {lg}: " + "; ".join(f"{b}: {vol[(lg, b)]:,.0f} ({vol[(lg, b)] / tot:.0%}), widened {wide[(lg, b)]}" for b in BUCKETS))
    big = sorted((x for v in steps.values() for x in v), key=lambda x: -x[0])[:10]
    print("\nlargest pre-start YES-ask rises:", [(x[3], round(x[0], 2)) for x in big])


if __name__ == "__main__":
    main()
