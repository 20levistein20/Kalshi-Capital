"""P3 read-only study: is the KXBTCY year-end bracket ladder consistent with its own touch siblings (KXBTCMINY)?

Bounds and reference used (all from ONE snapshot, so no spot/vol input and no look-ahead):
  * model-free: P(BTC touches below K before Jan 1) >= P(S_T < K).
  * reflection (driftless log-price, continuous monitoring): P(touch < K) ~= 2 P(S_T < K), so the bracket
    [K1, K2) ~= (touch(K2) - touch(K1)) / 2. Jumps that gap down and stay push the ratio toward 1, minute
    sampling lowers touch a little; so this is a reference, not an identity.
  * the book's own conditional persistence P(S_T < K) / touch(K) where the lower ladder is complete.
Usage: python3 pods/P3/research/year_ladder_touch.py      (reads data/snaps, writes nothing)
"""
import glob, gzip, json, re, statistics
from datetime import datetime, timezone

LOWS = (20000, 25000, 30000, 35000)          # bracket lower bounds below the money


def mid(m):
    b, a = m.get("yb"), m.get("ya")
    return None if b is None or a is None else (b + a) / 2


def load(f):
    d = json.load(gzip.open(f))
    br, below20, touch, touchmon = {}, None, {}, {}
    for m in d["markets"]:
        s, i = m["series"], m["id"]
        if s == "KXBTCY":
            mb = re.search(r"-B(\d+)$", i)
            if mb:
                br[int(mb.group(1)) - 2500] = m
            elif i.endswith("-T20000.00"):
                below20 = m
        elif s == "KXBTCMINY":
            k = re.search(r"-(\d+)\.00$", i)
            if k:
                touch[int(k.group(1))] = m
        elif s == "KXBTCMINMON":
            k = re.search(r"-(\d+)00$", i)
            if k:
                touchmon[int(k.group(1))] = m
    return d["ts"], br, below20, touch, touchmon


def main():
    gap_rows, cdf_rows = [], []
    for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
        ts, br, below20, touch, touchmon = load(f)
        # 1) bracket vs reflection value, wherever both bounding touch rungs exist
        for lo in LOWS:
            hi = lo + 5000
            if lo in br and lo in touch and hi in touch:
                tl, th, b = mid(touch[lo]), mid(touch[hi]), br[lo]
                if None in (tl, th) or b.get("yb") is None:
                    continue
                gap_rows.append((ts, lo, b["yb"], b.get("ya"), int(b.get("ybs") or 0), (th - tl) / 2))
        # 2) conditional persistence where the lower ladder is complete
        if below20 is not None and all(k in br for k in LOWS) and 35000 in touch and 40000 in touch:
            ps = [mid(below20)] + [mid(br[k]) for k in LOWS]
            t35, t40 = mid(touch[35000]), mid(touch[40000])
            if None not in ps and None not in (t35, t40):
                c35, c40 = sum(ps[:4]), sum(ps)
                tm = mid(touchmon[35000]) if 35000 in touchmon else None
                cdf_rows.append((ts, c35, c40, t35, t40, tm))

    hm = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d %H:%M")
    print("== 1) bracket YES bid vs reflection value (touch(hi) - touch(lo)) / 2")
    for lo in LOWS:
        rs = [r for r in gap_rows if r[1] == lo]
        if not rs:
            print(f"B{lo // 1000}-{lo // 1000 + 5}k: no snapshot has both touch rungs")
            continue
        print(f"B{lo // 1000}-{lo // 1000 + 5}k: {len(rs)} snapshots {hm(rs[0][0])} .. {hm(rs[-1][0])}")
        for ts, _, yb, ya, ybs, refl in rs:
            print(f"   {hm(ts)}  bid {yb:.3f} ask {ya if ya is None else f'{ya:.3f}'} (bid size {ybs:>5})"
                  f"  refl {refl:.4f}  bid-refl {yb - refl:+.4f}")
        g = [r[2] - r[5] for r in rs]
        print(f"   bid - refl: mean {statistics.mean(g):+.4f}  min {min(g):+.4f}  max {max(g):+.4f}"
              "  (serially dependent snapshots of one book, not independent events)")
    print("\n== 2) conditional persistence P(S_T<K)/touch(K) (reflection ~0.5; 1.0 = every touch stays below)")
    for ts, c35, c40, t35, t40, tm in cdf_rows:
        print(f"   {hm(ts)}  P(<35k) {c35:.3f} / touch35 {t35:.3f} = {c35 / t35:.2f}   "
              f"P(<40k) {c40:.3f} / touch40 {t40:.3f} = {c40 / t40:.2f}   MINMON35 {tm}")
    if cdf_rows:
        print(f"   mean 35k {statistics.mean(r[1] / r[3] for r in cdf_rows):.2f}, "
              f"40k {statistics.mean(r[2] / r[4] for r in cdf_rows):.2f}, n {len(cdf_rows)}")


if __name__ == "__main__":
    main()
