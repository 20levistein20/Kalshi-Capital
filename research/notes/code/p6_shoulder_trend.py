#!/usr/bin/env python3
"""Trend of each series over the candle sample, from the settlement prints of its daily ladder (panel.prints). Read-only.
Run: python3 -I research/notes/code/p6_shoulder_trend.py"""
import sys, math, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel
pr = panel.prints(str(ROOT / "data"))
for s in ("KXGOLDD", "KXSILVERD", "KXWTI", "KXCOPPERD"):
    rows = sorted((v["close"], float(v["v"])) for v in pr.values() if v.get("series") == s and v.get("close"))
    a, b = rows[0], rows[-1]
    print(s, len(rows), time.strftime("%F", time.gmtime(a[0])), a[1], "->", time.strftime("%F", time.gmtime(b[0])), b[1],
          "%+.1f%%" % (100 * math.log(b[1] / a[1])), "mean log move per close day bp %.1f" % (10000 * math.log(b[1] / a[1]) / (len(rows) - 1)))
