"""Exploration: which close days exist for KXGOLDD/KXSILVERD/KXWTI/KXCOPPERD, candle-based vs recorded."""
import sys, time, collections
sys.path.insert(0, "/home/claude/kalshi-capital/scripts"); sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel
DATA = "/home/claude/kalshi-capital/data"
SER = {"KXGOLDD", "KXSILVERD", "KXWTI", "KXCOPPERD"}
def d(ts): return time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))
res = panel.outcomes(DATA)
closes = collections.defaultdict(set)   # series -> set of (event, close)
src = collections.defaultdict(lambda: collections.defaultdict(set))
nfr = collections.Counter()
for fr in panel.history_frames(DATA):
    nfr["hist"] += 1
    for m in fr["markets"]:
        if m.get("series") in SER:
            src[m["series"]]["hist"].add((m["event"], m["close"]))
for fr in panel.frames(DATA):
    nfr["rec"] += 1
    for m in fr.get("markets") or []:
        if m.get("series") in SER:
            src[m["series"]]["rec"].add((m["event"], m["close"]))
print(nfr)
for s in sorted(src):
    for k in ("hist", "rec"):
        ev = sorted(src[s][k], key=lambda x: x[1])
        print(s, k, len(ev), "events", d(ev[0][1]) if ev else None, "->", d(ev[-1][1]) if ev else None)
    both = src[s]["hist"] & src[s]["rec"]
    print("  overlap events", len(both))
# example rec event closes
for s in ("KXGOLDD","KXSILVERD"):
    ev = sorted(src[s]["rec"], key=lambda x: x[1])
    print(s, [(e, d(c)) for e, c in ev])
# history frames last ts
last = None
for fr in panel.history_frames(DATA): last = fr["ts"]
print("last hist frame", d(last))
first=None
for fr in panel.frames(DATA):
    first = fr["ts"]; break
print("first rec frame", d(first))
