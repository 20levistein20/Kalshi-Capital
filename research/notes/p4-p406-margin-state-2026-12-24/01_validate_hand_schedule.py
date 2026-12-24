"""Validate the hand-margin schedule (0.75 / 0.93 from 12-22 11:10Z / 0.75 from 12-23 ~17:20Z) by replaying the real P4-06 on
every recorded frame since seating with the real fill timeline and comparing the funnel counters with the live account.
Also tries two alternative flip times to show the counters are not sensitive to the flip tick within one frame."""
import json, sys, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import common as C
from common import *

frames = load_frames(); fills = p4_06_fills()
start = next(i for i, f in enumerate(frames) if f["ts"] >= 1797895440.76 - 1)
live = json.load(open(ROOT / "data/accounts/P4-06.json"))["mem"]
print("frames", len(frames), T(frames[0]["ts"]), "->", T(frames[-1]["ts"]), "; replay from", T(frames[start]["ts"]))
print("live fn ", live["fn"]); print("live efn", live["efn"]); print("live last margin shown", live["cnt"]["margin"], "gate", live["cnt"]["gate"])
res = {}
for name, flip in (("flip 17:20Z", 1798046400.0), ("never flips back (0.93 to end)", 9e12), ("flip 12-23 13:11Z (the thesis-flipped tick)", 1798031479.0 - 1)):
    C.FLIP_TS = flip
    rows = run_gas(frames, fills, lambda ts: C.margin_at(ts), start=start)
    fn = collections.Counter(r["gate"] for r in rows); efn = collections.Counter(g for r in rows for g in r["ev"].values())
    acts = [(r["t"], r["orders"], r["closes"]) for r in rows if r["orders"] or r["closes"]]
    print("\n==", name, "\n replay fn ", dict(fn), "\n replay efn", dict(efn), "\n last margin_used", rows[-1]["margin_used"], "gate", rows[-1]["gate"], "ticks with actions", len(acts))
    res[name] = {"fn": dict(fn), "efn": dict(efn), "actions": len(acts), "last_margin_used": rows[-1]["margin_used"]}
    if name == "flip 17:20Z":
        for a in acts: print("   ", a[0], [(o[0][-12:], o[1], o[3]) for o in a[1]], [c[0][-12:] for c in a[2]])
json.dump({"live_fn": live["fn"], "live_efn": live["efn"], "replays": res}, open("01_validate_hand_schedule.json", "w"), indent=1)
