"""LONGSHOT-008 supply count: non-earnings "mention" legs in every synced engine frame (read-only).

Counts, per frame in data/snaps/*/*.json.gz, the markets with cat == "mentions" whose series is NOT an
earnings-call family (KXEARNINGSMENTION*, KXMENTIONEARN*): total legs, two-sided legs, and legs whose
YES mid sits in the 3-25c band. Prints every frame that holds one, with the legs.

Usage: python3 pods/P1/audits/LONGSHOT-008_mention_frames.py
"""
import glob, gzip, json, time

EARN = ("KXEARNINGSMENTION", "KXMENTIONEARN")


def main():
    files = sorted(glob.glob("data/snaps/*/*.json.gz"))
    tot = hit = band = 0
    series = {}
    for f in files:
        d = json.load(gzip.open(f))
        rows = [v for v in d["markets"] if v.get("cat") == "mentions" and not v["series"].startswith(EARN)]
        tot += 1
        if not rows:
            continue
        hit += 1
        legs = []
        for v in rows:
            series[v["series"]] = series.get(v["series"], 0) + 1
            yb, ya = v.get("yb"), v.get("ya")
            inb = bool(yb and ya and 0.03 <= (yb + ya) / 2 <= 0.25)
            band += inb
            legs.append(f"{v['id'].split('-')[-1]} {yb}/{ya} v24={round(v.get('vol24') or 0)}{' *' if inb else ''}")
        print(time.strftime("%Y-%m-%d %H:%M", time.gmtime(d["ts"])), "|", "; ".join(legs))
    print(f"frames {tot}; frames with a non-earnings mention leg {hit}; leg-frames by series {series}; "
          f"in-band (3-25c two-sided mid) leg-frames {band}  (* = in band)")


if __name__ == "__main__":
    main()
