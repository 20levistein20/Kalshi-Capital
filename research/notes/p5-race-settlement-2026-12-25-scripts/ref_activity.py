"""PART 2 support: does the perp's index `ref` (the bot's S) keep moving outside the settlement source's session hours, and how old is it?
Per perp, by proxy session class (see perp_vs_barriers.session; the class is a PROXY, the rule text gives no hours): the share of 30-min bars
whose ref differs from the previous bar's, from data/meta/perp_bars.json since the relaunch; and ref age (frame ts - ref_ts) on the frames that carry ref_ts."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *   # noqa
from perp_vs_barriers import session   # noqa

bars = jl(DATA / "meta" / "perp_bars.json", {})
REL = 1797723000.0
for k in ("KXGOLDPERP", "KXSILVERPERP", "KXWTIFUTURE"):
    rows = [r for r in bars[k] if r[0] >= REL]
    st = {}
    for a, b in zip(rows, rows[1:]):
        c = session(b[0] - 900)           # the bar interval's midpoint class
        s = st.setdefault(c, [0, 0])
        s[1] += 1
        if b[2] != a[2]:
            s[0] += 1
    print("%-13s ref changed vs previous 30-min bar, by proxy class [changed/total]: %s" % (k, {c: "%d/%d" % tuple(v) for c, v in sorted(st.items())}))
print()
fr = frames()
for k in ("KXGOLDPERP", "KXSILVERPERP", "KXWTIFUTURE"):
    ages = [(f["ts"], f["ts"] - f["perps"]["P:" + k]["ref_ts"]) for f in fr if "P:" + k in f["perps"] and f["perps"]["P:" + k].get("ref_ts")]
    if not ages:
        print(k, "no ref_ts on any frame"); continue
    print("%s: ref_ts present on %d frames (%s .. %s); ref age min %.0fs, median %.0fs, max %.1f h at %s ; frames with age > 3 h: %d" % (
        k, len(ages), utc(ages[0][0]), utc(ages[-1][0]), min(a for _, a in ages), sorted(a for _, a in ages)[len(ages) // 2], max(a for _, a in ages) / 3600.0,
        utc(max(ages, key=lambda x: x[1])[0]), sum(1 for _, a in ages if a > 3 * 3600)))
last = fr[-1]
for k in ("KXGOLDPERP", "KXSILVERPERP", "KXWTIFUTURE"):
    q = last["perps"]["P:" + k]
    print("last frame %s %s: ref %.4f ref_ts %s (age %.1f h) open %s" % (utc(last["ts"]), k, q["ref"], utc(q["ref_ts"], "%m-%d %H:%M:%SZ") if q.get("ref_ts") else None,
          (last["ts"] - q["ref_ts"]) / 3600.0 if q.get("ref_ts") else float("nan"), q.get("open")))
