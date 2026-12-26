"""Read-only: which KXBRENTD rungs did the recorded frames show 0.4-1.6 h before the close, and were any two-sided with a YES mid in 10-25c?
Run from the repo root: python3 research/notes/p1-brent-shoulder-bot-2026-12-26.recorded-window.py"""
import sys
sys.path.insert(0, ".")
from pathlib import Path
from engine import panel

rows = {}
for fr in panel.frames(Path("data")):
    ts = fr["ts"]
    for m in fr["markets"]:
        if m.get("series") != "KXBRENTD" or not m.get("close") or m["close"] <= ts:
            continue
        h = (m["close"] - ts) / 3600
        if 0.4 <= h <= 1.6:
            rows.setdefault((m["event"][-9:], round(h, 2)), []).append((m.get("yb"), m.get("ya")))
for k in sorted(rows):
    r = rows[k]
    two = [(a, b) for a, b in r if a and b]
    print(k, "rungs", len(r), "two-sided", len(two), "mids", sorted(round((a + b) / 2, 3) for a, b in two)[:14])
