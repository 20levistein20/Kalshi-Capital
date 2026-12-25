#!/usr/bin/env python3
"""Sensitivity for the one duplicate event: fit both WTI ids of the 2026-11-03 19:30Z close at each horizon, same rules as the main script."""
import importlib.util, time
spec = importlib.util.spec_from_file_location("bf", "/home/claude/kalshi-capital/research/notes/p8-hist-blindfit-2026-12-25.py")
bf = importlib.util.module_from_spec(spec); spec.loader.exec_module(bf)
hm, pr, ev, frames = bf.load(); fts = sorted(frames)
for e in ["K:KXWTI-26NOV0314", "K:KXWTI-26NOV03"]:
    close = min(r["m"]["close"] for r in ev[e]); v = pr[e]["v"]
    for H in (2, 4, 24):
        t = [x for x in fts if x <= close - H * 3600][-1]
        ok = sorted((float(m["strike"]["floor"]), (m["yb"] + m["ya"]) / 2) for m in frames[t].get(e, [])
                    if m.get("yb") and m.get("ya") and m["ya"] > m["yb"] > 0 and 0.03 < (m["yb"] + m["ya"]) / 2 < 0.97)
        if len(ok) < 4: print(e, H, "rungs", len(ok), "not fitted"); continue
        c, s, sse, atb, _ = bf.fit([a for a, _ in ok], [b for _, b in ok])
        print(e, H, "rungs", len(ok), "c %.3f s %.3f print %.2f z %.2f bp %.1f" % (c, s, v, (v - c) / s, 1e4 * (v - c) / c))
