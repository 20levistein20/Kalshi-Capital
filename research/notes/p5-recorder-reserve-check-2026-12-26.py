#!/usr/bin/env python3
"""p5-recorder-reserve-check-2026-12-26: did recorder.reserve_extra (Engineering, 12-26 ~13:00Z) raise the share of P5 path
rungs that appear in every 30-minute frame, and is the near-close recorder (engine/fine.py) idle because it is broken or because
nothing closes within 3 h on a Saturday? Read-only on data/. Run: python3 -I research/notes/p5-recorder-reserve-check-2026-12-26.py"""
import glob, gzip, json, os, collections, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = os.path.join(ROOT, "data")
P5 = json.load(open(os.path.join(ROOT, "config", "fund.json")))["universe"]["series_by_pod"]["P5"]
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")
CUT = dt.datetime(2026, 12, 26, 13, 0, tzinfo=dt.timezone.utc).timestamp()
fr = []
for f in sorted(glob.glob(os.path.join(D, "snaps", "2026-12-2[56]", "*.json.gz"))):
    j = json.load(gzip.open(f, "rt")); fr.append((j["ts"], j["markets"]))
fr.sort(key=lambda x: x[0])
pre = [x for x in fr if x[0] < CUT and x[0] >= CUT - 12 * 3600]       # 12 h before
post = [x for x in fr if x[0] >= CUT + 1800]                          # after the first full tick since
print(f"frames: pre {len(pre)} ({iso(pre[0][0])}..{iso(pre[-1][0])}), post {len(post)} ({iso(post[0][0])}..{iso(post[-1][0])})")
def stats(F):
    per = collections.defaultdict(list)       # id -> frames present
    for k, (ts, ms) in enumerate(F):
        for m in ms:
            if m["series"] in P5:
                per[m["id"]].append(k)
    rows = [len(v) for v in per.values()]
    return per, sum(len(ms) for ts, ms in F if True) , rows
for name, F in (("pre", pre), ("post", post)):
    per, _, rows = stats(F)
    n = len(F)
    full = sum(1 for v in per.values() if len(v) == n)
    part = sum(1 for v in per.values() if 0 < len(v) < n)
    avg = sum(len(ms) for _, ms in [(0, [m for m in ms if m["series"] in P5]) for ts, ms in F]) / n
    print(f"{name}: distinct P5 ids {len(per)}, present in all {n} frames {full}, flicker {part}, mean P5 rows/frame {avg:.1f}")
print("\nper series, mean rows/frame pre -> post, distinct ids pre -> post")
for s in P5:
    a = [sum(1 for m in ms if m["series"] == s) for _, ms in pre]; b = [sum(1 for m in ms if m["series"] == s) for _, ms in post]
    ia = {m["id"] for _, ms in pre for m in ms if m["series"] == s}; ib = {m["id"] for _, ms in post for m in ms if m["series"] == s}
    print(f"  {s:16s} {sum(a)/len(a):6.1f} -> {sum(b)/len(b):6.1f}   ids {len(ia):3d} -> {len(ib):3d}")
# near-close supply: markets closing within 3 h by frame, last 36 h
print("\nmarkets closing within 3 h of the frame (any series, quoted both-or-either side), by frame hour")
byh = collections.Counter()
for ts, ms in fr:
    k = sum(1 for m in ms if 0 < (m.get("close") or 0) - ts <= 3 * 3600 and (m.get("yb") is not None or m.get("ya") is not None))
    byh[iso(ts)[:8]] = max(byh[iso(ts)[:8]], k)
print(dict(byh))
h = json.load(open(os.path.join(D, "health.json")))
print("health.stats.fine:", h["stats"].get("fine"), "| tick", h["tick"], h["iso"])
import time
nxt = []
for ts, ms in fr[-1:]:
    cl = sorted({(m.get("close"), m["series"]) for m in ms if (m.get("close") or 0) > ts and (m.get("yb") is not None or m.get("ya") is not None)})
    print("next closes after the last frame:", [(iso(c), s) for c, s in cl[:6]])
