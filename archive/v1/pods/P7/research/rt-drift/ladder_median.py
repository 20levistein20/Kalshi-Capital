"""EVENTS-005 shadow log helper (read-only on data/snaps). Ladder-implied median score m of a KXRT film.
m = score where linearly interpolated P(score > k) (mid of yb/ya) crosses 0.5, plus 0.5 ("above k" is strict).
Usage: python3 ladder_median.py FILM data/snaps/<day>/<HHMM>.json.gz [more snaps...]"""
import gzip, json, sys

def ladder(path, film):
    d = json.load(gzip.open(path))
    out = []
    for v in d["markets"]:
        if v.get("event") != f"K:KXRT-{film}":
            continue
        k = int(v["id"].rsplit("-", 1)[1])
        yb, ya = v.get("yb"), v.get("ya")
        if yb is None or ya is None or ya <= 0:
            continue
        out.append((k, (yb + ya) / 2, yb, ya))
    return d.get("ts"), sorted(out)

def median(lad):
    for (k1, p1, *_), (k2, p2, *_) in zip(lad, lad[1:]):
        if p1 >= 0.5 > p2:
            return k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1) + 0.5
    return None

if __name__ == "__main__":
    film = sys.argv[1]
    for p in sys.argv[2:]:
        ts, lad = ladder(p, film)
        inband = sum(1 for _, m, *_ in lad if 0.10 <= m <= 0.90)
        print(p, ts, "m=%s" % (None if median(lad) is None else round(median(lad), 2)), "in-band strikes", inband,
              " ".join(f"{k}:{yb:.2f}/{ya:.2f}" for k, _, yb, ya in lad if 0.02 < _ < 0.98))
