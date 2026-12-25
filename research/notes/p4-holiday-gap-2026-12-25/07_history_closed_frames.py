"""How often has RBOB been closed in a frame a live P4 bot ran on, and did any P4-06 / P4-05 fill or gate decision happen in one?  (context for what a 'stand aside while closed' guard would cost)"""
import collections, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *
frames = load_frames()
i6 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
i5 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
def closed(f, t="KXRBOBFUTURE"): return not f["perps"]["P:" + t].get("open")
for nm, i, t in (("P4-06", i6, "KXRBOBFUTURE"), ("P4-05", i5, "KXDIESELFUTURE")):
    fs = frames[i:]
    cl = [f for f in fs if closed(f, t)]
    print(f"{nm}: frames since seating {len(fs)} (ticks {fs[0]['tick']}..{fs[-1]['tick']}); {t} closed in {len(cl)} ({100*len(cl)/len(fs):.0f}%)")
    blocks, cur = [], []
    for f in fs:
        if closed(f, t): cur.append(f)
        elif cur: blocks.append(cur); cur = []
    if cur: blocks.append(cur)
    for b in blocks:
        print(f"   closed block {T(b[0]['ts'])}..{T(b[-1]['ts'])} Z, {len(b)} frames ({(b[-1]['ts']-b[0]['ts'])/3600+0.5:.1f} h)")
for nm, bot, t in (("P4-06", "P4-06", "KXRBOBFUTURE"), ("P4-05", "P4-05", "KXDIESELFUTURE")):
    print(f"\n{nm} fills vs perp state at the frame at or just before each fill:")
    for r in fills_of(bot):
        f = [x for x in frames if x["ts"] <= r["ts"] + 1][-1]
        print(f"   {T(r['ts'])} {r['side']:4s} {r['inst'][-14:]} x{r['qty']} @{r['px']}  frame {T(f['ts'])} perp {t} open={f['perps']['P:'+t].get('open')}")
print("\nRBOB open flag by day (frames), whole ledger:")
d = collections.OrderedDict()
for f in frames:
    d.setdefault(T(f["ts"], "%m-%d"), []).append(int(bool(f["perps"]["P:KXRBOBFUTURE"].get("open"))))
for k, v in d.items():
    print(f"   {k}: {sum(v)}/{len(v)} open frames")
