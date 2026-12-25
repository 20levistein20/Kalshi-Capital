"""Fidelity check of the replay harness (common.make_ctx + the live bot): re-run the frame at which P5-02 actually bought the gold NO
(ledger: 12-24 06:33:47Z, 10 NO at 0.38, fair 0.541, tag 'touch N edge 0.062') and compare. Read-only; does not touch the ledger."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *   # noqa

fills = [json.loads(l) for fn in sorted(glob.glob(str(DATA / "fills" / "*.jsonl"))) for l in open(fn) if '"P5-02"' in l]
buy = [f for f in fills if f["side"] == "buy"][0]
print("ledger fill: %s %s qty %s px %s fee %s fair %s edge %s tag %r" % (utc(buy["ts"], "%m-%d %H:%M:%SZ"), buy["inst"], buy["qty"], buy["px"], buy["fee"], buy["fair"], buy["edge"], buy["tag"]))
hist = load_hist()
fr = min(frames(), key=lambda f: abs(f["ts"] - buy["ts"]))
print("nearest recorded frame: %s (%.0f s from the fill)" % (utc(fr["ts"], "%m-%d %H:%M:%SZ"), abs(fr["ts"] - buy["ts"])))
ctx = make_ctx(fr, hist=hist, cash=5000.0)
TouchRace().on_tick(ctx)
for o in ctx.orders:
    print("replayed order: %s %s qty %s limit %s fair %.4f tag %r" % (o["side"], o["inst"], o["qty"], o["limit"], o["fair"], o["tag"]))
print("(replayed qty is the REQUESTED size; the ledger's 10 is what the book depth allowed)")
