"""(1) First frame containing KXAAAGASD-26DEC25 and its 0.5 crossing per frame (bot's own crossing())."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

frames, _ = frames_fills()
first, n, nx = None, 0, []
print("frames on 12-24:", sum(f["ts"] >= DAY for f in frames), "| newest frame:", T(frames[-1]["ts"]))
prev = None
for f in frames:
    e = ladder(f, D25)
    if e is None:
        if first is None and f["ts"] >= DAY:
            prev = f["ts"]
        continue
    if first is None:
        first = f["ts"]
        print("last frame without D-25:", T(prev), "| first frame with D-25:", T(first))
        print("frame        rungs two-sided  crossing  half-spread  rung values (strike:value)")
    n += 1
    cx = G.crossing(e["rows"])
    two = sum(m.yb is not None and m.ya is not None for _k, _v, m in e["rows"])
    if cx:
        nx.append(cx["x"])
    print(f"{T(f['ts'])}  {len(e['rows']):5d} {two:9d}  {'%.4f' % cx['x'] if cx else '   none'}  "
          f"{'%.4f' % cx['hs'] if cx else '-':>11}  " + " ".join(f"{k:.3f}:{v:.3f}" for k, v, m in e["rows"] if v is not None and 0.02 < v < 0.98))
print(f"\nD-25 frames n={n}, with crossing n={len(nx)}, crossing min {min(nx):.4f} max {max(nx):.4f} last {nx[-1]:.4f}")
print("note: data/snaps drops vol24=0 markets, so the first frame is an upper bound on the listing time.")
