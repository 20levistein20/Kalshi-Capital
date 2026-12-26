#!/usr/bin/env python3
"""Cross-check for audit (a): where a candle frame (history_frames, ts = end of the hour) overlaps a RECORDED frame
(panel.frames) of the same market within 150 s, compare the candle's closing yb/ya with the recorded yb/ya.
If the candle close is as of its ts, they agree; if it is stale (an earlier quote) they differ."""
import sys, collections, statistics as st
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine import panel
DATA = "/home/claude/kalshi-capital/data"
SER = ("KXAAAGASD", "KXDIESELD")
hist = {}
for fr in panel.history_frames(DATA, start=1797000000):
    for m in fr["markets"]:
        if m.get("series") in SER:
            hist[(m["id"], fr["ts"])] = (m.get("yb"), m.get("ya"), m.get("volh"))
print("history rows since 2026-12-11:", len(hist), "last candle ts", max(t for _, t in hist) if hist else None)
rec = collections.defaultdict(list)
n_fr = 0
for fr in panel.frames(DATA, start=1797000000):
    n_fr += 1
    for m in fr["markets"]:
        if m.get("series") in SER:
            rec[m["id"]].append((fr["ts"], m.get("yb"), m.get("ya")))
print("recorded frames since then:", n_fr, "markets", len(rec))
same = diff = 0; dy = []; cmp_ = 0; ex = []
for (mid, ts), (yb, ya, vh) in hist.items():
    best = None
    for t2, b2, a2 in rec.get(mid, []):
        if abs(t2 - ts) <= 150 and (best is None or abs(t2 - ts) < abs(best[0] - ts)):
            best = (t2, b2, a2)
    if best is None:
        continue
    cmp_ += 1
    if yb is not None and best[1] is not None:
        d = yb - best[1]
        dy.append(d)
        if abs(d) < 1e-9: same += 1
        else: diff += 1; ex.append((mid[-14:], ts, yb, best[1], ya, best[2]))
print(f"compared {cmp_} (market, hour-end) pairs; both-bid present {len(dy)}; identical bid {same}; different {diff}")
if dy: print("mean |bid diff| cents:", st.mean(abs(x) for x in dy) * 100, " max", max(abs(x) for x in dy) * 100)
for e in ex[:10]: print("  diff example", e)
