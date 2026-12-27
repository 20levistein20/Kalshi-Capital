"""Recorded frames (12-19 on): gold/silver rungs at each frame 0.5-1.5h before close; shows mids and outcomes."""
import sys, time
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel
DATA = "/home/claude/kalshi-capital/data"
res = panel.outcomes(DATA)
def d(ts): return time.strftime("%m-%d %H:%M", time.gmtime(ts))
for fr in panel.frames(DATA):
    ts = fr["ts"]
    for s in ("KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI"):
        rows = [m for m in fr.get("markets") or [] if m.get("series") == s and m.get("close") and 0.4 <= (m["close"]-ts)/3600 <= 1.6 and (m.get("strike") or {}).get("type") == "greater"]
        if not rows: continue
        print(d(ts), s, "close", d(rows[0]["close"]), "h=%.2f" % ((rows[0]["close"]-ts)/3600), "n=%d" % len(rows))
        for m in sorted(rows, key=lambda m: m.get("strike", {}).get("floor") or 0):
            if m.get("yb") is None or m.get("ya") is None: continue
            mid = (m["yb"]+m["ya"])*50
            if 5 <= mid <= 95:
                print("    ", m["id"], "yb %.2f ya %.2f mid %.1f ybs %s res %s" % (m["yb"], m["ya"], mid, m.get("ybs"), res.get(m["id"])))
