"""Any live fill by P4-05 / P4-06 (or any P4 bot) after the perp close 12-24 18:46:29Z?"""
from h import *
CLOSE = 1798137989
for bot in ("P4-01", "P4-02", "P4-03", "P4-04", "P4-05", "P4-06"):
    fl = fills_of(bot)
    post = [f for f in fl if f["ts"] >= CLOSE]
    print(bot, "fills total", len(fl), "| last fill", T(fl[-1]["ts"], "%m-%d %H:%M:%S") if fl else "-", "| fills at/after the close:", len(post))
import glob, json
n = 0
for f in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
    for line in open(f):
        r = json.loads(line)
        if r["ts"] >= CLOSE and r.get("pod") == "P4":
            n += 1
print("all P4-pod fills at/after the close (any bot):", n)
