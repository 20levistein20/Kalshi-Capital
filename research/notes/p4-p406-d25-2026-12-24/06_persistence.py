"""(6) Persistence: AAA gas prints (history csv to 12-21, settled rungs after) and what flat / drift persistence say for 12-28."""
import csv, datetime, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

pr = {datetime.date.fromisoformat(r["date"]): (float(r["lo"]), float(r["hi"]))
      for r in csv.DictReader(open(ROOT / "research" / "notes" / "p4-aaa-history-2026-12-22" / "gas_prints.csv"))}
br = {}
for mid, (pay, _ts) in H.SETTLED.items():
    g = G.parse_id(mid)
    if g and g[0] == G.DAILY:
        d = datetime.date.fromordinal(g[1])
        lo, hi = br.get(d, (0.0, 99.0))
        br[d] = (max(lo, g[2]), hi) if pay >= .5 else (lo, min(hi, g[2]))
for d, v in br.items():
    if d in pr and pr[d] != v:
        print("csv/settled differ", d, pr[d], v)
    pr[d] = v
days = sorted(pr)
mid = {d: sum(pr[d]) / 2 for d in days}
last = days[-1]
print(f"prints n={len(days)} {days[0]} .. {last}; contiguous={len(days) == (last - days[0]).days + 1}")
print("date        bracket          mid     change_c (from bracket mids, +/-0.5c)")
for i in range(len(days) - 8, len(days)):
    d = days[i]
    print(d, f"({pr[d][0]:.3f},{pr[d][1]:.3f}]  {mid[d]:.4f}  {100*(mid[d]-mid[days[i-1]]):+.1f}")
tgt = datetime.date(2026, 12, 28)
h = (tgt - last).days
print(f"\nforecasts for {tgt} (h={h} days) from last print {mid[last]:.4f}:")
print(f"  flat last print              {mid[last]:.4f}")
for k in (1, 3, 7):
    dr = (mid[last] - mid[days[-1 - k]]) / k
    print(f"  drift of last {k} day(s) ({100*dr:+.2f}c/day) {mid[last] + h * dr:.4f}")
frames, _ = frames_fills()
x = G.crossing(ladder(frames[-1], W28)["rows"])["x"]
print(f"  W-28 ladder crossing ({T(frames[-1]['ts'])})  {x:.4f}  = {100*(x-mid[last]):+.2f}c vs flat")


def dist(sub, label):
    ch = [100 * (mid[d + datetime.timedelta(h)] - mid[d]) for d in sub if d + datetime.timedelta(h) in mid]
    n = len(ch)
    lo = [sum(c <= t + 1e-6 for c in ch) / n for t in (-1.5, -1.0)]
    mi = sum(-1.0 + 1e-6 < c <= 0.5 + 1e-6 for c in ch)
    print(f"  {label}: n={n} overlapping windows (~{n // h} independent); {h}-day change mean {sum(ch)/n:+.2f}c min {min(ch):+.1f} max {max(ch):+.1f}; "
          f"share <= -1.5c {lo[0]:.2f}, <= -1.0c {lo[1]:.2f}, >= +1.0c {sum(c >= 1 - 1e-6 for c in ch)/n:.2f}")


print(f"\nhistorical {h}-day changes (from D24 mid, print <= 3.34 means a change of about -1.25c or lower; bins are 0.5c)")
dist(days, "all")
dist([d for d in days if d >= last - datetime.timedelta(14)], "windows starting in the last 14 days")
