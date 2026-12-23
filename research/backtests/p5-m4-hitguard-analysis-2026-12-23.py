#!/usr/bin/env python3
"""Tables for research/notes/p5-m4-hitguard-2026-12-23.md from the replay log (read-only on the log).
  python3 research/backtests/p5-m4-hitguard-analysis-2026-12-23.py > research/backtests/p5-m4-hitguard-analysis-2026-12-23.out.txt"""
import collections, gzip, json, pathlib, re
ROOT = pathlib.Path(__file__).resolve().parents[2]
o = json.load(gzip.open(ROOT / "research/backtests/p5-m4-hitguard-replay-2026-12-23.out.json.gz", "rt"))
print("frames", len(o["frames"]))
def short(mid):
    m = re.match(r"K:KX([A-Z]+?)(HIGHM|LOWM|MAX|MIN)-[0-9A-Z]+-T([0-9P]+)", mid)
    return f"{m.group(1)} {m.group(2)} T{m.group(3).replace('P','.')}" if m else mid
for v in ("m3", "m4", "m4_guard0"):
    for mode in ("iso", "seq"):
        lg = o[f"{v}_{mode}"]
        c = collections.Counter(); best = {}
        for t in lg["ticks"]:
            for r in t.get("rungs", []):
                if r.get("monthly"):
                    c[r["cls"]] += 1
                if r.get("held") or not r.get("quote_ok"):
                    continue
                for side, k in (("Y", "ey"), ("N", "en")):
                    x = r.get(k)
                    if x is not None and (r["cls"] not in best or x > best[r["cls"]][0]):
                        best[r["cls"]] = (x, short(r["id"]), side, t["ts"])
        oc = collections.Counter((short(od.get("market", od.get("id", "?"))) if isinstance(od, dict) else "?") for od in lg["orders"])
        print(f"\n== {v} {mode}: orders {len(lg['orders'])} {dict(oc)}  rung-frames by class {dict(c)}")
        for cl, b in sorted(best.items()):
            print(f"   best gated net edge, class {cl}: {b[0]:+.3f} {b[1]} {b[2]} ts {b[3]:.0f}")
