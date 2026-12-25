"""PART 1: the market's quote over its recorded life, collapsed into runs of identical (yb, ya, nb, na) with sizes. Read-only."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *   # noqa

fr = [f for f in frames() if any(m["id"] == RACE for m in f["markets"])]
runs = []
for f in fr:
    m = next(x for x in f["markets"] if x["id"] == RACE)
    q = (m.get("yb"), m.get("ya"), m.get("nb"), m.get("na"))
    if runs and runs[-1]["q"] == q:
        runs[-1]["n"] += 1
        runs[-1]["to"] = f["ts"]
        runs[-1]["last"] = m.get("last")
    else:
        runs.append(dict(q=q, n=1, frm=f["ts"], to=f["ts"], last=m.get("last"), ybs=m.get("ybs"), yas=m.get("yas"), oi=m.get("oi"), v24=m.get("vol24")))
print("quote runs (YES bid / YES ask / NO bid / NO ask; '-' = no resting order on that side). ya size* = YES ask size at the first frame of the run")
print("%-13s %-13s %3s  %5s %5s %5s %5s  %7s %8s %6s %7s" % ("from", "to", "n", "yb", "ya", "nb", "na", "last", "ya size*", "oi", "vol24"))
fx = lambda x: "-" if x is None else "%.2f" % x
for r in runs:
    print("%-13s %-13s %3d  %5s %5s %5s %5s  %7s %8.1f %6.0f %7.1f" % (utc(r["frm"]), utc(r["to"]), r["n"], *[fx(x) for x in r["q"]], fx(r["last"]), r["yas"], r["oi"], r["v24"]))
print("\nframes with a YES bid: %d of %d (last one %s); frames with a NO ask: %d" % (
    sum(1 for r in runs if r["q"][0] is not None for _ in range(r["n"])), len(fr),
    utc(max(r["to"] for r in runs if r["q"][0] is not None)), sum(1 for r in runs if r["q"][3] is not None for _ in range(r["n"]))))
yas = [r["q"][1] for r in runs for _ in range(r["n"])]
print("YES ask range over life: %.2f .. %.2f" % (min(yas), max(yas)))
